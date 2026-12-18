#!/bin/zsh -f
# Execute each suite in its own process so a failure doesn't mask the next.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
top=$PWD
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
unset FPP_CACHE_DIR FPP_ANE_ROWS FPLUS_MODULE_DIR
args=()
case ${1:-} in
  '') ;;
  --m5) args=(--m5);;
  *) print -u2 'usage: ./test.sh [--m5]';exit 2;;
esac
cd compiler/fxx
mkdir -p build/v13
logs=$(mktemp -d "$PWD/build/v13/accept.XXXXXXXX")
print "Results: $logs"
passed=0;failed=0
suite() {
  local title=$1;shift
  if "$@" >"$logs/$title.log" 2>&1;then
    ((++passed));print "PASS $title"
  else
    ((++failed));print "FAIL $title";tail -12 "$logs/$title.log"
  fi
}
suite compiler tests/v1/test.sh "${args[@]}"
suite control tests/v13/language/test.sh "${args[@]}"
suite math tests/v13/math/run.sh "${args[@]}"
suite cli tests/v13/cli/test.sh
suite project "$top/FPlusPlus-Start.command"
suite templates tests/cpu.sh
if (( ${#args} ));then
  suite vector tests/v11/check.sh
  suite reductions tests/v12/ordered.sh
  suite metal tests/gpu.sh
  suite cache tests/v13/cache/check.sh
  suite adaptive "$top/FPlusPlus-M5-Adaptive.command"
fi
print "$passed passed, $failed failed"
((failed==0))
