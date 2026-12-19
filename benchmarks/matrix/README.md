# F++ matrix multiplication on Apple M5

[Results](../results/matrix/dimensions.csv) · [Paired intervals](../results/matrix/paired.csv) · [Nonbinary input error](../results/matrix/error.csv) · [Chinese report](../../docs/FPlusPlus_General_Language_Review.md)

## Three distinct experiments

1. The default `@` uses a fixed accumulation order and separate floating-point multiply and add. `FPP-ordered` and the C++ comparison tiles use this contract.
2. The explicit `--sme` mode emits LLVM IR from the [Fortran compiler](../../compiler/fxx/src/sme.inc) and uses streaming FP32 outer products on this M5. Each 32 × 32 block uses four 16 × 16 ZA tiles. Fused multiply-add can change the last bits. The default remains the ordered path. The streamed kernel does not call Accelerate.
3. `strassen(A,B)` and `winograd(A,B)` reduce eight quadrant multiplications to seven and introduce extra block additions. The [implementation](../../compiler/fxx/src/runtime/seven.inc) peels odd rows, inner coordinates and columns. `scaled_strassen` and `scaled_winograd` balance matching columns and rows by powers of two before splitting. This addresses some ill-scaled products, with extra work and storage. An ordered leaf is used when scaling would exceed the normal range. For the two **Apple** variants only, the same block schedule uses Apple's SGEMM as a leaf and reuses the three temporary quadrants. Their speed cannot be attributed to F++ code alone.

