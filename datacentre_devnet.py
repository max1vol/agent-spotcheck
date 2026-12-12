"""Run an attested capital call on Solana devnet using a pre-deployed immutable program.

The signer is a trusted bridge to a previously enrolled workload. It receives a
single legacy Solana transaction message (standard base64, one line on stdin)
and returns its 64-byte Ed25519 signature (standard base64 on stdout). The
workload must check the instruction, job, participants and quote itself before
signing either proposal. Its signature authorizes submitting a proposal for
the program's decision. The external model's identity is outside that proof.

The local test payer finances three simulated investor deposits (0.205 devnet
SOL), account rent and fees. A public nonce and that payer recover all demo
roles except the enrolled harness. Use --resume with the same arguments and
output file after an interruption. Only a complete bundle proves both outcomes.
"""
import argparse
from base64 import b64decode
from hashlib import sha256
import hmac
from http.client import HTTPException, HTTPSConnection
import json
import os
from pathlib import Path
from secrets import token_hex
import ssl
from struct import pack, unpack_from
import subprocess
import tempfile
import time

from solders.hash import Hash
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.presigner import Presigner
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.system_program import CreateAccountParams, TransferParams, create_account, transfer
from solders.transaction import Transaction

from datacentre_agent import negotiate
from datacentre_chain import (BINARY, CAPS, CLOCK, FIRST, JOB_SIZE, MINIMUM, PARTIES, QUOTE,
                              REVISED, SCC_VERIFIER, SYSTEM, UNIT, encoded, meta)


GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
SYSVAR = "Sysvar1111111111111111111111111111111111111"
FINAL = {"commitment": "finalized", "encoding": "base64"}
DENIAL = {"InstructionError": [0, {"Custom": 8}]}


