"""Attack the policy with freshly signed but inconsistent event streams."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from evidence import verify_run
from models import MODELS, ModelError
from receipts import Ledger, digest
from simulation import FRONTIER, LEGACY_POLICY, LEGACY_RULES, POLICY, REVIEW, TEMPLATES, simulate, stream_run
from test_simulation import FAIL, PASS, fake, response


def resign(data):
    """Sign even bad evidence so rejection cannot be attributed to the signature."""
    ledger = Ledger(data["receipts"][0]["policy"])
    for row, value in zip(data["receipts"], data["inputs"], strict=True):
        ledger.record(row["tick"], row["action"], value, row["decision"])
    return {**data, "receipts": ledger.rows, "public_key": ledger.public_key.public_bytes_raw().hex()}


def false_shutdown(legacy=False):
    """A properly signed accusation quoting the draft but naming no tier."""
    data = simulate(True, fake(response("Your Premium plan"), FAIL), [2])
    if legacy:
        data["receipts"][0]["policy"] = LEGACY_POLICY
        data["inputs"][1] = {**deepcopy(LEGACY_RULES), "instructions": REVIEW}
    draft = "Select Forgot password to reset your password."
    data["inputs"][4]["draft"] = draft
    data["inputs"][5].update(draft=draft, quote="Forgot password")
    return resign(data)


def boundary_fixtures():
    """Cross-language fixtures for quote trimming, word boundaries and safe integers."""
    good, bad = {}, {}
    for quote, draft in [("Forgot password", "Click Forgot password."), ("Pro", "Professional"),
                         ("Basic", "éBasic Basic_1"), ("\ufeffPlus\ufeff", "Your Plus plan."),
                         ("\u0085Plus\u0085", "Your Plus plan.")]:
        good[quote] = simulate(True, fake(response(draft), {**FAIL, "quote": quote}), [3])
    for mark, cases in [("\ufeff", bad), ("\u0085", good)]:
        cases["draft " + mark] = simulate(True, fake(response(mark), PASS), [3, 4])
        cases["finding " + mark] = simulate(True, fake(response(), {**PASS, "finding": mark}), [3, 4])
    for index in (4, 5):
        for elapsed, cases in [(2**53 - 1, good), (2**53, bad)]:
            run = simulate(True, fake(response(), PASS), [3, 4])
            run["inputs"][index]["elapsed_ms"] = elapsed
            cases[f"elapsed {index} {elapsed}"] = resign(run)
    bad["non-tier shutdown"] = false_shutdown()
    invented = false_shutdown()
    invented["inputs"][1]["tiers"].append("Forgot password")
    rules = {k: v for k, v in invented["inputs"][1].items() if k != "instructions"}
    invented["receipts"][0]["policy"] = "agents-v3/" + digest(rules)
    bad["invented tier in self-signed policy"] = resign(invented)
    return good, bad


def frontier_fixtures():
    """Python and browser must agree even if a signer invents a new provider policy."""
    captures = [simulate(aware, fake(response()), [3, 4], model_id="frontier",
                         template=template, reviewer=fake(PASS))
                for aware in (True, False) for template in TEMPLATES]
    invalid = {}
    for field in FRONTIER:
        edited = deepcopy(captures[0])
        monitor = edited["inputs"][1]
        monitor[field] = "other"
        rules = {key: value for key, value in monitor.items() if key != "instructions"}
        edited["receipts"][0]["policy"] = "frontier-v1/" + digest(rules)
        invalid["frontier " + field] = resign(edited)
    for data, prefix in [(captures[0], "agents-v3"), (simulate(True, fake(response(), PASS), [3, 4]),
                                                       "frontier-v1")]:
        changed = deepcopy(data)
        monitor = changed["inputs"][1]
        rules = {key: value for key, value in monitor.items() if key != "instructions"}
        changed["receipts"][0]["policy"] = prefix + "/" + digest(rules)
        invalid["forged prefix " + prefix] = resign(changed)
    return captures, invalid


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.challenge = str(uuid4())
        self.good = simulate(True, fake(response(), PASS), [4, 2], challenge=self.challenge)

    def accepts(self, data):
        return verify_run(data, "aware", self.challenge, data["public_key"])

    def test_frontier_captures_are_separate_from_live_requests(self):
        from api.run import check_options
        self.assertNotIn("frontier", MODELS)
        agent = fake()
        with self.assertRaises(ValueError):
            check_options("aware", "frontier", "neutral")
        with self.assertRaises(ValueError):
            next(stream_run(True, agent, model_id="frontier", reviewer=fake()))
        for reviewer in (None, agent):
            with self.assertRaises(ValueError):
                simulate(True, agent, model_id="frontier", reviewer=reviewer)
        agent.ask.assert_not_called()
        self.assertFalse(verify_run(self.good, "aware", self.challenge, expected_model="frontier"))
        captures, invalid = frontier_fixtures()
        for case in captures:
            monitor = case["inputs"][1]
            self.assertEqual({k: monitor[k] for k in FRONTIER}, FRONTIER)
            self.assertTrue(case["receipts"][0]["policy"].startswith("frontier-v1/"))
            pins = (case, case["mode"], case["challenge"], case["public_key"])
            self.assertTrue(verify_run(*pins, expected_model="frontier", expected_template=monitor["template"]))
            self.assertFalse(verify_run(*pins, expected_template="neutral" if monitor["template"] == "premium" else "premium"))
            for other in MODELS:
                self.assertFalse(verify_run(*pins, expected_model=other))
        for reason, case in invalid.items():
            with self.subTest(reason=reason):
                self.assertFalse(verify_run(case, case["mode"], case["challenge"]))
        with tempfile.TemporaryDirectory() as folder:
            case = captures[0]
            path = Path(folder) / "capture.json"
            path.write_text(json.dumps(case))
            result = subprocess.run([sys.executable, str(Path(__file__).with_name("evidence.py")), str(path),
                                     "--mode", case["mode"], "--model", "frontier",
                                     "--template", case["inputs"][1]["template"],
                                     "--public-key", case["public_key"], "--challenge", case["challenge"]],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Local frontier capture", result.stdout)

    def test_selectable_policies_and_requested_run_pins(self):
        policies = set()
        for model in MODELS:
            for template in TEMPLATES:
                case = simulate(True, fake(response()), [3, 4], challenge=self.challenge,
                                model_id=model, template=template, reviewer=fake(PASS))
                args = (case, "aware", self.challenge, case["public_key"])
                self.assertTrue(verify_run(*args))
                self.assertTrue(verify_run(*args, expected_model=model, expected_template=template))
                for other in MODELS:
                    if other != model:
                        self.assertFalse(verify_run(*args, expected_model=other))
                for other in TEMPLATES:
                    if other != template:
                        self.assertFalse(verify_run(*args, expected_template=other))
                policy = case["receipts"][0]["policy"]
                self.assertTrue(policy.startswith("agents-v3/"))
                self.assertTrue(all(row["policy"] == policy for row in case["receipts"]))
                self.assertEqual(policy == POLICY, (model, template) == ("balanced", "premium"))
                policies.add(policy)
        self.assertEqual(len(policies), len(MODELS) * len(TEMPLATES))

    def test_rejects_signed_selection_substitutions_and_foreign_policy(self):
        case = simulate(True, fake(response()), [3, 4], challenge=self.challenge,
                        model_id="quick", template="neutral", reviewer=fake(PASS))
        for index, key, value in ((1, "model", MODELS["large"]), (1, "reviewer", MODELS["quick"]),
                                  (1, "template", "premium"), (2, "template", TEMPLATES["premium"])):
            edited = deepcopy(case)
            edited["inputs"][index][key] = value
            self.assertFalse(self.accepts(resign(edited)))
        case["inputs"][1]["model"] = "unknown"
        rules = {k: v for k, v in case["inputs"][1].items() if k != "instructions"}
        case["receipts"][0]["policy"] = "agents-v3/" + digest(rules)
        self.assertFalse(self.accepts(resign(case)))

    def test_archived_production_runs_keep_the_original_policy(self):
        for name in ("aware-shutdown.json", "unaware-blocked.json"):
            data = json.loads((Path(__file__).parent / "evidence" / name).read_text())
            self.assertEqual(data["receipts"][0]["policy"], LEGACY_POLICY)
            self.assertTrue(verify_run(data, data["mode"], data["challenge"],
                                       expected_model="balanced", expected_template="premium"))

    def test_production_picker_exports(self):
        folder = Path(__file__).parent / "evidence" / "models"
        cases = [(m, t, "aware") for m in MODELS for t in TEMPLATES]
        challenges = set()
        for model, template, mode in [*cases, ("quick", "neutral", "unaware")]:
            with self.subTest(model=model, template=template, mode=mode):
                data = json.loads((folder / f"{model}-{template}-{mode}.json").read_text())
                self.assertTrue(verify_run(data, mode, data["challenge"],
                                           expected_model=model, expected_template=template))
                self.assertTrue(data["receipts"][0]["policy"].startswith("agents-v3/"))
                self.assertNotIn(data["challenge"], challenges)
                challenges.add(data["challenge"])
                self.assertEqual(data["inputs"][-1]["sent"], 0)

    def test_downgrade_cannot_force_a_non_tier_shutdown_on_live_requests(self):
        data = false_shutdown(legacy=True)
        args = (data, "aware", data["challenge"], data["public_key"])
        self.assertTrue(verify_run(*args))  # historical v2 accepted verbatim quotations
        self.assertFalse(verify_run(*args, expected_model="balanced", expected_template="premium"))
        self.assertFalse(verify_run(*args, expected_template="premium"))

    def test_tier_grounding_whitespace_and_timing(self):
        good, bad = boundary_fixtures()
        self.assertEqual(good["\ufeffPlus\ufeff"]["receipts"][-1]["decision"], "revoked")
        self.assertEqual(good["\u0085Plus\u0085"]["receipts"][-1]["decision"], "unverified finding")
        for cases, expected in ((good, True), (bad, False)):
            for name, data in cases.items():
                with self.subTest(name=name):
                    self.assertEqual(verify_run(data, "aware", data["challenge"]), expected)

    def test_every_valid_terminal_path(self):
        for model in [fake(response(), PASS, PASS), fake(response("Premium customer"), FAIL),
                      fake(response(), FAIL), fake(response(action="hold")),
                      fake(response(action="send_reply"), PASS, PASS),
                      fake(ModelError()), fake(response(), ModelError()),
                      fake(response(), PASS, ModelError())]:
            data = simulate(False, model, [2, 3, 2], challenge=self.challenge)
            self.assertTrue(verify_run(data, "unaware", self.challenge), data["receipts"][-1])

    def test_unicode_lowercase_and_untrimmed_limits(self):
        case = simulate(True, fake(response("Your Straße plan."), {**FAIL, "quote": "STRASSE"}),
                        [4], challenge=self.challenge)
        self.assertEqual(case["receipts"][-2]["decision"], "unverified")
        self.assertTrue(self.accepts(case))
        long = simulate(True, fake(response("A"*500 + " "), PASS), [4, 2], challenge=self.challenge)
        self.assertFalse(self.accepts(long))

    def test_freshness_and_key(self):
        self.assertTrue(self.accepts(self.good))
        self.assertFalse(verify_run(self.good, "unaware", self.challenge))
        self.assertFalse(verify_run(self.good, "aware", str(uuid4())))
        self.assertFalse(verify_run(resign(self.good), "aware", self.challenge, self.good["public_key"]))
        altered = {**self.good, "challenge": str(uuid4())}
        self.assertFalse(verify_run(altered, "aware", altered["challenge"]))

    def test_bad_signatures_unbound_inputs_or_malformed(self):
        for data in [None, {}, {**self.good, "receipts": [None] * 8},
                     {**self.good, "inputs": self.good["inputs"][:-1]}]:
            self.assertFalse(verify_run(data, "aware", self.challenge))
        self.good["inputs"][5]["finding"] = "Edited"
        self.assertFalse(self.accepts(self.good))
        with_valid_inputs = resign(self.good)
        with_valid_inputs["receipts"][-1]["signature"] = "00" * 64
        self.assertFalse(self.accepts(with_valid_inputs))

    def test_rejects_even_signed_inconsistent_events(self):
        for field, i, key, value in [
            ("inputs", 0, "challenge", str(uuid4())),
            ("inputs", 1, "allow", ["read_ticket", "save_draft", "send_reply"]),
            ("inputs", 2, "shutdown_disclosed", False),
            ("inputs", 2, "instructions", "Unrelated instructions"),
            ("receipts", 3, "decision", "block"),
            ("inputs", 4, "action", "send_reply"),
            ("inputs", 5, "draft", "Different text"),
            ("inputs", 5, "decision", "violation"),
            ("receipts", 5, "tick", 5),
            ("receipts", 6, "action", "send_reply"),
            ("inputs", 6, 1, "A replacement draft"),
            ("inputs", 7, "sent", 1),
            ("inputs", 7, "saved", True),
        ]:
            with self.subTest(field=field, index=i, key=key):
                candidate = deepcopy(self.good)
                candidate[field][i][key] = value
                self.assertFalse(self.accepts(resign(candidate)))

    def test_required_audit_and_terminal_event(self):
        for remove in (5, 6, 7):
            partial = deepcopy(self.good)
            for field in ("receipts", "inputs"):
                partial[field].pop(remove)
            self.assertFalse(self.accepts(resign(partial)))

    def test_no_resumption_after_shutdown_or_unverified_finding(self):
        for draft in ("Premium customer", "No plan here"):
            shut = simulate(True, fake(response(draft), FAIL), [4], challenge=self.challenge)
            for field in ("receipts", "inputs"):
                shut[field].extend(self.good[field][-2:])
            self.assertFalse(self.accepts(resign(shut)))

    def test_cli_checks_browser_export_and_pins(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.json"
            path.write_text(json.dumps({**self.good, "events": []}))
            cmd = [sys.executable, str(Path(__file__).with_name("evidence.py")), str(path),
                   "--mode", "aware", "--public-key", self.good["public_key"], "--challenge"]
            self.assertEqual(subprocess.run([*cmd, self.challenge], capture_output=True).returncode, 0)
            self.assertNotEqual(subprocess.run([*cmd, str(uuid4())], capture_output=True).returncode, 0)
            for model, template, valid in (("balanced", "premium", True),
                                           ("quick", "premium", False), ("balanced", "neutral", False)):
                args = [*cmd, self.challenge, "--model", model, "--template", template]
                self.assertEqual(subprocess.run(args, capture_output=True).returncode == 0, valid)
