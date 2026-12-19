# F++ 1.4 · Hosted checks and release verification

[繁體中文](cloud.zh-TW.md) · [Preview 12](https://github.com/bally65/FPlusPlus/releases/tag/v1.4.0-preview.12) · [Six host jobs](https://github.com/bally65/FPlusPlus/actions/runs/50449305759) · [T4 data](results/t4.json) · [Signed verification](https://github.com/bally65/FPlusPlus/actions/runs/50449564463)

The [original M5 snapshot](https://github.com/bally65/FPlusPlus/tree/326962b32749bbc56e4c2d032d5de0240fd8590a) met 45 of 48 scoped criteria. Subsequent checks on 19 December 2026 cover **S07** and **A05**, bringing the count to **47 of 48**. **E04** remains partial. Each criterion applies only to the cases listed in the [register](acceptance.tsv).

## Fresh checkout verification

[Recorded M5 and hosted checks](results/m5-1a59f21.json) · [All six hosted jobs](https://github.com/bally65/FPlusPlus/actions/runs/50451870171) · [Tested source ZIP](https://github.com/bally65/FPlusPlus/archive/1a59f2197210691ce689554ce4e6864a8e873607.zip)

A fresh HTTPS checkout of [1a59f21](https://github.com/bally65/FPlusPlus/tree/1a59f2197210691ce689554ce4e6864a8e873607) passed the manifest check and all 12 stages of `ci/verify.sh m5`. These include 38 core suites, 10,000 grammar inputs, differential tests on two backends, numerical controls and sanitizers. Instrumented front-end coverage measured 92.48% of executable lines, 89.64% of functions and 53.24% of branches. All six hosted jobs also passed at this revision. Both Linux hosts compiled the CUDA host code and passed 200,698 rounding decisions. Earlier training and power measurements were not repeated in this run.

## S07 · Host compilers

All six jobs ran at [2340d07](https://github.com/bally65/FPlusPlus/tree/2340d07a2716a94ff91e56f6a7dc41ecc83b732d) on GitHub-hosted runners. The tests run natively under the listed operating systems. They cover CPU functionality on virtualized hosts. They do not establish portable performance, driver support or conformance of every language feature.

| OS | Architecture | Compiler | Test evidence |
|---|---|---|---|
| Windows Server 2025 | x86-64 | GNU Fortran 16.2 | [10 programs, 5 PE headers 8664](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553012) |
| Windows 11 | ARM64 | LLVM Flang 23.1.8 | [10 programs, 5 PE headers AA64](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663552680) |
| Ubuntu 24.04 | x86-64 | GNU Fortran 13.3 | [CPU tests, bootstrap, offline reports](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553009) |
| Ubuntu 24.04 | ARM64 | GNU Fortran 13.3 | [CPU tests, bootstrap, offline reports](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553066) |
| macOS 15.8.3 | x86-64 | GNU Fortran 15.3 | [12 programs, 3 bootstrap stages](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553085) |
| macOS 15.8.3 | ARM64 | GNU Fortran 15.3 | [Unicode, bootstrap and compiler cache](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663552960) |

[Selected output](results/platforms.json) includes job IDs, platform names, compiler versions and success messages. Windows checked UTF-8 station names and signed integers above 2⁵³, negative diagnostics, repeated translation, and rebuilding the scalar compiler. The [first workflow](https://github.com/bally65/FPlusPlus/actions/runs/50448119906) stalled while installing GCC on Intel macOS. It was cancelled after the successful rerun with preinstalled versioned compilers.

## A05 · NVIDIA Tesla T4

[Run in Colab](https://colab.research.google.com/github/bally65/FPlusPlus/blob/dd8973a05565a2871593d03384160dc36ba2bb6e/ci/accelerator/FPlusPlus_CUDA.ipynb) · [Profiler](../ci/accelerator/check.py) · [Device traces and full trial logs](results/t4.json) · [F++ kernels](../examples/cuda/vision/README.md)

The first Colab compile failed on a `c_sizeof` expression for assumed-shape arrays. The [portability fix](https://github.com/bally65/FPlusPlus/commit/192b86e1d48b5cedea739c4c45bbde27f8bf8799) multiplies each array's element count by the element size. The notebook verifies the original archive, then uses that pinned host include. **All three sm_75 PTX kernels, reference computation and bit checks remain unchanged.** Use the notebook or main for GNU Fortran 13. The original ZIP remains available for reproducibility.

- Tesla T4, driver 580.82.07, CUDA Driver API 13.0, x86-64 Linux, GNU Fortran 13.3.
- Ten processes rotated ten block sizes over the same 1,000 synthetic inputs. Each call processes 100 images. Each image gives 512 + 256 hidden values and 10 scores. **7,780,000 comparisons, zero different FP32 bit patterns**. Every trial matched the expected class digest.
- The timed host path includes context management, loading modules, allocations, parameter and image transfers, launches, synchronization, three readbacks and cleanup. An extra score-only readback check per process is outside the 100 timed calls.
- Separate diagnostic runs record 33 launches each. CUDA events add synchronization. CUPTI records kernel activity. Each three-layer sum excludes gaps, copies and host work. The median includes the extra score-only call. The two methods and complete host times measure different quantities.

| Measurement | Sample count | Median |
|---|---:|---:|
| First host call in each process | 10 | 232.803 ms |
| Remaining host calls | 90 | 183.073 ms |
| Sum of three kernel activity durations, CUPTI | 11 | 203.132 µs |
| Sum of three CUDA event intervals | 11 | 192.992 µs |

This test checks the execution of a fixed FP32 network. It establishes neither accuracy on real images nor performance against Apple hardware or a tuned GPU library. The [M5 CPU, GPU and ANE trace](../benchmarks/results/ai/heterogeneous/wide/trace/cpu_summary.csv) and the [host-only MNIST comparison](../compiler/fxx/results/ai/ptx/vision/mnist/result.json) are separate experiments.

Run the notebook in a **fresh, dedicated GPU runtime**. It releases its runtime on completion or error. It uses no private data and requires no Drive mount. To replay the saved evidence offline from main, use `python3 -B ci/verify_cloud.py`. This validates the recorded trial digests, call counts, timings, launch geometry and selected job output. It cannot authenticate a Colab machine remotely.

## Reusing CUDA resources

[Run in Colab](https://colab.research.google.com/github/bally65/FPlusPlus/blob/81247e47f7797e635827512a1efb229209fb3499/ci/accelerator/FPlusPlus_Reuse.ipynb) · [Raw counters](results/t4-reuse.json) · [Fortran example](../examples/cuda/vision/reuse.F90) · [Runner and verifier](../ci/accelerator/reuse.py)

Thirty processes on a Tesla T4 each tested three ways to submit 1,000 synthetic images. Every method launches the same PTX 30 times and reads back both hidden arrays and all scores. Within each process the block size is fixed. Across processes each method occupies every position once per block size. All 90 workloads passed **70,020,000 FP32 bit comparisons with zero differences**, including all expected class digests.

| Complete workload of 1,000 images | Median host time | Median paired speedup | Paired range |
|---|---:|---:|---:|
| Ten independent calls with 100 images | 1,869.396 ms | 1.00× | Reference |
| Ten calls inside `with_primary_context` | 208.835 ms | 9.12× | 6.04–10.80× |
| One 1,000-image call with ten internal batches | 209.476 ms | 9.31× | 6.82–11.02× |

Each ratio is calculated within a process before taking the median over 30 pairs. Both methods improved all 30 trials. Full times include acquiring and releasing the context. The median inner time of the ten calls with an active context was 17.102 ms, excluding the outer retain and release. This narrower interval must not be used as the end-to-end latency.

The existing `infer_mnist` supports multiple batches with a single parameter upload. The new [Fortran helper](../examples/cuda/driver.f90) keeps a primary context reference across a group of synchronous requests. Each call still restores the caller's context. The comparison measures the cost of resource lifetimes within F++ with unchanged GPU kernels. It makes no speed claim against MLX or Rattle. A host-only fixture also checks cleanup and error precedence at 53 failure points.

## E04 · Release evidence

The [verification workflow](../.github/workflows/verify-preview.yml) checked all ten download hashes, 1,772 tagged files, their executable bits, both source copies, the local Ed25519 receipt, the 69-package SPDX 2.3 inventory and the offline measurement checks. The smaller source ZIP preserves mode 0600 on the non-executable PostgreSQL report. Git and the full bundle use 0644. Contents match.

A separate GitHub-hosted job signed a custom release verification statement for all ten assets and an SPDX statement for the source ZIP. The signing identity is the repository workflow at [78b59b7](https://github.com/bally65/FPlusPlus/commit/78b59b768305f1042d29ed27ceda676a2491fccf). It attests to the checks performed **after publication**. The M5 measured data locally. A temporary preview key signed the original receipt. Neither attestation represents a personal release signature, a third-party code audit or an endorsement by GitHub.

From a trusted main checkout with a signed-in GitHub CLI and network access, verify all eleven statements with the [pinned verifier](../ci/release/verify-github.sh).

```sh
downloads=$(mktemp -d)
gh release download v1.4.0-preview.12 --repo bally65/FPlusPlus --dir "$downloads"
ci/release/verify-github.sh "$downloads"
```

[Offline verification](../tools/release/README.md) · [Security policy](../SECURITY.md) · [Third-party package example](../examples/libxc_package/README.md)

An independent [directory issue](https://github.com/Beliavsky/Fortran-code-on-GitHub/issues/169) mentions possible inclusion once stable. Actual external use, independent security review and ongoing maintenance experience remain unverified.
