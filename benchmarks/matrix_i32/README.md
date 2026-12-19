# Historical 1.4 control on one x86-64 Linux host

The newer [M1 trials on three hosts](../results/m1/README.md) use the same timed programs and add a separate full-output oracle. This page preserves the earlier measurements before checked loop specialization.

[中文比較](../../docs/rattle.zh-TW.md) · [Registered protocol](PROTOCOL.md) · [Hosted job](https://github.com/bally65/FPlusPlus/actions/runs/50452678308/job/155674177904) · [All 200 records](../results/matrix_i32/epyc.jsonl) · [Summary including process times and RSS](../results/matrix_i32/summary.csv)

**Rattle was faster in all eight matched cases.** The F++ checked list loops took 2.91–23.43 times as long, using the median of the paired time ratios in each configuration. The experiment tests one integer workload. It does not rank the languages across other applications.

## Matched work

Each of the 200 processes returned the expected sum of all output entries. This check does not compare every entry. All five configurations per size ran ten times in distinct processes, with randomized block and method order. Both programs were pinned to logical CPU 0 of the same AMD EPYC 9V45 guest on Ubuntu 24.04. The programs use identical bounded input values and the same exposed signed 32-bit operations. The F++ representation uses 64-bit list slots while Rattle uses a 32-bit vector.

| N | Loop | Rattle ms | F++ ms | Rattle time / F++ time | Median interval |
|---:|---|---:|---:|---:|---:|
| 128 | i-j-k | 1.554 | 15.934 | 0.0974× | 0.0965–0.1015 |
| 256 | i-j-k | 12.207 | 122.506 | 0.0980× | 0.0968–0.1022 |
| 512 | i-j-k | 125.854 | 1,011.235 | 0.1240× | 0.1223–0.1311 |
| 1024 | i-j-k | 2,833.357 | 8,107.029 | 0.3433× | 0.3235–0.3548 |
| 128 | i-k-j | 0.953 | 20.937 | 0.0456× | 0.0445–0.0466 |
| 256 | i-k-j | 7.263 | 168.173 | 0.0435× | 0.0427–0.0444 |
| 512 | i-k-j | 57.032 | 1,322.423 | 0.0428× | 0.0413–0.0439 |
| 1024 | i-k-j | 454.539 | 10,601.381 | 0.0427× | 0.0420–0.0437 |

Ratios above 1 favor F++. None reached the preregistered 0.97 lower-bound threshold. Times are medians of per-process medians. Ratios use matching trials before taking a median. The second and ninth order statistics give nominal 97.85% coverage under the assumptions in the protocol. VM load ranged from 1.03 to 10.78 at the process starts. No guest thermal sensors were visible. No power or P99 claim follows from this run.

## Different operation path

F++ also tried a separate matrix operation with explicit packing into binary64 and conversion back to i32. Each product and sum lies inside the exact integer range of binary64 for these inputs. Timings include packing and conversion. This experiment uses a different implementation contract, so it has no matched speedup column.

| N | F++ packed kernel ms | Whole process seconds | Peak RSS MiB |
|---:|---:|---:|---:|
| 128 | 0.480 | 1.007 | 3.66 |
| 256 | 3.194 | 1.024 | 6.30 |
| 512 | 26.768 | 1.113 | 16.74 |
| 1024 | 217.661 | 1.811 | 58.84 |

For N = 1024 in the reordered matched case, the median whole process took 2.730 seconds in Rattle and 42.519 seconds in F++. Peak RSS was 12.52 versus 26.72 MiB. Process time includes startup, initialization, at least one second of warm-up, timed repetitions, checksum and exit. It is not single-call latency. Full process times for every configuration are in the CSV.

## How to check

The [workflow](../../.github/workflows/integer-comparison.yml) used [aff8a13](https://github.com/bally65/FPlusPlus/tree/aff8a13cec8df3b333d1ebdb3e4a3d0282bbdc1c) and the [unmodified public Rattle Rust-dialect program](https://github.com/CS21B043/rattle-bench/blob/9e8d0dd7d82031bd4d204019895c7ab64fb5a189/matmul/rattle/rust-dialect/src/main.rt). Two unofficial compiler packages yielded byte-identical binaries. It built the Rattle program with Bazel 9.3.1, the default proof-enabled rule and O3. The dialect provides memory safety checks. This does not prove the benchmark computes the specified product. F++ used GNU Fortran 13.3.0 with the CPU backend, O3 and `--deny-unsafe`. The measured clean F++ build was 11.14 seconds. The Rattle build with proof work and a prebuilt compiler took 502.13 seconds. The two build scopes differ.

Use Python 3.12 or later to check the schedule, recompute the independent checksums in O(N²) time, validate the recorded outputs and reproduce the summary.

```sh
python3 -B benchmarks/matrix_i32/report.py
./fpp emit benchmarks/matrix_i32/checked.fplus -o /tmp/fpp-matrix-inspect.f90
```

Inspect the generated inner loop for repeated `checked_i` and `store_index` operations. [Signed arithmetic](../../compiler/fxx/src/runtime/integers.inc) uses a wider temporary and checks the target range. [Integer container storage](../../compiler/fxx/src/runtime/containers_decl.inc) is generic. These are candidates for optimization. The observations do not isolate their individual costs. Any replacement must preserve overflow rejection, index bounds and error locations.
