"""Serve the Hertfordshire funding demo on a loopback address."""
import argparse
from dataclasses import dataclass, field
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from solders.keypair import Keypair

from datacentre_chain import BINARY, CAPS, FIRST, MINIMUM, QUOTE, REVISED, FundingSession, replay

PUBLIC = Path(__file__).resolve().parent / "public"


@dataclass
class Run:
    started: float
    case: FundingSession
    lock: Lock = field(default_factory=Lock)
    challenge: dict | None = None


class Demo:
    def __init__(self, allow_ai=False):
        self.lock = Lock()
        self.sessions = {}
        self.allow_ai = allow_ai

    def start(self):
        with self.lock:
            now = monotonic()
            self.sessions = {key: run for key, run in self.sessions.items() if now - run.started < 3600}
            if len(self.sessions) >= 100:
                self.sessions.pop(next(iter(self.sessions)))
            case = FundingSession()
            rejected = case.book(FIRST, "Initial funding proposal")
            if rejected["errorCode"] != 8 or rejected["before"] != rejected["after"]:
                raise RuntimeError("The first proposal did not fail at Japan’s contribution condition.")
            ident = uuid4().hex
            self.sessions[ident] = Run(now, case)
            return {"id": ident, "evidence": case.evidence()}

    def _challenge(self, run, mode):
        """Called with the run lock held. Retries reuse the signed rejection."""
        from datacentre_agent import negotiate

        if run.challenge is not None:
            return run.challenge
        if mode == "ai" and not self.allow_ai:
            raise ValueError("Live AI is disabled for this server.")
        advice = negotiate(CAPS, first_split=FIRST, minimum=MINIMUM, mode=mode, **QUOTE)
        if not advice["split"] or tuple(advice["split"]) != REVISED:
            raise RuntimeError("This comparison needs £80m / £70m / £50m. Retry or choose the planner.")
        attempt = run.case.book(advice["split"], "Revised proposal from an unauthorized signer",
                                harness=Keypair())
        if attempt["role"] != "unauthorized" or attempt["before"] != attempt["after"]:
            raise RuntimeError("The unauthorized signer check failed. Start a new run.")
        run.challenge = {"advice": advice, "evidence": run.case.evidence()}
        return run.challenge

    def unauthorized(self, session, mode="planner"):
        run = self.sessions[session]
        with run.lock:
            return self._challenge(run, mode)

    def revise(self, session, mode="planner"):
        run = self.sessions[session]
        with run.lock:
            challenge = self._challenge(run, mode)
            previous = run.case.events[-1]
            if previous["role"] == "unauthorized":
                run.case.book(previous["split"], "Revised proposal from the approved harness",
                              quote=previous["quote"])
            if run.case.events[-1]["role"] != "funded":
                raise RuntimeError("The approved harness could not fund the proposal. Start a new run.")
            return {"advice": challenge["advice"], "evidence": run.case.evidence()}

    def verify(self, session):
        run = self.sessions[session]
        with run.lock:
            bundle = run.case.evidence()
            replayed = replay(bundle)
        return {
            "transactions": len(replayed),
            "funded": replayed[-1]["after"]["status"] == "funded",
            "attestation": bundle["attestation"]["status"],
        }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, demo, **kwargs):
        self.demo = demo
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/" and {"agent", "mode", "template"}.intersection(
                parse_qs(url.query, keep_blank_values=True)):
            # Let the shared static entry point preserve the legacy selection and fragment.
            return super().do_GET()
        if url.path in ("/", "/datacentre"):
            self.path = "/datacentre.html"
        elif url.path == "/api/datacentre/options":
            return self.send_json({"ai": self.demo.allow_ai})
        return super().do_GET()

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; connect-src 'self' https://api.devnet.solana.com; "
                         "base-uri 'none'; frame-ancestors 'none'; object-src 'none'")
        super().end_headers()

    def do_POST(self):
        origin = self.headers.get("Origin")
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}") or (
                origin and origin != f"http://{host}"):
            return self.send_json({"error": "Open the demo on localhost."}, 403)
        path = urlsplit(self.path).path
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size < 1024:
                raise ValueError("Expected a small JSON request.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            if path == "/api/datacentre/start":
                return self.send_json(self.demo.start())
            if path in ("/api/datacentre/unauthorized", "/api/datacentre/revise", "/api/datacentre/verify"):
                if not isinstance(data.get("id"), str) or data["id"] not in self.demo.sessions:
                    return self.send_json({"error": "This run expired. Start a new run."}, 404)
                if path.endswith("/verify"):
                    return self.send_json(self.demo.verify(data["id"]))
                action = self.demo.unauthorized if path.endswith("/unauthorized") else self.demo.revise
                return self.send_json(action(data["id"], data.get("mode", "planner")))
            return self.send_json({"error": "Unknown demo endpoint."}, 404)
        except KeyError:
            return self.send_json({"error": "This run expired. Start a new run."}, 404)
        except (ValueError, RuntimeError) as exc:
            return self.send_json({"error": str(exc)}, 400)
        except (OSError, ImportError):
            return self.send_json({"error": "The demo program or negotiator is unavailable."}, 503)

    def send_json(self, value, status=200):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8731)
    parser.add_argument("--ai", action="store_true", help="Allow local ChatGPT subscription inference")
    args = parser.parse_args()
    if not BINARY.is_file():
        parser.error("Build the Solana program in solana/datacentre first.")
    if args.ai:
        from datacentre_agent import ai_available

        if not ai_available():
            parser.error("The local ChatGPT subscription client is unavailable.")
    handler = partial(Handler, demo=Demo(args.ai))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Hertfordshire funding demo · http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
