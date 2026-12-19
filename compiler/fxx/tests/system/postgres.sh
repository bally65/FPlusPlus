#!/bin/zsh -f
# Isolated, unprivileged local cluster. No TCP listener and no preexisting data.
emulate -LR zsh
setopt errexit nounset pipefail extendedglob
cd ${0:A:h:h:h}
pg=${FPP_PG_BIN:-$(pg_config --bindir)}
if [[ ! -x "$pg/initdb" && -x /opt/homebrew/opt/postgresql@16/bin/initdb ]];then pg=/opt/homebrew/opt/postgresql@16/bin;fi
[[ $EUID != 0 && -x "$pg/initdb" && -x "$pg/pg_ctl" ]] || { print -ru2 'an unprivileged local PostgreSQL toolchain is needed';exit 2; }
d=$(mktemp -d /tmp/fpp-pg.XXXXXXXX)
umask 077
trap 'if [[ -f $d/db/postmaster.pid ]]; then "$pg/pg_ctl" -D "$d/db" -m fast -w stop >/dev/null;fi; if [[ ! -e $d/db/postmaster.pid ]];then rm -rf -- "$d";fi' EXIT
mkdir "$d/socket"
for key in ${(k)parameters};do
  if [[ $key == PG[A-Z]# ]];then unset "$key";fi
done
export LC_ALL=C
"$pg/initdb" -D "$d/db" -U fpp_test --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject > "$d/init.log"
"$pg/pg_ctl" -D "$d/db" -w -t 45 -l "$d/pg.log" -o "-h '' -k '$d/socket' -p 55492 -c unix_socket_permissions=0700 -c max_connections=24" start >"$d/begin.log" || {
  tail "$d/pg.log";exit 1
}
"$pg/postgres" --version
[[ $("$pg/psql" -h "$d/socket" -p 55492 -U fpp_test -d postgres -Atqc "show listen_addresses") == '' ]]
for m in debug cpu llvm incremental lto;do
  ./fpp build tests/system/db_cases.fplus --services --"$m" -o "$d/queries"
  for t in {1..10};do
    "$d/queries" "$d/socket" 55492 >"$d/output"
    grep -Fq postgres-pass "$d/output"
    grep -Fq sqlite-pass "$d/output"
  done
  print "PASS SQLite and PostgreSQL $m 10 connections each"
done
if [[ -n ${FPP_PG_HTTP_RESULTS:-} ]];then
  python3 ../../examples/server/verify.py "$FPP_PG_HTTP_RESULTS" --pg "$d/socket" 55492 --modes cpu --runs 10
fi
"$pg/pg_ctl" -D "$d/db" -m fast -w stop >/dev/null
print 'PASS temporary cluster shutdown'
