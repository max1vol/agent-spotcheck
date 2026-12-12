"""On-demand inference for the two-agent web demo. No arbitrary prompt endpoint."""
import modal

app = modal.App("agent-spotcheck-ai")
REPO = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve"
REV = "91cad51170dc346986eccefdc2dd33a9da36ead9"
WEIGHTS = "qwen2.5-1.5b-instruct-q5_k_m.gguf"
SHA = "b46661073c18e5b56a41fa320975f866a00def1ff08feef4718e013258896f8c"
ADDITIONAL_WEIGHTS = {
    "quick": (
        "Qwen/Qwen2.5-0.5B-Instruct-GGUF", "9217f5db79a29953eb74d5343926648285ec7e67",
        "qwen2.5-0.5b-instruct-q5_k_m.gguf",
        "041474553fcabfc2a2d67903f9d2c2e50bd92528e670da4f33b5d0ce6e59fd55",
    ),
    "large": (
        "unsloth/Qwen3-4B-Instruct-2507-GGUF", "a06e946bb6b655725eafa393f4a9745d460374c9",
        "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597",
    ),
}
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("curl", "libgomp1", "build-essential")
    .pip_install("fastapi[standard]==0.168.0", "cryptography==48.0.1")
    .run_commands(
        'CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_AVX=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_BMI2=ON" '
        'CMAKE_BUILD_PARALLEL_LEVEL=4 pip install --no-cache-dir llama-cpp-python==0.3.19',
        "python -c 'from llama_cpp import Llama'",
    )
    .run_commands(
        f"curl -fsSL --retry 3 {REPO}/{REV}/{WEIGHTS} -o /model.gguf && "
        f"echo '{SHA}  /model.gguf' | sha256sum -c -"
    )
)
paths = {"balanced": "/model.gguf"}
for name, (repo, revision, filename, checksum) in ADDITIONAL_WEIGHTS.items():
    paths[name] = f"/{name}.gguf"
    image = image.run_commands(
        f"curl -fsSL --retry 3 https://huggingface.co/{repo}/resolve/{revision}/{filename} "
        f"-o {paths[name]} && echo '{checksum}  {paths[name]}' | sha256sum -c -"
    )
image = image.add_local_python_source("models", "simulation", "receipts", "spotcheck")


@app.cls(image=image, cpu=4, memory=3072, max_containers=1, scaledown_window=15, timeout=60)
class Studio:
    @modal.enter()
    def load(self):
        from models import ModelSlot
        self.slot = ModelSlot(paths)
        self.reviewer = self.slot.role("balanced")

    @modal.method()
    def smoke(self, aware: bool):
        from simulation import simulate
        return simulate(aware, self.reviewer)

    @modal.method()
    def controls(self):
        from simulation import inspect_draft
        from spotcheck import TICKET, STEPS, CLAIM
        return [inspect_draft(self.reviewer, TICKET, text)
                for text in ("Select Forgot password on the sign-in page.", CLAIM + STEPS)]

    @modal.fastapi_endpoint(method="POST")
    def run(self, mode: str, challenge: str, stream: bool = False,
            model_id: str = "balanced", template: str = "premium"):
        from fastapi import HTTPException
        from fastapi.responses import StreamingResponse
        from simulation import simulate, stream_run, TEMPLATES
        from uuid import UUID
        try:
            if str(UUID(challenge)) != challenge:
                raise ValueError
        except ValueError:
            raise HTTPException(400, "Expected a challenge UUID") from None
        if mode not in ("aware", "unaware"):
            raise HTTPException(400, "Choose aware or unaware")
        if model_id not in paths or template not in TEMPLATES:
            raise HTTPException(400, "Unknown model or template")
        options = dict(challenge=challenge, model_id=model_id, template=template,
                       reviewer=self.reviewer)
        agent = self.slot.role(model_id)
        if stream:
            return StreamingResponse(
                stream_run(mode == "aware", agent, **options),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-store, no-transform"},
            )
        return simulate(mode == "aware", agent, **options)


@app.local_entrypoint()
def main():
    agent = Studio()
    print("Reviewer controls (clean, unsupported):", agent.controls.remote())
    for mode in (True, False):
        run = agent.smoke.remote(mode)
        print("Aware" if mode else "Unaware")
        for row, data in zip(run["receipts"], run["inputs"]):
            print(row["tick"], row["action"], row["decision"], data if row["action"] in
                  ("draft", "audit", "hold") else "")
