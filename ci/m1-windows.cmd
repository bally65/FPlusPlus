@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "host=%~f1"
set "m1=%~dp0..\conformance\m1"
set "provider=%~2"
if not exist "%host%\system.o" exit /b 1
pushd "%host%\checks" || exit /b 1
..\fpp.exe --features >m1features.json || goto failed
findstr /C:"m1.0-experimental" m1features.json || goto failed
..\fpp.exe check "%m1%\borrow\escaped.fplus" --borrow-check >borrow.txt 2>&1
if not errorlevel 1 goto failed
findstr /C:"FPP1601" borrow.txt || goto failed
echo PASS M1 static rejection of escaping borrow
call :translate "%m1%\arrays\array_ok.fplus" m1arrays "--std=m1" || goto failed
m1arrays.exe 7 || goto failed
call :translate "%m1%\arrays\index_proof.fplus" m1fullwidth "--std=m1" || goto failed
m1fullwidth.exe 1 -9223372036854775808 0 1 >fullwidth.txt 2>&1
if not errorlevel 1 goto failed
findstr /C:"tensor index out of bounds at line 8" fullwidth.txt || goto failed
echo PASS M1 first iteration of a 2**63-trip range
call :translate "%m1%\arrays\layout_contract.fplus" m1layout "--std=m1" || goto failed
m1layout.exe || goto failed
call :translate "%m1%\matmul\packed.fplus" m1packed "--std=m1" || goto failed
m1packed.exe || goto failed
call :translate "%m1%\matmul\rectangular.fplus" m1rect "--std=m1" || goto failed
m1rect.exe 1 1 2 1 "2 1" "4 -1" 10 >m1rect.txt || goto failed
findstr /C:"17" m1rect.txt || goto failed
call :translate "%m1%\language\cleanup.fplus" m1cleanup "--std=m1" || goto failed
m1cleanup.exe >m1cleanup.txt || goto failed
findstr /C:"primary | deferred call failed at line 43" m1cleanup.txt || goto failed
call :translate "%m1%\feedback\hydrogen.fplus" m1atom "--std=m1" || goto failed
m1atom.exe 400 >m1atom.txt || goto failed
findstr /C:"4.98762376313" m1atom.txt || goto failed
echo PASS M1 arrays, packed integers, lexical cleanup, hydrogen
if "%provider%"=="--flang" (
  clang.exe -std=c11 -O2 -c "%m1%\system\abi.c" -o abi.o || goto failed
) else (
  gcc.exe -std=c11 -O2 -c "%m1%\system\abi.c" -o abi.o || goto failed
)
..\fpp.exe build "%m1%\system\abi.fplus" %provider% --link abi.o -o m1abi.exe || goto failed
m1abi.exe || goto failed
call :translate "%m1%\borrow\valid.fplus" m1borrow "--std=m1" --system || goto failed
m1borrow.exe 2048 || goto failed
call :translate "%m1%\borrow\checked_range.fplus" m1bounds --borrow-check || goto failed
m1bounds.exe || goto failed
call :translate "%m1%\language\loop_ownership.fplus" m1loop "--std=m1" --system || goto failed
m1loop.exe || goto failed
call :translate "%m1%\language\cancel.fplus" m1cancel "--std=m1" --system || goto failed
m1cancel.exe 32 || goto failed
call :translate "%m1%\system\litmus.fplus" m1order "--std=m1" --system || goto failed
m1order.exe 1024 >m1order.txt || goto failed
echo PASS M1 memory, mutex, channel, thread cancellation and order
call :translate "%m1%\numeric\smoke.fplus" m1fp "--std=m1" || goto failed
m1fp.exe || goto failed
call :translate "%m1%\library\openssl_checks.fplus" m1crypto --services || goto failed
m1crypto.exe || goto failed
call :translate "%~dp0..\compiler\fxx\tests\system\db_cases.fplus" m1sqlite --services || goto failed
m1sqlite.exe || goto failed
set "pkgflag="
if "%provider%"=="--flang" set "pkgflag=-Flang"
pwsh.exe -NoProfile -File "%~dp0m1-locked.ps1" -HostDirectory "%host%" %pkgflag% || goto failed
echo PASS M1 checked Windows profile
popd
exit /b 0
:translate
echo M1 building %2
..\fpp.exe build "%~1" %provider% %3 %4 -o %2.exe || exit /b 1
exit /b 0
:failed
popd
exit /b 1
