# Native tools on Apple M5

[English guide](../../../docs/native-tools.md) · [中文說明](../../../docs/native-tools.zh-TW.md) · [All medians](summary.csv) · [F++ reducer](../../../conformance/m1/native/times.fplus)

Apple M5, macOS 27.2.1, GNU Fortran 16.2 and Flang 23.1.7. The baseline is [4f15ccf](https://github.com/bally65/FPlusPlus/tree/4f15ccfb16baae659477518254bb6fa694d342c9). These experiments use deterministic synthetic matrices. They establish equivalence for the tested inputs. Hardware load varied, especially during the first cold builds. There was no thermal isolation.

## Building the applications

[Raw paired observations](builds.json) cover the first F++ exporter in [57e9bc1](https://github.com/bally65/FPlusPlus/tree/57e9bc1e370019a18d21b121082e6d5f1674d565), before aligning four profiler labels. Each build starts a new process. Six adaptive pairs use a new F++ build directory per side. The operating system and Metal toolchain may retain caches. For cache reuse, each side uses one directory and the two modes alternate. Trial 6 is the first invocation of each mode in this directory. Both warm-ups are recorded and excluded. A seeded order (44811) determines which version runs first in each pair.

| 1,024-square build | Pairs | Old median | Native median | Median paired old/new | Native faster |
|---|---:|---:|---:|---:|---:|
| Empty compiler cache, adaptive | 6 | 10.796 s | 8.334 s | 1.091× | 5 |
| Reused cache, adaptive | 11 | 2.086 s | 1.585 s | 1.335× | 11 |
| Reused cache, hybrid | 11 | 1.526 s | 1.027 s | 1.465× | 11 |

The separate execution timer includes process launch, device initialization, adaptive tuning when applicable and three verified calls. In the six cold pairs that timer was **3.5% slower** by median paired ratio (old/new 0.9662). Both cache-reuse groups were faster on that timer. The input and all 1,048,576 output words matched within each pair. The plan indicates device preference only.

## Comparing inference on the same compiled driver

The [test program](../../../conformance/m1/native/projection.F90) links once per shape and mode. Both variants run the same executable with the same fixed partition, bypassing adaptive calibration. The [paired runner](../../../conformance/m1/native/paired.sh) checks the input weights, FP16 payloads, Metal library and compiled MIL instructions. It removes only the build provenance line before comparing the MIL. Legacy conversion metadata is absent on the native path.

For each configuration 16 process pairs use a balanced order. The first three calls in each process are reported but excluded from steady timing. Every timed call ends before comparison with the FP32 reference. Within each process take the median of the remaining 21 calls. Within each pair divide old by new. Finally take the median of those ratios. The ratio of the table's time columns can therefore differ from the paired ratio.

| Final exporter | Old µs | Native µs | Paired old/new | Native faster |
|---|---:|---:|---:|---:|
| 512, adaptive layout | 1,332.5 | 1,335.5 | 0.9978× | 8/16 |
| 512, hybrid layout | 298.5 | 293.5 | 1.0034× | 9/16 |
| 1,024, adaptive layout | 2,609.5 | 2,593.0 | 1.0017× | 9/16 |
| 1,024, hybrid layout | 811.5 | 815.5 | 0.9963× | 4/16 |

Across the two final files there are 3,072 calls including warm-ups, with **2,013,265,920** checked FP32 words and zero observed mismatches. Differences fall on both sides of 1×. A speed gain or a strict absence of any regression is unproven. For the tested shapes the compiler produced the same MIL instructions and FP16 data.

- Final runs with aligned operation names [512](matched-512.csv) and [1,024](matched-1024.csv).
- Earlier runs before name alignment [initial reused bundles](paired-run1.csv), [fresh 512](fresh-512.csv), [fresh 1,024](fresh-1024.csv).
- Other checks [ten bootstrap chains](bootstrap.log), [standalone tools](standalone.log) and [five native modes](tools.log).

## Reproduce

From the current source root with the baseline checkout in a different directory, use the old exporter's Python environment for `CORE_PY`. The native path explicitly sets it to a nonexistent path. Use a fresh CSV for each run.

```sh
./fpp run conformance/m1/native/times.fplus --std=m1 --cpu --deny-unsafe > summary-current.csv
cmp summary-current.csv benchmarks/results/native/summary.csv
FPP_PAIR_SIZE=512 FPP_PAIR_OUTPUT="$PWD/check-512.csv" conformance/m1/native/apple.sh /path/to/old
FPP_PAIR_SIZE=1024 FPP_PAIR_OUTPUT="$PWD/check-1024.csv" conformance/m1/native/apple.sh /path/to/old
```

The Apple tests require the Xcode tools on Apple Silicon. Local clocks, calibration, compiler metadata and device preferences may differ. A changed Xcode version can also change the MIL format. A mismatch is a reason to inspect the generated models before timing them.
