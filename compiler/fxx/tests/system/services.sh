#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
root=${0:A:h:h:h:h:h}
cd "$root"
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
modes=(cpu debug)
if [[ ${1:-} == --m5 ]];then modes+=(llvm incremental lto);fi
python3 examples/server/verify.py "$d/http.csv" --runs 1 --modes $modes
python3 examples/server/fanout.py "$d/fanout.csv" --runs 1 --clients 128
FPP_POLL_BACKEND=poll python3 examples/server/verify.py "$d/portable.csv" --runs 1 --modes cpu
./fpp run compiler/fxx/tests/system/db_cases.fplus --services --cpu
print 'PASS loopback HTTP, TLS, invalid certificates, deadlines, backpressure, shutdown, SQLite'
