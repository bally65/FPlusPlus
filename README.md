[![F++ 1.4 · An Apple M5 CPU sample during GPU and ANE hardware overlap in run 1, batch 3](assets/preview14.svg)](docs/cloud.md)

<div align="center">

**English** · [繁體中文](README.zh-TW.md)　 | 　[Get the 1.4 preview](https://github.com/bally65/FPlusPlus/releases/tag/v1.4.0-preview.12) · [Guide](GUIDE.md) · [M5 results](benchmarks/verification12.md) · [Cloud validation](docs/cloud.md) · [MIT](LICENSE)

</div>

# F++ 1.4 preview

Write numerical programs with indentation, functions and `@`. F++ infers tensor shapes and precision and compiles to native code. The [compiler, LLVM IR generator](compiler/fxx/src) and device scheduler use Fortran. A separate [scalar compiler](compiler/fxx/tools/bootstrap/README.md) written in F++ can rebuild itself.

```python
def energy(x):
    return sum(x ** 2)

a = [[1, 2, 3], [4, 5, 6]]
b = [[1, 2], [3, 4], [5, 6]]
print(a @ b)
print(energy(a))
print(energy([3, 4]))
```

This [example](compiler/fxx/samples/quick.fplus) prints the matrix rows `22 28` and `49 64`, followed by the sums of squares `91` and `25`.

**[Historical 1.4 cloud-test source](https://github.com/bally65/FPlusPlus/archive/1a59f2197210691ce689554ce4e6864a8e873607.zip) · [Original full bundle](https://github.com/bally65/FPlusPlus/releases/download/v1.4.0-preview.12/FPlusPlus-1.4.0-preview12-bundle.zip)**　Open `START-HERE.md` inside the full bundle. It preserves the original Preview 12 measurements. The main branch adds a GNU Fortran 13 CUDA portability fix and subsequent cloud validation. This is a prerelease.

## Experimental M1 on main

[Native tools and self-hosting](docs/native-tools.md) · The scalar compiler can package both WebAssembly kernels into the wave lab. F++ now generates Core ML projections and the review dashboard. The complete tensor compiler still uses Fortran.

**Run the same numerical program, inspect the generated Fortran, and keep bounds and overflow checks.** M1 is a language milestone. The default CLI remains compatible with the 1.4 preview. Use the [current source](https://github.com/bally65/FPlusPlus/archive/refs/heads/main.zip) for these additions. [M1 measurements and limits](docs/m1.md) · [Specification](spec/m1/LANGUAGE.md) · [Tests](conformance/m1/README.md)

```sh
./fpp --features
./fpp run conformance/m1/feedback/hydrogen.fplus --std=m1 -- 400
./fpp check conformance/m1/borrow/valid.fplus --borrow-check
```

| What changed | Reproduced measurement | Scope |
|---|---|---|
| Fixed shifts and conditional increments | [GNU 0.518 → 0.141 s, C 0.146 s](benchmarks/results/m1/scalar3/times.json) | Apple M5, 50 million Monte Carlo samples, 15 paired rounds |
| Checked i32 matrix loops | [2.76–11.72× kernel speed](benchmarks/results/m1/README.md) vs Rattle | Three paired Linux hosts. Complete processes ran 1.00–5.68× as fast and F++ used 1.17–1.97× peak RSS |
| Small M5 batches | [4.04–4.09× from reusing one F++ process](benchmarks/m1_batch/README.md) | Sixteen 128-square products compared with sixteen launches of the same executable |
| Native memory | [37 negative programs and 1,546 interval decisions](conformance/m1/borrow/README.md) | Checked Buffer, View and MatrixStorage profile |
| Synthetic FP32 classification | [63,018,000 matching values](docs/results/m1/t4-energy.json) | NVIDIA T4, including the hidden layers. No model accuracy claim |

[![Three checked integer benchmark rounds with kernel, whole-process and memory ratios](assets/m1-matrix.svg)](benchmarks/results/m1/README.md)

The [earlier measurement](benchmarks/matrix_i32/README.md) favored Rattle in all eight matched cases. The improvement comes from packed i32 storage, checked loop specialization and independent column blocking. The new result is limited to these source programs and inputs.

## Earlier Apple M5 measurements

Apple M5 with 32 GiB of memory. Ratios above 1.00× favor F++. The [protocol](benchmarks/verification12.md) explains reference selection, tolerances and how to repeat the runs.

| Workload | GNU | LLVM | Reference |
|---|---:|---:|---|
| [9 native kernels](benchmarks/results/language/series12/strongest.csv) | 1.010× | 1.019× | Fastest qualifying C++ or Rust implementation per case |
| [5 scientific groups](benchmarks/results/scientific/series12/verification.json) | 1.045× | 1.019× | Matched scientific implementations |
| [MNIST training steps](benchmarks/results/ai/vision12/summary.csv) | 1.451× | 1.312× | Fastest tested PyTorch. Both F++ paths reached 97.89% median test accuracy |

The [Qwen3 BF16 path](benchmarks/results/ai/qwen12/summary.csv) shares MLX and matched all 180 token sequences. Relative to MLX, prompt processing reached 1.1007× and decoding 1.0026×. The native mixed-precision path matched 80 of 180. Scientific solvers reached 0.823× and 0.795×. These results do not demonstrate a general 2× speedup.

## Hardware and verification

- **Apple M5** passed [38 suites](docs/results/m5-1a59f21.json). The [wide model trace](benchmarks/results/ai/heterogeneous/wide/trace/cpu_summary.csv) captured CPU work inside the overlap of GPU and ANE execution in 672 batches. The header shows one such batch.
- **Windows, Linux and macOS** passed [all six hosted jobs](https://github.com/bally65/FPlusPlus/actions/runs/50451870171). Each OS ran CPU builds, execution checks and scalar bootstrapping on x86-64 and ARM64.
- **NVIDIA Tesla T4** matched [7,780,000 FP32 values bit for bit](docs/cloud.md) over ten trials on 1,000 synthetic inputs. A separate 30-pair test measured 9.12× median speedup from retaining the primary context across ten calls. [Run in a dedicated Colab GPU runtime](https://colab.research.google.com/github/bally65/FPlusPlus/blob/dd8973a05565a2871593d03384160dc36ba2bb6e/ci/accelerator/FPlusPlus_CUDA.ipynb). The notebook releases the runtime on success or failure.
- **Release checks** include [GitHub attestations](https://github.com/bally65/FPlusPlus/actions/runs/50449564463) for verification of ten downloads and the source SPDX inventory. [47 of 48 criteria](docs/acceptance.tsv) meet their tested scope. Independent review and external adoption remain open.


**Numerical accuracy** · [The Rattle rounding experiment](benchmarks/rounding/README.md) checks 31 hard cases and additional inputs against MPFR. The optional F++/Fortran example matched 658,463 function-input pairs per backend. This is a finite test.

**[Register](docs/acceptance.tsv) · [Detailed review in Chinese](docs/FPlusPlus_General_Language_Review.md) · [Spectral research](research/spectra/README.md)**　After downloading, open the [interactive checklist](docs/checklist.html), [M5 explorer](docs/measurements.html) and [device timeline](benchmarks/results/ai/heterogeneous/wide/trace/index.html) locally.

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
| `fpp ptx` | [NVIDIA PTX](examples/cuda/README.md) for explicit targets. Device tests cover a fixed three-layer classifier. |
| `fpp object` | A C ABI kernel for a host program. Try the [spacing-ratio kernel](research/spectra/native/gap.fplus). |
| `fpp adaptive` | For supported fixed-matrix products, time CPU, Metal and Core ML partitions, check the outputs, and reuse the chosen schedule. Core ML decides device placement. |

[Language and limits](compiler/fxx/LANGUAGE.md) · [CLI and installation](CLI.md) · [Fortran compiler source](compiler/fxx/src) · [38 preview suites passed on M5](VALIDATION.md)

## Historical 1.3 results · Fixed matrices on M5

Median milliseconds per matrix product, measured after warm-up. Each cell shows **run A / run B**. The ratio compares a four-thread CPU implementation in Clang++ with F++ adaptive execution, which can use multiple devices. A ratio above 1 means F++ took less time.

| M × K × N | F++ adaptive | C++ CPU × 4 | Accelerate | CPU time ÷ F++ |
| --- | ---: | ---: | ---: | ---: |
| 1024 × 1024 × 1024 | 3.752 / 4.268 | 8.006 / 8.003 | 1.098 / 1.096 | **2.13× / 1.88×** |
| 512 × 512 × 512 | 1.289 / 1.268 | 1.058 / 1.056 | 0.173 / 0.173 | 0.82× / 0.83× |
| 768 × 512 × 1024 | 3.036 / 3.173 | 3.099 / 3.097 | 0.475 / 0.477 | 1.02× / 0.98× |
| 1024 × 512 × 2048¹ | 1.999 / 1.943 | 8.263 / 8.264 | 1.119 / 1.120 | 4.13× / 4.25× |

¹ Restricted quarter-step values. The first three rows use general FP32 inputs. **All 528,482,304 adaptive outputs** matched the ordered CPU reference bit for bit across both runs. Accelerate was fastest in all four cases and showed bit differences in the first three. C++ was faster for the small square. These measurements cover one Mac and four workloads.

[Method, same-schedule C++ comparison and cache timings →](benchmarks/README.md) · [Raw CSV](benchmarks/results) · [Recompute the table](benchmarks/summarize.fplus)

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

**Standalone source distribution** · Derived from [fgpu](https://github.com/bally65/fgpu). Everything needed from that project is included. [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md). [Regenerate the M5 trace](assets/preview.py) · [Regenerate the spectra](assets/plots.py).
