## 1.4 preview validation

[38 M5 suites](compiler/fxx/results/v14/acceptance.log) cover 31 base groups and seven additional M5 groups. The [48-goal review](docs/FPlusPlus_General_Language_Review.md) lists the scope. Full model comparisons, hardware traces and long-running stress tests run separately.

> **1.4 development preview** · See the [current syntax and limits](compiler/fxx/LANGUAGE.md) and [new benchmark](benchmarks/language/README.md). The material below documents 1.3.

# F++ 1.3.0 validation

[Home](README.md) · [繁體中文](VALIDATION.zh-TW.md) · [M5 report](benchmarks/README.md)

The standalone release was tested on Apple M5, 32 GiB, macOS 27.2.1. [All 11 suites passed](benchmarks/results/acceptance.log). Run `./test.sh` for six CPU suites or `./test.sh --m5` for all eleven. The latter requires Xcode and the [optional tools](CLI.md). Logs are written under `compiler/fxx/build/`. The launcher reports their exact directory.

| Suites | Scope |
| --- | --- |
| Compiler, templates | Compiler examples, diagnostics, legacy template selection, precision and width |
| Control, math | Branches, runtime loops, bounds, modules, CSV, REPL, 67 numerical checks, 21 module outputs, negative cases and device comparisons |
| CLI, project | Install and uninstall guards, paths with spaces and Chinese characters, test discovery and the regression example |
| Vector, reductions, Metal | Tail processing, FP32 and FP64, ordered accumulations, bounds and GPU results |
| Cache, adaptive | Plan validation, corruption, dispatch, forced partitions, batch and single runs |

[Matrix products](benchmarks/README.md) use a bitwise reference. [Math tests](compiler/fxx/MATH.md) use tolerances. Passing Core ML checks does not identify the executing hardware. The [spectral experiment](research/spectra/README.md) has a separate numerical verification script.

Detailed [archived logs](compiler/fxx/results/v13) are from the previous 1.3 integration. Earlier releases retain their own benchmark records. Check extracted files with `shasum -a 256 -c MANIFEST.sha256`. Checksums detect changes and do not authenticate the publisher.
