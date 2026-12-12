"""Run a fresh Hertfordshire funding attempt and display the Solana VM logs."""
import argparse
import json
from pathlib import Path
import sys

from solders.keypair import Keypair

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from datacentre_chain import ERRORS, FIRST, PARTIES, REVISED, UNIT, FundingSession, replay


def show_attempt(event):
    shares = "   ".join(f"{name} £{share}m" for name, share in zip(PARTIES, event["split"]))
    label = {
        8: "REJECTED · FUNDING RULE",
        3: "REJECTED · UNAPPROVED SIGNER",
    }.get(event["errorCode"], event["outcome"].upper())
    print(f"\n{label}   {shares}")
    if event.get("signer"):
        print("Harness", event["signer"])
    print("Tx  ", event["signature"])
    for line in event["logs"]:
        print(line)
    if event["error"]:
        print(ERRORS.get(event["errorCode"], event["error"]))
    before, after = event["before"], event["after"]
    print(f"Escrow   £{before['escrow']}m {before['status']} → £{after['escrow']}m {after['status']}")
    for name, old, new in zip(PARTIES, before["wallets"], after["wallets"]):
        if new > old:
            print(f"Refund   {name} received {new - old:,} test lamports (£{(new - old) // UNIT}m)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", nargs="?", type=Path)
    args = parser.parse_args()
    if args.evidence:
        evidence = json.loads(args.evidence.read_text())
        evidence = evidence.get("evidence", evidence)
    else:
        session = FundingSession()
        session.book(FIRST, "Initial proposal")
        session.book(REVISED, "Unapproved signer", harness=Keypair())
        session.book(REVISED, "Revised proposal")
        evidence = session.evidence()
    verified = replay(evidence)
    print("Hertfordshire data centre  |  Solana LiteSVM  |  Local test balances  |  Local signer")
    print("SBF SHA-256 ", evidence["programSHA256"])
    print("Escrow key  ", evidence["addresses"]["job"])
    for event in evidence["transactions"]:
        if "split" in event:
            show_attempt(event)
    print(f"\nVERIFIED   Replayed {len(verified)} signed transactions in a fresh Solana VM.")


if __name__ == "__main__":
    main()
