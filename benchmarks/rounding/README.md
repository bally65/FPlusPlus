# F++ and Rattle · FP32 rounding on Apple M5

[中文比較](../../docs/rattle.zh-TW.md) · [M5 results](../results/rounding/m5.json) · [First timing run](../results/rounding/first.csv) · [Timing replay](../results/rounding/replay.csv)

**Question.** Can an F++ program recover the nearest binary32 result on the inputs where Rattle's ordinary implementation needs a correction?

The [Rattle example](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/rounding) describes proofs for 17 functions and three bounded trigonometric functions. Its [implementation](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/rounding/src/lib.rt) contains 31 corrected function-input pairs across nine functions. We read only those numerical pairs from the pinned file and confirmed all 31 target bit patterns using MPFR. Rattle source and executables are not included. The rounding program was not built or timed. The [separate integer study](../matrix_i32/README.md) runs both languages on one CPU. Its public correction constants serve as a cross-check on this fixed input set.

## What ran

- Apple M5, macOS 27.2.1 arm64. The F++ program was compiled with GNU Fortran 16.2 and with Flang 23.1.7. Both use the same small GNU Fortran shared library for the optional midpoint test and binary128 evaluation.
- [F++ expressions](robust.fplus) use FP32 intrinsics for natural log, log10, sinh, acos and atan. For the four other functions, exp2, log1p, asinh and acosh, this benchmark composes available FP64 operations. The regular column includes both groups. Of the 31 selected inputs, 12 are covered by the five intrinsics and 19 by compositions.
- [MPFR](https://www.mpfr.org/) 4.2.2 via gmpy2 2.3.2 supplies the oracle. Each reference uses IEEE binary32 nearest rounding and is checked again by evaluating at 256-bit precision and rounding to binary32. F++ receives the argument, never the expected result. The harness checks the round-trip input bits.
- **Guarded** evaluates the widened expression and checks whether the result lies within 64 binary64 spacings of a binary32 midpoint. If so, the [Fortran helper](wide.f90) recomputes it with binary128 and narrows once. The cutoff is a heuristic. The fast check inspects the low 29 fraction bits for a normal binary32 destination. Subnormal destinations use adjacent values explicitly. There are no per-input or per-function correction constants.
- The [control program](check_guard.f90) tests 200,698 decisions including adjacent powers of two, both signs, subnormal values, the threshold at 64 versus 65 spacings and nonfinite inputs. The numerical experiment covers finite inputs in the specified domains.

## Mismatches against MPFR

Both F++ compiler paths produced matching output digests in two independent runs. Each cell counts differing results, with at most one representable step of error in the observed data. The nine functions and selected domains do not constitute an exhaustive accuracy or safety guarantee.

| Inputs | Pairs | Regular | Widen then round | Always binary128 | Guarded | Guard triggered |
|---|---:|---:|---:|---:|---:|---:|
| Rattle correction cases | 31 | 25 | 31 | 0 | 0 | 31 |
| Up to 512 adjacent inputs on each side | 31,744 | 122 | 0 | 0 | 0 | 16 |
| Random controls, seed 140031 | 36,864 | 68 | 0 | 0 | 0 | 0 |
| Separate bit-pattern distribution, seed 805041 | 589,824 | 26,492 | 0 | 0 | 0 | 0 |
| **Distinct function-input pairs per backend** | **658,463** | **26,707** | **31** | **0** | **0** | **47** |

On the 12 boundary inputs with direct FP32 intrinsics, 6 matched. None of the 19 composed results matched on these deliberately difficult cases. Binary64 alone can land on a midpoint and lose the information needed for the final rounding. The guarded variant recovered all 31 in the tested build. This result is a finite check, whereas the Rattle example states a proof over its specified domains.

The first random set uses the intervals in [run.py](run.py), with positive normal bit patterns for logarithms. The held-out set samples distinct admissible finite bit patterns, excluding zero and every earlier pair. This gives large magnitudes substantial weight. Of the 26,492 regular mismatches there, 26,446 were in atan. For example, at 10⁸, FP32 atan returned 1.570796251296997 and the nearest result was 1.5707963705062866. Calling the macOS `atanf` function directly reproduced that value. These counts cannot estimate an application error rate.

## Time cost

Medians in nanoseconds per item over 24 processes per backend, each processing the original 68,639 pairs. Four methods rotate position. Every process warms up all four methods before measurement. The [timed loop](latency.fplus) includes input array access, dispatch and a checksum. Parsing, printing, MPFR and compilation stay outside the measured interval. Per-value checks run separately.

| F++ path | Regular | Widen then round | Always binary128 | Guarded |
|---|---:|---:|---:|---:|
| GNU | 5.749 | 5.947 | 439.097 | 7.459 |
| LLVM | 8.072 | 8.442 | 442.944 | 13.535 |

The guarded example adds about 30% on GNU and 68% on LLVM relative to regular evaluation here. Its cost depends on the distribution of inputs. It does not change the default compiler, the standard math library or any published 1.4 timing contract.

## Reproduce

The offline report verifier uses Python 3.12+ and no third-party packages.

```sh
python3 -B benchmarks/rounding/verify.py
```

To run the full experiment, use GNU Fortran with binary128 and libquadmath, Flang, Python and gmpy2. The driver reads one source file at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, checks its SHA-256 before parsing and never executes downloaded code. Supply `--rattle /path/to/checkout` for a local copy instead. The first run used a local checkout and the second fetched the pinned file. Input digests, output digests, counts and toolchain summaries matched byte for byte.

```sh
d=$(mktemp -d)
gfortran -std=f2018 -O3 -fno-fast-math -ffp-contract=off -fcheck=all -J "$d" \
  benchmarks/rounding/wide.f90 benchmarks/rounding/check_guard.f90 -o "$d/control"
"$d/control"
python3 -m venv "$d/env"
"$d/env/bin/python" -m pip install gmpy2==2.3.2
"$d/env/bin/python" -B benchmarks/rounding/run.py "$d/fresh"
```

Rattle is © 2026 Anthropic PBC, [Apache-2.0](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/LICENSE). Only the reproducible harness, observations and original F++/Fortran implementation are included here.
