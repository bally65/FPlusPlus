# F++ project tools

[中文編輯指南](editor.zh-TW.md) · [Offline package example](../examples/local_packages/README.md) · [Compiler in F++](../compiler/fxx/tools/bootstrap/README.md) · [Large builds](../benchmarks/scale/README.md)

## Get a project running

From an extracted source tree run `./fpp doctor`. All examples below use the local launcher. Replace `./fpp` by `fpp` after installing with `./install.sh --prefix DIR`.

```sh
./fpp run examples/inspect.fplus -- 5
./fpp debug examples/inspect.fplus --break 3 -- 5
```

At the prompt enter `locals`, `clear`, `next`, `step`, `bt`, `finish`, `p smaller` and `continue`. The suspended frame shows the recursive result 24 before returning 120. `--focus inspect.fplus:6` limits instrumentation to one executable source line. With this option, stepping only sees selected stops. It keeps the size of generated code manageable in large functions with many locals. `--debug` alone enables GNU runtime checks.

```sh
out=$(mktemp -d)
./fpp profile examples/inspect.fplus --memory -o "$out/rows.tsv" -- 5
cat "$out/rows.tsv"
```

The profile contains per-line hit counts and elapsed time excluding instrumented callees. Memory is a process high-water mark sampled at instrumentation boundaries. A row cannot identify which object allocated the memory. A sample can be zero for operations shorter than the timer resolution. The interactive debugger and profiler target single-threaded CPU programs. Release builds do not insert these probes.

## Use a local registry

```sh
demo=$(mktemp -d)
cp -R examples/local_packages/app "$demo/project"
./fpp pack examples/local_packages/geometry --registry "$demo/catalog"
./fpp pack examples/local_packages/units --registry "$demo/catalog"
./fpp vendor "$demo/project" --registry "$demo/catalog"
mv "$demo/catalog" "$demo/offline"
./fpp verify "$demo/project"
./fpp run "$demo/project/main.fplus" --locked --offline
```

The sample already includes its lockfile. When creating a project, use `./fpp lock PROJECT --registry CATALOG` before disconnecting. Pass `--update` for an explicit re-resolution. `vendor` restores the pinned content without upgrading. Carry `fpp.pkg`, `fpp.lock` and `.fpp/store` with the program sources. Both `--locked` and `--offline` select the local, verified resolution path. The registry stores immutable packages in a directory. Packages contain only a manifest, license and named F++ modules. Trust the lockfile and review native dependencies before running code.

## Decide how much to rebuild

```sh
dir=$(mktemp -d)
./fpp build examples/inspect.fplus --incremental --jobs 4 --stats -o "$dir/program"
./fpp build examples/inspect.fplus --incremental --cache --stats -o "$dir/cached"
./fpp build examples/inspect.fplus --incremental --cache --stats -o "$dir/again"
cmp "$dir/cached" "$dir/again"
```

| Options | Work at a hit | Work at a miss |
|---|---|---|
| `--cache` | Parse, type-check, emit, verify the executable | Rebuild the executable |
| `--incremental` | Parse, type-check, emit and verify all cached units | Compile changed units, link if needed |
| `--incremental --cache` | Verify local inputs, toolchain identity, compiler settings, package contents and executable | Parse the input snapshot and reuse unchanged units |
| `--lto` | Same unit cache rules with different flags | Run link-time optimization at the final link |

With `--incremental` or `--lto`, `--jobs N` sets the maximum number of simultaneous native compilers from 1 through 64. Build the shared interface first. Then compile independent submodules in a private directory. The linker always receives a deterministic list of objects. Increasing the worker count also increases memory pressure. A changed interface invalidates all client units.

The optional whole-project cache considers local sibling `.fplus` files, including new names that shadow a library, and the standard library and runtime inputs. It falls back to ordinary translation for custom module roots, editor overlays, symbolic links, instrumentation and external link inputs. A cache hit does not rerun the parser. It still executes a `run` command with its current arguments and data files. Set `FPLUS_BUILD_DIR` to an owner-controlled directory. Content hashes detect accidental corruption, and anyone who can replace both code and its hashes can change the result.

## Share build directories across versions

Starting in preview 12, `FPLUS_BUILD_DIR/tools-v2` holds separate compiler, package tool, REPL and language server entries. The launcher checks the hash of each executable and rechecks a cold build under a per-entry lock provided by `zsh/system`. Older flat files are left untouched. Use `./fpp compiler-path`, `./fpp compiler-path fpp-package` or `./fpp compiler-path repl` to locate the active tool. Before preview 12, a newer file timestamp could select a 1.3 compiler in a shared custom directory. Use separate directories for those versions.

Set `FPP_FRONT_CHECKS=1` for a checked GNU compiler build. When using a wrapper whose underlying toolchain changes independently of the wrapper executable, change `FPP_TOOL_SALT` or choose a new cache. The checks cover specific inputs and do not traverse the entire SDK. Both the cache and the selected toolchain must be trusted.

`check --cache` checks the F++ program every time. It can reuse a silent syntax-only result from GNU Fortran on the exact same translation. `--stats` reports syntax hits and misses. Separate compilation batches module lookups starting at ten translation units. `FPP_BATCH_UNITS=0` selects individual checks. `1` enables grouped reads and `auto` restores the default. [Regression records](../compiler/fxx/results/quality/upgrade) · [Detailed cache guide](cache.zh-TW.md)

## Connect a language client

Run `./fpp lsp --build-only` once to prepare the server. Set the client's command to the absolute path of `fpp`, arguments to `["lsp","--stdio"]`, its working directory to the project root, file pattern to `*.fplus` and synchronization to full text. Use `--root DIR` to override the project directory. Locations use UTF-16 code units. The [server](../compiler/fxx/tools/lsp/main.fplus) supports diagnostics, hover, completion, definition, references, document and workspace symbols, and rename previews. Navigation is limited to open buffers. Inspect the edits and run project tests before accepting a cross-file rename.

## Rebuild the subset compiler

```sh
work=$(mktemp -d)
./fpp bootstrap --keep "$work/generations"
"$work/generations/stage3" "$work/generations/seed.fplus" "$work/check.f90"
cmp "$work/check.f90" "$work/generations/third.f90"
```

The [scanner](../compiler/fxx/tools/bootstrap/scanner.fplus) and [seed](../compiler/fxx/tools/bootstrap/seed.fplus) implement the standalone scalar front end in F++. This path checks the production compiler against three generations of generated Fortran. Each one must match the supplied starter source exactly. A second path, `./fpp self verify`, starts from that portable source and GNU Fortran alone. The [standalone guide](../compiler/fxx/tools/bootstrap/KIT.md) explains supported syntax and how to use the kit apart from the main toolchain.
