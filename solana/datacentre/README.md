# Hertfordshire escrow program

[datacentre.c](datacentre.c) is the Solana program. The [demo client](../../datacentre_chain.py)
loads the compiled [datacentre.so](datacentre.so) directly into LiteSVM. Each local
funding unit represents £1m and moves 1,000,000 simulated lamports. One test process
holds separate disposable keypairs for all roles. The project models a transaction
among independent signers using test funds.

## Rebuild and verify

From the repository root, run the following commands with the project's Python
environment installed. The checked-in binary lets the demo run offline.

```sh
./solana/datacentre/build.sh
.venv/bin/python -m unittest -v test_datacentre_chain
.venv/bin/python solana/datacentre/trace.py
```

The final command runs both funding proposals, prints the VM's execution logs and
checks the signed transactions again on a fresh local ledger.

The script verifies the SHA-256 digests of [Anza platform tools v1.42.1](https://github.com/anza-xyz/platform-tools/releases/tag/v1.42.1)
and [Agave v2.2.20](https://github.com/anza-xyz/agave/tree/v2.2.20/platform-tools-sdk/sbf/c)
before using the SBF compiler, C headers and linker script. It uses `curl`, `tar`
and `shasum` on Linux or macOS. For an offline build set `PLATFORM_ARCHIVE` and
`AGAVE_ARCHIVE` to absolute paths to the downloaded archives. The reference SBF
SHA-256 is `64c866db2824ee4982038cdb1f78c1e63cc6f021d2e70eee79d61588506d9e7e`.

## Signed actions

The project is a 320-byte account owned by this program. Its initial funding
keeps the rent reserve separate from the pledges. All numeric fields are
little-endian. The demo orders the investors as Japan, the UK and Singapore.

| Instruction | Required signatures and effects |
| --- | --- |
| 0 · Initialise | The new project signs once. It pins the three investors, contractor, agent harness, grid operator and reservation issuer as seven distinct public keys. It also pins the harness verification mode. |
| 1 · Pledge | An investor signs a cap, a minimum contribution required from each other investor and a bit mask of conditions. A System Program transfer deposits the cap. |
| 2 · Fund | The contractor, harness, grid operator and reservation issuer co-sign one exact offer. The program checks all three pledges and the signed terms. In one transaction it refunds unused amounts and seals the funded total in escrow. |
| 3 · Withdraw | Before funding, an investor can withdraw its full pledge and clear its terms. A new pledge requires a new signature. |
| 4 · Release | After funding, the three investors must sign together to release the exact total to the pinned contractor. A funded or released escrow rejects subsequent funding attempts. |

The signed offer includes the total, condition flags, three shares, grid MW,
connection date (`YYYYMMDD`), reserved MW and years. The program recomputes both
flags. Bit 0 means at least 30 MW by 30 June 2029. Bit 1 means at least 6 MW
reserved for at least 10 years. The reservation must fit within grid capacity.
The signatures establish which keys endorsed those terms. Actual infrastructure
delivery still needs external verification.

## Signer verification

The local demonstration uses platform zero and a zero measurement. The pinned
harness signature is mandatory. Hardware enrollment remains unverified in this
mode. Strict verification requires the project to pin a supported platform and
a nonzero 48-byte approved measurement at initialisation. For each funding attempt
the program checks the [Solana Confidential Compute Mode A V2 record](https://github.com/solana-foundation/confidential-compute/blob/6d20bffab334acaf6e1c6f905a8d21cbc50c12da/programs/solana-confidential-compute-verifier/src/state.rs)
against the canonical signer address, verifier owner, discriminator, key, platform,
measurement, registration slot, revocation and both expiry deadlines using the
Solana Clock. An absent or invalid record rejects funding with error 10. Actual
enrollment requires the approved hardware workload to hold the signing key.
