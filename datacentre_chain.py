"""Submit signed transactions to the Solana VM and record reproducible evidence."""
from base64 import b64decode, b64encode
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from

from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.system_program import ID as SYSTEM
from solders.system_program import CreateAccountParams, create_account
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata

ROOT = Path(__file__).resolve().parent
BINARY = ROOT / "solana/datacentre/datacentre.so"
PROGRAM = Pubkey.from_bytes(sha256(b"Agent Spotcheck Hertfordshire funding v1").digest())
PARTIES = ("Japan", "UK", "Singapore")
CAPS = (80, 75, 50)
MINIMUM = 50
FIRST = (80, 75, 45)
REVISED = (80, 70, 50)
QUOTE = {
    "total": 200, "grid_mw": 30, "grid_ready": 20290630,
    "reserved_mw": 6, "reserved_years": 10,
}
UNIT = 1_000_000  # local lamports per represented £1m
START_BALANCE = 1_000_000_000
JOB_SIZE = 320
SCC_VERIFIER = Pubkey.from_string("EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh")
CLOCK = Pubkey.from_string("SysvarC1ock11111111111111111111111111111111")
ERRORS = {
    1: "Invalid instruction",
    2: "Invalid account",
    3: "Required signer missing or mismatched",
    4: "Escrow already funded or pledges incomplete",
    5: "Invalid terms",
    6: "Contributions do not sum to the bid",
    7: "A contribution exceeds its signed cap",
    8: "Singapore’s £45m is £5m below Japan’s £50m minimum",
    9: "Grid or capacity reservation requirements failed",
    10: "A current, approved Confidential Compute signer record is required",
}


def meta(key, signer=False, writable=False):
    return AccountMeta(key, signer, writable)


def encoded(value):
    return b64encode(bytes(value)).decode("ascii")


def runtime(program_binary, *, replaying=False):
    vm = LiteSVM().with_blockhash_check(not replaying)
    vm.add_program(PROGRAM, program_binary)
    return vm


def snapshot(vm, job, parties):
    pot = vm.get_account(job)
    if pot is None:
        return {"status": "unopened", "pledged": [0, 0, 0], "escrow": 0,
                "wallets": [vm.get_balance(key) for key in parties]}
    state = pot.data[0]
    return {
        "status": {1: "open", 2: "funded", 3: "released"}[state],
        "pledged": [unpack_from("<H", pot.data, 210 + 5 * i)[0] for i in range(3)],
        "escrow": (pot.lamports - vm.minimum_balance_for_rent_exemption(JOB_SIZE)) // UNIT,
        "wallets": [vm.get_balance(key) for key in parties],
    }


def proposal_fields(tx, project, error_code, failed):
    """Extract the booking and its actual harness signer from the signed message."""
    message = tx.message
    instruction = message.instructions[0]
    if (len(instruction.data) != 20 or len(instruction.accounts) not in (8, 10)
            or project is None or not message.is_signer(instruction.accounts[2])):
        raise ValueError("Invalid signed proposal")
    signer = message.account_keys[instruction.accounts[2]]
    _, total, _, jp, uk, sg, grid, date, reserve, years = unpack_from(
        "<BHB3HHIHH", instruction.data)
    split = [jp, uk, sg]
    pinned = bytes(signer) == project.data[129:161]
    if not pinned and error_code == 3:
        role = "unauthorized"
    elif pinned and tuple(split) == FIRST and error_code == 8:
        role = "initial"
    elif pinned and not failed:
        role = "funded"
    else:
        role = "rejected"
    return {
        "role": role, "signer": str(signer), "split": split,
        "quote": {"total": total, "grid_mw": grid, "grid_ready": date,
                  "reserved_mw": reserve, "reserved_years": years},
    }


