@echo off
setlocal EnableExtensions DisableDelayedExpansion
if "%~1"=="" goto usage
if not "%~3"=="" goto usage
if not "%~2"=="" if not "%~2"=="--flang" goto usage
set "root=%~dp0.."
set "fxx=%root%\compiler\fxx"
set "tests=%fxx%\tests\v14"
set "kit=%fxx%\tools\bootstrap"
set "provider=%~2"
set "out=%~f1"
if exist "%out%" goto existing
call "%fxx%\tools\windows\build-host.cmd" "%out%" %provider% || exit /b 1
pushd "%out%" || exit /b 1
mkdir checks || goto failed
pushd checks || goto failed
for %%A in (control integers recursive fields tensor_paths axis lanes range64) do (
  call :build %%A "%tests%\%%A.fplus" || goto checkfailed
)
call :build observations "%root%\examples\observations.fplus" || goto checkfailed
call :build inspect_observations "%fxx%\tests\platform\inspect_observations.fplus" || goto checkfailed
for %%A in (control integers recursive fields) do (
  %%A.exe || goto checkfailed
)
for %%N in (1 2 3 4 5 6 7 8 9 10) do (
  tensor_paths.exe %%N 13 || goto checkfailed
  lanes.exe %%N || goto checkfailed
  axis.exe %%N 11 -1 || goto checkfailed
)
range64.exe 9007199254740993 9007199254741002 3 4 >range64.txt || goto checkfailed
set "first="
for /f "tokens=1" %%A in (range64.txt) do if not defined first set "first=%%A"
if not "%first%"=="9007199254740993" goto checkfailed
echo PASS i64 above the FP64 integer boundary
observations.exe "%root%\examples\observations.json" >observations.txt || goto checkfailed
inspect_observations.exe observations.txt || goto checkfailed
echo PASS Unicode observations and exact identifiers
echo print(missing_value)>invalid.fplus
..\fpp.exe check invalid.fplus >invalid.txt 2>&1
if not errorlevel 1 goto checkfailed
echo unsafe extern def probe(x: f64) -^> f64 = "fabs">native.fplus
echo print(probe(-1))>>native.fplus
..\fpp.exe check native.fplus --deny-unsafe >denied.txt 2>&1
if not errorlevel 1 goto checkfailed
..\fpp.exe emit "%tests%\integers.fplus" -o control.f90 >stale.txt 2>&1
if not errorlevel 1 goto checkfailed
echo PASS rejected unknown name, unsafe extern and existing output
call :native "%fxx%\tests\platform\compare.f90" compare.exe || goto checkfailed
..\fpp.exe emit "%tests%\control.fplus" -o repeat.f90 || goto checkfailed
compare.exe control.f90 repeat.f90 || goto checkfailed
compare.exe control.f90 integers.f90
if errorlevel 2 goto checkfailed
if not errorlevel 1 goto checkfailed
echo PASS repeated translation and differing source control
call :native "%kit%\stage0.f90" starter.exe "%kit%\runtime.f90" || goto checkfailed
starter.exe "%kit%\seed.fplus" first.f90 || goto checkfailed
compare.exe "%kit%\stage0.f90" first.f90 || goto checkfailed
call :native first.f90 next.exe "%kit%\runtime.f90" || goto checkfailed
next.exe "%kit%\seed.fplus" second.f90 || goto checkfailed
compare.exe first.f90 second.f90 || goto checkfailed
next.exe "%kit%\summary.fplus" stats.f90 || goto checkfailed
call :native stats.f90 stats.exe "%kit%\runtime.f90" || goto checkfailed
(echo 1&echo 2&echo 3&echo 4&echo 5)>data.txt
stats.exe data.txt >summary.txt || goto checkfailed
set "total="
for /f "tokens=1,2 delims==" %%A in (summary.txt) do if "%%A"=="sum" set "total=%%B"
if not "%total%"=="15" goto checkfailed
echo PASS self-hosted compiler comparison and statistics sum 15
popd
popd
echo PASS Windows CPU validation built entirely from sources
exit /b 0

:build
..\fpp.exe check "%~2" --deny-unsafe || exit /b 1
..\fpp.exe emit "%~2" --deny-unsafe -o %1.f90 || exit /b 1
..\fpp.exe build "%~2" %provider% --deny-unsafe -o %1.exe || exit /b 1
echo PASS compiled %1 from source
exit /b 0

:native
if "%provider%"=="--flang" goto llvm
gfortran.exe -O0 -ffree-line-length-none -frecursive -ffp-contract=off -ftrapv -static -Wl,--stack,33554432 %3 %1 -o %2
exit /b %errorlevel%
:llvm
flang.exe -O0 -ffp-contract=off --rtlib=compiler-rt -fuse-ld=lld -static -Wl,--stack,33554432 %3 %1 -lc++ -lc++abi -lunwind -lwinpthread -o %2
exit /b %errorlevel%

:checkfailed
popd
:failed
echo Windows CPU checks failed. The build directory was preserved. 1>&2
popd
exit /b 1
:existing
echo Choose a new directory for the Windows CPU checks. 1>&2
exit /b 2
:usage
echo Usage: ci\windows.cmd NEW_DIRECTORY [--flang] 1>&2
exit /b 2
