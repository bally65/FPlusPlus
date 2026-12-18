#!/bin/zsh -f
set -eu
cd ${0:A:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
./fpp doctor
print '\nF++ · 用八筆範例資料擬合直線'
cd examples/regression
../../fpp test
../../fpp build
./build/main 4.5
print '\n預期結果為斜率 2、截距 1、RMSE 0.1、估計值 10。'
print '打開 main.fplus 可查看程式，或另開 FPlusPlus-REPL.command 輸入算式。'