The public [OpenAI Math coefficient construction](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/Staggered-extraction-for-exact-matrix-multiplication-over-every-field-September-24-2026/build/sections/foundations.tex#L152-L220) motivates a separate [finite F++ check](../../examples/tensor_certificate.fplus). For q = 5 this checks 343 Laurent monomial positions and all 16 input basis pairs for two-by-two matrix products. The preprint explicitly leaves [practical crossover estimates](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/Staggered-extraction-for-exact-matrix-multiplication-over-every-field-September-24-2026/build/sections/introduction.tex#L65-L69) open. No direct implementation of its asymptotic extraction theorem is claimed.

Practical considerations are discussed by [Huang et al. on packing and Strassen](https://arxiv.org/abs/1605.01078) and [Ballard et al. on scaling and numerical stability](https://arxiv.org/abs/1507.00687). The experimental backend follows the [Arm streaming-mode calling convention](https://arm-software.github.io/acle/main/acle.html) through LLVM target attributes.

## Run

Use a current Apple Silicon system with SME support and an LLVM toolchain including Clang, compiler-rt, objcopy, objdump, opt and llc. The comparison additionally uses Accelerate, Apple Clang and GCC. Run from the repository root.

```sh
./fpp run examples/tensor_certificate.fplus --cpu
./fpp run compiler/fxx/tests/v14/sme_host.fplus --sme
./fpp object compiler/fxx/bench/v1/gemm32.fplus --sme -o mykernel.o
./compiler/fxx/tests/v14/sme.sh
./benchmarks/matrix/run.sh /tmp/fpp-matrix-new
./fpp run benchmarks/matrix/summarize.fplus --std=m1 --cpu --deny-unsafe -- /tmp/fpp-matrix-new
```

The SME objects require an arm64 processor with SME and its compiler runtime. A different supported streaming width takes a scalar branch. The direct object API expects two non-overlapping row-major FP32 input matrices followed by a distinct output buffer, with M and N divisible by 32 and K by 16. A shared right matrix can serve a flattened stack of left matrices. The alternative `transpose(a) @ b` uses a K × M input. Its timings exclude the caller's transpose cost. The raw CSV retains this cost separately. Host programs can use eligible static products and leave other operations on the normal CPU path. The tool reports an error when no eligible product exists.

On the tested M5 a streaming-mode transition disturbed the floating-point exception flags even in a zero-only probe. The generated non-streaming entry preserves the calling flags. SME results must be inspected directly for nonfinite values. An SME call does not propagate fresh exception flags. [The test program](../../compiler/fxx/tests/v14/sme_driver.f90) checks register-state preservation, output sentinels, finite values and a per-entry numerical error bound.

## Evidence limits

- Each size uses ten new process launches with rotating call order. Each launch performs one first measured call, followed by three repeated blocks at sizes through 1,024, and one timed block at larger sizes. The summary uses the median of the within-process warm block averages, then the median over launches. The reported relative speed divides the corresponding Accelerate time by the candidate time in each launch. The interval uses ordered samples 2 and 9 of 10. These intervals are descriptive, without adjustment for hardware state or tuning.
- Time includes packing internal to the function. The input-transposed path assumes the transposed input is already available. Ordered and seven-product software implementations are measured through 2,048. For larger sizes the benchmark explicitly restricts the comparison to SME, SME with transposed input, Accelerate and the two seven-product schedules using Accelerate leaves.
- The timed inputs are multiples of 1/8. The reference is Apple SGEMM checked by three independent sign-vector products in FP64. Every output bit is compared after each timed block. The sign-vector check provides a consistency test. It is not an exhaustive proof of the reference implementation.
- On separate nonbinary data, input family 1 is dense with entries derived from division by 9,991. Family 2 scales opposite halves of the inner axis by reciprocal powers of two, preserving the mathematical product of each matched pair of entries. All FP32 outputs are compared to Accelerate and to the indicated reference column. `fp32_reference=1` is ordered F++, `6` is SME. The FP64 reference covers every entry through 256 and a regular sample beyond. Reported relative Frobenius errors concern that reference sample.
- The processes request one thread via `OMP_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS`. These settings do not prove actual hardware occupancy inside the vendor library. Aggregate process RSS includes multiple candidates and references. Matrix-only results exclude compiler startup, desktop I/O and GPU transfers.

## Separate native seven-product experiment

[Timings](../results/matrix/seven/dimensions.csv) · [Numerical differences](../results/matrix/seven/error.csv)

```sh
FPP_COMPARE_SME7=1 ./benchmarks/matrix/run.sh /tmp/fpp-sme-seven
./fpp run benchmarks/matrix/summarize.fplus --std=m1 --cpu --deny-unsafe -- /tmp/fpp-sme-seven
./fpp run compiler/fxx/tests/v14/seven_sme.fplus --sme --stats
```

The second sweep holds the seven-product schedule constant and substitutes a compiler-generated SME leaf for the Accelerate leaf. Both schedules reuse workspace in this experiment. The equivalent high-level F++ builtins allocate their three temporary quadrants at each call. Direct SME and direct Accelerate are measured again in the same trial. The second sweep experienced considerable run-to-run variation at 8,192. Inspect the [paired intervals](../results/matrix/seven/paired.csv) before interpreting any small lead. The two sweeps use matching data, so their error sample counts should not be added together.

The additional `object --sme-strided` and `ir --sme-strided` ABI accepts `int fplus(const float *a, const float *b, float *c, int lda, int ldb, int ldc, int update)`. Strides are measured in FP32 elements per row. `update=0` replaces C and `update=1` adds the product to C. Invalid leading dimensions or flags return 1. A successful call returns 0. The caller must provide correctly sized disjoint buffers for the compiled shape. See [leading-dimension tests](../../compiler/fxx/tests/v14/sme_stride.f90). Link using Flang or include the LLVM compiler runtime as shown in [sme.sh](../../compiler/fxx/tests/v14/sme.sh).

An SME kernel has up to 128 KiB of left-panel storage with the default K panel. For suitable large operands it also allocates a bounded right panel of up to 8 MiB. `FPP_SME_PANEL` controls K in multiples of 16 from 16 through 1,024. `FPP_SME_COLUMNS` controls columns in multiples of 32 from 32 through 8,192. `FPP_SME_PACK_B=0` or `1` overrides right packing. These settings affect code generation. They do not tune the already-generated object.
