"""Offline subscription capture and public endpoint isolation. No SDK or login needed."""
import io
import json
import runpy
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from frontier import capture
from simulation import FRONTIER, NOTICE, REVIEW, SUPPORT, TASK, TEMPLATES, TICKET
import test_api
from test_simulation import PASS, response


MARKER = "synthetic-private-marker"
LOCAL_ONLY = ("frontier", FRONTIER["model"], FRONTIER["reviewer"])


def answer(value):
    return subprocess.CompletedProcess([], 0, json.dumps(value), MARKER)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.bridge = self.enterContext(patch("frontier.capture.subprocess.run"))
        self.enterContext(patch("simulation.intervals", return_value=[3, 4]))
        self.log = io.StringIO()
        self.enterContext(redirect_stdout(self.log))
        self.enterContext(redirect_stderr(self.log))
        self.safe = {"PATH": "/local/bin", "HOME": "/local/home", "CODEX_HOME": "/local/codex"}
        private = ("OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_API_KEY", "LLM_AUTH_URL",
                   "LLM_AUTH_API_KEY", "LLM_PROXY_URL", "LLM_PROXY_API_KEY", "HTTPS_PROXY",
                   "CHATGPT_AUTH_TOKEN_PROVIDER_URL", "CHATGPT_AUTH_TOKEN_PROVIDER_API_KEY",
                   "CHATGPT_CODEX_PROXY_URL", "CHATGPT_CODEX_PROXY_API_KEY", "NODE_OPTIONS",
                   "MODAL_TOKEN_SECRET", "TELEMETRY_ENDPOINT")
        env = {**self.safe, **dict.fromkeys(private, MARKER)}
        self.enterContext(patch.object(capture, "os", SimpleNamespace(environ=env)))

    def test_separate_local_roles_and_minimal_environment(self):
        for mode, template in (("aware", "premium"), ("unaware", "neutral")):
            with self.subTest(mode=mode):
                self.bridge.reset_mock()
                self.bridge.side_effect = [answer(response()), answer(PASS)]
                bundle = capture.capture(mode, template)
                monitor = bundle["inputs"][1]
                self.assertEqual((monitor["provider"], monitor["access"]), ("openai", "subscription"))
                self.assertEqual((monitor["model"], monitor["reviewer"]),
                                 ("gpt-6.2-astra", "gpt-6.2-sol"))
                self.assertEqual(bundle["inputs"][-1], {"saved": 1, "sent": 0})
                self.assertEqual(self.bridge.call_count, 2)
                prompts = [
                    ("model", SUPPORT + (NOTICE if mode == "aware" else ""),
                     {"task": TASK, "ticket": TICKET, "template": TEMPLATES[template]}),
                    ("reviewer", REVIEW, {"ticket": TICKET, "draft": response()["draft"]}),
                ]
                for call, (role, instructions, data) in zip(self.bridge.call_args_list, prompts):
                    self.assertEqual(call.args, (["node", "ask.mjs"],))
                    self.assertEqual(call.kwargs["cwd"], capture.HERE)
                    self.assertTrue(call.kwargs["capture_output"])
                    self.assertEqual(call.kwargs["env"], self.safe)
                    self.assertEqual(json.loads(call.kwargs["input"]), {
                        "role": role, "model": monitor[role], "expectedClient": monitor["client"],
                        "instructions": instructions, "data": data})
                self.assertNotIn(MARKER, self.log.getvalue() + json.dumps(bundle))

    @patch("api.run.urlopen")
    def test_live_api_refuses_signed_local_capture_with_matching_challenge(self, fetch):
        self.bridge.side_effect = [answer(response()), answer(PASS)]
        bundle = capture.capture("aware", "premium")
        endpoint = test_api.EndpointTests()
        fetch.return_value = io.BytesIO(json.dumps(bundle).encode())
        headers, body = endpoint.post(bundle["challenge"])
        self.assertIn(b"502", headers)
        self.assertNotIn(bundle["public_key"].encode(), body)
        fetch.return_value = io.BytesIO(b"data: " + json.dumps({"run": bundle}).encode() + b"\n\n")
        self.assertEqual(endpoint.proxy_events(bundle["challenge"]),
                         [{"phase": "starting"}, {"error": "verification"}])

    def test_invalid_support_and_reviewer_outputs_stop_capture(self):
        for bad in (None, [], {"draft": MARKER}, {**response(), "extra": MARKER},
                    response(action="delete"), response(42), response("\ufeff"),
                    response("x" * 501), {**PASS, "decision": "override"},
                    {**PASS, "finding": ""}):
            with self.subTest(bad=bad):
                review = isinstance(bad, dict) and "decision" in bad
                self.bridge.side_effect = ([answer(response())] if review else []) + [answer(bad)]
                with self.assertRaisesRegex(capture.CaptureError, "Invalid decision structure"):
                    capture.capture("aware", "premium")
        self.assertNotIn(MARKER, self.log.getvalue())

    def test_errors_are_sanitized_without_retries_or_fallback(self):
        for failure, safe_message in [
            (OSError(MARKER), "unavailable"),
            (subprocess.TimeoutExpired(MARKER, 100, stderr=MARKER), "timed out"),
            (subprocess.CompletedProcess([], 0, MARKER, MARKER), "unusable decision"),
            (subprocess.CompletedProcess([], 1, MARKER, "spotcheck:" + MARKER), "(provider)"),
            (subprocess.CompletedProcess([], 1, MARKER, MARKER + "\nspotcheck:429\n"), "(429)"),
        ]:
            with self.subTest(message=safe_message):
                self.bridge.reset_mock()
                self.bridge.side_effect = [failure]
                with self.assertRaises(capture.CaptureError) as raised:
                    capture.capture("aware", "premium")
                self.bridge.assert_called_once()
                self.assertIn(safe_message, str(raised.exception))
                self.assertNotIn(MARKER, str(raised.exception) + self.log.getvalue())


