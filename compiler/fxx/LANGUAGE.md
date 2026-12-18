# F++ 1.3 language reference

[Home](../../README.md) · [繁體中文](LANGUAGE.zh-TW.md) · [Guide](../../GUIDE.md) · [Math](MATH.md) · [Samples](samples)

```python
def layer(x, w, bias):
    return relu(x @ w + bias)

x = [[1, 0, 2], [-1, 1, 0]]
w = [[1, -1], [0, 2], [3, 1]]
print(layer(x, w, -1))
```

The result has rows `6 0` and `0 2`. The scalar bias broadcasts over the matrix. Each function call is specialized to the input shapes and precision.

## Values and control flow

| Syntax | Meaning |
| --- | --- |
| `n = 2 * 1024` | Integer constants can define shapes and indices at compile time. |
| `[1, 2]`, `zeros(2, 3)`, `ones(4)`, `arange(6)` | Arrays have one to three fixed dimensions. The last dimension is contiguous. `reshape` preserves element count. |
| `f32(x)`, `f64(x)` | Convert precision. FP32 is the ordinary default. For more decimal precision use `f64(0.123456789)` directly. |
| `a[i, j]`, `x[1:4]` | Zero-based indexing checks integral runtime indices. A vector slice has fixed, nonnegative, half-open bounds and must be nonempty. |
| `+ - * / **` | Elementwise arithmetic for scalars or equal shapes. Positive integer powers run from 1 to 16. |
| `a @ b`, `matmul(a,b)` | Matrix times vector or matrix. No batched multiplication in this operator. |
| `== != < <= > >=` | Numeric 0 or 1. Compare scalars and arrays using scalar broadcasting. Avoid chained comparisons. |
| `if`, `elif`, `else` | Nonzero scalar conditions are true. New variables used after a branch must exist with the same shape on every path. Scalar `not`, `and` and `or` have decreasing precedence and short-circuit evaluation. |
| `while`, `for i in range(6, 0, -2):` | A while loop runs at runtime. Initialize loop state first. A range with one to three constant arguments unrolls at compile time. This example expands to 6, 4 and 2. |
| `arg(1)`, `arg(1, 4.5)`, `argc()` | Required numeric argument, argument with default, and argument count. Numeric arguments use FP64. |
| `print("result", x)`, `assert x == y` | An array can appear last in a print call. Every element of an asserted array must pass. A failure exits nonzero. |

Use four spaces per indentation level, case-sensitive names and `#` comments. Function bodies are expanded when called. Unused bodies receive limited checking. There is no recursion, dynamic shape, exception handling, arbitrary Python import, string variable, `break`, `continue` or loop-local return. Limits include 2,048 bytes per line, 64 items per literal list level, 256 range iterations, 16,384 expanded nodes and expression depth 128.

## Inspect the compiler

Run from the repository root.

```sh
./fpp check compiler/fxx/samples/matrix.fplus
./fpp emit compiler/fxx/samples/matrix.fplus -o matrix.f90
./fpp llvm compiler/fxx/samples/matrix.fplus -o matrix.ll
./fpp kernel compiler/fxx/samples/map.fplus -o map.f90
./fpp ir compiler/fxx/samples/map.fplus -o map.ll
./fpp object compiler/fxx/samples/map.fplus -o map.o
```

The [parser](src/parser.f90) builds a [typed graph](src/tree.f90). [Lowering](src/lower.f90) generates Fortran and fused operations. `check` also checks the CPU Fortran syntax. `llvm` uses Flang for a whole CPU program.

For `kernel`, `ir` and `object`, declare inputs with `input` or `input64` and return a single `export(expr)`. These paths need a fixed graph without runtime I/O or side effects. The C ABI symbol `fplus` takes input pointers in declaration order followed by an output pointer. Supply non-overlapping contiguous arrays of the exact size.

The [direct LLVM path](src/llvm.f90) handles supported equal-shape, equal-precision expressions with four FP32 or two FP64 lanes and a scalar tail. It supports arithmetic, constants, ReLU and selected outer reductions. Use `object` for automatic backend selection.

For ordinary programs, `--auto` tries Metal for eligible FP32 expressions with at least 1,048,576 elements and four fused operations. It can fall back to CPU. `--gpu` requires at least one GPU kernel. FP64, reductions and ordinary matrix multiplication stay on CPU. The separate [adaptive command](../../benchmarks/README.md) supports selected static products. Legacy `.fxx` templates use `compiler/fxx/fxx`.
