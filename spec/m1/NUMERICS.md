# Numeric contracts · m1.0-experimental

[Core language](LANGUAGE.md) · [Exact integer tests](../../conformance/m1/language/integer_edges.py) · [MPFR replay](../../conformance/m1/numeric/mpfr_check.py) · [Shape and migration tests](../../conformance/m1/arrays/verify.py)

## N01 · Scalar integer domains

| Signed | Inclusive range | Unsigned | Inclusive range |
|---|---|---|---|
| `i8` | −128 to 127 | `u8` | 0 to 255 |
| `i16` | −32,768 to 32,767 | `u16` | 0 to 65,535 |
| `i32` | −2³¹ to 2³¹−1 | `u32` | 0 to 2³²−1 |
| `i64` | −2⁶³ to 2⁶³−1 | `u64` | 0 to 2⁶⁴−1 |

The table is the source-level domain. The unsigned implementation stores a zero-extended value in a wider internal integer. Signed minima are valid. Direct decimal constructors and the integer argument parser must preserve integers above 2⁵³. An unadorned compile-time integer is subject to the constant-expression range in the front end. Use fixed-width constructors for large values.

| Operands or conversion | Required behavior |
|---|---|
| Two signed or two unsigned widths | Widen to the larger width for arithmetic and integer comparisons. |
| Signed and unsigned | Reject an implicit mixed-sign arithmetic operation. Explicit conversion must be representable. The shift count has its own rule. |
| Integer and untyped integral constant | The constant must fit the selected width. |
| Fixed-width integer and typed real | Require an explicit conversion. Numeric predicates represent false as zero and true as one. |
| Wider to narrower integer, or negative to unsigned | Check the destination range before storing. |
| Real to fixed-width integer | Reject nonfinite, fractional and out-of-range inputs. The conversion sees the already rounded real value. |
| Integer to real | Round to destination precision. All integers of magnitude at most 2²⁴ fit binary32 exactly, and at most 2⁵³ fit binary64. |
| `+`, `-`, `*`, `abs` | Check each result before any later cancellation. No wraparound on arithmetic overflow. |
| `//`, `idiv`, `%` and `mod` | Floor quotient and remainder with divisor sign. Zero divisor fails. Division of a signed minimum by −1 overflows. |
| `/` on two integer operands | Convert to binary64 before real division. Its zero-divisor behavior is the real arithmetic rule. |
| `shl`, `shr`, `ashr` | Require a fixed-width left operand and an integer count in [0, width). Discard shifted-out bits. `shr` zero-fills and `ashr` sign-extends signed values. Both right shifts zero-fill unsigned values. |
| `bit_not`, `bit_and`, `bit_or`, `bit_xor`, `popcount` | Operate within the selected width. The count ignores high carrier bits. |
| Full integer sum | Use checked signed or unsigned 64-bit accumulation. |

### N02 · Checked specialization

Literal shifts may become `shiftl`, `shiftr` or `shifta` only after a range proof. Out-of-range constants and dynamic counts retain runtime failure on the executed path. A conditional increment checks the maximum on its taken arm. A zero-origin unit-stride signed range has a representable trip count and final increment. The general range increments a wide cursor before its exclusive stop test. The compiler never needs a signed 64-bit trip count for the whole i64 domain. A nonnegative index proof may remove negative-index normalization. Lower and upper bounds remain checked.

For a recognized rectangular i32 product let `A`, `B` and `C` be upper bounds on the absolute values of the corresponding entries. Set `C = 0` for the overwrite operation. Require disjoint output, sufficient lengths, representable offsets, a positive reduction length `K`, and `A × B ≤ floor((2³¹−1−C) / K)`. This bounds the magnitude of every prefix sum by the triangle inequality. The prescan widens before taking the magnitude of −2³¹. If proof fails the checked source loop executes. Grouping sixteen independent output columns preserves the order within each dot product. Every element of the matched output remains i32. The separately timed FP64 packing method does not enter the matched ratio. See [the registered protocol](../../conformance/m1/matmul/PROTOCOL.md).

## N03 · Floating point

The supported CPU contract uses binary32 (`f32`) and binary64 (`f64`). An ordinary decimal defaults to binary32. Direct `f64(-0.995)` selects binary64 before rounding the signed literal. A binary32 expression converted afterwards retains its earlier rounding. Default program arithmetic uses the normal nontrapping, round-to-nearest, ties-to-even environment. Implicit fusion and relaxed reassociation are disabled. `round` as a language function rounds ties away from zero. Compiler constant expressions and runtime floating expressions have different operand domains.

