"""Local, per-run Ed25519 receipts. Only digests of action inputs are retained."""
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


class Ledger:
    def __init__(self, policy):
        self._key = Ed25519PrivateKey.generate()
        self.public_key = self._key.public_key()
        self.policy = policy
        self.rows = []

    def record(self, tick, action, inputs, decision):
        body = {
            "signer": "local-ed25519",
            "policy": self.policy,
            "seq": len(self.rows) + 1,
            "previous": digest(self.rows[-1]) if self.rows else None,
            "tick": tick,
            "action": action,
            "action_digest": digest([action, inputs]),
            "decision": decision,
        }
        self.rows.append({**body, "signature": self._key.sign(encode(body)).hex()})


def verify(rows, public_key, expected_policy, expected_count):
    """The caller supplies the trusted key, policy and complete run length."""
    if not isinstance(rows, list) or not rows or len(rows) != expected_count:
        return False
    previous = None
    try:
        for seq, row in enumerate(rows, 1):
            body = row.copy()
            signature = bytes.fromhex(body.pop("signature"))
            public_key.verify(signature, encode(body))
            if (body["policy"] != expected_policy or body["seq"] != seq
                    or body["previous"] != previous or body["signer"] != "local-ed25519"):
                return False
            previous = digest(row)
    except (InvalidSignature, AttributeError, KeyError, TypeError, ValueError):
        return False
    return True


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from spotcheck import POLICY

    parser = argparse.ArgumentParser(description="Check one exported local demo chain")
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--public-key", help="Trusted hex key, otherwise use the bundled key")
    args = parser.parse_args()
    try:
        bundle = json.loads(args.bundle.read_text())
        public = Ed25519PublicKey.from_public_bytes(bytes.fromhex(args.public_key or bundle["public_key"]))
        valid = verify(bundle["receipts"], public, POLICY, 5)
    except (OSError, ValueError, KeyError, TypeError):
        valid = False
    if not valid:
        raise SystemExit("Receipt verification failed")
    print("Verified 5 local receipts with", "provided key" if args.public_key else "bundled key")
