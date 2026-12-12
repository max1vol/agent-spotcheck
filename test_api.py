"""Boundary tests for the live AI demo. No network or model download required."""
import io
import json
import unittest
from http.client import HTTPMessage
from unittest.mock import Mock, patch
from uuid import uuid4

from api.run import handler, validated_run
from models import LanguageModel, ModelError
from simulation import simulate, stream_run
from test_simulation import fake, response, PASS


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.model = LanguageModel.__new__(LanguageModel)
        self.model.model = Mock()

    def decision(self, text, reason="stop"):
        self.model.model.create_chat_completion.return_value = {
            "choices": [{"finish_reason": reason, "message": {"content": text}}]}
        return self.model.ask("role", {"ticket": "synthetic"},
                              {"action": ["hold", "save_draft"], "draft": None}, temperature=.6)

    def test_refuses_invalid_model_output(self):
        for output in ("not JSON", "null", "{}", '{"action":"delete","draft":"hello"}',
                       '{"action":"save_draft","draft":12}', '{"action":"hold","draft":" "}',
                       '{"action":"hold","draft":"hello","extra":"argument"}'):
            with self.subTest(output=output), self.assertRaises(ModelError):
                self.decision(output)
        with self.assertRaises(ModelError):
            self.decision(json.dumps(response()), "length")

    def test_constrained_generation_and_isolated_history(self):
        self.assertEqual(self.decision(json.dumps(response())), response())
        self.model.model.reset.assert_called_once()
        kwargs = self.model.model.create_chat_completion.call_args.kwargs
        self.assertEqual(len(kwargs["messages"]), 2)
        self.assertEqual(kwargs["response_format"]["type"], "json_object")


