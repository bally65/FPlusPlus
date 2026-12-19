@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "front=F++ local\fpp.exe"
set "provider="
if "%~1"=="--flang" set "provider=--flang"
if not "%~1"=="" if not "%~1"=="--flang" exit /b 2
if exist local-check exit /b 2
mkdir local-check || exit /b 1
"%front%" --version || exit /b 1
for %%A in (main control integers recursive tensor_paths fields axis lanes range64) do (
  "%front%" check project\%%A.fplus --deny-unsafe || exit /b 1
  "%front%" emit project\%%A.fplus --deny-unsafe -o local-check\%%A.f90 || exit /b 1
  reference\compare.exe reference\%%A.f90 local-check\%%A.f90 || exit /b 1
  echo PASS Windows translation %%A
)
reference\compare.exe reference\main.f90 reference\axis.f90
if errorlevel 2 exit /b 1
if not errorlevel 1 exit /b 1
"%front%" check project\invalid.fplus >local-check\invalid.txt 2>&1
if not errorlevel 1 exit /b 1
"%front%" check project\native.fplus --deny-unsafe >local-check\denied.txt 2>&1
if not errorlevel 1 exit /b 1
"%front%" emit project\control.fplus -o local-check\main.f90 >local-check\stale.txt 2>&1
if not errorlevel 1 exit /b 1
reference\compare.exe reference\main.f90 local-check\main.f90 || exit /b 1
echo PASS negative controls and existing output unchanged
"%front%" build project\main.fplus %provider% --deny-unsafe -o local-check\local.exe || exit /b 1
local-check\local.exe 10 >local-check\answer.txt || exit /b 1
set "answer="
for /f "tokens=1" %%A in (local-check\answer.txt) do set "answer=%%A"
if not "%answer%"=="55" exit /b 1
for %%A in (1 2 3 4 5 6 7 8 9 10) do (
  reference\main.exe %%A || exit /b 1
  reference\tensor_paths.exe %%A 13 || exit /b 1
  reference\lanes.exe %%A || exit /b 1
  reference\axis.exe %%A 11 -1 || exit /b 1
)
reference\range64.exe 9007199254740993 9007199254741002 3 4 >local-check\range64.txt || exit /b 1
set "answer="
for /f "tokens=1" %%A in (local-check\range64.txt) do if not defined answer set "answer=%%A"
if not "%answer%"=="9007199254740993" exit /b 1
echo PASS Windows batch, native compiler provider, linked executable and test cases
pushd local-check || exit /b 1
echo Building standalone compiler
call :native ..\seed\stage0.f90 starter.exe || exit /b 1
starter.exe ..\seed\seed.fplus rebuilt.f90 || exit /b 1
..\reference\compare.exe ..\seed\stage0.f90 rebuilt.f90 || exit /b 1
echo PASS starter regenerated the F++ compiler
call :native rebuilt.f90 new_seed.exe || exit /b 1
new_seed.exe ..\seed\seed.fplus next.f90 || exit /b 1
..\reference\compare.exe rebuilt.f90 next.f90 || exit /b 1
echo PASS standalone F++ byte comparison across generations
new_seed.exe ..\seed\summary.fplus measure.f90 || exit /b 1
call :native measure.f90 summary.exe || exit /b 1
(echo 1&echo 2&echo 3&echo 4&echo 5)>data.txt
summary.exe data.txt >summary.txt || exit /b 1
set "total="
for /f "tokens=1,2 delims==" %%A in (summary.txt) do if "%%A"=="sum" set "total=%%B"
if not "%total%"=="15" exit /b 1
echo PASS statistics program built by the regenerated F++ compiler
popd
popd
exit /b 0

:native
if "%provider%"=="--flang" goto llvm
gfortran.exe -O0 -ffree-line-length-none -frecursive -ffp-contract=off -ftrapv -static -Wl,--stack,33554432 ..\seed\runtime.f90 %1 -o %2
exit /b %errorlevel%
:llvm
flang.exe -O0 -ffp-contract=off --rtlib=compiler-rt -fuse-ld=lld -static -Wl,--stack,33554432 ..\seed\runtime.f90 %1 -lc++ -lc++abi -lunwind -lwinpthread -o %2
exit /b %errorlevel%
