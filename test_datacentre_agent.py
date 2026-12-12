"""Exercise the planner and the local model boundary with synthetic terms."""
from itertools import product
import unittest
from unittest.mock import patch

from datacentre_agent import negotiate
from frontier.capture import CaptureError
from simulation import FRONTIER


class NegotiatorTests(unittest.TestCase):
    @patch("frontier.capture.SubscriptionRole.ask")
    def test_default_plan_moves_five_million_from_the_uk(self, ask):
        proposal = negotiate()
        self.assertEqual(proposal["split"], [80, 70, 50])
        self.assertIn("£5m", proposal["message"])
        self.assertEqual(proposal["mode"], "planner")
        self.assertIsNone(proposal["model"])
        ask.assert_not_called()

    def test_funding_matches_feasible_splits_and_preserves_priority(self):
        # Exhaust small inputs independently of the planner's interval calculation.
        for caps in product((1, 3, 5), repeat=3):
            for minimum in (0, 2, 4):
                choices = list(product(*(range(1, cap + 1) for cap in caps)))
                for total in range(1, sum(caps) + 2):
                    valid = [split for split in choices
                             if sum(split) == total and min(split[1:]) >= minimum]
                    best = min(valid, key=lambda s: (abs(s[0] - 2), abs(s[1] - 3)), default=None)
                    result = negotiate(caps, total, [2, 3, 4], minimum=minimum)
                    self.assertEqual(result["split"], list(best) if best else None)

    def test_no_repricing_or_rewriting_signed_terms(self):
        for invalid in ({"grid_mw": 29}, {"grid_ready": 20290701}, {"reserved_mw": 5},
                        {"reserved_years": 9}, {"reserved_mw": 31}, {"minimum": 51},
                        {"total": 206}, {"total": 100}):
            with self.subTest(invalid=invalid):
                self.assertIsNone(negotiate(**invalid)["split"])
        self.assertEqual(negotiate(total=205)["split"], [80, 75, 50])
        self.assertEqual(negotiate(total=101)["split"], [1, 50, 50])

    @patch("frontier.capture.SubscriptionRole.ask")
    def test_invalid_requests_do_not_reach_model(self, ask):
        for invalid in ({"grid_ready": 20290229}, {"mode": "remote"}, {"caps": [10, 20]},
                        {"total": True}, {"first_split": [70, 80, "50"]}, {"minimum": -1}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                negotiate(**{"mode": "ai", **invalid})
        ask.assert_not_called()

    @patch("frontier.capture.SubscriptionRole.ask")
    def test_real_model_choice_and_explanation_are_preserved(self, ask):
        ask.return_value = {"split": "77/73/50", "message": "Singapore would contribute £50m."}
        proposal = negotiate(mode="ai")
        self.assertEqual(proposal, {"mode": "ai", "model": FRONTIER["model"],
                                    "split": [77, 73, 50], "message": ask.return_value["message"]})
        ask.return_value = {"split": "hold", "message": "The grid date is too late."}
        self.assertIsNone(negotiate(mode="ai", grid_ready=20290701)["split"])

    @patch("frontier.capture.SubscriptionRole.ask")
    def test_invalid_model_proposal_stops_without_fallback(self, ask):
        for proposal in ("hold", "80/75/45", "85/65/50", "80/70/49", "80/70/500", "80/70/50/0"):
            ask.return_value = {"split": proposal, "message": "Proposed split."}
            with self.subTest(proposal=proposal), self.assertRaises(RuntimeError):
                negotiate(mode="ai")
        ask.return_value = {"split": "80/70/50", "message": "Proposed split."}
        with self.assertRaises(RuntimeError):
            negotiate(mode="ai", reserved_years=9)
        ask.side_effect = CaptureError("Client unavailable")
        with self.assertRaisesRegex(RuntimeError, "Client unavailable"):
            negotiate(mode="ai")
