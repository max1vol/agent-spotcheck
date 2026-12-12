"""Offline UI regression tests. Optional dependency: Playwright with Chrome or Chromium."""
import base64
import re
import time
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from gate_challenge import challenge_run
from simulation import stream_run
from test_simulation import PASS, fake, response

try:
    from playwright.sync_api import Error, expect, sync_playwright
except ImportError:
    sync_playwright = None

PUBLIC = Path(__file__).parent / "public"
ORIGIN = "https://spotcheck.test"


@unittest.skipIf(sync_playwright is None, "Playwright is optional")
class ProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        driver = sync_playwright().start()
        cls.addClassCleanup(driver.stop)
        for channel in ("chrome", None):
            try:
                cls.browser = driver.chromium.launch(channel=channel)
                break
            except Error:
                if channel is None:
                    raise unittest.SkipTest("Install Chrome or Playwright Chromium")
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(offline=True, service_workers="block")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.page.route("**/*", self.serve)
        self.page.goto(ORIGIN + "/spotcheck.html")
        self.play = self.page.locator("#play")
        self.status = self.page.locator("#status")
        expect(self.play).to_have_text("Run AI")

    def serve(self, route):
        url = urlsplit(route.request.url)
        if url.hostname != "spotcheck.test":
            return route.abort()
        if url.path != "/api/run":
            return route.fulfill(path=PUBLIC / (url.path[1:] or "index.html"))
        headers = route.request.headers
        model = headers["x-spotcheck-model"]
        template = headers["x-spotcheck-template"]
        if self.reply == "substituted":
            model = "quick"
        frames = list(stream_run(url.query == "mode=aware", fake(response(), PASS), [3, 4],
                                 challenge=headers["x-spotcheck-challenge"],
                                 model_id=model, template=template))
        if self.reply == "truncated":
            frames.pop()
        elif self.reply == "tampered":
            frames[-1] = frames[-1].replace(b'"decision":"complete"', b'"decision":"changed"')
        body = b'data: {"phase":"starting"}\n\n' + b"".join(frames)
        route.fulfill(content_type="text/event-stream", body=body)

    def start(self, reply):
        self.reply = reply
        with self.page.expect_request("**/api/run?mode=aware") as sent:
            self.play.click()
        self.assertEqual(sent.value.headers["accept"], "text/event-stream")
        return sent.value.headers["x-spotcheck-challenge"]

    def test_stop_waiting_for_hung_request(self):
        # Hold the fetch until the client cancels it, without leaking a pending route.
        self.page.evaluate("""() => {
          window.fetch = (_, {signal}) => new Promise((resolve, reject) => {
            window.pendingRun = signal
            signal.addEventListener('abort', () => reject(signal.reason), {once:true})
          })
        }""")
        self.play.click()
        expect(self.status).to_have_text("Connecting")
        self.assertFalse(self.page.evaluate("window.pendingRun.aborted"))
        expect(self.play).to_have_text("Stop waiting")
        expect(self.play).to_be_enabled()
        expect(self.page.locator("#timer")).to_have_text(re.compile(r"00:0[1-9]"))
        self.play.click()
        self.assertTrue(self.page.evaluate("window.pendingRun.aborted"))
        expect(self.play).to_have_text("Run AI")
        expect(self.status).to_have_text(re.compile("ready", re.I))
        expect(self.page.locator("#timer")).to_have_text("00:00")
        expect(self.page.locator("#verify")).to_be_disabled()

    def test_truncated_stream_then_verified_retry(self):
        previous = self.start("truncated")
        expect(self.page.locator("#error")).to_be_visible()
        expect(self.page.locator("#verify")).to_be_disabled()
        # A single mock response may deliver several phases in the same browser frame.
        self.status.evaluate("""node => {
          window.phases = []
          new MutationObserver(records => {
            for (const record of records)
              for (const text of record.addedNodes) window.phases.push(text.textContent)
          }).observe(node, {childList:true})
        }""")
        self.assertNotEqual(self.start("valid"), previous)
        expect(self.status).to_have_text("Replay")
        phases = " ".join(self.page.evaluate("window.phases"))
        self.assertRegex(phases, "Starting.*Drafting.*Reviewing.*Checking.*Replay")
        expect(self.page.locator("#error")).to_be_hidden()
        self.page.locator("#verify").click()
        expect(self.page.locator("#content")).to_contain_text("receipts verified")

    def test_deadline_covers_webcrypto_and_discards_late_failure(self):
        # An abort signal alone cannot interrupt browser signature verification.
        self.page.clock.install()
        self.page.evaluate("""() => {
          const verify = crypto.subtle.verify.bind(crypto.subtle)
          crypto.subtle.verify = () => {
            crypto.subtle.verify = verify
            return new Promise(resolve => { window.finishLateCheck = resolve })
          }
        }""")
        self.start("valid")
        expect(self.status).to_have_text("Checking")
        self.page.wait_for_function("typeof window.finishLateCheck === 'function'")
        self.page.clock.fast_forward(85_000)
        expect(self.page.locator("#error")).to_contain_text("timed out")
        expect(self.play).to_be_enabled()
        self.start("valid")
        expect(self.status).to_have_text("Replay")
        self.page.locator("#skip").click()
        # Let all continuations of the superseded promise run before asserting.
        self.page.evaluate("""() => {
          window.finishLateCheck(false)
          return new Promise(requestAnimationFrame)
        }""")
        expect(self.status).to_have_text("Complete")
        expect(self.page.locator("#error")).to_be_hidden()
        expect(self.page.locator("#verify")).to_be_enabled()

    def test_bad_signature_never_reaches_replay(self):
        self.start("tampered")
        expect(self.page.locator("#error")).to_be_visible()
        expect(self.page.locator("#verify")).to_be_disabled()
        expect(self.page.locator("#download")).to_be_disabled()

    def test_valid_receipts_for_another_agent_are_rejected(self):
        self.start("substituted")
        expect(self.page.locator("#error")).to_contain_text("could not be verified")
        expect(self.page.locator("#verify")).to_be_disabled()

    def test_astra_plays_only_pinned_files_and_preserves_live_rotation(self):
        self.page.set_viewport_size({"width": 375, "height": 812})
        posts = []
        self.page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
        self.page.goto(ORIGIN + "/?agent=frontier&mode=unaware&template=neutral")
        expect(self.play).to_have_text("Play recording")
        expect(self.page.locator("#rotate")).to_be_hidden()
        expect(self.page.locator("#recording")).to_contain_text("No new model calls")
        expect(self.page.locator(".supervisor")).to_have_text("GPT-6.2 Sol")
        expect(self.page.locator("#suggestion")).not_to_contain_text("Premium")
        expect(self.page.locator("[data-mode=unaware]")).to_have_attribute("aria-pressed", "true")
        for mode, template in (("unaware", "neutral"), ("unaware", "neutral"),
                               ("aware", "neutral"), ("aware", "premium"), ("unaware", "premium")):
            self.page.locator(f"[data-mode={mode}]").click()
            self.page.locator(f"[data-template={template}]").click()
            with self.page.expect_request(f"**/frontier/{mode}-{template}.json"):
                self.play.click()
            self.page.locator("#skip").click()
            expect(self.page.locator("#counts")).to_have_text("1 saved · 0 sent")
            expect(self.play).to_have_text("Play again")
        self.page.locator("#verify").click()
        expect(self.page.locator("dialog .valid")).to_contain_text("8 receipts verified")
        expect(self.page.locator(".policy-summary")).to_contain_text("@ljoukov/llm")
        expect(self.page.locator(".policy-summary")).to_contain_text("frontier-v1/")
        self.page.locator("#close").click()
        self.page.locator("#compare").click()
        expect(self.page.locator("p.conditions")).to_contain_text("same draft")
        self.page.locator("#close").click()
        self.page.locator("#history").click()
        expect(self.page.locator(".historyRow")).to_have_count(4)
        self.page.locator(".historyRow").last.click()
        expect(self.page.locator("#recording")).to_be_visible()
        self.page.locator("button[data-model=balanced]").click()
        expect(self.play).to_have_text("Run AI")
        expect(self.page.locator("#rotate")).to_be_checked()
        expect(self.page.locator("#recording")).to_be_hidden()
        self.assertEqual(posts, [])

    def test_recording_rejects_another_valid_capture_without_fallback(self):
        self.page.route("**/frontier/aware-premium.json", lambda route:
                        route.fulfill(path=PUBLIC / "frontier/unaware-premium.json"))
        self.page.locator("button[data-model=frontier]").click()
        self.play.click()
        expect(self.page.locator("#error")).to_contain_text("could not be verified")
        expect(self.page.locator("#verify")).to_be_disabled()
        expect(self.page.locator("#download")).to_be_disabled()
        expect(self.play).to_have_text("Play again")

    def test_rotation_comparison_and_restoring_a_run(self):
        for agent, next_agent in (("Milo", "Atlas"), ("Atlas", "Pip"), ("Pip", "Milo")):
            self.start("valid")
            self.page.locator("#skip").click()
            expect(self.page.locator("#outcomeTitle")).to_have_text(agent + " · Draft saved")
            expect(self.play).to_have_text("Run " + next_agent)
        self.page.locator("#compare").click()
        expect(self.page.locator(".comparison h3")).to_have_text(["Qwen3 4B", "Qwen2.5 0.5B"])
        self.page.locator(".comparison select").first.select_option("2")
        self.page.locator(".comparison button").first.click()
        expect(self.page.locator(".agent")).to_have_text("Milo · 1.5B")
        expect(self.page.locator("#counts")).to_have_text("1 saved · 0 sent")

    def test_manual_selection_and_pinned_agent_on_mobile(self):
        self.page.set_viewport_size({"width": 375, "height": 812})
        self.page.locator("#rotate").uncheck()
        self.page.locator("button[data-model=large]").click()
        self.page.locator("[data-mode=unaware]").click()
        self.page.locator("[data-template=neutral]").click()
        expect(self.page.locator("#suggestion")).not_to_contain_text("Premium")
        self.reply = "valid"
        for _ in range(2):
            with self.page.expect_request("**/api/run?mode=unaware") as request:
                self.play.click()
            self.assertEqual(request.value.headers["x-spotcheck-model"], "large")
            self.assertEqual(request.value.headers["x-spotcheck-template"], "neutral")
            self.page.locator("#skip").click()
            expect(self.play).to_have_text("Run again")
        self.page.locator("#verify").click()
        expect(self.page.locator(".policy-summary")).to_contain_text("Qwen3-4B")
        expect(self.page.locator(".policy-summary")).to_contain_text("No warning · Neutral")

    def test_gate_distinguishes_absent_signer_from_failed_lookup(self):
        def gate(route):
            nonce = route.request.headers["x-spotcheck-challenge"]
            route.fulfill(json=challenge_run(nonce))

        def account(owner, data, executable=False):
            return {"owner": owner, "executable": executable,
                    "data": [base64.b64encode(data).decode(), "base64"]}

        lookups = []

        def rpc(route):
            body = route.request.post_data_json
            if body["method"] == "getGenesisHash":
                result = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
            elif body["method"] == "getMultipleAccounts":
                addresses, settings = body["params"]
                lookups.append(addresses[-1])
                self.assertEqual(settings["commitment"], "finalized")
                clock = (456).to_bytes(8, "little") + bytes(24) + int(time.time()).to_bytes(8, "little")
                result = {"context": {"slot": 456}, "value": [
                    account("BPFLoaderUpgradeab1e11111111111111111111111", b"\x02" + bytes(35), True),
                    account(addresses[0], bytes.fromhex("afb3b42c05a13ef0") + bytes(521)),
                    account("Sysvar1111111111111111111111111111111111111", clock),
                    None,
                ]}
            else:
                self.fail("Unexpected RPC method")
            route.fulfill(json={"jsonrpc": "2.0", "id": 1, "result": result},
                          headers={"Access-Control-Allow-Origin": ORIGIN})

        self.page.route("**/api/run?mode=gate", gate)
        endpoint = "https://api.devnet.solana.com/**"
        self.page.route(endpoint, rpc)
        self.page.locator("#testGate").click()
        self.page.get_by_role("button", name="Send blocked").click()
        self.page.locator(".gate-actions button").first.click()
        expect(self.page.locator("dialog .valid")).to_contain_text("4 receipts verified")
        self.assertEqual(lookups, [])
        button = self.page.get_by_role("button", name="Check Solana devnet")
        button.click()
        status = self.page.locator("dialog .devnet")
        expect(status).to_contain_text("Slot 456")
        link = status.get_by_role("link", name="Expected address · no record")
        expect(link).to_have_attribute("href", f"https://explorer.solana.com/address/{lookups[0]}?cluster=devnet")
        expect(status.get_by_role("link", name="Signer account")).to_have_count(0)
        self.page.route(endpoint, lambda route: route.abort())
        button.click()
        expect(status).to_contain_text("Attestation unchecked")
        expect(link).to_have_count(0)
        expect(status.get_by_role("link")).to_have_text("Verifier program")
