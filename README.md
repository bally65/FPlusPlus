![F++ 1.3 · Numerical computing for Apple Silicon · Simulated Th I levels](assets/fplusplus.svg)

<div align="center">

**English** · [繁體中文](README.zh-TW.md)　 | 　[Get 1.3.0](https://github.com/bally65/FPlusPlus/releases/tag/v1.3.0) · [Guide](GUIDE.md) · [M5 measurements](benchmarks/README.md) · [Spectra](research/spectra/README.md) · [MIT](LICENSE)

</div>

# F++ · A numerical language built in Fortran

Write fixed-shape array programs with indentation, functions and `@` for matrix multiplication. F++ infers shapes and precision, then compiles the program to native code. The CPU path needs **zsh and gfortran**. The compiler, LLVM IR generator and device scheduler are written in Fortran.

```python
def energy(x):
    return sum(x ** 2)

a = [[1, 2, 3], [4, 5, 6]]
b = [[1, 2], [3, 4], [5, 6]]
print(a @ b)
print(energy(a))
print(energy([3, 4]))
```

## Run the example

On the tested Apple Silicon Mac, install GNU Fortran with `brew install gcc` if needed. Run these commands from a writable directory.

```sh
git clone https://github.com/bally65/FPlusPlus.git
cd FPlusPlus
./fpp doctor
./fpp compiler/fxx/samples/quick.fplus
```

Expect rows `22 28` and `49 64`, then `91` and `25`. Try `./fpp repl`, or run `./FPlusPlus-Start.command` for an offline [linear regression](examples/regression/main.fplus) with tests and a native executable.

**New in 1.3** · Local modules, runtime control flow, checked indexing, CSV, a REPL, project commands, [numerical functions](compiler/fxx/MATH.md) and an optional [cross-process scheduling cache](compiler/fxx/CACHE.md).

## Where the work runs

| Entry point | Execution path |
| --- | --- |
| `fpp run` / `build` | Native CPU code. Use `--llvm` for Flang and LLVM. Automatic mode can fuse large eligible FP32 expressions on Metal. |
| `fpp object` | A C ABI kernel for a host program. Try the [spacing-ratio kernel](research/spectra/native/gap.fplus). |
| `fpp adaptive` | For supported fixed-matrix products, time CPU, Metal and Core ML partitions, check the outputs, and reuse the chosen schedule. Core ML decides device placement. |

[Language and limits](compiler/fxx/LANGUAGE.md) · [CLI and installation](CLI.md) · [Fortran compiler source](compiler/fxx/src) · [11 suites passed on M5](VALIDATION.md)

## Apple M5 · Same inputs, two runs

Median milliseconds per matrix product, measured after warm-up. Each cell shows **run A / run B**. The ratio compares a four-thread CPU implementation in Clang++ with F++ adaptive execution, which can use multiple devices. A ratio above 1 means F++ took less time.

| M × K × N | F++ adaptive | C++ CPU × 4 | Accelerate | CPU time ÷ F++ |
| --- | ---: | ---: | ---: | ---: |
| 1024 × 1024 × 1024 | 3.752 / 4.268 | 8.006 / 8.003 | 1.098 / 1.096 | **2.13× / 1.88×** |
| 512 × 512 × 512 | 1.289 / 1.268 | 1.058 / 1.056 | 0.173 / 0.173 | 0.82× / 0.83× |
| 768 × 512 × 1024 | 3.036 / 3.173 | 3.099 / 3.097 | 0.475 / 0.477 | 1.02× / 0.98× |
| 1024 × 512 × 2048¹ | 1.999 / 1.943 | 8.263 / 8.264 | 1.119 / 1.120 | 4.13× / 4.25× |

¹ Restricted quarter-step values. The first three rows use general FP32 inputs. **All 528,482,304 adaptive outputs** matched the ordered CPU reference bit for bit across both runs. Accelerate was fastest in all four cases and showed bit differences in the first three. C++ was faster for the small square. These measurements cover one Mac and four workloads.

[Method, same-schedule C++ comparison and cache timings →](benchmarks/README.md) · [Raw CSV](benchmarks/results) · [Recompute the table](benchmarks/summarize.py)

## Riemann zeros and heavy-atom spectra

How does the direction of a magnetic field affect the gaps between simulated energy levels? We used tabulated cerium and thorium levels to construct a simplified Hamiltonian and compared its spacing ratios with 10,000 zeros of the Riemann zeta function. F++ computes the matrix components, Zeeman shifts and gap ratios. Python coordinates the experiment and SciPy diagonalizes the matrices.

![Empirical CDF differences from the zero sample, for Ce I and Th I at two field orientations](assets/gap-ratios.svg)

Closer to the horizontal zero line means a closer match. Tilting the effective field from 0° to 20° moved the thorium mean from **0.528514 to 0.601367**. The held-out zero sample averaged **0.601933**. The joint fit required a **1,600 T equivalent field** in the model. The 1–10 T tests did not reproduce the match. This statistical comparison establishes neither a laboratory observation nor a proof of the Riemann hypothesis.

```sh
./fpp examples/spacing.fplus
./fpp examples/zeeman.fplus -- 1
```

[Full experiment, assumptions and data sources →](research/spectra/README.md) · [13,440 simulated spectra in the parameter scan](research/spectra/reference/scan.csv) · [Held-out results](research/spectra/reference/validation.csv)

---

**Standalone source distribution** · Derived from [fgpu](https://github.com/bally65/fgpu). Everything needed from that project is included. [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md). The cover follows fourteen simulated thorium levels from a single realization. [Regenerate the figures](assets/plots.py).
