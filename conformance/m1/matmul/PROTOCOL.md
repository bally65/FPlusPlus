# M1 checked integer comparison

[Original protocol](../../../benchmarks/matrix_i32/PROTOCOL.md) · [Timed F++](../../../benchmarks/matrix_i32/checked.fplus) · [Output comparison](cells.py) · [Fortran reference](reference.f90) · [Workflow](../../../.github/workflows/integer-comparison.yml)

This registration precedes the M1 shared-host run. The timed programs, selection rules, O3 levels, random schedule, thread count, sizes, input seed, independent process count, thresholds and limits follow the original experiment. F++ and the public Rattle Rust-dialect program run on the same logical CPU, without network access during execution. Archive all 200 processes including failures. Report the median paired reference time divided by F++ time separately for each loop order and size. Report minimum, maximum and second through ninth ordered ratios. As before, 0.97 and 1.25 are the lower-bound thresholds. Report full-process times and peak RSS too. The separate F++ FP64 packing path remains outside matched ratios.

## What changed

The F++ compiler stores i32 lists in 32-bit slots. For a recognized dense matrix loop it emits a guarded implementation and keeps the checked original body. Shape and maximum-magnitude scans are inside the timed region. The reordered path uses the original i-k-j loop. The dot path processes sixteen independent columns per group with a scalar tail. Each result keeps its k order. These are identical source-level algorithms with different compiler optimizations, including explicit column grouping by the F++ backend. No external BLAS, FP packing or thread pool is used in either matched implementation. We screened widths 1, 4, 8, 16 and 32 on an Apple M5 at sizes 191 and 257. The selected 16-lane group was fast in both. Those screening cases are excluded from the Linux timing results.

The preflight must prove the lists cover all touched positions, every index expression fits, and the sum of absolute product bounds plus any starting output magnitude fits signed i32. On inconclusive bounds the original program checks every operation. The optimized path only applies to semantically matched, non-aliased output with no additional effects or externally visible intermediate variables.

## Stronger output check

Build a second pair with an extra output loop after timing. Use the same proof-enabled Rattle rule on both Rattle builds. Compare every row-major i32 cell to an independent 64-bit Fortran dot product for N = 17, 128, 256, 512, 1024, in both loop orders. The odd case exercises a SIMD tail. Only aggregate metadata and output digests are retained. Any mismatch disqualifies the run. The original binaries continue to emit the original checksum during timing.

For the compiler trust boundary see the [original registration](../../../benchmarks/matrix_i32/PROTOCOL.md). Matching binary packages come from independent community publishers. The proof-enabled rule does not certify the mathematical benchmark answer or the published compiler binary. Neither input set establishes general language superiority.
