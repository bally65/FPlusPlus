> **1.4 development preview** · See the [current syntax and limits](compiler/fxx/LANGUAGE.md) and [new benchmark](benchmarks/language/README.md). The material below documents 1.3.

[1.4 project tools and build modes](docs/toolchain.md)

## Experimental M1 checks

```sh
./fpp --features
./fpp run conformance/m1/feedback/hydrogen.fplus --std=m1 -- 400
./fpp check conformance/m1/borrow/valid.fplus --borrow-check
./fpp build examples/science/hydrogen_dense.fplus --cpu --std=m1 --cache -o hydrogen
./fpp opencl examples/cuda/vision/layer1.fplus --deny-unsafe -o layer1.cl
```

See the [M1 profile](spec/m1/LANGUAGE.md), [device boundary](examples/opencl/README.md) and [test driver](conformance/m1/verify.py). The default remains 1.4 preview. The M1 milestone is independent of Apple's chip names.

Apple Silicon with GNU Fortran uses a verified three-worker build on a compiler cache miss. Set `FPP_FRONT_JOBS=1` for the serial path, `3` for a GNU parallel build, or `auto` for the default. This is independent of `--jobs` for application modules. An instrumented front end (`FPP_FRONT_CHECKS=1`) uses its original checked build. The worker count is part of the compiler cache key. Use an owner-controlled cache directory.

## Verified host tools and cached checks

The [tool guide](docs/cache.zh-TW.md) explains a shared-directory upgrade issue corrected in preview 12. The earlier compiler could reuse a tool from 1.3 when its timestamp was more recent. The current driver verifies inputs and executable bytes separately. Each F++ invocation rechecks language rules, imports and the selected native boundary. `check --cache` can reuse a previous silent Fortran syntax check for identical generated text and compiler identity.

```sh
./fpp compiler-path
./fpp check examples/observations.fplus --cache --deny-unsafe --stats
./fpp check examples/observations.fplus --cache --deny-unsafe --stats
```

## Standalone scalar compiler and evidence checks

```sh
work=$(mktemp -d)
./fpp self verify
./fpp self kit "$work/kit"
./fpp self check compiler/fxx/tools/bootstrap/summary.fplus
./fpp self build compiler/fxx/tools/bootstrap/summary.fplus -o "$work/summary"
printf '1\n2\n3\n4\n5\n' > "$work/values.txt"
"$work/summary" "$work/values.txt"
python3 -B tools/report/verify.py
```

The [standalone kit](compiler/fxx/tools/bootstrap/KIT.md) requires ordinary shell tools, zsh and GNU Fortran. `./fpp migrate SOURCE -o NEW --self` uses it to build the migration program, then validates the result with the full compiler. Add `--preserve-1.3` to preserve the older rounding. `./fpp check SOURCE --deny-unsafe` rejects explicit native interfaces. The offline audit uses measurements bundled in the source tree. It does not retrain models, execute device tests or upload files.

# Project tools

[Home](README.md) · [繁體中文](CLI.zh-TW.md) · [Language guide](GUIDE.md)

Start in the checkout or extracted release. Run `./fpp doctor` to compile and execute a small CPU program. The front end is built locally on first use, so keep the directory writable. Use only projects you trust. Tests and programs can read and write local files.

## First project

```sh
./fpp --version
./fpp doctor
./fpp init demo
cd demo
../fpp run
../fpp run -- 5
../fpp check
../fpp test
../fpp build
./build/main 6
```

The two runs print 9 and 25. The executable prints 36. `init` creates `main.fplus`, `mathlib.fplus` and `test_main.fplus`. It refuses to replace existing files or symlinks. Run `fpp init` inside an empty directory to create the files in place.

## Optional local installation

Return to the checkout root first. Choose a writable prefix. The installer copies the launcher, sources, library, examples and notices, then validates the installed CPU compiler. It leaves shell profiles untouched.

```sh
PREFIX="$PWD/.tools"
./install.sh --prefix "$PREFIX"
export PATH="$PREFIX/bin:$PATH"
fpp doctor
fpp test demo
```

The launcher is `$PREFIX/bin/fpp`. The files are under `$PREFIX/lib/fplusplus`. Use `./uninstall.sh --prefix "$PREFIX"` from the checkout to remove this installation. The uninstaller checks the file inventory and launcher link first. Back up local changes and restore modified files before removal. Shared directories and compiled projects are preserved.

## Command reference

| Command | Effect |
| --- | --- |
| `fpp run`, `fpp check` | Use `main.fplus` in the current project. Arguments after `--` go to the program, including negative numbers. |
| `fpp run demo/main.fplus --cpu -- 4` | Compile an explicit source file for CPU and pass the value 4. |
| `fpp build` | Write `build/main` in project mode. Use `-o app` to choose a path. Single-file builds default to the source stem. |
| `fpp test demo` | Run CPU tests matching `test_*.fplus` or `*_test.fplus` in the project root and the `tests` subtree. All discovered tests run. Failure or an empty suite gives a nonzero exit status. |
| `fpp test demo/test_main.fplus` | Run a single test in its parent directory. Multi-file tests run from the project root. |
| `fpp repl` | Open the [interactive CPU session](GUIDE.md). |
| `fpp --help` | List project, code generation and accelerator options. |

## Optional backends

The exit status of `doctor` measures the CPU test. Detection of optional tools only confirms availability. Use [device tests](VALIDATION.md) to exercise them.

* Install Flang and LLVM for `--llvm` and object generation. Put `flang` on PATH. `LLVM_BIN` selects the directory containing `opt` and `llc`. The current optimization script targets arm64 macOS 27.2.
* Metal requires the Xcode Metal toolchain. Use `METAL_BIN` to select it. Keep any generated `.metallib` beside its executable.
* Hybrid and adaptive builds use the [F++ projection exporter](compiler/fxx/src/tri/pack.fplus), Xcode's Core ML compiler and a small Objective-C plan inspector. Python packages are still used by independent reference experiments. See the [M5 instructions](benchmarks/README.md).
* To reproduce installation and removal tests with spaces and non-ASCII paths, run `./compiler/fxx/tests/v13/cli/test.sh`.
