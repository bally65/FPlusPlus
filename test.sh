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
suite language14 tests/v14/check.sh "${args[@]}"
suite types tests/v14/features.sh "${args[@]}"
suite ai tests/ai/check.sh "${args[@]}"
suite interop "$top/examples/interop/test.sh" "${args[@]}"
suite system tests/system/check.sh "${args[@]}"
suite compatibility python3 "$top/compiler/fxx/tests/v14/compat.py"
suite scopes python3 tests/v14/names.py
suite parallel python3 tests/v14/parallel.py
suite snapshot python3 tests/v14/project_cache.py
suite host_tools python3 tests/quality/host_tools.py
suite reproducible python3 tests/quality/reproducible.py "$args[@]"
suite packages python3 tests/packages/resolve.py
suite server_lsp python3 tests/lsp/protocol.py
suite debugger python3 tests/lsp/debug.py
suite bootstrap python3 tests/bootstrap/check.py
suite seed_tools python3 tests/bootstrap/standalone.py
suite range64 python3 tests/v14/range64.py --seed "$args[@]"
suite native_tensor python3 tests/v14/native_tensor.py "${args[@]}"
suite safety_policy python3 tests/quality/safe_source.py
suite strings python3 tests/v14/string_methods.py "${args[@]}"
if (( ${#args} ));then
  suite axis "${CORE_PY:-python3}" tests/v14/axis.py --m5 --numpy
else
  suite axis python3 tests/v14/axis.py
fi
suite lanes python3 tests/v14/lanes.py "$args[@]"
suite strides python3 tests/v14/strides.py "$args[@]"
suite scientific python3 tests/v14/scientific.py "${args[@]}"
suite science "$top/fpp" test "$top/examples/science"
suite math tests/v13/math/run.sh "${args[@]}"
suite cli tests/v13/cli/test.sh
suite project "$top/FPlusPlus-Start.command"
suite templates tests/cpu.sh
if (( ${#args} ));then
  suite ptx tests/ptx/check.sh
  suite services tests/system/services.sh --m5
  suite vector tests/v11/check.sh
  suite reductions tests/v12/ordered.sh
  suite metal tests/gpu.sh
  suite cache tests/v13/cache/check.sh
  suite adaptive "$top/FPlusPlus-M5-Adaptive.command"
fi
print "$passed passed, $failed failed"
((failed==0))
