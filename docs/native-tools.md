# F++ tools that build with F++

[繁體中文](native-tools.zh-TW.md) · [M1 scope](m1.md) · [Standalone kit](../compiler/fxx/tools/bootstrap/KIT.md) · [Contract tests](../conformance/m1/native/verify.sh)

Use a checkout of the default branch. The published 1.4 preview archives predate this experiment. The full compiler and native code generator use Fortran. GNU Fortran also builds the machine-code stages of the independent scalar compiler.

## Try the tools

Run from the project root. The numerical summaries and both reports read the included records.

```sh
./fpp run benchmarks/summarize.fplus --std=m1 --cpu --deny-unsafe
tools/report/build.sh --check
./fpp run tools/report/m1_chart.fplus --std=m1 --cpu --deny-unsafe
tools/report/core.sh
tools/report/core.sh --self
conformance/m1/native/verify.sh cpu
conformance/m1/native/reports.sh cpu
```

| Task | Implementation | Observable check |
|---|---|---|
| Read paired M5 runs | [Summary](../benchmarks/summarize.fplus) | Two original stdout digests. Missing or repeated rounds fail. |
| Analyze native timings | [Language](../benchmarks/language/summarize.fplus), [matrix](../benchmarks/matrix/summarize.fplus), [XOR](../benchmarks/xor/summarize.fplus) | Reproduce ten language datasets, two matrix datasets and three XOR datasets. |
| Build the 48-entry review | [Page generator](../tools/report/build.fplus) | The wrapper checks links before publishing. `--check` compares bytes. |
| Draw the matrix chart | [SVG writer](../tools/report/m1_chart.fplus) | Recreate 24 matched points from three hosts. The offline audit also checks the recorded intervals. |
| Package a browser demo | [Wave lab](../examples/waves/embed.fplus) | The same F++ source can run on the daily compiler or the standalone seed. |
| Package an Apple projection | [Core ML writer](../compiler/fxx/src/tri/pack.fplus) | Check the FP16 payload, model plan and every output against a previous checkout on Apple Silicon. |

A general-purpose development installation still needs the [toolchains](../CLI.md) for its selected targets. Independent comparison programs, historical experiments and some tests use Python. Old inputs used for authenticated replay live under [preview12](../benchmarks/results/preview12/README.md). They are data, never a fallback for running the new tools.

## How far the compiler builds itself

The [compiler in F++](../compiler/fxx/tools/bootstrap/seed.fplus) reads its own source as bytes, locates line feeds, then validates UTF-8 for complete lines. A byte offset cannot split a multibyte character at an ASCII line feed. The resulting source is checked against the supplied [stage 0](../compiler/fxx/tools/bootstrap/stage0.f90). Each translation in the standalone flow runs with an empty tool search path. To verify this locally and package the same page through both routes, install the [Wasm tools](../examples/waves/README.md) and run

```sh
./fpp self verify
./fpp bootstrap
examples/waves/build.sh --self wave-from-seed.html
examples/waves/build.sh wave-from-full.html
cmp wave-from-seed.html wave-from-full.html
```

Both builds use the full compiler to generate the scalar and SIMD WebAssembly kernels. The seed compiles the application that packages the page. Its supported language remains the scalar and byte subset. Full tensors, modules with transitive imports, native interfaces and device lowering still use the daily compiler.

## Data and device boundaries

* `byte_chr(n)` produces one raw byte for an integral value from 0 through 255. `base64_encode(b)` uses the standard alphabet with padding and no line breaks. Both are available in M1 programs and the standalone compiler.
* `format_fixed(x,d)` formats a finite real with 0 to 18 places, a decimal point when needed and nearest rounding. It is part of the full M1 compiler. Binary64 inputs should be explicit.
* `format_shortest(x)` produces a shortest decimal that returns the same bits at the original real precision. `format_general(x,d)` rounds to 1 through 17 significant digits. Both preserve negative zero and reject non-finite inputs. The [integer conversion routine](../compiler/fxx/src/runtime/shortest.inc) compares the two exact rounding boundaries. [18,416 cases](../conformance/m1/native/decimal.fplus) cover both signs of every finite exponent.
* [Delimited files](../compiler/fxx/stdlib/delimited.fplus) require a unique header and a rectangular body, with quoted separators, escaped quotes and multiline values. [Wire helpers](../compiler/fxx/stdlib/wire.fplus) cover unsigned fields representable in i64. They support the fixed projection model, a subset of [Apple's model format](https://apple.github.io/coremltools/mlmodel/index.html).
* The Apple path uses the same snapshot for model export and inference. It preserves the original eligibility rules for FP16. A small [Objective-C component](../compiler/fxx/src/tri/plan.m) calls the public [MLComputePlan API](https://developer.apple.com/documentation/coreml/mlcomputeplan). A device preference alone provides no hardware timing. An actual trace is needed to establish overlap. To compare the two builders, run `conformance/m1/native/apple.sh /path/to/previous/checkout` with the old builder's Python environment available as `CORE_PY`. The native build sets `CORE_PY=/no-python`.

## Apple M5

The [report measurements](../benchmarks/results/native/reports.md) cover six prebuilt tools. Building each tool once has a separate cost.

[M5 timing tables and raw observations](../benchmarks/results/native/README.md) separate program builds, process launch and repeated inference. The final two matrix sizes produced identical FP16 weights and executable MIL instructions. All 2,013,265,920 checked FP32 words matched. Median paired steady-call ratios ranged from 0.9963× to 1.0034×. The initial cold execution test had a 3.5% slowdown, including launch, tuning and verification.

## What the percentages measure

[Core accounting](../tools/report/core.fplus) includes every tracked byte under `compiler/fxx/src/` and the entry file `compiler/fxx/fxx.f90`. This includes C interfaces, shell, Objective-C, F++ and non-code files. A separate [Linguist configuration](../.gitattributes) describes the actual source language of ambiguous includes. The GitHub sidebar counts the repository on its own terms. The `.fplus` extension is deliberately separate from Fortran. The earlier [baseline](https://github.com/bally65/FPlusPlus/tree/de34483591ed230c8d0744715021cc51b5f1f366) contained 605,183 Fortran bytes out of 717,613 under this definition.
