"""Exercise real model routing without downloading weights."""
import unittest
from unittest.mock import Mock, patch

from models import MODELS, ModelSlot
from simulation import simulate
from test_simulation import response, PASS


class RoutingTests(unittest.TestCase):
    @patch("models.LanguageModel")
    def test_switch_weights_only_when_needed(self, load):
        slot = ModelSlot({k: f"/{k}.gguf" for k in MODELS})
        large, supervisor = Mock(), Mock()
        large.ask.return_value = response()
        supervisor.ask.return_value = PASS
        load.side_effect = [large, supervisor]
        run = simulate(True, slot.role("large"), [2, 2, 4], model_id="large",
                       reviewer=slot.role("balanced"))
        self.assertEqual([call.args[0] for call in load.call_args_list],
                         ["/large.gguf", "/balanced.gguf"])
        large.ask.assert_called_once()
        large.close.assert_called_once()
        self.assertEqual(supervisor.ask.call_count, 2)
        self.assertEqual(run["inputs"][1]["model"], MODELS["large"])
        self.assertEqual(run["inputs"][1]["reviewer"], MODELS["balanced"])
        self.assertEqual(run["inputs"][-1], {"saved": 1, "sent": 0})

    @patch("models.LanguageModel")
    def test_fail_closed_on_missing_model(self, load):
        slot = ModelSlot({k: f"/{k}.gguf" for k in MODELS})
        with self.assertRaises(ValueError):
            slot.role("unknown")
        load.assert_not_called()
        load.side_effect = OSError("missing weights")
        with self.assertRaises(OSError):
            slot.role("quick").ask()
        self.assertIsNone(slot.active)
