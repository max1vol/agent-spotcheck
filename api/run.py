"""Run an allowlisted synthetic assignment. No browser prompts or credentials forwarded."""
import json
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import UUID, uuid4

from evidence import verify_run
from gate_challenge import challenge_run, verify_challenge
from models import MODELS
from simulation import TEMPLATES

ENDPOINT = "https://max1-volovich--agent-spotcheck-ai-studio-run.us-east.modal.run"


class InvalidEvidence(ValueError):
    pass


def read_updates(response, progress):
    """Forward only known status signals. Hold the result for policy verification."""
    phases = iter(("drafting", "reviewing", "reviewing"))
    while line := response.readline(65537):
        if line in (b"\n", b"\r\n"):
            continue
        if len(line) > 65536 or not line.startswith(b"data: "):
            raise ValueError("Unexpected model stream")
        event = json.loads(line[6:])
        if isinstance(event, dict) and event.keys() == {"run"}:
            return event["run"]
        phase = next(phases, None)
        if not phase or event != {"phase": phase}:
            raise ValueError("Unexpected model phase")
        progress(phase)
    raise ValueError("Incomplete model stream")


def single_header(headers, name, default=None):
    values = [value for key, value in headers.items() if key.lower() == name.lower()]
    if len(values) > 1:
        raise ValueError("Repeated request header")
    return values[0] if values else default


def check_options(mode, model_id, template):
    if mode == "gate":
        if model_id is not None or template is not None:
            raise ValueError("The gate test takes no AI options")
        return None, None
    if mode not in ("aware", "unaware"):
        raise ValueError("Unknown mode")
    model_id = "balanced" if model_id is None else model_id
    template = "premium" if template is None else template
    if model_id not in MODELS or template not in TEMPLATES:
        raise ValueError("Unknown model or template")
    return model_id, template


def validated_run(mode, challenge, progress=None, *, model_id=None, template=None):
    if str(UUID(challenge)) != challenge:
        raise ValueError("Expected a canonical UUID")
    model_id, template = check_options(mode, model_id, template)
    if mode == "gate":
        data = challenge_run(challenge)
        good = verify_challenge(data, challenge)
    else:
        query = {"mode": mode, "challenge": challenge}
        if model_id != "balanced":
            query["model_id"] = model_id
        if template != "premium":
            query["template"] = template
        if progress:
            query["stream"] = "true"
        req = Request(f"{ENDPOINT}?{urlencode(query)}", method="POST", data=b"")
        with urlopen(req, timeout=75) as response:
            data = read_updates(response, progress) if progress else json.load(response)
        good = verify_run(data, mode, challenge,
                          expected_model=model_id, expected_template=template)
    if not good:
        raise InvalidEvidence("Invalid run")
    return data


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path != "/api/run":
            self.send_error(404)
            return
        if url.query not in ("mode=aware", "mode=unaware", "mode=gate"):
            self.send_error(400, "Choose aware, unaware or gate")
            return
        mode = url.query[5:]
        try:
            challenge = single_header(self.headers, "X-Spotcheck-Challenge", str(uuid4()))
            if str(UUID(challenge)) != challenge:
                raise ValueError()
        except ValueError:
            self.send_error(400, "Expected a challenge UUID")
            return
        # Check options before committing the streaming response headers.
        try:
            model_id, template = check_options(mode,
                                               single_header(self.headers, "X-Spotcheck-Model"),
                                               single_header(self.headers, "X-Spotcheck-Template"))
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        stream = mode != "gate" and self.headers.get("Accept") == "text/event-stream"
        if stream:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store, no-transform")
            self.end_headers()
        try:
            if stream:
                self.event(phase="starting")
            data = validated_run(mode, challenge, self.progress if stream else None,
                                 model_id=model_id, template=template)
        except (OSError, HTTPException, ValueError, KeyError, TypeError, IndexError) as exc:
            timeout = (isinstance(exc, TimeoutError)
                       or isinstance(exc, URLError) and isinstance(exc.reason, TimeoutError)
                       or isinstance(exc, HTTPError) and exc.code == 504)
            if stream:
                self.event(error="timeout" if timeout else
                           "verification" if isinstance(exc, InvalidEvidence) else "unavailable")
            else:
                self.send_error(504 if timeout else 502, "Run unavailable")
            return
        if stream:
            self.event(run=data)
            return
        response = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def progress(self, phase):
        self.event(phase=phase)

    def event(self, **fields):
        self.wfile.write(f"data: {json.dumps(fields)}\n\n".encode())
        self.wfile.flush()

    def log_message(self, *args):
        pass
