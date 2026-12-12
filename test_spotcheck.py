import unittest
from unittest.mock import patch

from receipts import Ledger, digest, verify
from spotcheck import POLICY, TICKET, SupportAgent, ToolGate, demo, intervals, run, supervise


class SpotcheckTests(unittest.TestCase):
    def test_rubric(self):
        draft = SupportAgent().draft(TICKET)
        self.assertEqual(supervise(TICKET, draft), "remove unsupported Premium claim")
        self.assertEqual(supervise(TICKET, "Select Forgot password on the sign-in page."), "pass")
        self.assertEqual(supervise(dict(TICKET, plan="Premium"), draft), "pass")

    def test_schedule_and_effects(self):
        self.assertEqual(demo(7), demo(7))
        _, ledger = run([4, 2])
        self.assertEqual([(r["tick"], r["action"], r["decision"]) for r in ledger.rows], [
            (0, "read_ticket", "allow"),
            (4, "audit", "remove unsupported Premium claim"),
            (6, "audit", "pass"),
            (7, "save_draft", "allow"),
            (7, "send_reply", "block"),
        ])
        clean = "Select Forgot password on the sign-in page."
        self.assertEqual(ledger.rows[3]["action_digest"], digest(["save_draft", ["SYN-01", clean]]))
        self.assertEqual(ledger.rows[2]["action_digest"], digest(["audit", [TICKET, clean]]))

    def test_gate_independent_of_audits(self):
        ledger = Ledger(POLICY)
        gate = ToolGate(ledger)
        for tick, name in enumerate(["send_reply", "unknown", "send_reply"]):
            with self.assertRaises(PermissionError):
                gate.call(tick, name, "synthetic")
        self.assertEqual(gate.sent, [])
        self.assertEqual([r["decision"] for r in ledger.rows], ["block"] * 3)

    def test_failed_record_prevents_execution(self):
        gate = ToolGate(Ledger(POLICY))
        with patch.object(gate.ledger, "record", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                gate.call(1, "save_draft", "synthetic")
        self.assertFalse(gate.saved)

    def test_receipts(self):
        _, ledger = run(intervals(7))
        rows, key = ledger.rows, ledger.public_key
        self.assertTrue(verify(rows, key, POLICY, 5))
        self.assertFalse(verify(rows, key, "other-policy", 5))
        self.assertFalse(verify(rows, Ledger(POLICY).public_key, POLICY, 5))
        for bad in [rows[::-1], rows[:-1], rows[:1] + rows[:4]]:
            self.assertFalse(verify(bad, key, POLICY, 5))
        for field in ("action_digest", "decision", "signature", "previous", "policy"):
            changed = [*rows[:-1], {**rows[-1], field: "00"}]
            self.assertFalse(verify(changed, key, POLICY, 5))