`fp_from_bits(u32|u64)` and `fp_bits(f32|f64)` preserve representation at the matching width. `fma(a,b,c)` explicitly requests a fused scalar result. `fp_probe(op, a, b, c [, mode])` returns `.value` and `.flags` for one operation on three same-precision scalar real inputs. Unused operands are evaluated but excluded from the operation. The probe saves and restores the caller's rounding mode and standard flags. Where supported, it selects gradual underflow for the probe and restores the caller's setting. Enabled halting exceptions cause rejection. This is an isolated observation API. The flags describe the selected operation, without an ambient exception contract for entire optimized programs.

| `op` | Result |
|---|---|
| 1, 2, 3, 4 | `a+b`, `a-b`, `a*b`, `a/b` |
| 5 | `a*b+c` rounded once |
| 6 | Square root of `a` |
| 7 | Round `a` to binary32 and return in the original format |

| Parameter | Values |
|---|---|
| Mode | 0 nearest-even, 1 toward −∞, 2 toward +∞, 3 toward zero |
| Flag bits | 1 invalid, 2 divide by zero, 4 overflow, 8 underflow, 16 inexact |

Signed zeros, infinity sign, subnormal values and ordinary finite result bits are compared exactly. Arithmetic NaNs are compared by classification. Payload selection, signaling NaNs, transcendental correct rounding for arbitrary inputs, GPU denormal policy and non-default ambient flags are outside the measured guarantee. The oracle uses [MPFR subnormalization](https://www.mpfr.org/mpfr-current/mpfr.html) and requires inexactness for the IEEE underflow flag. The GNU profile uses the [Fortran IEEE options](https://gcc.gnu.org/onlinedocs/gfortran/IEEE-modules.html) on the supported launcher.

There is no blanket fast-math option in this profile. `lanes=` is an explicit different reduction order. It must match that specified order exactly. It has no general relative error bound against the serial answer for cancellation-heavy inputs. Explicit SME and seven-product APIs have separate contracts. Never count a tolerance result as bitwise agreement.

For finite scalar reals, the M1 program profile provides [explicit decimal formats](../../conformance/m1/native/decimal.fplus). `format_shortest` chooses the shortest round-tripping significand for the argument's own precision. If several candidates have that length it chooses the closest, breaking midpoint ties toward an even last digit. Use fixed notation for decimal exponents −4 through 15, with at least one digit after the point in integer-valued fixed notation. `format_general(x,d)` selects up to d significant digits (1–17), using scientific notation below −4 or at exponents at least d. `format_fixed(x,d)` selects 0–18 fractional digits. All three preserve the sign of zero. Unsupported digit counts and nonfinite arguments fail on the executed path. Default print formats are unchanged.

## N04 · Tensors

A rank-zero tensor contains one value. A zero-length axis yields zero values. Validate all dimensions and the remaining stride products even when an axis is zero. Negative real-array subscripts add the axis length once and then undergo bounds checks. Slices clamp to the axis and may be empty. A zero step fails. `reshape(x, ())` requires exactly one element. A single `-1` can infer one dimension from the input count. A zero product of the other dimensions is ambiguous and fails. A second `-1` or an incompatible element count also fails.

Broadcast dimensions from the right. Equal lengths match. A singleton expands to its peer, including zero. All other unequal lengths fail. Explicit real conversions preserve shape. A mixed real pair selects the wider format when necessary. An empty sum, dot product or norm is zero. Empty means, population variances and standard deviations are NaNs. Empty extrema or extremum indices fail when an output element would require an empty extremum. A valid matrix product with inner dimension zero fills its outputs with zero. If an output axis is empty the result has that shape and no values.

A full floating sum or mean is sequential by default. `lanes=1,2,4,8,16,32` chooses distinct accumulators, combines them by index and then processes the remainder. Widen before summing a large binary32 array with `sum(f64(x))`. A single-use, adjacent dynamic widening can be folded into this loop. The [rounding example](../../conformance/m1/feedback/sum32.fplus) deliberately loses 4,096 units during serial binary32 summation.

This real tensor profile is a subset. Dynamic shapes, fixed real arrays and conversions between them are checked in the [array cases](../../conformance/m1/arrays/array_ok.fplus). Static integer arrays and specialized packed operators retain their own restrictions. The [upstream bridge](../../conformance/m1/arrays/fpp_shape_namespace.py) verifies selected shape and index operations. NumPy provides test payloads and dtype storage. These tests do not establish full Array API conformance.

The [layout module](../../compiler/fxx/stdlib/layout.fplus) implements shape and row-major index plans in F++. It accepts up to 256 axes with a bounded product of nonzero extents of 16,777,216. The runtime’s lower configured budgets still apply. `insert_remove` adds or removes singleton dimensions. `move_axes` and `permute` select axis order. `roll`, `repeat_axis` and `tile` construct source offsets. `stack` and `concat` address the joined input payloads in their original order. `unstack` puts the requested dimension first. `apply64` checks a plan and gathers from a one-dimensional binary64 tensor. See [element-level cases](../../conformance/m1/arrays/layout_contract.fplus).