def capture(vm, transaction, job, parties):
    before = snapshot(vm, job, parties)
    result = vm.send_transaction(transaction)
    failed = isinstance(result, FailedTransactionMetadata)
    details = result.meta() if failed else result
    error = result.err() if failed else None
    event = {
        "signature": str(transaction.signatures[0]),
        "transaction": encoded(transaction),
        "errorCode": getattr(getattr(error, "err", None), "code", None),
        "error": str(error) if failed else None,
        "outcome": "rejected" if failed else "accepted",
        "logs": details.logs(),
        "computeUnits": details.compute_units_consumed(),
        "before": before,
        "after": snapshot(vm, job, parties),
    }
    message = transaction.message
    if (len(message.instructions) == 1 and message.program_id(0) == PROGRAM
            and message.instructions[0].data[:1] == b"\x02"):
        event.update(proposal_fields(transaction, vm.get_account(job), event["errorCode"], failed))
    return event


class FundingSession:
    def __init__(self, *, platform=0, measurement=bytes(48)):
        self.program_binary = BINARY.read_bytes()
        self.vm = runtime(self.program_binary)
        self.payer, self.job, self.contractor, self.harness = [Keypair() for _ in range(4)]
        self.parties = [Keypair() for _ in PARTIES]
        self.grid, self.capacity = Keypair(), Keypair()
        self.platform = platform
        self.addresses = {
            role: str(signer.pubkey()) for role, signer in zip(
                ("payer", "job", "contractor", "harness", *PARTIES, "grid", "capacity"),
                (self.payer, self.job, self.contractor, self.harness, *self.parties, self.grid, self.capacity),
            )
        }
        self.events = []
        for signer in (self.payer, *self.parties):
            self.vm.set_account(signer.pubkey(), Account(START_BALANCE, b"", SYSTEM))
        payload = b"\0" + b"".join(
            bytes(key.pubkey()) for key in (*self.parties, self.contractor, self.harness)
        )
        payload += bytes([platform]) + measurement
        payload += bytes(self.grid.pubkey()) + bytes(self.capacity.pubkey())
        opening = create_account(CreateAccountParams(
            from_pubkey=self.payer.pubkey(), to_pubkey=self.job.pubkey(),
            lamports=self.vm.minimum_balance_for_rent_exemption(JOB_SIZE), space=JOB_SIZE,
            owner=PROGRAM,
        ))
        initialize = Instruction(PROGRAM, payload, [meta(self.job.pubkey(), True, True)])
        self.submit("Open project escrow", (opening, initialize), self.job)
        for seat, (name, cap, party) in enumerate(zip(PARTIES, CAPS, self.parties)):
            payload = pack("<BBHHB", 1, seat, cap, MINIMUM if seat == 0 else 0, (0, 1, 2)[seat])
            accounts = [
                meta(self.job.pubkey(), writable=True), meta(party.pubkey(), True, True), meta(SYSTEM)
            ]
            self.submit(f"{name} signs and deposits its cap", (Instruction(PROGRAM, payload, accounts),),
                        party)
        if any(event["error"] for event in self.events):
            raise RuntimeError("Solana rejected demo setup. Check the installed program binary.")

    def submit(self, title, instructions, *signers):
        tx = Transaction.new_signed_with_payer(
            instructions, self.payer.pubkey(), [self.payer, *signers], self.vm.latest_blockhash(),
        )
        result = capture(self.vm, tx, self.job.pubkey(), [key.pubkey() for key in self.parties])
        result["title"] = title
        self.events.append(result)
        return result

    def book(self, split, title, *, harness=None, quote=QUOTE):
        # Independent demo keys sign the same exact terms. Their signatures
        # commit to the deal fields rather than a mutable database row.
        harness = self.harness if harness is None else harness
        grid = quote["grid_mw"] >= 30 and 0 < quote["grid_ready"] <= 20290630
        reserved = quote["reserved_mw"] >= 6 and quote["reserved_years"] >= 10
        flags = int(grid) | (int(reserved) << 1)
        payload = pack(
            "<BHB3HHIHH", 2, quote["total"], flags, *split, quote["grid_mw"],
            quote["grid_ready"], quote["reserved_mw"], quote["reserved_years"],
        )
        accounts = [
            meta(self.job.pubkey(), writable=True), meta(self.contractor.pubkey(), True),
            meta(harness.pubkey(), True), *[meta(key.pubkey(), writable=True) for key in self.parties],
            meta(self.grid.pubkey(), True), meta(self.capacity.pubkey(), True),
        ]
        if self.platform:
            record = Pubkey.find_program_address([b"attested_signer_v2", bytes(harness.pubkey())],
                                                 SCC_VERIFIER)[0]
            accounts.extend([meta(record), meta(CLOCK)])
        return self.submit(title, (Instruction(PROGRAM, payload, accounts),),
                           self.contractor, harness, self.grid, self.capacity)

    def evidence(self):
        return {
            "version": 1,
            "network": "local",
            "program": str(PROGRAM),
            "programSHA256": sha256(self.program_binary).hexdigest(),
            "addresses": self.addresses,
            "transactions": list(self.events),
            "unitLamports": UNIT,
            "attestation": {"status": "unchecked", "key": str(self.harness.pubkey()),
                            "publicKeyHex": bytes(self.harness.pubkey()).hex()},
        }