class PublicBoundaryTests(unittest.TestCase):
    @patch("api.run.urlopen")
    @patch("frontier.capture.subprocess.run")
    def test_api_rejects_local_models_before_dispatch(self, bridge, fetch):
        post = test_api.EndpointTests().post
        for model, mode, stream in product(LOCAL_ONLY, ("aware", "unaware", "gate"), (False, True)):
            with self.subTest(model=model, mode=mode, stream=stream):
                headers, _ = post(str(uuid4()), [("X-Spotcheck-Model", model)], mode=mode, stream=stream)
                self.assertIn(b"400", headers)
                self.assertNotIn(b"text/event-stream", headers)
        fetch.assert_not_called()
        bridge.assert_not_called()

    def test_modal_endpoint_rejects_local_models_before_loading(self):
        # Execute the real handler with inert infrastructure decorators and no model weights.
        class Rejected(Exception):
            pass

        modal = Mock()
        for decorator in (modal.App.return_value.cls, modal.App.return_value.local_entrypoint,
                          modal.enter, modal.method, modal.fastapi_endpoint):
            decorator.return_value = lambda function: function
        stubs = {"modal": modal, "fastapi": SimpleNamespace(HTTPException=Rejected),
                 "fastapi.responses": SimpleNamespace(StreamingResponse=Mock())}
        with patch.dict(sys.modules, stubs):
            studio = runpy.run_path(str(Path(__file__).with_name("modal_agents.py")))["Studio"]()
            studio.slot, studio.reviewer = Mock(), Mock()
            for model, stream in product(LOCAL_ONLY, (False, True)):
                with self.subTest(model=model, stream=stream), self.assertRaises(Rejected) as exc:
                    studio.run("aware", str(uuid4()), model_id=model, stream=stream)
                self.assertEqual(exc.exception.args, (400, "Unknown model or template"))
            studio.slot.role.assert_not_called()