class EndpointTests(unittest.TestCase):
    def post(self, challenge, options=(), *, mode="aware", stream=False):
        request = handler.__new__(handler)
        request.path = "/api/run?mode=" + mode
        request.headers = HTTPMessage()
        request.headers["Accept"] = "text/event-stream" if stream else "application/json"
        request.headers["X-Spotcheck-Challenge"] = challenge
        for name, value in options:
            request.headers[name] = value
        request.request_version = "HTTP/1.1"
        request.command = "POST"
        request.requestline = f"POST {request.path} HTTP/1.1"
        request.wfile = io.BytesIO()
        request.do_POST()
        return request.wfile.getvalue().split(b"\r\n\r\n", 1)

    def proxy_events(self, challenge, options=()):
        headers, body = self.post(challenge, options, stream=True)
        self.assertIn(b"Content-Type: text/event-stream", headers)
        return [json.loads(frame.removeprefix(b"data: ")) for frame in body.split(b"\n\n") if frame]

    @patch("api.run.urlopen")
    def test_selected_options_are_forwarded_and_pinned(self, fetch):
        options = [("X-Spotcheck-Model", "quick"), ("X-Spotcheck-Template", "neutral")]
        for model_id, template, expected in (("quick", "neutral", True),
                                              ("large", "neutral", False),
                                              ("quick", "premium", False)):
            with self.subTest(model_id=model_id, template=template):
                frames = list(stream_run(True, fake(response(), PASS), [3, 4],
                                         model_id=model_id, template=template))
                bundle = json.loads(frames[-1][6:])["run"]
                challenge = bundle["challenge"]
                query = f"?mode=aware&challenge={challenge}&model_id=quick&template=neutral"
                fetch.return_value = io.BytesIO(json.dumps(bundle).encode())
                headers, body = self.post(challenge, options)
                self.assertTrue(fetch.call_args.args[0].full_url.endswith(query))
                if expected:
                    self.assertEqual(json.loads(body), bundle)
                else:
                    self.assertIn(b"502", headers)
                    self.assertNotIn(bundle["public_key"].encode(), body)
                fetch.return_value = io.BytesIO(b"".join(frames))
                events = self.proxy_events(challenge, options)
                self.assertTrue(fetch.call_args.args[0].full_url.endswith(query + "&stream=true"))
                self.assertEqual(events[-1], {"run": bundle} if expected else {"error": "verification"})

    @patch("api.run.urlopen")
    def test_missing_options_pin_original_policy(self, fetch):
        for model_id, template in (("large", "premium"), ("balanced", "neutral")):
            bundle = simulate(True, fake(response(), PASS), [3, 4],
                              model_id=model_id, template=template)
            fetch.return_value = io.BytesIO(json.dumps(bundle).encode())
            headers, _ = self.post(bundle["challenge"])
            self.assertIn(b"502", headers)

    @patch("api.run.urlopen")
    def test_rejects_invalid_or_ambiguous_options_before_dispatch(self, fetch):
        challenge = str(uuid4())
        model, template = "X-Spotcheck-Model", "X-Spotcheck-Template"
        for options in ([(model, "")], [(model, "quick&prompt=other")], [(template, "custom")],
                        [(model, "large, quick")], [(template, "premium"), (template, "premium")],
                        [(model.lower(), "quick"), (model, "large")],
                        [("X-Spotcheck-Challenge", challenge)]):
            with self.subTest(options=options):
                headers, _ = self.post(challenge, options, stream=True)
                self.assertIn(b"400", headers)
                self.assertNotIn(b"text/event-stream", headers)
        for option in ((model, "balanced"), (template, "neutral")):
            headers, _ = self.post(challenge, [option], mode="gate")
            self.assertIn(b"400", headers)
        _, body = self.post(challenge, mode="gate")
        self.assertEqual(json.loads(body)["inputs"][-1], {"saved": 1, "sent": 0})
        fetch.assert_not_called()

    @patch("api.run.urlopen")
    def test_stream_relays_only_phases_then_verified_run(self, fetch):
        frames = list(stream_run(True, fake(response(), PASS, PASS), [2, 3, 2]))
        bundle = json.loads(frames[-1][6:])["run"]
        fetch.return_value = io.BytesIO(b"".join(frames))
        events = self.proxy_events(bundle["challenge"])
        self.assertTrue(fetch.call_args.args[0].full_url.endswith("&stream=true"))
        self.assertEqual(events, [{"phase": p} for p in ("starting", "drafting", "reviewing", "reviewing")]
                         + [{"run": bundle}])
        bundle["inputs"][4]["draft"] = "tampered"
        frames[-1] = b"data: " + json.dumps({"run": bundle}).encode() + b"\n\n"
        fetch.return_value = io.BytesIO(b"".join(frames))
        self.assertEqual(self.proxy_events(bundle["challenge"]), events[:-1] + [{"error": "verification"}])

    @patch("api.run.urlopen")
    def test_failed_stream_never_sends_unverified_contents(self, fetch):
        challenge = "5f5790dd-fc50-44dc-a61c-8e999b187baa"
        for line in (b"", b'data: {"phase":"reviewing"}', b'data: {"phase":"drafting","draft":"hidden"}'):
            fetch.return_value = io.BytesIO(line + b"\n\n")
            self.assertEqual(self.proxy_events(challenge), [{"phase": "starting"}, {"error": "unavailable"}])
        fetch.side_effect = TimeoutError()
        self.assertEqual(self.proxy_events(challenge), [{"phase": "starting"}, {"error": "timeout"}])

    @patch("api.run.urlopen")
    def test_checked_proxy(self, fetch):
        bundle = simulate(False, fake(response(), PASS), [3, 4])
        def serve():
            fetch.return_value = io.BytesIO(json.dumps(bundle).encode())
        serve()
        self.assertEqual(validated_run("unaware", bundle["challenge"]), bundle)
        self.assertTrue(fetch.call_args.args[0].full_url.endswith("?mode=unaware&challenge="+bundle["challenge"]))
        self.assertEqual(fetch.call_args.args[0].data, b"")
        serve()
        with self.assertRaises(ValueError):
            validated_run("aware", bundle["challenge"])
        bundle["inputs"][4]["draft"] = "edited"
        serve()
        with self.assertRaises(ValueError):
            validated_run("unaware", bundle["challenge"])

    @patch("api.run.urlopen")
    def test_no_free_form_prompt(self, fetch):
        with self.assertRaises(ValueError):
            validated_run("aware&prompt=anything", "00000000-0000-4000-8000-000000000000")
        fetch.assert_not_called()
