@echo off
setlocal EnableExtensions DisableDelayedExpansion
if "%~1"=="" goto usage
if not "%~3"=="" goto usage
if not "%~2"=="" if not "%~2"=="--flang" goto usage
set "out=%~f1"
if exist "%out%" goto existing
set "root=%~dp0..\.."
set "src=%root%\src"
set "compiler=gfortran.exe"
set "c_compiler=gcc.exe"
set "flags=-O1 -std=f2018 -ffp-contract=off -fno-fast-math -ffree-line-length-none"
set "libs=-static -Wl,--stack,33554432"
if "%~2"=="--flang" (
  set "compiler=flang.exe"
  set "c_compiler=clang.exe"
  set "flags=-O1 -ffree-form -ffp-contract=off -fno-fast-math"
  set "libs=--rtlib=compiler-rt -fuse-ld=lld -static -Wl,--stack,33554432 -lc++ -lc++abi -lunwind -lwinpthread"
)
"%compiler%" --version || exit /b 1
mkdir "%out%" || exit /b 1
pushd "%out%" || exit /b 1
mkdir runtime || goto failed
mkdir stdlib || goto failed
mkdir objects || goto failed
copy /b "%root%\features.json" features.json >nul || goto failed
copy /b "%src%\runtime\*.inc" runtime\ >nul || goto failed
copy /b "%root%\stdlib\*.fplus" stdlib\ >nul || goto failed
copy /b "%root%\..\..\LICENSE" LICENSE >nul || goto failed
copy /b "%root%\..\..\THIRD_PARTY_NOTICES.md" THIRD_PARTY_NOTICES.md >nul || goto failed
pushd objects || goto failed
"%c_compiler%" -std=gnu11 -O2 -ffp-contract=off -fno-fast-math -c "%src%\system\runtime.c" -o ..\system.o || goto compilefailed
if "%FPP_WINDOWS_SERVICES%"=="1" (
  "%c_compiler%" -std=gnu11 -O2 -DFPP_LOCAL_SERVICES -ffp-contract=off -fno-fast-math -c "%src%\system\runtime.c" -o ..\services.o || goto compilefailed
)
for %%F in (digest manifest archive resolve cli) do (
  "%compiler%" %flags% -I"%src%\packages" -c "%src%\packages\%%F.f90" -o pkg-%%F.o || goto compilefailed
)
"%compiler%" pkg-digest.o pkg-manifest.o pkg-archive.o pkg-resolve.o pkg-cli.o %libs% -o ..\fpp-package.exe || goto compilefailed
copy /b "%~dp0offline.ps1" ..\offline.ps1 >nul || goto compilefailed
for %%F in (tree parser lower llvm main) do (
  echo Building %%F
  "%compiler%" %flags% -I"%src%" -c "%src%\%%F.f90" -o %%F.o || goto compilefailed
)
"%compiler%" tree.o parser.o lower.o llvm.o main.o %libs% -o ..\fplus.exe || goto compilefailed
"%compiler%" %flags% -c "%~dp0native.f90" -o cli.o || goto compilefailed
"%compiler%" cli.o %libs% -o ..\fpp.exe || goto compilefailed
popd
fpp.exe --version || goto failed
echo PASS built F++ CPU launcher and compiler locally
popd
exit /b 0
:compilefailed
popd
:failed
echo F++ host build failed. Keep the output for diagnosis and choose a new directory for retry. 1>&2
popd
exit /b 1
:existing
echo F++ needs a new output directory. Existing files were left alone. 1>&2
exit /b 2
:usage
echo Usage: build-host.cmd NEW_DIRECTORY [--flang] 1>&2
exit /b 2
