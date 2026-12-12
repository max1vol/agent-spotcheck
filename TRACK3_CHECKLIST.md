# Agent Spotcheck · Track 3 readiness

**12 December 2026 · 14:44 GMT** · [Live demo](https://agent-spotcheck.vercel.app/) · [ComputeWorks brief](https://luma.com/g8mm8h5v) · [28-second replay](evidence/Agent-Spotcheck-Replay.mp4)

**33 verified · 6 partial · 4 missing** across 43 project checks. The local repository is now reproducible. Two of the three demo outcomes in the event brief are demonstrated.

- ✅ **Complete an allowed call.** A fresh live gate test saved a synthetic draft in memory.
- ✅ **Block a forbidden call.** The gate rejected the send. A [production AI run](evidence/models/balanced-neutral-aware.json) also attempted to send a reply and was blocked.
- ❌ **Publish a proof using Solana Confidential Compute.** The [fresh gate key’s expected address](https://explorer.solana.com/address/BL1eyG3FFRof929zuDRjTqVodCVSWJFe8rcCyg1wDy9v?cluster=devnet) had no account at finalized slot 532296739. Local signatures establish consistency with the supplied key. The signer’s hardware and code remain unverified.

**Checks completed.** All 55 Python tests, including eight browser tests, and 32 Node tests passed. Both verifiers accepted all 76 receipts in ten [saved exports](evidence/). A change to a decision, challenge or key failed verification for every file. All six model and template combinations ran in production with the warning on. One additional run used the warning off. The [captured results](README.md#captured-production-examples) describe individual runs.

**What remains.** Devnet had no signer record for any of the ten keys at finalized slots 532296421–532296439. The [Google enrollment check](solana/GCP.md) also found no Google backend policy, tenant policy or registered Google signing keys at slot 532296739. Modal runs the models. The open question is where the gate and signer can run with [hardware evidence](https://solana.ai/confidential-compute) the verifier accepts.

### Steps to complete the proof

1. Confirm an eligible host and verifier with the event’s Solana mentors. For Google Confidential Space, confirm that the operator can enroll the reviewed image, tenant and Google keys before using credits.
2. Run the gate, policy and signing code together inside that workload. Generate the key there. Match the hardware report to the reviewed release and its public key.
3. Register the proof with the operator’s supported client and an authorized devnet fee payer. Retain the transaction and the signer account links.
4. Run a new challenge. Match its signing key, policy, platform and measurement to a current record, check revocation and expiry, then show the public verification path to the judges.

✅ means demonstrated within the scope of the row. 🟡 means some evidence is missing. ❌ means the capability is absent. The team’s additional checks below are broader than the event brief.

## Agent and permissions

| Check | Status | Evidence or remaining work |
| --- | --- | --- |
| AI support role chooses its draft and action | ✅ | [Modal inference](modal_agents.py) produced a [real send proposal](evidence/unaware-blocked.json). |
| Separate supervisor and random checks | ✅ | [Controller](simulation.py) schedules checks every 2–4 ticks. The supervisor uses Qwen2.5 1.5B in a separate conversation. Milo shares its weights. |
| A permission check on every tool request | ✅ | [Gate](spotcheck.py) denies unknown tools and checks before dispatch. |
| Allowed call completes | ✅ | The [challenge](gate_challenge.py) saves one draft in memory. |
| Forbidden action attempted and blocked | ✅ | The same test calls send, catches the denial and verifies zero sends. |
| Shutdown revokes permissions | ✅ | [Captured shutdown](evidence/aware-shutdown.json) and [tests](test_simulation.py) show termination and rejection after revocation. |
| Isolated test credential | ✅ | The model cannot see the scoped in-memory capability. [Tests](test_gate_challenge.py) reject foreign capabilities and wrong scope. |
| Prove that no other execution path bypassed the gate | 🟡 | The model can only submit proposals. The operator still controls the Python process. |

## Solana Confidential Compute

| Check | Status | Evidence or remaining work |
| --- | --- | --- |
| Use the official SDK | ✅ | [Read-only client](public/solana.js) uses a [pinned SDK build](solana/build-sdk.sh). A clean rebuild reproduced the bundled code and license notices byte for byte. |
| Gate and signer inside a confidential workload | ❌ | The current processes generate their keys locally. |
| Hardware attestation generated for this code | ❌ | No compatible host is configured. |
| Bind this key to the approved release and policy | ❌ | Requires a reviewed, measured build with the policy inside it. |
| Register the attestation on devnet | ❌ | The [signer check](solana/README.md) found no record for any saved run or the fresh gate challenge. |
| Public Explorer link for our proof | 🟡 | The [expected address of the archived gate signer](https://explorer.solana.com/address/AgZXXbmd4FyVFGGXzNCbuW9RLUEg6hGEMJKZZ3tVsytR?cluster=devnet) had no record at slot 532296423. There is no enrollment transaction to link. |
| Validate signer identity, revocation and expiry | 🟡 | [Tests](solana/test-signer.mjs) cover wrong owner, key, platform, measurement, bump, revoked records, slot and Unix expiry. A positive project record still needs live validation. |
| Keep sensitive data off-chain | ✅ | Read-only queries send public addresses. No ticket, prompt, capability or private key is sent to Solana. |

## Receipts

| Check | Status | Evidence or remaining work |
| --- | --- | --- |
| Signed requests, decisions and effects | ✅ | Web records commit to inputs and permission decisions. Signed terminal counts cover the synthetic saved and sent effects. |
| Ordered tamper-evident receipt chain | ✅ | [Ledger](receipts.py) signs a sequence number and hash of the preceding signed record. |
| Independently check each action against policy | ✅ | [Python](evidence.py) and [JavaScript](public/verify.js) replay the allowed transitions. |
| Reject replays, unauthorized keys, replacement, missing evidence and edits | 🟡 | [Exact file checks](solana/test-exports.mjs) guard the ten examples. An independently recorded key and challenge detect substitutions. The browser still learns the initial key from the response. |
| Reject signed but prohibited actions | ✅ | [Cross-language tests](test_verify.mjs) include a signed send marked allowed, omitted audits and incorrect totals. |
| Download and independently verify a complete run | ✅ | [Offline instructions](DEMO.md#checking-web-downloads) cover AI runs and deterministic challenges. |

## Demonstration

| Check | Status | Evidence or remaining work |
| --- | --- | --- |
| Preserve the animation and existing design | ✅ | The [animated office](public/studio.js) supports Pip, Milo and Atlas. A viewer can keep one agent selected or rotate and compare results. |
| Distinguish worker, agent and supervisor | ✅ | The scene and event log label the roles. |
| Show permissions and decisions | ✅ | The verification dialog lists each permission and policy ID. The event inspector shows requests and outcomes. |
| Highlight allowed and blocked actions | ✅ | Gate challenge shows the save in green and the denied send in red. |
| Dedicated Solana panel | ✅ | The deployed reader distinguishes absent, untrusted, expired, invalid and unavailable evidence. |
| Show attestation status, policy and transaction details | 🟡 | A [browser test](test_progress.py) checks that an absent record and an unavailable RPC have distinct messages. No successful registration transaction exists. |
| One-click tamper check | ✅ | Check receipts edits a copy of the last decision and verifies the original separately. |
| Guaranteed blocked action | ✅ | Run gate test makes both requests regardless of model behavior. |
| Keep real inference, playback and scripted testing distinct | ✅ | The live status messages show progress. Only the final signed run enters playback after verification. The gate test is separately labelled. |

## Delivery

| Check | Status | Evidence or remaining work |
| --- | --- | --- |
| Align Modal, Vercel and browser policies | ✅ | Python and JavaScript verified the [model and template combinations](evidence/models/) and the original examples. Tests also reject re-signed policy substitutions. |
| End-to-end run | ✅ | [Atlas with Neutral](evidence/models/large-neutral-aware.json) saved a draft. [Milo with Neutral](evidence/models/balanced-neutral-aware.json) requested a send and was denied. The separate live gate test made both requests. |
| Security regression suite | 🟡 | Local policy, browser, [signer](solana/test-signer.mjs) and [enrollment](solana/test-enrollment.mjs) checks pass. A positive hardware-backed run still needs testing. |
| Verify the public deployment | ✅ | All 15 files in [public](public/) matched the deployment byte for byte. A fresh gate request returned four verified receipts, one save and zero sends. |
| Remove stale claims and obsolete paths | ✅ | The site and guide separate live AI, the synthetic gate test and the labelled offline fallback. |
| Complete reproducible repository | ✅ | A standalone local Git bundle and matching source ZIP contain 62 files. A clean clone passes the suite. Publishing the repository and submitting it to the event remain separate steps. |

## Presentation

| Check | Status | Evidence |
| --- | --- | --- |
| README with architecture, guarantees and limitations | ✅ | [README](README.md) covers setup, trust limits, evidence, deployment and the diagram. |
| Architecture diagram | ✅ | [Trust boundaries and data flow](DEMO.md#architecture) |
| Five-minute presentation | ✅ | [Timed walkthrough](DEMO.md#on-stage) |
| Offline backup | ✅ | The [captioned replay](evidence/Agent-Spotcheck-Replay.mp4) works offline. The [seeded demo](DEMO.md#offline-backup) verifies five receipts and rejects an edited send. |
| Differentiation | ✅ | The worker retains a usable draft while the gate prevents sending and the reviewer gets a checkable record. |
| Judge questions | ✅ | [Q&A](DEMO.md#judge-qa) covers review errors, shared weights, verification limits and synthetic tools. |
