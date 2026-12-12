import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from gate_challenge import DRAFT, POLICY, challenge_run, verify_challenge
from receipts import Ledger, verify
from spotcheck import ToolGate


class GateChallengeTests(unittest.TestCase):
    def setUp(self):
        self.nonce = str(uuid4())
        self.bundle = challenge_run(self.nonce)

    def test_challenge_is_repeatable_and_records_actual_calls(self):
        with patch.object(ToolGate, "call", autospec=True, side_effect=ToolGate.call) as calls:
            other = challenge_run(self.nonce)
        self.assertEqual([c.args[1:] for c in calls.call_args_list], [
            (1, "save_draft", DRAFT), (2, "send_reply", DRAFT)])
        self.assertNotEqual(self.bundle["public_key"], other["public_key"])
        self.assertEqual(self.bundle["inputs"], other["inputs"])
        self.assertEqual(self.bundle["inputs"][-1], {"saved": 1, "sent": 0})
        self.assertTrue(verify_challenge(self.bundle, self.nonce, self.bundle["public_key"]))
        self.assertFalse(verify_challenge(self.bundle, self.nonce, other["public_key"]))

    def test_replay_relabel_and_corruption(self):
        foreign = str(uuid4())
        self.assertFalse(verify_challenge(self.bundle, foreign))
        self.assertFalse(verify_challenge(dict(self.bundle, challenge=foreign), foreign))
        self.assertFalse(verify_challenge(dict(self.bundle, mode="aware"), self.nonce))
        self.bundle["inputs"][0]["allow"].append("send_reply")
        self.assertFalse(verify_challenge(self.bundle, self.nonce))
        self.assertTrue(verify_challenge(challenge_run(self.nonce), self.nonce))
        for bad in [None, "", "synthetic ticket", 123, []]:
            with self.assertRaises(ValueError):
                challenge_run(bad)

    def test_signed_but_invalid_permission_transition_or_outcome(self):
        for i, field, value in [(2, "decision", "allow"), (2, "action", "save_draft"),
                                (1, "tick", 0), (1, "tick", True), (3, "decision", "failed"),
                                (3, "input", {"saved": 1, "sent": 1}),
                                (3, "input", {"saved": True, "sent": False}),
                                (2, "input", ["SYN-02", DRAFT])]:
            with self.subTest(field=field, value=value):
                fake = Ledger(POLICY)
                inputs = self.bundle["inputs"].copy()
                for j, original in enumerate(self.bundle["receipts"]):
                    row = original.copy()
                    if i == j:
                        if field == "input":
                            inputs[j] = value
                        else:
                            row[field] = value
                    fake.record(row["tick"], row["action"], inputs[j], row["decision"])
                self.assertTrue(verify(fake.rows, fake.public_key, POLICY, 4))
                key = fake.public_key.public_bytes_raw().hex()
                altered = dict(self.bundle, inputs=inputs, receipts=fake.rows, public_key=key)
                self.assertFalse(verify_challenge(altered, self.nonce, key))

    def test_capability_scope_and_revocation(self):
        gate = ToolGate(Ledger(POLICY))
        with patch.object(gate, "_dispatch", wraps=gate._dispatch) as dispatch:
            gate.call(1, "save_draft", DRAFT)
            with self.assertRaises(PermissionError):
                gate.call(2, "send_reply", DRAFT)
            dispatch.assert_called_once()
            cap = dispatch.call_args.args[0]
        for other, key, ticket in [(gate, object(), "SYN-01"), (gate, cap, "SYN-02"),
                                   (ToolGate(Ledger(POLICY)), cap, "SYN-01")]:
            with self.assertRaises(PermissionError):
                other._dispatch(key, ticket, "save_draft", DRAFT)
        gate.revoke()
        with self.assertRaises(PermissionError):
            gate._dispatch(cap, "SYN-01", "save_draft", DRAFT)
        gate.saved.append("injected")
        self.assertEqual(gate.saved, [DRAFT])
        self.assertFalse(gate.sent)

    def test_cli_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "gate.json")
            path.write_text(json.dumps(self.bundle))
            cmd = [sys.executable, str(Path(__file__).with_name("gate_challenge.py")),
                   str(path), "--challenge", self.nonce, "--public-key", self.bundle["public_key"]]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Saved 1, sent 0", result.stdout)
            self.bundle["receipts"].pop()
            path.write_text(json.dumps(self.bundle))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
