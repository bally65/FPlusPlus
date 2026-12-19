#!/bin/sh
# Execute inside a disposable, network-free Linux test guest with Wine.
set -eu
cd "$(dirname "$0")"
export XDG_RUNTIME_DIR=/tmp/xdg
mkdir -p -m 700 "$XDG_RUNTIME_DIR"
export WINEPREFIX=/tmp/fpp-wine
export WINEDLLOVERRIDES='mscoree,mshtml=d'
export WINEDEBUG=-all
mkdir -p "$WINEPREFIX"
case "$(uname -m)" in
  aarch64) run=wine; set -- --flang ;;
  x86_64) run=wine64; set -- ;;
  *) echo "Unknown guest architecture" >&2;exit 2;;
esac
echo "Guest $(uname -m)"
"$run" --version
if command -v wineserver >/dev/null;then wineserver -p || echo "Wine session active";fi
run_win() {
  timeout 360 "$run" "$@" </dev/null
}
cli="$PWD/F++ local/fpp.exe"
run_win "$cli" --version
echo "BEGIN windows native translation"
for app in main control integers recursive tensor_paths fields axis lanes range64; do
  run_win "$cli" check "project/$app.fplus" --deny-unsafe
  run_win "$cli" emit "project/$app.fplus" --deny-unsafe -o "$app.win.f90"
  tr -d '\r' < "$app.win.f90" > "$app.lf"
  cmp "reference/$app.f90" "$app.lf"
  echo "PASS PE compiler $app byte comparison after CRLF normalization"
done
if run_win "$cli" emit project/main.fplus -o main.win.f90 > control1.log 2>&1;then exit 1;fi
grep -q 'new output file' control1.log
if run_win "$cli" check project/invalid.fplus > control2.log 2>&1;then exit 1;fi
grep -q 'undefined variable' control2.log
if run_win "$cli" check project/native.fplus --deny-unsafe > control3.log 2>&1;then exit 1;fi
grep -q 'FPP1404' control3.log
echo "PASS existing output, undefined name and unsafe declaration rejected"
for app in control integers recursive fields; do
  run_win "$PWD/reference/$app.exe" > test.log
  tr -d '\r' < test.log |head -3
  echo "PASS PE application $app"
done
index=0
for expected in 1 1 2 3 5 8 13 21 34 55; do
  index=$((index+1))
  run_win "$PWD/reference/main.exe" "$index" > test.log
  actual=$(tr -d ' \r\n' < test.log)
  test "$actual" = "$expected"
  run_win "$PWD/reference/tensor_paths.exe" "$index" 13 > test.log
  grep -q 'path-ok' test.log
  run_win "$PWD/reference/axis.exe" "$index" 11 -1 > test.log
  grep -q 'axis-pass' test.log
  run_win "$PWD/reference/lanes.exe" "$index" > test.log
  grep -q 'lanes-pass' test.log
done
echo "PASS 10 JSON, recursion, UTF8 and matrix trials and 10 tensor paths and reductions"
run_win "$PWD/reference/range64.exe" 9007199254740993 9007199254741002 3 4 > test.log
tr -d ' \r' < test.log > checked.out
printf '%s\n' 9007199254740993 9007199254740996 9007199254740999 9007199254740999 3 > wanted.out
cmp wanted.out checked.out
echo "PASS typed i64 loop above the exact FP64 integer range"
if test -d tools/bin;then
  export WINEPATH=$(printf "Z:%s/tools/bin" "$PWD" | tr / '\\')
  run_win "$cli" build project/main.fplus "$@" --deny-unsafe -o from_windows.exe
  test -s from_windows.exe
  run_win "$PWD/from_windows.exe" 10 > output.log
  test "$(tr -d ' \r\n' < output.log)" = 55
  echo "PASS Windows compiler, Fortran provider, link and execution inside guest"
  timeout 1200 "$run" cmd.exe /d /c windows-ci.cmd "$@" </dev/null
  test -s local-check/answer.txt
  test "$(tr -d ' \r\n' < local-check/answer.txt)" = 55
  grep -q FPP1404 local-check/denied.txt
  grep -q 'undefined variable' local-check/invalid.txt
  grep -q 'new output file' local-check/stale.txt
  grep -q 'sum=15' local-check/summary.txt
  echo "PASS checked native batch artifacts and compiler built from F++"
else
  echo "No Windows-hosted Fortran provider in this run"
fi
