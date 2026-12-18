#!/bin/zsh -f
set -eu
cd ${0:A:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
print '輸入 norm([3,4])，結果應為 5。用 :help 看指令，:q 離開。'
exec ./fpp repl
