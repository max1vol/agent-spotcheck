"""Propose a data centre funding split. Only the Solana program can commit it."""
from datetime import date
from pathlib import Path
import re
import shutil
import subprocess


COUNTRIES = ("Japan", "UK", "Singapore")
GRID_DEADLINE = 20290630
INSTRUCTIONS = """You represent a three-party data centre consortium. Propose a
revised split in whole millions of pounds, ordered Japan, UK, Singapore.
Keep the quote total fixed. Every party must contribute at least 1, respect its
cap and meet its minimum. Japan requires both other contributions to meet the
partner minimum. Keep Japan's original offer as close as possible, then the
UK's. Require at least 30 MW by 30 June 2029 (YYYYMMDD), with Singapore
reserving at least 6 MW for at least 10 years. You cannot modify the signed
terms. If any requirement is impossible, report a hold and name the obstacle.
Return only JSON. Use the string "split" for three slash-separated integers
or "hold", and "message" for one or two short sentences explaining whose
condition caused the change. Avoid repeating the other terms. Never claim
funds have moved."""


def ai_available():
    """Check for a local subscription client without sending a model request."""
    client = Path(__file__).resolve().parent / "frontier/node_modules/@ljoukov/llm"
    if not client.is_dir() or not shutil.which("node"):
        return False
    try:
        status = subprocess.run(["codex", "login", "status"], timeout=5,
                                capture_output=True, text=True)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return status.returncode == 0 and "ChatGPT" in status.stdout + status.stderr


def _hold_reason(caps, total, minimum, grid_mw, grid_ready, reserved_mw, reserved_years):
    if grid_mw < 30 or grid_ready > GRID_DEADLINE:
        return "The UK requires a signed offer for at least 30 MW by 30 June 2029."
    if reserved_mw < 6 or reserved_years < 10:
        return "Singapore needs a signed reservation for at least 6 MW for 10 years."
    if reserved_mw > grid_mw:
        return "The reservation exceeds the grid capacity in the offer."
    for country, cap in zip(COUNTRIES[1:], caps[1:]):
        if cap < minimum:
            return f"{country} can offer £{cap}m. Japan requires at least £{minimum}m from each partner."
    if total > sum(caps):
        return f"The quote exceeds the three funding caps by £{total - sum(caps)}m."
    if total < 1 + 2 * max(1, minimum):
        return "The total is too low to cover both partner minimums and a positive Japanese contribution."
    return None


def _plan(caps, total, first_split, floors):
    # Give the earlier parties priority while leaving a feasible remainder for the others.
    remaining = total
    split = []
    for index, original in enumerate(first_split):
        lower = max(floors[index], remaining - sum(caps[index + 1:]))
        upper = min(caps[index], remaining - sum(floors[index + 1:]))
        proposal = min(max(original, lower), upper)
        split.append(proposal)
        remaining -= proposal
    return split


def _explain(first_split, split, minimum):
    changes = [new - old for old, new in zip(first_split, split)]
    if not any(changes):
        return "All three commitments fit the signed terms. I propose keeping the original split."
    if sum(changes) == 0 and changes.count(0) == 1:
        names = ("Japan", "the UK", "Singapore")
        source = names[changes.index(min(changes))]
        target = names[changes.index(max(changes))]
        proposal = f"Shift £{max(changes)}m of the commitment from {source} to {target}."
        if min(first_split[1:]) < minimum:
            return f"{proposal} Both partners would then meet Japan’s £{minimum}m minimum."
        return f"{proposal} This keeps all three contributions within their caps."
    return f"I propose £{split[0]}m from Japan, £{split[1]}m from the UK and £{split[2]}m from Singapore."


def _ask(data, floors, hold):
    from frontier.capture import CaptureError, SubscriptionRole
    from simulation import FRONTIER

    try:
        answer = SubscriptionRole("negotiator").ask(
            INSTRUCTIONS, data, {"split": None, "message": None}, temperature=0)
    except CaptureError as exc:
        raise RuntimeError(str(exc)) from None

    raw = answer["split"].strip()
    if hold and raw == "hold":
        return None, answer["message"], FRONTIER["model"]
    if hold or not re.fullmatch(r"[1-9][0-9]{0,4}(/[1-9][0-9]{0,4}){2}", raw):
        raise RuntimeError("The agent returned an incompatible proposal.")
    split = [int(value) for value in raw.split("/")]
    if sum(split) != data["total"] or any(
        not floor <= share <= cap for floor, share, cap in zip(floors, split, data["caps"])
    ):
        raise RuntimeError("The agent's proposed split violates a funding condition.")
    return split, answer["message"], FRONTIER["model"]


def negotiate(caps=(80, 75, 50), total=200, first_split=(80, 75, 45), *, grid_mw=30,
              grid_ready=GRID_DEADLINE, reserved_mw=6, reserved_years=10, minimum=50,
              mode="planner"):
    """Return a proposal or hold. Only an explicit AI request uses the local subscription."""
    if mode not in ("planner", "ai"):
        raise ValueError("Choose planner or ai.")
    for values in (caps, first_split):
        if not isinstance(values, (tuple, list)) or len(values) != 3:
            raise ValueError("Expected three parties in Japan, UK, Singapore order.")
    numbers = [*caps, *first_split, total, grid_mw, reserved_mw, reserved_years, minimum]
    if any(type(n) is not int or not 0 <= n <= 65535 for n in numbers):
        raise ValueError("Expected whole units between 0 and 65535.")
    if min(caps) < 1 or total < 1:
        raise ValueError("Caps and the total must be positive.")
    if type(grid_ready) is not int or not 10000101 <= grid_ready <= 99991231:
        raise ValueError("Expected a grid date in YYYYMMDD format.")
    date.fromisoformat(str(grid_ready))

    floors = (1, max(1, minimum), max(1, minimum))
    hold = _hold_reason(caps, total, minimum, grid_mw, grid_ready, reserved_mw, reserved_years)
    if mode == "ai":
        data = dict(parties=COUNTRIES, caps=caps, total=total, first_split=first_split,
                    partner_minimum=minimum, grid_mw=grid_mw, grid_ready=grid_ready,
                    reserved_mw=reserved_mw, reserved_years=reserved_years)
        split, message, model = _ask(data, floors, hold)
    elif hold:
        split, message, model = None, hold, None
    else:
        split = _plan(caps, total, first_split, floors)
        message, model = _explain(first_split, split, minimum), None
    return {"split": split, "message": message, "mode": mode, "model": model}
