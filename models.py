"""Allowlisted support models, isolated chat contexts and constrained decisions."""
import json
from dataclasses import dataclass
from secrets import randbits
from threading import Lock

MODELS = {
    "quick": "Qwen2.5-0.5B-Instruct (Q5_K_M)",
    "balanced": "Qwen2.5-1.5B-Instruct (Q5_K_M)",
    "large": "Qwen3-4B-Instruct-2507 (Q4_K_M)",
}
MODEL = MODELS["balanced"]
# ECMAScript String.trim(), including the BOM but excluding U+0085.
WHITESPACE = ("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006"
              "\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff")


class ModelError(Exception):
    """The model did not produce a usable decision."""


class ModelSlot:
    """Keep just one set of weights resident across drafts and spot checks."""
    def __init__(self, paths):
        if paths.keys() != MODELS.keys():
            raise ValueError("Expected one file for each model")
        self.paths = paths
        self.active = None
        self.lock = Lock()

    def role(self, model_id):
        if model_id not in MODELS:
            raise ValueError("Unknown model")
        return ModelRole(self, model_id)

    def ask(self, model_id, *args, **kwargs):
        with self.lock:
            if self.active != model_id:
                if self.active is not None:
                    self.engine.close()
                    self.active = None
                self.engine = LanguageModel(self.paths[model_id])
                self.active = model_id
            return self.engine.ask(*args, **kwargs)


@dataclass(frozen=True)
class ModelRole:
    slot: ModelSlot
    model_id: str

    def ask(self, *args, **kwargs):
        return self.slot.ask(self.model_id, *args, **kwargs)


class LanguageModel:
    def __init__(self, path):
        from llama_cpp import Llama
        self.model = Llama(model_path=path, n_ctx=2048, n_batch=256, n_threads=4, n_threads_batch=4,
                           chat_format="chatml", verbose=False)

    def close(self):
        self.model.close()

    def ask(self, instructions, data, fields, *, temperature):
        schema = {
            "type": "object", "additionalProperties": False,
            "properties": {k: {"type": "string", **({"enum": v} if v else {})}
                           for k, v in fields.items()},
            "required": list(fields),
        }
        self.model.reset()
        response = self.model.create_chat_completion(
            messages=[{"role": "system", "content": instructions},
                      {"role": "user", "content": json.dumps(data)}],
            response_format={"type": "json_object", "schema": schema},
            temperature=temperature, seed=randbits(31) if temperature else 0, max_tokens=140,
        )
        try:
            choice = response["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ModelError()
            answer = json.loads(choice["message"]["content"])
            if not isinstance(answer, dict) or set(answer) != set(fields):
                raise ModelError()
            for key, options in fields.items():
                val = answer[key]
                if not isinstance(val, str) or not val.strip(WHITESPACE) or len(val) > 500 or (options and val not in options):
                    raise ModelError()
            return answer
        except (ValueError, IndexError, KeyError, TypeError):
            raise ModelError() from None
