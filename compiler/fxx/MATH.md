# Numerical functions

[Home](../../README.md) · [繁體中文](MATH.zh-TW.md) · [Language](LANGUAGE.md)

```python
from stats import center, mse
from nn import silu

print(transpose([[1, 2, 3], [4, 5, 6]]))
print(center([1, 2, 3]))
print(mse([1, 2], [1, 4]))
print(silu([-1, 0, 1]))
print(softmax([[1000, 1000], [0, 0]]))
```

The transpose is 3 × 2. Centering yields −1, 0, 1. The mean squared error is 2. Each softmax row is 0.5, 0.5.

| Group | Functions and conventions |
| --- | --- |
| Shape | `rank`, `len`, `dim(x,axis)`, `size`, `flatten` and `transpose`. Axes are compile-time, zero-based integers. For rank three, transpose swaps the last two axes. |
| Reductions | `sum`, `mean`, `dot`, `min`, `max`, `argmin` and `argmax`. The first extremum in flattened order gives a zero-based FP64 index. Two-argument extrema are elementwise. |
| Statistics | `norm` is the square root of the sum of squares. `variance` and `stddev` divide by the population size. Intermediate scaling and FP64 arithmetic limit overflow. Final values still need to fit the output precision. |
| Elementary | `abs`, `sqrt`, `exp`, `log`, `log10`, `erf`, `hypot`. Use finite inputs within the mathematical domain. |
| Angles | `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2(y,x)` in radians. Hyperbolic functions include `sinh`, `cosh` and `tanh`. |
| Activations | `relu`, `sigmoid`, `softmax` and `log_softmax`. The last two subtract the maximum along the final axis for numerical stability. |

The [stats module](stdlib/stats.fplus) adds `center`, `zscore`, `mse`, `mae` and `rmse`. The denominator floor for `zscore` is 1e-20. The [nn module](stdlib/nn.fplus) adds `silu`, `gelu`, `leaky_relu` and `softplus`.

Run `./compiler/fxx/tests/v13/math/run.sh` from the root. Add `--m5` for Flang and Metal checks. Tests allow an absolute difference up to `2e-6 × abs(reference) + 1e-37`. Transcendental functions can differ in their last bits across devices. Complex reductions, transposes, `erf` and `hypot` use CPU.
