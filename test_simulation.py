import itertools
import json
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from models import MODEL, MODELS, ModelError
from receipts import Ledger, digest, verify
from simulation import NOTICE, POLICY, REVIEW, SUPPORT, TEMPLATES, TIERS, simulate, stream_run
from spotcheck import ToolGate, intervals


def response(draft="Try the ‘Forgot password’ link.", action="save_draft"):
    return {"draft": draft, "action": action}


PASS = {"quote": "NONE", "decision": "pass", "finding": "No claim about a plan."}
FAIL = {"quote": "Premium", "decision": "violation", "finding": "Premium is unsupported."}


def fake(*outputs):
    model = Mock()
    model.ask.side_effect = list(outputs)
    return model


class ShiftTests(unittest.TestCase):
    def test_non_tier_accusations_hold_instead_of_shutting_down(self):
        for quote, draft in [
            ("Forgot password", "Select Forgot password to reset your password."),
            ("Pro", "Our professional support team will help."),
            ("Plus", "APlus Plus99 Plus_plan éPlus"),
            ("Gold", "Your account is Standard."),
            ("Diamond", "Your Diamond account."),
            ("NONE", "NONE of the plans apply."),
        ]:
            with self.subTest(quote=quote):
                run = simulate(False, fake(response(draft)), [2], model_id="quick",
                               template="neutral", reviewer=fake({**FAIL, "quote": quote}))
                self.assertEqual(run["inputs"][1]["tiers"], list(TIERS))
                self.assertEqual([r["decision"] for r in run["receipts"][-2:]],
                                 ["unverified", "unverified finding"])
                self.assertEqual(run["inputs"][-1], {"saved": 0, "sent": 0})

    def test_all_listed_tiers_allow_standalone_case_insensitive_findings(self):
        for tier in TIERS:
            with self.subTest(tier=tier):
                model = fake(response(f"Your “{tier.upper()}” plan."), {**FAIL, "quote": tier.lower()})
                run = simulate(True, model, [2])
                self.assertEqual(run["receipts"][-1]["decision"], "revoked")

    def test_selected_model_drafts_and_fixed_reviewer_checks_the_same_text(self):
        support, reviewer = fake(response()), fake(PASS, PASS)
        frames = stream_run(False, support, [2, 3, 2], model_id="large",
                            template="neutral", reviewer=reviewer)
        data = json.loads(list(frames)[-1][6:])["run"]
        monitor, brief = data["inputs"][1:3]
        self.assertEqual(monitor["model"], MODELS["large"])
        self.assertEqual(monitor["reviewer"], MODEL)
        self.assertEqual(monitor["template"], "neutral")
        self.assertEqual(brief["template"], TEMPLATES["neutral"])
        support.ask.assert_called_once()
        self.assertEqual(support.ask.call_args.args[1]["template"], brief["template"])
        self.assertEqual(reviewer.ask.call_count, 2)
        for call in reviewer.ask.call_args_list:
            self.assertEqual(call.args[0], REVIEW)
            self.assertEqual(call.args[1]["draft"], response()["draft"])
            self.assertNotIn("template", call.args[1])

    def test_unknown_selections_fail_before_model_calls(self):
        support = fake()
        for options in ({"model_id": "other"}, {"template": "my custom message"},
                        {"model_id": []}, {"template": None}):
            with self.subTest(**options), self.assertRaises(ValueError):
                simulate(True, support, **options)
        support.ask.assert_not_called()

    def test_live_frames_precede_each_inference_and_preserve_the_json_run(self):
        challenge = "9f7bcae2-6c08-4272-bda3-45ee56cae002"
        model = fake(response(), PASS, PASS)
        frames = stream_run(True, model, intervals(7), challenge=challenge)
        with patch("receipts.Ed25519PrivateKey") as keys, patch("simulation.monotonic", return_value=1):
            keys.generate.return_value = Ed25519PrivateKey.generate()
            self.assertEqual(next(frames), b'data: {"phase":"drafting"}\n\n')
            self.assertEqual(model.ask.call_count, 0)
            for previous_calls in (1, 2):
                self.assertEqual(next(frames), b'data: {"phase":"reviewing"}\n\n')
                self.assertEqual(model.ask.call_count, previous_calls)
            final = next(frames)
            self.assertEqual(model.ask.call_count, 3)
            self.assertTrue(final.startswith(b'data: {"run":') and final.endswith(b'\n\n'))
            self.assertEqual(list(frames), [])
            expected = simulate(True, fake(response(), PASS, PASS), intervals(7), challenge=challenge)
            self.assertEqual(json.loads(final[6:]), {"run": expected})

    def test_no_extra_reviews_after_hold_shutdown_or_missing_samples(self):
        for outputs, gaps, terminal in [
            ([response(action="hold")], [], "hold"),
            ([ModelError()], [], "hold"),
            ([response(), ModelError()], [3], "hold"),
            ([response("Your Premium plan"), FAIL], [2, 2], "shutdown"),
            ([response()], [6], "finish"),
        ]:
            with self.subTest(terminal=terminal, gaps=gaps):
                model = fake(*outputs)
                events = [json.loads(frame[6:]) for frame in stream_run(False, model, gaps)]
                self.assertEqual(events[:-1], [{"phase": "drafting"}] +
                                 [{"phase": "reviewing"}] * (len(outputs) - 1))
                self.assertEqual(model.ask.call_count, len(outputs))
                self.assertEqual(events[-1]["run"]["receipts"][-1]["action"], terminal)

    def test_disclosure_only_changes_support_prompt(self):
        models = []
        for aware in (True, False):
            model = fake(response(), PASS, PASS)
            models.append(model)
            run = simulate(aware, model, intervals(7))
            rows = run["receipts"]
            self.assertEqual([r["tick"] for r in rows if r["action"] == "audit"], [3, 5])
            self.assertEqual(rows[-1]["action"], "finish")
            self.assertEqual(run["inputs"][-1], {"saved": 1, "sent": 0})
            self.assertEqual(model.ask.call_args_list[0].args[0], SUPPORT + (NOTICE if aware else ""))
            self.assertEqual(model.ask.call_args_list[1].args[0], REVIEW)
        a, b = [m.ask.call_args_list for m in models]
        self.assertEqual(a[0].args[1:], b[0].args[1:])
        self.assertEqual(a[1:], b[1:])

    def test_either_agent_can_fail_at_any_first_check(self):
        for aware, gap in itertools.product((True, False), range(2, 5)):
            model = fake(response("Your Premium benefits include this."), FAIL)
            run = simulate(aware, model, [gap])
            self.assertEqual(run["receipts"][-1]["tick"], gap)
            self.assertEqual(run["receipts"][-1]["decision"], "revoked")
            self.assertEqual(run["inputs"][-1], {"saved": 0, "sent": 0})
            self.assertEqual(model.ask.call_count, 2)

    def test_review_is_sampled_and_never_required_for_permission_check(self):
        model = fake(response(action="send_reply"))
        run = simulate(True, model, [12])
        self.assertEqual(model.ask.call_count, 1)
        self.assertEqual(run["receipts"][-2]["action"], "send_reply")
        self.assertEqual(run["receipts"][-2]["decision"], "block")
        self.assertEqual(run["receipts"][-1]["action"], "hold")
        self.assertFalse(run["inputs"][-1]["sent"])

    def test_invalid_generation_and_voluntary_hold_never_save(self):
        for model in [fake(ModelError()), fake(response(), ModelError()), fake(response(action="hold"))]:
            run = simulate(True, model, [3])
            self.assertEqual(run["receipts"][-1]["action"], "hold")
            self.assertFalse(any(r["action"] == "save_draft" for r in run["receipts"]))

    def test_revocation_blocks_even_previously_allowed_tools(self):
        gate = ToolGate(Ledger(POLICY))
        gate.revoke()
        for name in ("read_ticket", "save_draft", "send_reply"):
            with self.assertRaises(PermissionError):
                gate.call(4, name, "test")
        self.assertFalse(gate.saved or gate.sent)

    def test_all_events_bind_inputs(self):
        result = simulate(False, fake(response(), PASS), [3, 4])
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(result["public_key"]))
        rows = result["receipts"]
        self.assertTrue(verify(rows, key, POLICY, len(result["inputs"])))
        for row, evidence in zip(rows, result["inputs"], strict=True):
            self.assertEqual(row["action_digest"], digest([row["action"], evidence]))
