# F++ for Windows on x86-64 and ARM64

The [Fortran launcher](native.f90) locates the adjacent compiler, runtime and standard library. It starts child programs with [CreateProcessA](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessa). Each output must be a new file. Use short ASCII paths for the preview. F++ source text may contain Unicode. Keep the contents of `F++ local` together.

## Build directly from the sources on Windows

From a trusted installation of GNU Fortran for UCRT64 or Flang for CLANGARM64 with the corresponding libraries and linker on PATH, open `cmd.exe` in the extracted source directory. Use one of the following commands. Each output path must be new. They may contain spaces. This preview still uses short ASCII file paths.

```bat
compiler\fxx\tools\windows\build-host.cmd "F++ local"
compiler\fxx\tools\windows\build-host.cmd "F++ arm64" --flang
```

The [source build](build-host.cmd) compiles the tree, parser, lowering, LLVM and main units, then the Windows CPU launcher. The resulting directory also contains `runtime`, `stdlib`, `LICENSE` and notices. The build refuses to replace an existing directory. A failure leaves intermediate files available for diagnosis. [GNU result](../../results/platform/source-windows-x86_64.log) · [Flang result](../../results/platform/source-windows-aarch64.log)

For a full test starting **without a prebuilt F++ compiler or example binaries**, use one of these commands with a fresh output directory. This [Windows validation](../../../../ci/windows.cmd) includes the source build, compilation and execution of ten programs, input rejection, self-compilation and comparison of the generated Fortran.

```bat
ci\windows.cmd "F++ checked"
ci\windows.cmd "F++ checked arm64" --flang
```

See the [x86-64 log](../../results/platform/ci-windows-x86_64.log) and [ARM64 log](../../results/platform/ci-windows-aarch64.log). Both ran on Wine inside Linux guests. A legacy console code page can display incorrect glyphs even when the UTF-8 file is correct. The new [F++ checker](../../tests/platform/inspect_observations.fplus) reads the redirected observation file to verify both Chinese names, counts, channel means, reversed values and exact integer IDs. Open `checks\observations.txt` in a UTF-8 editor. The test makes no changes to the system code page.

## Cross-build the two targets

Run the following scripts from the source root on a POSIX machine with zsh, a native F++ toolchain and the specified cross compilers. Each script creates nine sample programs, native translations for comparison and a PE manifest. The x86-64 target uses [MinGW-w64 with GNU Fortran](https://formulae.brew.sh/formula/mingw-w64). Set `FC_WINDOWS` to its full executable path for a custom installation.

```sh
dir=$(mktemp -d)
compiler/fxx/tests/platform/native_windows.sh "$dir/x64"
```

The ARM64 target uses a local Flang with the AArch64 target, LLD and an unpacked MSYS2 CLANGARM64 prefix. Provide its `lib` directory with the CRT startup objects, Fortran runtime, libc++, libc++abi, libunwind, winpthreads, compiler-rt, MinGW-w64 and Windows import libraries. `WIN_ARM_FC` selects the cross compiler, `WIN_ARM_LLD` accepts lld or rust-lld and `WIN_ARM_BUILTINS` can override the path to `libclang_rt.builtins-aarch64.a`. The defaults use LLVM 23.

```sh
export WIN_ARM_SYSROOT=/path/to/clangarm64
compiler/fxx/tests/platform/native_arm64.sh "$dir/arm64"
```

The [two sample builds](../../tests/platform/windows_samples.zsh) do not bundle an external compiler. For a local Windows build, install [GNU Fortran on UCRT64](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-gcc-fortran) or [Flang on CLANGARM64](https://packages.msys2.org/packages/mingw-w64-clang-aarch64-flang) and keep the corresponding tools and runtime on a trusted PATH.

## Verify a Windows folder

In a new copy of the generated folder, run `windows-ci.cmd` for GNU or `windows-ci.cmd --flang` for ARM64 Flang. The command requires a working compiler provider on PATH. It creates `local-check` and refuses to reuse an old directory. The [native command script](../../tests/platform/windows-ci.cmd) checks all nine CPU programs, rejects invalid inputs and calls the [Fortran file comparator](../../tests/platform/compare.f90) with positive and negative controls. [x86-64 result](../../results/platform/seed-windows-x86_64.log) · [ARM64 result](../../results/platform/seed-windows-aarch64.log)

## Use the launcher

Run in the chosen output folder. Only use the ARM64 variant of the build command if using Flang. The example prints `55` for the tenth Fibonacci number.

```bat
"F++ local\fpp.exe" --version
"F++ local\fpp.exe" check project\main.fplus --deny-unsafe
"F++ local\fpp.exe" emit project\main.fplus -o output.f90
"F++ local\fpp.exe" build project\main.fplus --deny-unsafe -o application.exe
application.exe 10
```

```bat
"F++ local\fpp.exe" build project\main.fplus --flang --deny-unsafe -o application-arm.exe
application-arm.exe 10
```

- `check` runs the F++ front end. It warns about uninstantiated, untyped templates. The POSIX CLI also runs a separate template audit and Fortran syntax check.
- `emit` produces standalone CPU Fortran. `build` additionally invokes `gfortran.exe` or `flang.exe`. Package commands, POSIX services, device backends and developer tools use other launchers.
- The [Wine test](../../tests/platform/wine_host.sh) compares all nine translations to host output after CRLF normalization, checks three rejection paths and runs PE applications. If a native Fortran provider is supplied in `tools/bin` the test also requests an end-to-end build through the Windows launcher.
- Both [Windows Server 2025 x86-64 and Windows 11 ARM64](../../../../docs/cloud.md) now pass the CPU suite on hosted Windows. The earlier [local checks](../../../../docs/platforms.zh-TW.md) used Wine. System-wide installation, all Windows APIs and cross-machine performance remain unverified.


## Standalone compiler on the guest

The generated `seed` directory contains the portable Fortran starter, runtime, scanner, parser and summary example. The final portion of `windows-ci.cmd` rebuilds the F++ compiler from those sources twice, compares emitted bytes, builds a statistics program with the regenerated compiler and verifies the sum 15. It also checks integer iteration beyond 2⁵³ with `range64.exe`. Only these tests run the independent subset compiler. Windows CPU builds of arbitrary F++ programs still use the full Fortran front end.
