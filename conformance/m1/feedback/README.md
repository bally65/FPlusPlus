# Scalar and scientific regression cases

Ten new, independently written programs exercise workloads described in a user report. The original sources and exact timing harness were unavailable. The additional negative inputs, C references and SciPy calls are local test fixtures. The tests do not imply third-party review.

```sh
python3 conformance/m1/feedback/verify.py --modes cpu llvm debug incremental --scipy --json feedback.json
python3 conformance/m1/language/integer_edges.py --modes cpu llvm debug incremental --json integers.json
python3 conformance/m1/feedback/time_cases.py --baseline /path/to/preview --json times.json
python3 conformance/m1/feedback/time_cases.py --json times.json
```

Use a clean preview checkout at `e799cdbab7fac80f41afde01ade362c2b965f6a3` for the baseline argument. Use a disposable external directory for JSON outputs. A compiler build directory outside both trees is recommended. The correctness scripts use Python assertions, so run without `-O`. Omit `--scipy` or select `--modes cpu` on hosts without optional tools. Timing requires Apple Clang, GNU Fortran and the F++ Flang pipeline on the same host.

## Timing plan

Both C programs compile with `-O3 -ffp-contract=off`. Use the regular F++ CPU and LLVM options for both revisions. No relaxed floating-point flags, hand-edited generated sources, kernel-specific compiler flags, threading or skipped overflow tests. Use 50 million iterations per process. Each coordinate in the two-draw Monte Carlo example has 26 bits. The two squares and their sum are exactly representable in binary64. The count, final signed state and binary64 result must agree on every trial. The reciprocal-square series must match bitwise in its original summation order. A Python integer reference also checks smaller Monte Carlo inputs.

After one untimed full warm-up per executable, repeat fifteen paired rounds, randomly permuting the five executables within each round with seed 20261219. Record kernel time and process wall time separately. Compare median paired reference / candidate ratios and report second and penultimate order statistics, including losses. No outlier trimming. macOS schedules the processes without a pinned core. Clock, battery, thermal state, compilation and hardware variation can change these results.

The separate `solve.fplus` fixture times a small dense solve program. Both toolchains are built before measuring application builds. Use seven rounds per configuration. Include a verified warm application cache as a separate configuration. The small input cannot measure the original 190-line application's compile time.

## What is checked

- `sample_pi` and `reciprocals` compare discrete and binary64 outputs. `case_names` and `unicode` check distinct identifier bindings and UTF-8 semantics.
- `hydrogen` applies bisection with a tridiagonal positive-definiteness test, Dirichlet boundaries at 0 and 40 bohr and N interior nodes. SciPy solves the same matrix independently. Discretization error relative to −0.5 Hartree is separate from solver disagreement.
- `sum32` supplies an explicit rounding counterexample. Select `sum(f64(x))` for wider accumulation. Thirty-two lanes give the correct answer on this fixture only.
- `overflow` checks a fatal runtime failure, exit code and F++ call frames. `range_hint` and `matmul_error` are intentional compile failures. `solve` reads `Solve.x` and checks the residual.
- `--stable-output` selects explicit formats for CPU `print`. The default 1.4 format remains compiler-native. `--std=m1` also opts into the experimental array profile. Exact text comparisons require equal values. Do not compare elapsed times as text.


## Larger independent reconstruction

[hydrogen_dense.fplus](../../../examples/science/hydrogen_dense.fplus) uses a shifted inverse iteration with a checked dense solve at each step. The separate [timing driver](dense.py) compares the original preview and M1 with warm front ends, with and without the verified application cache. It checks six grid resolutions against SciPy and ten shuffled build rounds at 400 interior points. The initial trial ran concurrently with other regressions. The second trial ran after the index optimization with no other compiler benchmark scheduled. Use the within-trial preview comparison. The difference across sessions includes machine load.

```sh
python3 conformance/m1/feedback/dense.py --baseline /path/to/preview --json atoms.json
python3 conformance/m1/feedback/frontend.py --controls --json builds.json
```

The second command measures compiler construction only. On the M5, jobs 1 and 3 were interleaved in ten paired rounds. Each observation starts with a new cache root, builds the compiler, reopens the same cache, and emits the same dense example. The benchmark requires matching executable bytes and generated source across all attempts. Worker failure and a concurrent six-client retry are separate controls. The previous `--cache` application measurements used the earlier serial front-end builder and excluded its construction time.

## Two radial states and first-use latency

The independent [190-line application](../../../examples/science/hydrogen_pair.fplus) computes 1s and 2s states using shifted inverse iteration and checked dense solves. It verifies the radial node counts, norms, orthogonality and residuals. The program length matches the report. Its computational work, source text and toolchain may differ from the unavailable original.

```sh
python3 conformance/m1/feedback/dense.py --pair --baseline /path/to/preview --json pair.json
python3 conformance/m1/feedback/dense.py --pair --json pair.json
```

The first command needs NumPy and SciPy. Compare eigenvalues with the same tridiagonal operator on 100, 200, 400, 800 and 1,024 interior points. Check all 22 numeric outputs across the six timing configurations at 400 points. Time ten shuffled rounds with existing compilers, separating uncached application builds, verified cache hits and process execution. Then measure five shuffled pairs using a fresh compiler directory per build, with automatic front-end parallelism and application cache population. This last time includes first-time compiler construction. It excludes the example's execution. The OS file cache remains in place. The second command rechecks recorded inputs, order, values and timing summaries offline.