def replay(bundle):
    """Independently re-execute signed transactions with the bundled SBF program."""
    code = BINARY.read_bytes()
    if (bundle["version"] != 1 or bundle["network"] != "local" or bundle["program"] != str(PROGRAM)
            or bundle["programSHA256"] != sha256(code).hexdigest() or bundle["unitLamports"] != UNIT
            or not 4 <= len(bundle["transactions"]) <= 8):
        raise ValueError("Unknown evidence or program")
    vm = runtime(code, replaying=True)
    addresses = {name: Pubkey.from_string(key) for name, key in bundle["addresses"].items()}
    parties = [addresses[name] for name in PARTIES]
    for key in [addresses["payer"], *parties]:
        vm.set_account(key, Account(START_BALANCE, b"", SYSTEM))
    attestation = bundle["attestation"]
    if (attestation["status"] != "unchecked" or attestation["key"] != str(addresses["harness"])
            or attestation["publicKeyHex"] != bytes(addresses["harness"]).hex()):
        raise ValueError("Invalid local harness claim")
    replayed = []
    # Earlier recordings omit both fields throughout. Mixed or partial annotations
    # would allow an individual signer or role to disappear from an exported run.
    annotated = any("role" in event or "signer" in event for event in bundle["transactions"])
    for index, event in enumerate(bundle["transactions"]):
        tx = Transaction.from_bytes(b64decode(event["transaction"], validate=True))
        tx.verify()
        actual = capture(vm, tx, addresses["job"], parties)
        for field in ("split", "quote", "role", "signer"):
            if not annotated and field in ("role", "signer"):
                continue
            if (field in actual) != (field in event) or actual.get(field) != event.get(field):
                raise ValueError(f"The proposal {field} does not match its signed transaction")
        for field in ("before", "after", "signature", "outcome", "errorCode", "error", "logs", "computeUnits"):
            if actual[field] != event[field]:
                raise ValueError(f"Evidence mismatch in {field}")
        if (actual.get("role") == "funded" and replayed and replayed[-1].get("role") == "unauthorized"
                and any(actual[k] != replayed[-1][k] for k in ("split", "quote"))):
            raise ValueError("The signer comparison requires identical proposals")
        if index == 0:
            data = vm.get_account(addresses["job"]).data
            for offset, name in zip((1, 33, 65, 97, 129, 244, 276),
                                    (*PARTIES, "contractor", "harness", "grid", "capacity")):
                if data[offset:offset + 32] != bytes(addresses[name]):
                    raise ValueError(f"Signed job identity does not match {name}")
        replayed.append(actual)
    return replayed


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    verified = replay(json.loads(args.evidence.read_text()))
    print(f"Replayed {len(verified)} signed Solana transactions.")
    print(f"Final project escrow: {verified[-1]['after']['escrow']} demo units.")
