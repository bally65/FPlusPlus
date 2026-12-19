# One host, two checked integer matrix implementations

**Plan fixed before the first shared-host run.** The F++ program and this protocol are reviewed together. The GitHub job records the exact source revision. This is an exploratory comparison of one integer workload. No paid runners, hidden data, learned parameters or GPU use are involved.

## Question and inputs

How do checked F++ list operations compare to the corresponding Rattle Rust-dialect loops? Follow the [public input and timing specification](https://github.com/CS21B043/rattle-bench/blob/9e8d0dd7d82031bd4d204019895c7ab64fb5a189/matmul/SPEC.md) from the independent Apache-2.0 project CS21B043/rattle-bench. Build its [original Rattle program](https://github.com/CS21B043/rattle-bench/blob/9e8d0dd7d82031bd4d204019895c7ab64fb5a189/matmul/rattle/rust-dialect/src/main.rt) without edits using [Rattle](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56) with the ordinary proof-enabled Bazel rule and O3. Use the F++ CPU path with GNU Fortran O3 and unsafe declarations denied. No per-implementation tuning after observing times.

The public Rattle project provides source. We require matching compiler bytes independently packaged in [one](https://github.com/CS21B043/rattle-bench/releases/tag/rattle-3237c1496) and [another](https://github.com/suryarajendhran/rattle-builds/releases/tag/rattle-3237c1496) community release. Their common binary SHA-256 is `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. That is a reproducibility check. They remain unofficial binaries with no publisher authentication by Anthropic. The workflow uses a disposable public runner with no repository permissions, a dedicated unprivileged user, no credentials in the test environment and the upstream sandbox settings. Do not install these binaries on a trusted host based on this experiment.

Use one CPU on a shared x86-64 AVX2 Linux VM. Both programs receive the same two square arrays of signed 32-bit integers with values from 0 to 999. Generate both matrices row by row using the specified seed 42. The maximum possible dot product even at the protocol limit 2048 fits the signed 32-bit range. The F++ generic list currently stores integers in 64-bit slots with checked narrowing. Rattle uses a 32-bit vector. Compare the exposed i32 operations and disclose this storage difference. Runtime checks do not provide Rattle's formal guarantees.

- **Matched kernels** use naive i-j-k and reordered i-k-j loops on preallocated lists or vectors. Clearing the output of the reordered method is timed.
- **Separate F++ experiment** packs the same integer inputs into binary64 for `@` and converts the output back into an i32 list. Conversion, copying and the operation are timed. All products and partial sums are exactly representable within the given bounds. This variant is excluded from every matched ratio.
- For each size, verify each reported checksum with a separate Python integer calculation. For each inner dimension k, multiply the sum of column k of A by the sum of row k of B, then add these products. This checks the sum of every output element. The public Rattle executable does not return the full matrix. Equal checksums do not demonstrate per-entry identity.

## Trial plan and interpretation

| Dimension | Timed repetitions in each process | Independent processes per configuration |
|---:|---:|---:|
| 128 | 7 | 10 |
| 256 | 5 | 10 |
| 512 | 3 | 10 |
| 1024 | 3 | 10 |

Each process warms up for at least one second. A seeded shuffle (140091) orders the 40 blocks and the five configurations within each block. Record the process median and minimum, complete process wall time including initialization, warm-up, all repetitions and output, peak RSS, load and any visible host thermal sensors. The shared guest may hide physical power, frequency or thermal state. The registration uses a 300-second process limit and no application retries. Publish failures and retain their counts. A failed or missing sample prevents a passing verdict for that configuration.

For each loop order and size, pair Rattle time divided by F++ time within each block. Report the median, minimum, maximum and the second through ninth ordered ratios. This interval has nominal 97.85% coverage for a continuous median under independent, identically distributed pairs. Shared VM interference limits this interpretation. No P99 estimate is made from ten observations. For exploratory classification, require a lower bound of 0.97 for non-inferiority or 1.25 for a strong speed advantage. This scope cannot establish superiority against the fastest possible implementation in a language. Cold build times include the operations explicitly named in the job. Toolchain installation and upstream proof work differ and have no compiler speed ranking.
