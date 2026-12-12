"""Confirm the browser's golden path and its failure cases on the actual Solana VM."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import unittest
from unittest.mock import patch

from solders.keypair import Keypair

from datacentre_chain import BINARY, FIRST, QUOTE, REVISED, FundingSession, replay
from datacentre_demo import Demo


@unittest.skipUnless(BINARY.is_file(), "Build the data centre program first")
class DataCentreProgramTests(unittest.TestCase):
    def test_identical_deal_different_harness(self):
        demo = Demo()
        start = demo.start()
        session = start["id"]
        challenge = demo.unauthorized(session)
        final = demo.revise(session)
        bundle = final["evidence"]
        self.assertEqual(len(start["evidence"]["transactions"]), 5)
        self.assertEqual(len(challenge["evidence"]["transactions"]), 6)
        self.assertEqual(len(replay(bundle)), 7)

        initial, wrong, funded = bundle["transactions"][-3:]
        self.assertEqual([e["role"] for e in (initial, wrong, funded)],
                         ["initial", "unauthorized", "funded"])
        self.assertEqual([e["errorCode"] for e in (initial, wrong, funded)], [8, 3, None])
        self.assertEqual(initial["signer"], bundle["addresses"]["harness"])
        self.assertNotEqual(wrong["signer"], initial["signer"])
        self.assertEqual(funded["signer"], initial["signer"])
        self.assertEqual(wrong["before"], wrong["after"])
        self.assertEqual(wrong["split"], list(REVISED))
        self.assertEqual(funded["split"], wrong["split"])
        self.assertEqual(funded["quote"], wrong["quote"])
        self.assertEqual(demo.unauthorized(session), challenge)
        self.assertEqual(demo.revise(session), final)

        for field in ("signer", "role"):
            changed = deepcopy(bundle)
            changed["transactions"][-2][field] = funded[field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                replay(changed)
            del changed["transactions"][-2][field]
            with self.subTest(missing=field), self.assertRaisesRegex(ValueError, field):
                replay(changed)

    def test_direct_and_concurrent_retries_negotiate_once(self):
        demo = Demo(allow_ai=True)
        session = demo.start()["id"]
        with patch("datacentre_agent.negotiate", return_value={"split": list(REVISED)}) as negotiate:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(demo.revise, [session] * 3))
            negotiate.assert_called_once()
        self.assertEqual(results, [results[0]] * 3)
        self.assertEqual(len(results[0]["evidence"]["transactions"]), 7)

    def test_different_ai_offer_can_retry_with_planner(self):
        demo = Demo(allow_ai=True)
        session = demo.start()["id"]
        with patch("datacentre_agent.negotiate", return_value={"split": [77, 73, 50]}):
            with self.assertRaisesRegex(RuntimeError, "choose the planner"):
                demo.unauthorized(session, mode="ai")
        self.assertEqual(demo.verify(session)["transactions"], 5)
        self.assertEqual(demo.unauthorized(session)["advice"]["split"], list(REVISED))

    def test_reject_then_fund_and_replay(self):
        session = FundingSession()
        first = session.book(FIRST, "Initial proposal")
        self.assertEqual(first["errorCode"], 8)
        self.assertEqual(first["before"], first["after"])
        self.assertEqual(first["after"]["status"], "open")

        funded = session.book(REVISED, "Revised proposal")
        self.assertEqual(funded["outcome"], "accepted")
        self.assertEqual(funded["after"]["status"], "funded")
        self.assertEqual(funded["after"]["escrow"], 200)
        self.assertEqual(funded["after"]["wallets"][1] - funded["before"]["wallets"][1], 5_000_000)
        bundle = session.evidence()
        self.assertEqual(len(replay(bundle)), 6)
        legacy = deepcopy(bundle)
        for event in legacy["transactions"][-2:]:
            del event["signer"], event["role"]
        self.assertEqual(len(replay(legacy)), 6)

        changed = deepcopy(bundle)
        changed["transactions"][-1]["split"][2] = 45
        with self.assertRaisesRegex(ValueError, "signed transaction"):
            replay(changed)

        # A genuinely different, otherwise valid transaction cannot fund twice.
        duplicate = session.book((79, 71, 50), "Second valid proposal")
        self.assertEqual(duplicate["errorCode"], 4)
        self.assertEqual(duplicate["before"], duplicate["after"])

    def test_singapore_cap_is_enforced(self):
        session = FundingSession()
        result = session.book((80, 69, 51), "Exceeded Singapore's cap")
        self.assertEqual(result["errorCode"], 7)
        self.assertEqual(result["before"], result["after"])

    def test_scope_and_harness_signer_are_enforced(self):
        for quote in ({**QUOTE, "grid_mw": 29}, {**QUOTE, "reserved_years": 9},
                      {**QUOTE, "grid_ready": 20290701}):
            with self.subTest(quote=quote):
                result = FundingSession().book(REVISED, "Invalid scope", quote=quote)
                self.assertEqual(result["errorCode"], 9)
                self.assertEqual(result["before"], result["after"])
        wrong_harness = FundingSession().book(REVISED, "Wrong signer", harness=Keypair())
        self.assertEqual(wrong_harness["errorCode"], 3)
        self.assertEqual(wrong_harness["before"], wrong_harness["after"])

    def test_strict_attestation_fails_without_enrollment(self):
        session = FundingSession(platform=1, measurement=bytes(range(48)))
        result = session.book(REVISED, "Unenrolled harness")
        self.assertEqual(result["errorCode"], 10)
        self.assertEqual(result["before"], result["after"])
