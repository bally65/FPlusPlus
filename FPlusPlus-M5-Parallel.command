#!/bin/zsh
set -eu
cd ${0:A:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
./fpp --version
./fpp run compiler/fxx/samples/quick.fplus --llvm
./compiler/fxx/bench/v11/demo.sh
