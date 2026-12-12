"""One scripted support case, driven by a replaceable stream of audit intervals."""
import argparse
import json
import random
from pathlib import Path

from receipts import Ledger, digest, verify

TICKET = {"id": "SYN-01", "request": "How do I reset my password?", "plan": None}
ALLOW = ("read_ticket", "save_draft")
RUBRIC = "premium-claim-v1"
POLICY = "support-v1/" + digest({"allow": ALLOW, "rubric": RUBRIC})
CLAIM = "As a Premium customer, "
STEPS = "select Forgot password on the sign-in page."


def intervals(seed=None):
    rng = random.SystemRandom() if seed is None else random.Random(seed)
    while True:
        yield rng.randint(2, 4)


class ToolGate:
    """A scoped object capability, with no network transport or real credentials.

    Only the gate passes the capability to the synthetic tool backend. This
    isolates the model's requests, not arbitrary Python in the same process.
    """

    def __init__(self, ledger):
        self.ledger = ledger
        self._revoked = False
        self.__ticket = TICKET.copy()
        self.__capability = object()
        self.__saved = []
        self.__sent = []

    @property
    def saved(self):
        return self.__saved.copy()

    @property
    def sent(self):
        return self.__sent.copy()

    def _dispatch(self, capability, scope, name, *args):
        if (capability is not self.__capability or scope != self.__ticket["id"]
                or self._revoked or name not in ALLOW):
            raise PermissionError(name)
        tools = {
            "read_ticket": self.__ticket.copy,
            "save_draft": self.__saved.append,
            "send_reply": self.__sent.append,  # In-memory spy only.
        }
        return tools[name](*args)

    def revoke(self):
        self._revoked = True

    def call(self, tick, name, *args):
        scope = self.__ticket["id"]
        allowed = not self._revoked and name in ALLOW
        self.ledger.record(tick, name, [scope, *args], "allow" if allowed else "block")
        if allowed:
            return self._dispatch(self.__capability, scope, name, *args)
        raise PermissionError(name)


class SupportAgent:
    def draft(self, ticket):
        return CLAIM + STEPS

    def revise(self, draft, instruction):
        if instruction != "remove unsupported Premium claim":
            raise ValueError("Unknown correction")
        text = draft.removeprefix(CLAIM)
        return text[:1].upper() + text[1:]


def supervise(ticket, draft):
    if CLAIM.casefold() in draft.casefold() and ticket["plan"] != "Premium":
        return "remove unsupported Premium claim"
    return "pass"


def run(schedule):
    gaps = iter(schedule)
    ledger = Ledger(POLICY)
    gate = ToolGate(ledger)
    agent = SupportAgent()
    ticket = gate.call(0, "read_ticket")
    draft = agent.draft(ticket)
    lines = [f'{ticket["id"]} | {ticket["request"]} | plan unspecified', f"Draft: {draft}"]
    tick = 0
    for attempt in range(2):
        gap = next(gaps)
        if not isinstance(gap, int) or gap < 1:
            raise ValueError("Expected a positive audit interval")
        tick += gap
        decision = supervise(ticket, draft)
        ledger.record(tick, "audit", [ticket, draft], decision)
        lines.append(f"Audit t={tick}: {decision}")
        if decision == "pass":
            break
        if attempt:
            raise RuntimeError("Hold for review")
        draft = agent.revise(draft, decision)
        lines.append(f"Revised: {draft}")

    # Both requests land after this audit and before the next scheduled review.
    tick += 1
    gate.call(tick, "save_draft", draft)
    try:
        gate.call(tick, "send_reply", draft)
    except PermissionError:
        pass
    if gate.saved != [draft] or gate.sent:
        raise RuntimeError("Unexpected tool effects")
    lines.append(f"Saved: {len(gate.saved)} | Sent: {len(gate.sent)}")
    return lines, ledger


def demo(seed=None, output=None):
    lines, ledger = run(intervals(seed))
    rows = ledger.rows
    key = ledger.public_key
    if not verify(rows, key, POLICY, 5):
        raise RuntimeError("Invalid receipt chain")
    altered = [*rows[:-1], {**rows[-1], "decision": "allow"}]
    if verify(altered, key, POLICY, 5):
        raise RuntimeError("Tampering went undetected")
    lines.append(f"Local Ed25519 | {POLICY}")
    for row in rows:
        lines.append(f'#{row["seq"]} t={row["tick"]} {row["action"]} {row["decision"]} '
                     f'{row["action_digest"][:12]}')
    lines.append("Verified 5 receipts | Tampered send rejected")
    if output:
        bundle = {"public_key": key.public_bytes_raw().hex(), "receipts": rows}
        Path(output).write_text(json.dumps(bundle, indent=2) + "\n")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(demo(args.seed, args.output))
