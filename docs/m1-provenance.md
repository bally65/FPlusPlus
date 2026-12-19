# Experimental build identity and independent verification

## Q02 · What is signed

The [M1 workflow](../.github/workflows/verify-preview.yml) builds the same Git revision on two separate GitHub-hosted Ubuntu workers without signing permissions. Each worker verifies the committed source file manifest, builds the Fortran front end, compiles and runs the IEEE, array and hydrogen examples, and rejects a lifetime escape. A third, permission-separated job compares both output sets byte for byte before issuing [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations). It does not execute the downloaded native program.

| Artifact | Meaning |
|---|---|
| `FPlusPlus-m1-experimental.zip` | A deterministic source archive containing the Git file set at the recorded revision. Fixed ZIP metadata and uncompressed entries permit byte comparison across hosts. |
| `fplus-linux-x86_64` | A native front end, separate from the Unix CLI driver and from the compiler needed for the emitted Fortran. |
| `build.json` | Commit, compiler, flags, target and test information. |
| `source.spdx.json` | SPDX 2.3 source file digests and known direct dependencies. The inventory excludes unbundled system runtimes and the full transitive Python environment. |
| `SHA256SUMS` | Four materialized artifact digests verified against the two independent worker directories. |

The default build provenance covers the first four rows. A second attestation binds the source archive to its SPDX document. GitHub's outer artifact containers may have different ZIP metadata. Compare the contents, including `SHA256SUMS`. Automatic GitHub source downloads use a different container format.

## Verification procedure

The [first independently reproduced build](https://github.com/bally65/FPlusPlus/actions/runs/50471195213) tested the recipe at `423a2862e40ddc24089bf4252865e8c2e9337e46` on `m1-validation`. This historical ID identifies that build only. For a newer revision choose the matching successful run of the M1 target in [Actions](https://github.com/bally65/FPlusPlus/actions/workflows/verify-preview.yml). The build outputs have a seven-day retention period. Keep a copy for later verification.

```sh
gh run download 50471195213 --repo bally65/FPlusPlus --dir downloads
diff -rq downloads/experimental-first downloads/experimental-repeat
ci/release/verify-m1.sh downloads/experimental-first 423a2862e40ddc24089bf4252865e8c2e9337e46 m1-validation
```

The [verification script](../ci/release/verify-m1.sh) pins repository, workflow, source ref, commit, predicate type and GitHub-hosted runner identity. Choose a commit independently from the repository history. Do not trust a revision supplied solely by an unchecked build manifest. For a main-branch build the final argument is `main`.

To reproduce the build locally, use Python 3.11 or later and GNU Fortran in a clean Git checkout. The output directory must be new. Verify the artifact independently before using it.

```sh
python3 -B ci/release/m1_build.py ../local-m1
python3 -B tools/report/verify.py
python3 -B tools/report/verify_m1.py
```

The source ZIP should match for the same revision. Platform, compiler, libraries and native OS tools affect executable bytes. Binary agreement is required between the two pinned Linux workers. No cross-platform binary identity is claimed.

## Maintenance and evidence limits

The [security policy](../SECURITY.md) describes reporting and triage. New regressions need a minimized input, affected revision, observed behavior, severity, responsible component and a verified retest. Keep the failing history visible. An unresolved critical safety or numerical correctness issue blocks promotion to a stable profile.

Hosted reproducibility and automated tests establish a specific build path. Both workers run this repository's code. Independent human review and use by a separately maintained project are still open. The ten reported user examples prompted independent reconstructions. Those sources were unavailable. A [conditional repository-list request](https://github.com/Beliavsky/Fortran-code-on-GitHub/issues/169) alone cannot establish adoption. Publish external review or deployment evidence only when verifiable and authorized.
