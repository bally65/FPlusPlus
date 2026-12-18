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
* For adaptive execution, point `CORE_PY` at a Python executable with coremltools and NumPy. See the [M5 instructions](benchmarks/README.md).
* To reproduce installation and removal tests with spaces and non-ASCII paths, run `./compiler/fxx/tests/v13/cli/test.sh`.
