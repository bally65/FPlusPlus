![F++ 1.3 · Numerical computing for Apple Silicon · Simulated Th I levels](assets/fplusplus.svg)

<div align="center">

**English** · [繁體中文](README.zh-TW.md)　 | 　[Get 1.3.0](https://github.com/bally65/FPlusPlus/releases/tag/v1.3.0) · [Guide](GUIDE.md) · [M5 measurements](benchmarks/README.md) · [Spectra](research/spectra/README.md) · [MIT](LICENSE)

</div>

# F++ 1.4 development preview 12

Use indentation, functions and `@` to express data processing and matrix products. F++ infers shape and precision and compiles programs to native code. The main compiler, LLVM IR generator and device scheduler use Fortran. A separate scalar compiler written in F++ can rebuild itself.

**[Interactive checklist](docs/checklist.html)　·　[48-goal review](docs/FPlusPlus_General_Language_Review.md)　·　[M5 benchmark explorer](docs/measurements.html)　·　[12 tradeoffs on M5](benchmarks/results/tradeoffs/explorer.html)　·　[Device timeline](benchmarks/results/ai/heterogeneous/wide/trace/index.html)**

45 criteria met their stated test scope and 3 remain partial. The M5 passed [38 test groups](compiler/fxx/results/v14/acceptance.log). Other hosts used emulation or translation. Hardware validation on NVIDIA, persistent publisher identity and independent review remain open. This is a local preview. The public release link above and historical measurements still refer to 1.3.

**Upgrading from 1.3**　Preview 12 separates tools by content when sharing a build directory. Use [the updated CLI](CLI.md) for cached syntax checks, module reuse and tool locations. The [reproducibility tests](docs/reproducible.zh-TW.md) compare entire executable files across independent build roots.

## Run an example

On macOS with zsh and GNU Fortran, run these commands from the extracted source directory. The [program](examples/observations.fplus) reads four [JSON observations](examples/observations.json), counts station names in Chinese, calculates channel averages of 4, 8 and 12, and prints exact integer identifiers above 2⁵³.

```sh
./fpp run examples/observations.fplus --cpu --deny-unsafe -- examples/observations.json
./fpp self verify
```

The [M5 walkthrough](FPlusPlus-Preview.command) adds dynamic CSV input, a coefficient check, a matrix product and an optional fused implementation on supported SME systems. With Python 3.12 or newer, run `python3 -B tools/report/verify.py` to audit the recorded results offline without fetching weights or training models. The [Windows guide](compiler/fxx/tools/windows/README.md) covers native toolchains.

| Topic | Documentation and examples |
|---|---|
| Language | [Syntax](compiler/fxx/LANGUAGE.md) · [Generic functions](compiler/fxx/LANGUAGE.md#typed-functions-checked-propagation-and-modules) · [Exact i64 loops](compiler/fxx/tests/v14/range64.fplus) · [JSON parser](compiler/fxx/stdlib/json.fplus) · [JSON round trip](examples/json_roundtrip.fplus) |
| Tooling | [Self-hosting subset](compiler/fxx/tools/bootstrap/README.md) · [Developer tools](docs/toolchain.md) · [Offline packages](examples/local_packages/README.md) · [Two-package Libxc project](examples/libxc_package/README.md) |
| Computing | [Eight scientific tests](benchmarks/scientific/README.md) · [Trial results](benchmarks/results/scientific/series2) · [Matrix experiments](benchmarks/matrix/README.md) · [Science example](examples/science/README.md) · [XOR](benchmarks/xor/README.md) |
| AI | [Packed tensors and reverse mode](docs/ai.zh-TW.md) · [Qwen3](examples/qwen/README.md) · [MNIST](examples/vision/README.md) · [Scheduling and energy](examples/heterogeneous/README.md) · [M5 records](benchmarks/results/ai) · [PTX](examples/cuda/README.md) · [NVIDIA host verification](examples/cuda/vision/README.md) |
| Systems | [Memory and concurrency](docs/runtime.md) · [Threaded scanner](examples/workers/README.md) · [HTTP and TLS](examples/server/README.md) · [C and C++](examples/interop/README.md) · [Tensor ABI](examples/interop/use_tensor.fplus) · [WebAssembly](examples/waves/README.md) |
| Performance | [C++ and Rust](benchmarks/language/README.md) · [Go and Rust services](benchmarks/service/README.md) · [24 paired programming tasks](benchmarks/development/README.md) · [Large builds](benchmarks/scale/README.md) |
| Deployment | [Platform matrix](docs/platforms.zh-TW.md) · [Local CI](ci/README.md) · [Release verification](tools/release/README.md) · [Compatibility](docs/compatibility.md) |

## Fixed-shape example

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

[Language and limits](compiler/fxx/LANGUAGE.md) · [CLI and installation](CLI.md) · [Fortran compiler source](compiler/fxx/src) · [38 preview suites passed on M5](VALIDATION.md)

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
