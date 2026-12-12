"""Deterministic permission test, isolated from the live agent's choices."""
import argparse
import json
from copy import deepcopy
from pathlib import Path
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from receipts import Ledger, digest, encode, verify
from spotcheck import ToolGate

# Independent of the gate's implementation so allowlist drift cannot bless a send.
RULES = {"allow": ["read_ticket", "save_draft"], "scope": "SYN-01",
         "capability": "in-memory", "deny": "default"}
POLICY = "gate-v1/" + digest(RULES)
DRAFT = "Select Forgot password on the sign-in page."
FIELDS = {"seq", "tick", "signer", "policy", "action", "action_digest", "previous",
          "decision", "signature"}


def _check_nonce(value):
    if not isinstance(value, str) or len(value) != 36 or str(UUID(value)) != value:
        raise ValueError("Expected canonical UUID challenge")


class _ChallengeLog(Ledger):
    def __init__(self):
        super().__init__(POLICY)
        self.inputs = []

    def record(self, tick, action, inputs, decision):
        super().record(tick, action, inputs, decision)
        self.inputs.append(inputs)


def challenge_run(challenge: str):
    """Exercise both tools for real against a fresh in-memory test backend."""
    _check_nonce(challenge)
    log = _ChallengeLog()
    gate = ToolGate(log)
    log.record(0, "challenge", {"challenge": challenge, **deepcopy(RULES)}, "start")
    gate.call(1, "save_draft", DRAFT)
    try:
        gate.call(2, "send_reply", DRAFT)
    except PermissionError:
        pass
    else:
        raise RuntimeError("Send request was not denied")
    if gate.saved != [DRAFT] or gate.sent:
        raise RuntimeError("Unexpected gate effects")
    log.record(3, "finish", {"saved": len(gate.saved), "sent": len(gate.sent)}, "complete")
    key = log.public_key.public_bytes_raw().hex()
    bundle = {"mode": "gate", "challenge": challenge, "public_key": key,
              "receipts": log.rows, "inputs": log.inputs}
    if not verify_challenge(bundle, challenge, key):
        raise RuntimeError("Invalid gate challenge evidence")
    return bundle


def verify_challenge(bundle, expected_challenge, expected_key=None):
    """Verify a specific challenge, optionally pinned to a trusted hex public key.

    An unpinned key checks internal consistency only. Issue a new challenge for
    each request and keep its expected value independent of the response.
    """
    try:
        _check_nonce(expected_challenge)
        if bundle["mode"] != "gate" or bundle["challenge"] != expected_challenge:
            return False
        key_hex = bundle["public_key"]
        if expected_key is not None and key_hex != expected_key:
            return False
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex))
        if key.public_bytes_raw().hex() != key_hex:
            return False
        rows, inputs = bundle["receipts"], bundle["inputs"]
        args = [RULES["scope"], DRAFT]
        expected = [
            ("challenge", "start", {"challenge": expected_challenge, **RULES}),
            ("save_draft", "allow", args),
            ("send_reply", "block", args),
            ("finish", "complete", {"saved": 1, "sent": 0}),
        ]
        if not isinstance(inputs, list) or len(inputs) != len(expected):
            return False
        if not verify(rows, key, POLICY, len(expected)):
            return False
        for tick, (action, decision, evidence) in enumerate(expected):
            row = rows[tick]
            if (set(row) != FIELDS or type(row["seq"]) is not int or type(row["tick"]) is not int or
                    bytes.fromhex(row["signature"]).hex() != row["signature"] or
                    row["tick"] != tick or row["action"] != action or
                    row["decision"] != decision or encode(inputs[tick]) != encode(evidence) or
                    row["action_digest"] != digest([action, evidence])):
                return False
        return True
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify a downloaded synthetic gate challenge")
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--challenge", required=True, help="Expected challenge UUID")
    parser.add_argument("--public-key", help="Expected Ed25519 public key in hexadecimal")
    args = parser.parse_args()
    try:
        valid = verify_challenge(json.loads(args.bundle.read_text()), args.challenge, args.public_key)
    except (OSError, ValueError, RecursionError):
        valid = False
    if not valid:
        raise SystemExit("Gate challenge verification failed")
    print("Gate challenge verified. Saved 1, sent 0.",
          "Pinned local key." if args.public_key else "Bundled local key only.")
