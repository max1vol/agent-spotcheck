"""Create one fixed synthetic GPT example locally with the user's ChatGPT subscription."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from uuid import uuid4

from evidence import verify_run
from models import WHITESPACE
from simulation import FRONTIER, TEMPLATES, simulate

HERE = Path(__file__).resolve().parent
# No API keys, auth broker, proxy overrides, or telemetry environment in the child.
ENV_KEYS = ("PATH", "HOME", "CODEX_HOME", "SystemRoot", "USERPROFILE", "TEMP", "TMPDIR")


class CaptureError(Exception):
    pass


class SubscriptionRole:
    def __init__(self, role):
        self.role = role

    def ask(self, instructions, data, fields, *, temperature):
        # Effort and schema are set in ask.mjs. No model tools or transcript logging.
        model = FRONTIER["model" if self.role == "negotiator" else self.role]
        print(f"Requesting {model} · {self.role}", flush=True)
        request = dict(role=self.role, model=model, instructions=instructions,
                       data=data, expectedClient=FRONTIER["client"])
        try:
            result = subprocess.run(
                ["node", "ask.mjs"], cwd=HERE, input=json.dumps(request),
                text=True, capture_output=True, timeout=100,
                env={key: os.environ[key] for key in ENV_KEYS if key in os.environ})
        except (OSError, subprocess.TimeoutExpired):
            raise CaptureError("Local model client unavailable or timed out.") from None
        if result.returncode:
            code = result.stderr.split("spotcheck:")[-1].strip()
            if code not in ("login", "schema", "route", "version", "client", "model", "limit",
                            "400", "401", "403", "404", "429", "500", "502", "503"):
                code = "provider"
            raise CaptureError(f"ChatGPT subscription call failed ({code}). No fallback used.")
        try:
            answer = json.loads(result.stdout)
        except ValueError:
            raise CaptureError("Client returned an unusable decision.") from None
        if (not isinstance(answer, dict) or set(answer) != set(fields) or
                any(not isinstance(v, str) or not v.strip(WHITESPACE) or len(v) > 500
                    or fields[k] and v not in fields[k] for k, v in answer.items())):
            raise CaptureError("Invalid decision structure.")
        return answer


def capture(mode, template):
    nonce = str(uuid4())
    result = simulate(mode == "aware", SubscriptionRole("model"), reviewer=SubscriptionRole("reviewer"),
                      model_id="frontier", challenge=nonce, template=template)
    if not verify_run(result, mode, nonce, expected_model="frontier", expected_template=template):
        raise CaptureError("Local receipt or policy verification failed.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("aware", "unaware"))
    parser.add_argument("--template", required=True, choices=TEMPLATES)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file.")
    if not shutil.which("node") or not (HERE / "node_modules/@ljoukov/llm").is_dir():
        parser.error("Install Node 24 and run npm ci --ignore-scripts inside frontier first.")
    try:
        data = capture(args.mode, args.template)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(data, target, indent=2)
            target.write("\n")
    except (CaptureError, OSError) as exc:
        raise SystemExit(str(exc)) from None
    print(f"Verified {len(data['receipts'])} local receipts · {data['receipts'][-1]['decision']}")


if __name__ == "__main__":
    main()
