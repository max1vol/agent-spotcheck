# Google Cloud readiness for Agent Spotcheck

Run `./solana/gcp-preflight.sh` from the repository root. It looks for the
[Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk) at
`$HOME/.local/opt/spotcheck-gcloud/bin/gcloud`, then on `PATH`. Set
`GCLOUD_BIN` to select a different executable. The check reads local account
status and project selection without signing in or contacting Google Cloud.
Exit code 0 means both are selected, 1 means a selection is missing, and 2
means the CLI or its configuration could not be read. Credentials can still
be expired. The check neither provisions resources nor verifies access.

## Check the shared verifier before spending credits

Run `node solana/enrollment.mjs` from the repo root with Node 24. It uses
only public Solana devnet RPC reads and the bundled SDK. It checks the
cluster, executable verifier, finalized clock, canonical backend and
tenant accounts and Google key age and revocation. Backend numbers show
the number of measurements on file, including historical or disabled sources.
Only source **3** is relevant to Google Confidential Space.

| Exit | Meaning |
|---|---|
| 0 | Candidate records present. The actual image, tenant and key still need matching. This does not establish attestation. |
| 1 | One or more Google enrollment prerequisites are missing. |
| 2 | Unknown status due to RPC failure, clock mismatch or unexpected chain data. |

On 12 December 2026, finalized reads of the [devnet verifier](https://explorer.solana.com/address/EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh?cluster=devnet)
returned only source 1 and 4 backend policies at slot 532275196. No tenant
policy or Google signing-key accounts matched the [current layouts](https://github.com/solana-foundation/confidential-compute/blob/6d20bffab334acaf6e1c6f905a8d21cbc50c12da/programs/solana-confidential-compute-verifier/src/state.rs#L305-L456)
at slots 532275200 and 532275201. These were read-only `getProgramAccounts`
queries by account length (398, 299 and 574 bytes respectively), with each
discriminator checked. This snapshot gives no evidence that Google
Confidential Space enrollment is available there. The repeat check at
finalized slot 532295308 still found no source 3, tenant or signing keys.
Recheck before deployment.

Ask the event's verifier operator for a compatible devnet deployment and
confirmation of three [enrollment requirements](https://github.com/solana-foundation/confidential-compute/blob/6d20bffab334acaf6e1c6f905a8d21cbc50c12da/programs/solana-confidential-compute-verifier/src/processor.rs#L1660-L1859).

1. The source **3** policy admits the reviewed gate image's SHA-256 digest,
   with 16 trailing zero bytes to fill the 48-byte measurement field.
2. The tenant policy matches the token's audience and subject.
3. A fresh, unrevoked Google public key for the token's key ID is registered.

The verifier's registry authority controls these settings. A Google Cloud
project owner cannot change them by granting Google IAM permissions.
The [upstream CLI](https://github.com/solana-foundation/confidential-compute/blob/6d20bffab334acaf6e1c6f905a8d21cbc50c12da/bins/solana-confidential-compute-cli/README.md)
is a placeholder at the inspected revision. Confirm the operator has a
working enrollment client and a devnet fee payer.

## What a live run requires

- Use an existing event project with authorized billing, quota, a supported
  zone, Compute Engine and Confidential Computing access. The workload
  service account needs `roles/confidentialcomputing.workloadUser` and
  read access to the private image. The operator needs permission to launch
  the VM and attach that account. See Google's [deployment guide](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/deploy-workloads).
- Launch the production `confidential-space` image with Secure Boot. Pin
  the workload container by digest. Package the gate, policy and signing
  logic together, and generate the Ed25519 key inside the workload.
  Keep test credentials and the signing key inside that boundary.
- Request a [custom Google OIDC token](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/connect-external-resources)
  with two ordered nonces, the workload public key then a recent Solana
  slot hash, each encoded as unpadded base64url. Use the approved audience.
  Keep the raw token out of logs and review the fields disclosed by any
  public devnet submission before authorizing it.
- Once enrolled, verify the same signer against the approved measurement,
  platform and both deadlines on devnet. Check the signed run against the
  expected policy and a fresh challenge. Attach the signer record to the
  demo only after those checks pass. Local receipts alone leave this open.
