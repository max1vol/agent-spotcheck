# PactVM · Project Hertfordshire

A fictional UK–Japan–Singapore consortium negotiates funding for a 20 MW data centre. The website runs a compiled Solana program on a local Solana VM with disposable test wallets. It shows signed funding proposals, transaction logs, escrow balances and a separate Confidential Compute check.

PactVM represents signed mandates and the job’s funding status in a program-owned account. The coordinator can propose a funding split, and each participant can revoke its own pledge before funding. The program verifies the commitments and provider signatures, funds escrow atomically and returns unused deposits. A blocked decision gives the coordinator a reason to renegotiate. The program also supports unanimous release from escrow. Penalty schedules and milestone evidence are further applications of the same state machine.

## Open the demo

From the repository root, with Python 3.12:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python datacentre_demo.py
```

Open [PactVM](http://127.0.0.1:8731). Use the navigation or left and right arrow keys to move through Project, Rules, Negotiation and Verification. In Negotiation, choose **Submit first deal**, **Test unapproved signer** and **Fund with project signer** to advance manually, or **Run full sequence** to play all three attempts. Open a transaction inspector to see its signature, harness key and program output. The settlement diagram and balance table update after each attempt. **Replay and verify** executes the signed transactions again in a fresh VM.

The walkthrough starts in light mode. Use the theme control in the header to select a dark presentation. Your selection applies to the execution capture as well as the live walkthrough.

A static host can serve `public/` without the Python server. PactVM will play a captured Solana run and verify its transaction signatures in the browser. Download it for local execution replay. Append `?recording=legacy#negotiation` to `datacentre.html` to replay the original two-proposal capture.

The planner can run offline. Start the server with `--ai` to select **Live AI**. This uses the established local ChatGPT subscription client in [frontier](frontier/). Install its pinned dependencies with `npm ci --ignore-scripts` in that directory and use a Node 24 environment and an authenticated Codex CLI. The model receives the synthetic project details and no wallet keys.

## Signed terms

| Partner | Cap | Required at close |
| --- | ---: | --- |
| Japan | £80m | Both partners contribute at least £50m each |
| United Kingdom | £75m | At least 30 MW firm grid connection by 30 June 2029 |
| Singapore | £50m | At least 6 MW of IT capacity for 10 years |

The builder, grid operator and project company sign the exact bid, grid date and reservation. The local demo generates separate test keys for those three providers and each country. The scripted first proposal of £80m / £75m / £45m fails Japan’s minimum with program error `0x8`. An unapproved key then submits the valid £80m / £70m / £50m split and receives error `0x3`. Both rejections leave £205m refundable and £0m committed. The project harness key submits the identical revised split. That transaction locks £200m in job escrow and returns £5m to the UK. Contractor payment requires a later unanimous release.

Each simulated £1m represents 1,000,000 test lamports. The signer rejection exercises the project’s key check in the local VM. The public proof path checks an independently approved Confidential Compute measurement and signer enrollment.

## Verify the evidence

Download a run from the website and replay it with the same built artifact:

```sh
.venv/bin/python datacentre_chain.py /path/to/hertfordshire-solana-evidence.json
.venv/bin/python -m unittest test_datacentre_chain test_datacentre_agent -v
```

The verifier checks the program digest, transaction signatures, signed deal fields, wallet identities, errors, logs and account states on a fresh local ledger. The local ledger has no public Explorer history.

The Verification view shows the receipts, signer keys and balance changes from the current run. Select **Example VM capture** to see a separate recording. Reproduce that example by running `.venv/bin/python solana/datacentre/trace.py public/datacentre-replay.json`.

The program has a strict mode that requires a current Solana Confidential Compute enrollment for the exact harness key and workload measurement. The website’s default run uses a locally generated signing key. **Check signer on devnet** queries the actual public verifier and labels the result independently of execution. Real Track 3 hardware-backed proof requires a compatible attested host, an enrolled project signer and a funded devnet deployment. See the [enrollment preflight](solana/GCP.md) and [Track 3 brief](https://luma.com/g8mm8h5v).

## Public devnet proof

The [devnet runner](datacentre_devnet.py) requires an immutable devnet deployment of the exact [PactVM program](solana/datacentre/README.md), a funded test payer, and a signing bridge to a genuinely enrolled workload. The bridge takes the exact booking message on stdin and returns its Ed25519 signature. Keep the harness key inside the attested workload and obtain the trusted workload measurement independently of the evidence bundle.

Run `.venv/bin/python datacentre_devnet.py --help` for the arguments. The runner checks the deployed bytecode and enrollment before submitting anything. It writes public transaction links and a signed evidence file. Select **Verify a public devnet run** on the Verification view, load that file, and provide the trusted measurement. The browser checks the deployed program, finalized transaction bytes, escrow state and current enrollment against Solana devnet.