def rpc(method, params):
    paths = ssl.get_default_verify_paths()
    context = ssl.create_default_context()
    if not paths.cafile and not paths.capath and Path("/etc/ssl/cert.pem").is_file():
        context.load_verify_locations("/etc/ssl/cert.pem")
    connection = HTTPSConnection("api.devnet.solana.com", timeout=15, context=context)
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    try:
        connection.request("POST", "/", json.dumps(request), {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"{method} returned HTTP {response.status}.")
        data = json.load(response)
    finally:
        connection.close()
    if data.get("id") != 1 or data.get("jsonrpc") != "2.0" or "result" not in data or "error" in data:
        raise RuntimeError(f"Invalid devnet {method} response.")
    return data["result"]


def account_bytes(account, owner, executable=False):
    if (not account or account["owner"] != str(owner) or account["executable"] is not executable
            or account["data"][1] != "base64"):
        raise ValueError("Missing Solana account or unexpected owner or encoding.")
    return b64decode(account["data"][0], validate=True)


def signer_pda(harness):
    return Pubkey.find_program_address([b"attested_signer_v2", bytes(harness)], SCC_VERIFIER)


def verify_deployment(program, harness, platform, measurement):
    """Check loader v3 immutability, the complete ELF and current SCC V2 signer at one slot."""
    if platform not in (1, 2, 3, 5) or len(measurement) != 48 or not any(measurement):
        raise ValueError("Supply a trusted platform and nonzero 48-byte measurement.")
    if not harness.is_on_curve() or rpc("getGenesisHash", []) != GENESIS:
        raise ValueError("Invalid harness key or wrong network.")
    program_data = Pubkey.find_program_address([bytes(program)], LOADER)[0]
    record, bump = signer_pda(harness)
    keys = [program, program_data, SCC_VERIFIER, CLOCK, record]
    snapshot = rpc("getMultipleAccounts", [list(map(str, keys)), FINAL])
    slot = snapshot["context"]["slot"]
    code, payload, verifier, clock, signer = snapshot["value"]
    if account_bytes(code, LOADER, True) != pack("<I", 2) + bytes(program_data):
        raise ValueError("Unexpected deployed program or ProgramData address.")
    compiled = BINARY.read_bytes()
    deployed = account_bytes(payload, LOADER)
    # Loader v3 ProgramData has a 45-byte header. Byte 12 is the authority option.
    if (len(deployed) < 45 or deployed[:4] != pack("<I", 3) or deployed[12] != 0
            or not deployed[45:].startswith(compiled) or any(deployed[45 + len(compiled):])):
        raise ValueError("Devnet program is upgradeable or differs from the local binary.")
    verifier_data = Pubkey.find_program_address([bytes(SCC_VERIFIER)], LOADER)[0]
    if account_bytes(verifier, LOADER, True) != pack("<I", 2) + bytes(verifier_data):
        raise ValueError("Unexpected SCC verifier.")
    clock = account_bytes(clock, SYSVAR)
    if len(clock) != 40 or unpack_from("<Q", clock)[0] != slot:
        raise ValueError("Clock is inconsistent with the finalized slot.")
    now = unpack_from("<q", clock, 32)[0]
    if abs(time.time() - now) > 180:
        raise ValueError("Stale devnet clock or incorrect local time.")
    raw = account_bytes(signer, SCC_VERIFIER)
    prefix = bytes.fromhex("2bff7228e91c7fee") + bytes(harness) + bytes([platform]) + measurement
    if len(raw) != 154 or not raw.startswith(prefix) or raw[145] != bump:
        raise ValueError("The enrolled harness, platform or measurement differs from the trusted pins.")
    registered, expiry, _, deadline = unpack_from("<QQBq", raw, 129)
    if not registered <= slot <= expiry or not expiry or now >= deadline:
        raise ValueError("The harness record is expired, revoked or not yet valid.")
    return {"slot": slot, "clockUnix": now, "key": str(harness), "verifier": str(SCC_VERIFIER),
            "record": str(record), "recordBase64": encoded(raw), "expiresSlot": expiry,
            "expiresUnix": deadline, "platform": platform, "measurement": measurement.hex(),
            "accountUrl": f"https://explorer.solana.com/address/{record}?cluster=devnet"}


def sign_booking(bridge, harness, message):
    # The payer key and the caller's command-line arguments never enter the bridge.
    try:
        result = subprocess.run([str(bridge)], input=encoded(message).encode() + b"\n",
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=20, check=True, env={"PATH": os.defpath})
        signature = Signature.from_bytes(b64decode(result.stdout.strip(), validate=True))
    except (OSError, subprocess.SubprocessError, ValueError):
        raise RuntimeError("The remote signing bridge failed or returned a malformed signature.") from None
    if not signature.verify(harness, bytes(message)):
        raise ValueError("The external signature does not cover this exact booking message.")
    return Presigner(harness, signature)


def demo_keys(payer, nonce):
    """Reproducible synthetic roles allow the same public run to resume without a key export."""
    seed = bytes.fromhex(nonce)
    if len(seed) != 16:
        raise ValueError("Invalid demo nonce.")
    keys = {}
    for name in ("job", *PARTIES, "contractor", "grid", "capacity"):
        label = b"spotcheck-devnet-v1/" + seed + name.encode()
        keys[name] = Keypair.from_seed(hmac.digest(payer.secret(), label, "sha256"))
    return keys


def setup(program, payer, keys, harness, platform, measurement, rent):
    job = keys["job"].pubkey()
    parties = [keys[name] for name in PARTIES]
    mandate = b"".join(bytes(key.pubkey()) for key in [*parties, keys["contractor"]])
    mandate += bytes(harness) + bytes([platform]) + measurement
    providers = bytes(keys["grid"].pubkey()) + bytes(keys["capacity"].pubkey())
    instructions = [
        create_account(CreateAccountParams(from_pubkey=payer.pubkey(), to_pubkey=job,
                                           lamports=rent, space=JOB_SIZE, owner=program)),
        Instruction(program, b"\0" + mandate + providers, [meta(job, True, True)]),
    ]
    # Seed each test investor and deposit their cap in the same atomic transaction.
    for seat, (party, cap) in enumerate(zip(parties, CAPS)):
        instructions.append(transfer(TransferParams(from_pubkey=payer.pubkey(),
                                                    to_pubkey=party.pubkey(), lamports=cap * UNIT)))
        pledge = pack("<BBHHB", 1, seat, cap, MINIMUM if seat == 0 else 0, seat)
        accounts = [meta(job, writable=True), meta(party.pubkey(), True, True), meta(SYSTEM)]
        instructions.append(Instruction(program, pledge, accounts))
    return instructions, [payer, keys["job"], *parties]


def booking(program, payer, keys, harness, split):
    provider = keys["contractor"]
    payload = pack("<BHB3HHIHH", 2, QUOTE["total"], 3, *split, QUOTE["grid_mw"],
                   QUOTE["grid_ready"], QUOTE["reserved_mw"], QUOTE["reserved_years"])
    accounts = [
        meta(keys["job"].pubkey(), writable=True), meta(provider.pubkey(), True), meta(harness, True),
        *[meta(keys[name].pubkey(), writable=True) for name in PARTIES],
        meta(keys["grid"].pubkey(), True), meta(keys["capacity"].pubkey(), True),
        meta(signer_pda(harness)[0]), meta(CLOCK),
    ]
    return [Instruction(program, payload, accounts)], [payer, provider, keys["grid"], keys["capacity"]]


def save(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
        json.dump(data, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)


def confirmed(tx):
    result = rpc("getTransaction", [str(tx.signatures[0]), FINAL])
    if result and result["transaction"] != [encoded(tx), "base64"]:
        raise ValueError("Finalized bytes differ from the signed transaction.")
    return result


def submit(args, evidence, title, work, expected_error=None):
    """Persist signed bytes before broadcast. Reruns recheck every finalized transaction."""
    instructions, signers = work
    payer = signers[0].pubkey()
    events = evidence["transactions"]
    event = events.setdefault(title, {})
    tx = result = None
    if event:
        tx = Transaction.from_bytes(b64decode(event["transaction"], validate=True))
        tx.verify()
        if tx.message != Message.new_with_blockhash(instructions, payer, tx.message.recent_blockhash):
            raise ValueError("Saved transaction differs from the requested operation.")
        result = confirmed(tx)
        if not result and event.get("slot"):
            raise RuntimeError("Previously verified transaction unavailable on devnet.")
        validity = [str(tx.message.recent_blockhash), {"commitment": "finalized"}]
        if not result and not rpc("isBlockhashValid", validity)["value"]:
            result = confirmed(tx)
            if not result:
                tx = None
    if tx is None:
        recent = rpc("getLatestBlockhash", [{"commitment": "finalized"}])
        blockhash = Hash.from_string(recent["value"]["blockhash"])
        message = Message.new_with_blockhash(instructions, payer, blockhash)
        if title != "setup":
            signers.append(sign_booking(args.signer, args.harness, message))
        tx = Transaction.new_unsigned(message)
        tx.sign(signers, blockhash)
        tx.verify()
    signature = str(tx.signatures[0])
    if not result:
        simulation = rpc("simulateTransaction", [encoded(tx), {**FINAL, "sigVerify": True}])
        if simulation["value"]["err"] != expected_error:
            raise RuntimeError(f"Unexpected simulation result for {title}. Submission stopped.")
        events[title] = {"transaction": encoded(tx), "signature": signature}
        save(args.output, evidence)
        # A rejected transaction must reach the ledger so it can be inspected independently.
        options = {"encoding": "base64", "skipPreflight": expected_error is not None,
                   "preflightCommitment": "finalized"}
        reported = rpc("sendTransaction", [encoded(tx), options])
        if reported != signature:
            raise ValueError("RPC returned a different signature.")
        for _ in range(35):
            result = confirmed(tx)
            if result:
                break
            time.sleep(1.5)
    if not result:
        raise RuntimeError("Finalization pending. Repeat this command with --resume.")
    if result["meta"]["err"] != expected_error:
        raise RuntimeError(f"Unexpected finalized outcome for {title}. Inspect signature {signature}.")
    events[title] = {
        "transaction": encoded(tx), "signature": signature, "slot": result["slot"],
        "outcome": "rejected" if expected_error else "accepted", "error": expected_error,
        "explorer": f"https://explorer.solana.com/tx/{signature}?cluster=devnet",
    }
    if not event.get("slot"):
        save(args.output, evidence)
    print(title, events[title]["explorer"], flush=True)


def run(args):
    pins = args.program, args.harness, args.platform, args.measurement
    attestation = verify_deployment(*pins)
    if not args.signer.is_file() or not os.access(args.signer, os.X_OK):
        raise ValueError("Expected the executable path of the enrolled signing bridge.")
    try:
        payer = Keypair.from_json(args.payer.read_text())
    except (ValueError, OSError):
        raise ValueError("Could not read a devnet fee payer keypair.") from None
    if payer.pubkey() == args.harness:
        raise ValueError("Use a separate test payer.")
    config = {"version": 1, "network": "devnet", "genesis": GENESIS, "program": str(args.program),
              "programSHA256": sha256(BINARY.read_bytes()).hexdigest(), "payer": str(payer.pubkey()),
              "harness": str(args.harness), "platform": args.platform, "measurement": args.measurement.hex(),
              "mode": args.mode}
    if args.resume:
        previous = json.loads(args.output.read_text())
        if any(previous[key] != value for key, value in config.items()):
            raise ValueError("The existing run does not match these parameters.")
        nonce = previous["nonce"]
        events = previous["transactions"]
        if (not isinstance(events, dict) or list(events) != ["setup", "blocked", "funded"][:len(events)]
                or any(not isinstance(item, dict) or "transaction" not in item for item in events.values())):
            raise ValueError("Invalid transaction history.")
    else:
        nonce, events = token_hex(16), {}
    keys = demo_keys(payer, nonce)
    addresses = {name: str(key.pubkey()) for name, key in keys.items()}
    data = {**config, "status": "pending", "nonce": nonce, "addresses": addresses,
            "attestation": attestation, "quote": QUOTE, "transactions": events}
    if not args.resume:
        with args.output.open("x") as stream:
            json.dump(data, stream, indent=2)
    rent = rpc("getMinimumBalanceForRentExemption", [JOB_SIZE, {"commitment": "finalized"}])
    if not 0 < rent < 10_000_000:
        raise ValueError("Unexpected project rent.")
    opening = setup(args.program, payer, keys, args.harness, args.platform, args.measurement, rent)
    submit(args, data, "setup", opening)
    submit(args, data, "blocked", booking(args.program, payer, keys, args.harness, FIRST), DENIAL)
    # On resume submit() checks signed bytes against the exact, independently built instruction.
    if "funded" not in events:
        split = negotiate(CAPS, first_split=FIRST, minimum=MINIMUM, **QUOTE, mode=args.mode)["split"]
        if split is None or tuple(split) != REVISED:
            raise RuntimeError("The agent did not propose the agreed £80m / £70m / £50m split.")
    proposal = booking(args.program, payer, keys, args.harness, REVISED)
    submit(args, data, "funded", proposal)
    final = rpc("getAccountInfo", [addresses["job"], {**FINAL, "minContextSlot": events["funded"]["slot"]}])
    job = account_bytes(final["value"], args.program)
    if (len(job) != JOB_SIZE or job[0] != 2 or job[225:244] != proposal[0][0].data[1:]
            or final["value"]["lamports"] != rent + UNIT * QUOTE["total"]):
        raise ValueError("The finalized escrow differs from the accepted proposal.")
    data.update(status="complete", attestation=verify_deployment(*pins), firstSplit=FIRST,
                fundedSplit=REVISED, jobBase64=encoded(job), jobSlot=final["context"]["slot"],
                escrowLamports=final["value"]["lamports"] - rent)
    save(args.output, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--program", type=Pubkey.from_string, required=True)
    parser.add_argument("--payer", type=Path, required=True, help="Funded devnet test keypair JSON")
    parser.add_argument("--harness", type=Pubkey.from_string, required=True, help="Enrolled public key")
    parser.add_argument("--platform", type=int, choices=(1, 2, 3, 5), required=True)
    parser.add_argument("--measurement", type=bytes.fromhex, required=True, help="Trusted 96 hex digits")
    parser.add_argument("--signer", type=Path, required=True, help="Path to the trusted signing bridge")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("planner", "ai"), default="planner")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    args.signer = args.signer.resolve()
    try:
        run(args)
    except (ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    except (OSError, HTTPException, KeyError, TypeError, IndexError):
        parser.exit(1, "Check devnet connectivity, file paths, and saved transaction data.\n")


if __name__ == "__main__":
    main()
