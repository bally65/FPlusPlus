# Apple M5 performance report

[Home](../README.md) · [繁體中文](README.zh-TW.md) · [Run A](results) · [Run B](results/repeat) · [Test status](../VALIDATION.md)

**2026-12-18** · Apple M5, 32 GiB, macOS 27.2.1, GNU Fortran 16.2, Apple Clang 21, Flang 23.1.7, coremltools 9.0. Both runs used the 1.3.0 toolchain. The `v12` directory names identify the benchmark introduced in 1.2.

## A fair comparison for each question

The first table on the [homepage](../README.md) compares F++ adaptive execution with a four-thread CPU implementation. To isolate the CPU kernel, `cpp_same` keeps the selected device plan and replaces just the CPU worker. A schedule can assign zero rows to that worker. These comparisons measure different things.

Median milliseconds, **A / B**. Smaller values mean less time.

| Shape | F++ adaptive | Same schedule with C++ | Metal only | Forced three partitions |
| --- | ---: | ---: | ---: | ---: |
| 1024³ | 3.752 / 4.268 | 4.451 / 4.729 | 5.698 / 6.050 | 5.256 / 5.165 |
| 512³ | 1.289 / 1.268 | 1.199 / 1.259 | 1.350 / 1.270 | 1.202 / 1.230 |
| 768 × 512 × 1024 | 3.036 / 3.173 | 2.869 / 3.270 | 4.150 / 4.140 | 2.586 / 2.599 |
| 1024 × 512 × 2048, restricted | 1.999 / 1.943 | 2.036 / 2.035 | 9.496 / 9.460 | 2.203 / 2.069 |

The CPU-only comparison favors F++ most on the restricted grid. With the same device plan the differences are smaller and can change sign. Accelerate wins all four timing comparisons. For general FP32 it differs from the ordered reference in at least one output in every timed round. A change in rounding order can change bits without implying lower accuracy.

## Timing and correctness

1. The [generator](../compiler/fxx/bench/v12/data.f90) creates synthetic arrays locally using seed 27911. Each case multiplies an M × K input by a fixed K × N matrix. Restricted inputs are multiples of 0.25 in [−0.5, 0.5], with coefficients in {−0.25, 0, 0.25}. General inputs are FP32 values near [−1, 1].
2. The [driver](../compiler/fxx/bench/v12/measure.f90) launches three processes per shape. Each tunes separately, warms up twice and times 21 rounds, rotating seven methods on the same fresh input each round. We report the median of the three process medians. Each run covers 252 measured products per method.
3. Timings include dispatch, synchronization and any numerical correction. Setup, tuning, I/O, input generation and independent output checks are excluded. The [C++ workers](../compiler/fxx/bench/v12/compare.cpp) use 8 × 8 tiles and the same packing. Both ordered CPU implementations disable fast math and multiply-add contraction. The BLAS comparator calls Accelerate SGEMM.
4. Each result is compared as FP32 bits against the ordered CPU reference. All methods except BLAS must pass. Each run verified 264,241,152 adaptive output elements. General Core ML partitions can require a full CPU recomputation and replacement of differing elements. Hardware placement is system-controlled. This run did not record an ANE hardware trace.

## Schedule reuse

Three pairs of processes per run multiply the 1024 square with verification enabled. Each pair starts with a new schedule directory. The [timer](../compiler/fxx/tests/v13/cache/time.sh) checks the miss, validated hit and identical output files. The median **start-to-exit time** went from 633.133 to 138.895 ms in A and 628.774 to 141.069 ms in B. This includes device initialization and verification. OS and Core ML caches were left intact. [Cache mechanics](../compiler/fxx/CACHE.md) · [A](results/cache.csv) · [B](results/repeat/cache.csv)

## Reproduce

Run from the repository root. Summarizing the included CSV files needs only Python 3.

```sh
./fpp run benchmarks/summarize.fplus --std=m1 --cache --deny-unsafe
./fpp run benchmarks/summarize.fplus --std=m1 --cache --deny-unsafe -- benchmarks/results/repeat
```

For hardware tests, install the [optional toolchains](../CLI.md) and Xcode Metal tools. The original measurements used coremltools 9.0 and NumPy 2.5.5. Current builds use the F++ projection exporter, Xcode Core ML compiler and Clang. The driver creates a fresh directory under `build/` and leaves the published results intact.

```sh
./fpp doctor
./test.sh --m5
./benchmarks/run.sh
```

For your own input use headerless, little-endian row-major FP32. Rebuild the entire bundle whenever the fixed matrix changes. The adaptive form accepts `X @ W`, M ≥ 256 divisible by 64, K ≤ 2048 divisible by 16, and N divisible by 128.

```sh
./fpp adaptive compiler/fxx/samples/dense1024.fplus --weights W.f32 -o mymodel
./mymodel/fxauto X.f32 Y.f32 1
```

[Archived 1.2 report in Chinese](../compiler/fxx/M5-v12.zh-TW.md) · [1.3 runtime](../compiler/fxx/src/auto/engine.f90) · [Benchmark script](run.sh)
