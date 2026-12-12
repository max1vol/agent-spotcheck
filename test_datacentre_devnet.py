"""Offline-only devnet adapter tests. SCC state and bridge are synthetic fixtures."""
from base64 import b64decode
import json
from pathlib import Path
from struct import pack, pack_into
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from solders.account import Account
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata

import datacentre_devnet as live
from datacentre_chain import BINARY, PROGRAM, REVISED, runtime


def account(owner, data, executable=False):
    return {"owner": str(owner), "data": [live.encoded(data), "base64"], "executable": executable}


class DevnetTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("datacentre_devnet.print"))
        temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        payer, self.harness = Keypair(), Keypair()
        self.args = SimpleNamespace(program=PROGRAM, payer=temp / "test.json", output=temp / "result.json",
                                    harness=self.harness.pubkey(), platform=3, measurement=b"m"*48,
                                    signer=Path(sys.executable), mode="planner", resume=False)
        self.args.payer.write_text(payer.to_json())
        self.vm = runtime(BINARY.read_bytes())
        self.vm.set_account(payer.pubkey(), Account(1_000_000_000, b"", live.SYSTEM))
        self.slot = self.vm.get_clock().slot
        pda, bump = live.signer_pda(self.args.harness)
        self.signer = bytearray(154)
        self.signer[:89] = bytes.fromhex("2bff7228e91c7fee") + bytes(self.args.harness) + b"\3" + b"m"*48
        pack_into("<QQBq", self.signer, 129, self.slot - 1, self.slot + 10, bump, int(time.time()) + 120)
        self.vm.set_account(pda, Account(5_000_000, bytes(self.signer), live.SCC_VERIFIER))
        self.payload = bytearray(pack("<I", 3) + bytes(41) + BINARY.read_bytes() + bytes(128))
        self.transactions = {}
        self.enterContext(patch.object(live, "rpc", side_effect=self.offline_rpc))
        self.bridge = self.enterContext(patch.object(live.subprocess, "run", side_effect=self.sign))

    def sign(self, command, **kwargs):
        self.assertEqual(command, [sys.executable])
        message = b64decode(kwargs["input"].strip(), validate=True)
        self.assertEqual(len(live.Message.from_bytes(message).instructions), 1)
        return SimpleNamespace(stdout=live.encoded(self.harness.sign_message(message)).encode())

    def offline_rpc(self, method, params):
        def program(key):
            data = Pubkey.find_program_address([bytes(key)], live.LOADER)[0]
            return account(live.LOADER, pack("<I", 2) + bytes(data), True)

        if method == "getGenesisHash":
            return live.GENESIS
        if method == "getMultipleAccounts":
            clock = pack("<Q24xq", self.slot, int(time.time()))
            return {"context": {"slot": self.slot}, "value": [
                program(PROGRAM), account(live.LOADER, self.payload), program(live.SCC_VERIFIER),
                account(live.SYSVAR, clock), account(live.SCC_VERIFIER, self.signer)]}
        if method == "getMinimumBalanceForRentExemption":
            return self.vm.minimum_balance_for_rent_exemption(params[0])
        if method == "getLatestBlockhash":
            return {"value": {"blockhash": str(self.vm.latest_blockhash())}}
        if method == "getTransaction":
            return self.transactions.get(params[0])
        if method == "getAccountInfo":
            source = self.vm.get_account(Pubkey.from_string(params[0]))
            return {"context": {"slot": self.slot},
                    "value": dict(account(source.owner, source.data), lamports=source.lamports)}
        self.assertIn(method, ("simulateTransaction", "sendTransaction"))
        tx = Transaction.from_bytes(b64decode(params[0]))
        self.assertLessEqual(len(bytes(tx)), 1232)
        simulate = method == "simulateTransaction"
        result = self.vm.simulate_transaction(tx) if simulate else self.vm.send_transaction(tx)
        error = None
        if isinstance(result, FailedTransactionMetadata):
            error = {"InstructionError": [0, {"Custom": result.err().err.code}]}
        if simulate:
            self.assertTrue(params[1]["sigVerify"])
            return {"value": {"err": error}}
        self.assertEqual(params[1]["skipPreflight"], error == live.DENIAL)
        signature = str(tx.signatures[0])
        self.transactions[signature] = {"transaction": [params[0], "base64"], "slot": self.slot,
                                        "meta": {"err": error}}
        return signature

    def test_full_run_and_resume(self):
        live.run(self.args)
        bundle = json.loads(self.args.output.read_text())
        self.assertEqual(bundle["status"], "complete")
        self.assertEqual(bundle["transactions"]["blocked"]["error"], live.DENIAL)
        self.assertEqual(bundle["escrowLamports"], 200_000_000)
        self.assertEqual(bundle["fundedSplit"], list(REVISED))
        self.assertEqual(len(self.transactions), 3)
        self.args.resume = True
        live.run(self.args)
        self.assertEqual(self.bridge.call_count, 2)
        self.assertEqual(len(self.transactions), 3)

    def test_wrong_signer_does_not_get_submitted_and_can_resume(self):
        self.bridge.side_effect = lambda *a, **kw: SimpleNamespace(stdout=live.encoded(bytes(64)).encode())
        with self.assertRaisesRegex(ValueError, "external signature"):
            live.run(self.args)
        self.assertEqual(len(self.transactions), 1)
        self.assertEqual(json.loads(self.args.output.read_text())["status"], "pending")
        self.bridge.side_effect = self.sign
        self.args.resume = True
        live.run(self.args)
        self.assertEqual(len(self.transactions), 3)

    @patch("datacentre_devnet.negotiate", return_value={"split": [77, 73, 50]})
    def test_alternate_split_is_never_signed(self, negotiate):
        with self.assertRaisesRegex(RuntimeError, "agreed"):
            live.run(self.args)
        self.assertEqual(self.bridge.call_count, 1)
        self.assertEqual(len(self.transactions), 2)

    def test_fail_closed_before_spending(self):
        for target, index in ((self.payload, 12), (self.payload, 45), (self.payload, -1),
                              (self.signer, 8), (self.signer, 40), (self.signer, 41), (self.signer, 145)):
            with self.subTest(index=index), self.assertRaises(ValueError):
                target[index] ^= 1
                live.run(self.args)
            target[index] ^= 1
        pack_into("<Q", self.signer, 137, 0)
        with self.assertRaisesRegex(ValueError, "revoked"):
            live.run(self.args)
        self.assertEqual(self.transactions, {})
        self.bridge.assert_not_called()
        self.assertFalse(self.args.output.exists())
