#!/bin/zsh -f
# One auditable invocation for an isolated local CI runner. No publishing.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $# == 2 ]] || { print -ru2 'usage: ci/verify.sh quick|full|m5|linux|intel NEW_OUTPUT';exit 2; }
mode=$1
out=${2:a}
here=${0:A:h:h}
cd "$here"
case "$mode" in
  quick|full|m5|linux|intel) ;;
  *) print -ru2 'unknown tier';exit 2;;
esac
mkdir "$out"
private=$(mktemp -d)
trap 'rm -rf -- "$private"' EXIT
export FPLUS_BUILD_DIR="$private/cache"
unset FPLUS_MODULE_DIR FPLUS_PACKAGE_DIR FPLUS_LSP_OVERLAY FPP_MAX_NODES FPP_MAX_STEPS
result="$out/summary.log"
step() {
  local name=$1;shift
  if "$@" >"$out/$name.log" 2>&1;then
    print -r -- "PASS $name" |tee -a "$result"
  else
    print -r -- "FAIL $name" |tee -a "$result"
    tail -14 "$out/$name.log" >&2
    return 1
  fi
}
if [[ $mode == intel ]];then
  step intel compiler/fxx/tests/platform/intel.sh
  exit 0
fi
if [[ $mode == linux ]];then
  step linux /bin/sh compiler/fxx/tests/platform/portable.sh
  exit 0
fi
qa=compiler/fxx/tests/quality
params=()
if [[ $mode == m5 ]];then params+=(--m5);fi
step boundary python3 "$qa/safe_source.py"
step scopes python3 compiler/fxx/tests/v14/names.py
step cache python3 compiler/fxx/tests/v14/project_cache.py
if [[ $mode == quick ]];then
  step generated python3 "$qa/properties.py" "$out/generated" --seeds 100 --batches 1
  exit 0
fi
step core ./test.sh "$params[@]"
step manuals python3 "$qa/manuals.py" "$params[@]"
step differential python3 compiler/fxx/tests/v14/differential.py "$params[@]"
step generated python3 "$qa/properties.py" "$out/generated" "$params[@]"
step coverage python3 "$qa/coverage_front.py" "$out/coverage"
if [[ $mode == m5 ]];then
  step literals python3 "$qa/host_literals.py"
  step numerical "${CORE_PY:-python3}" benchmarks/scientific/checked.py
  step release python3 tools/release/test_release.py
  step sanitizers env FPP_SAN_ROUNDS=100 compiler/fxx/tests/system/sanitize.sh
fi
