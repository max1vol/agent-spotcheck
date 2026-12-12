"""Ephemeral Modal smoke run. No credentials or client files enter the demo."""
import modal

app = modal.App("agent-spotcheck")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install_from_requirements("requirements.txt")
    .add_local_python_source("spotcheck", "receipts")
)


@app.function(image=image, timeout=60)
def smoke():
    from spotcheck import demo

    return demo(seed=7)


@app.local_entrypoint()
def main():
    print(smoke.remote())
