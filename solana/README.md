# Check the signer on Solana devnet

The [live site](https://agent-spotcheck.vercel.app/) verifies the local receipt chain first. **Check Solana devnet** then looks for the signing key in the Solana Confidential Compute verifier. The check is read-only. It uses public addresses and never sends the ticket or draft. The current release has no registered project signer or trusted release measurement.

## Reproduce a check

Use Node 24 from the repository root. No package install, wallet, fee or model call is required to check an existing export. On the review Mac, Node is also available as `$HOME/.local/opt/spotcheck-node/bin/node`.

```sh
node solana/check.mjs evidence/gate-challenge.json --mode gate \
  --challenge 2cc18ab7-d83b-4927-abca-1315ce4838cf \
  --public-key 5e04a3d7a0600e2d98547e86f2edf2761729031be8f4aa3914e69e34156b6e11
```

For the captured sample, the expected result is a valid local chain followed by `absent` and exit 2. These published values make the example reproducible. They carry only the trust of this checkout. For a fresh run, use the original challenge UUID, mode and an independently trusted public key. Valid modes are `aware`, `unaware` and `gate`. An absent record has an `expectedAccountUrl` so anyone can inspect the derived address. Only an existing record can have an `accountUrl`. Neither link by itself proves attestation.

For AI runs, check the support model and reply template you requested. Here is the recorded send attempt with its original settings.

```sh
node solana/check.mjs evidence/unaware-blocked.json --mode unaware \
  --model balanced --template premium \
  --challenge 1ad6c26f-86c1-4b1b-b478-8c56ca0fe4cb \
  --public-key b9d7860501bc2462e78c28066f12646e7225decef9639c53440d2fa85f272006
```

Models are `quick` (Pip), `balanced` (Milo) and `large` (Atlas). Templates are `premium` and `neutral`. Omitted options leave that choice unpinned. Changing the expected model above to `large` should fail before contacting devnet. Gate tests reject both options because they run without a model.

| Exit | Meaning |
| --- | --- |
| 0 | The local checks passed and a current signer record matched separately supplied release pins. |
| 1 | Invalid arguments, input or receipt evidence. No lookup is made. |
| 2 | No matching trusted signer. Inspect the status for a missing record, invalid account, untrusted measurement or expired signer. |
| 3 | RPC unavailable or clock stale. Retry before drawing a conclusion. |

The optional pair `--platform` and `--measurement` must come from independent release review. The measurement is 48 bytes in lowercase hex. Supported platform IDs are 1 for AMD SEV-SNP, 2 for AWS Nitro, 3 for Google Confidential Space and 5 for Intel TDX. Never copy pins from the disputed run. A matched record describes **current** enrollment. Establishing what happened in a particular historical session also requires trustworthy timing, the original challenge, and review of the code controlling the key. Local signing code could produce internally consistent evidence without running inside protected hardware.

## What the reader checks

1. [The app verifier](../public/verify.js) checks Ed25519 signatures, input digests, order, program policy, outcome and challenge.
2. [The devnet client](../public/solana.js) uses the Solana Foundation SDK to derive the canonical signer and registry accounts. It checks the devnet genesis hash, executable verifier, registry and trusted Clock at a common finalized slot. A stale clock, unsupported format or network error cannot produce a match.
3. An existing record must have the verifier as owner, the V2 layout, the expected bump and the same signer. It must be registered, unrevoked and within both its slot and Unix deadlines. Check the [V2 account contract](https://github.com/solana-foundation/confidential-compute#current-mode-a-v2-contract).
4. A key needs both a trusted hardware platform and a matching approved software measurement. The browser has no such pins in this release. The CLI can test a separately supplied pair. The public devnet RPC, program upgrade authority and policy administrators are trust dependencies.

[Open the devnet verifier](https://explorer.solana.com/address/EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh?cluster=devnet). The program's presence alone says nothing about this project’s signer. Google Cloud setup and a repeatable check of devnet enrollment prerequisites are in [GCP.md](GCP.md).

## Tests and SDK provenance

```sh
node --test test_verify.mjs solana/test-*.mjs
node solana/enrollment.mjs
```

The [export tests](test-exports.mjs) pin the entire captured files to this checkout and check the CLI with the network disabled. The [enrollment tests](test-enrollment.mjs) exercise missing policies, stale keys, revocation and malformed accounts. These offline tests use synthetic devnet accounts and require the [Python environment](../README.md#run-the-local-prototype). A positive fixture is solely a parser and validation test. The enrollment command queries public devnet and reports operator readiness separately.

The [current upstream client](https://github.com/solana-foundation/confidential-compute/commit/475b7a3ec2d351f3a24c9bb499c7e25e7c9c0ec6) was reduced to a placeholder. The bundled reader uses the earlier [Foundation TypeScript source](https://github.com/solana-foundation/confidential-compute/blob/0f6ed285bf989959c487bb6965e9dd3c8eaa4009/sdks/typescript/src/index.ts) at commit `0f6ed285bf989959c487bb6965e9dd3c8eaa4009`. Run `./solana/build-sdk.sh` with Node 24, npm, curl, shasum and tar to rebuild. The script checks the source archive digest, installs locked build dependencies in a temporary directory and generates [the bundle](../public/scc-sdk.js) and [license notices](../public/scc-licenses.txt). The SDK and the shared verifier are development software. Keep the demo synthetic.
