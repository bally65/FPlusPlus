#!/bin/zsh -f
# Keep paths absolute when fpp is invoked through the installed symlink.
emulate -LR zsh
setopt errexit nounset pipefail
top=${0:A:h}
compiler="$top/compiler/fxx/fpp"
fail() { print -ru2 -- "fpp: $1"; exit 2; }

help_text() {
  cat <<'HELP'
F++ project tools
  fpp init [DIR]           Create main.fplus, mathlib.fplus and test_main.fplus
  fpp run [FILE] [-- ARGS] Run FILE or main.fplus with optional numeric arguments
  fpp check [FILE]         Check FILE or main.fplus
  fpp build [FILE] [-o P]  Project default: build/main
  fpp test [DIR|FILE]      Run test_*.fplus and *_test.fplus
  fpp doctor               Probe CPU compilation and optional backends
  fpp migrate SOURCE -o NEW [--preserve-1.3] [--self]    Migrate direct negative f64 literals
  fpp --version            Report compiler version

Compiler
HELP
  "$compiler" --help
}

create_project() {
  (( $# <= 1 )) || fail 'usage: fpp init [DIR]'
  local dir=${1:-.} file
  [[ "$dir" != -* && "$dir" != / ]] || fail 'expected a project directory'
  dir=${dir:a}
  [[ "$dir" != / && ! -L "$dir" ]] || fail 'project directory must not be / or a symbolic link'
  mkdir -p "$dir"
  for file in main.fplus mathlib.fplus test_main.fplus; do
    [[ ! -e "$dir/$file" && ! -L "$dir/$file" ]] || fail "refusing to overwrite $dir/$file"
  done
  # noclobber is local to this shell, including during a race with a second init.
  setopt localoptions noclobber
  cat > "$dir/main.fplus" <<'MAIN'
from mathlib import square

x = arg(1, 3.0)
print(square(x))
MAIN
  cat > "$dir/mathlib.fplus" <<'MODULE'
def square(x):
    return x * x
MODULE
  cat > "$dir/test_main.fplus" <<'TEST'
from mathlib import square

assert square(4) == 16
assert square(-2.5) == 6.25
TEST
  print -r -- "Created $dir"
  print -r -- "  cd ${(q)dir}"
  print '  fpp run -- 5'
  print '  fpp test'
  print '  fpp build'
}

project_tests() {
  (( $# <= 1 )) || fail 'usage: fpp test [DIR|FILE]'
  local dir=${1:-.} file label
  local -a files
  local -i passed=0 failed=0
  dir=${dir:a}
  if [[ -f "$dir" && "$dir" == *.fplus ]]; then
    files=("$dir")
    dir=${dir:h}
  elif [[ -d "$dir" ]]; then
    # Search the project root and its tests subtree only. Don't follow symlinks.
    files=("$dir"/(test_*.fplus|*_test.fplus)(N.))
    if [[ -d "$dir/tests" && ! -L "$dir/tests" ]]; then
      files+=("$dir"/tests/**/(test_*.fplus|*_test.fplus)(N.))
    fi
  else
    fail "missing test file or directory $dir"
  fi
  (( ${#files} )) || fail "no tests in $dir (expected test_*.fplus or *_test.fplus)"
  for file in "${files[@]}"; do
    label=${file#"$dir/"}
    if (cd "$dir" && "$compiler" run "$file" --cpu); then
      print -r -- "PASS $label"
      (( ++passed ))
    else
      print -ru2 -- "FAIL $label"
      (( ++failed ))
    fi
  done
  print -r -- "$passed passed, $failed failed"
  (( failed == 0 ))
}

doctor() {
  local fc=${FC:-gfortran} ll=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
  local meta=${METAL_BIN:-} py=${CORE_PY:-python3} smoke
  local -a bins
  local -i good=0
  "$compiler" --version
  if command -v "$fc" >/dev/null 2>&1; then
    print -r -- "CPU compiler: $(command -v "$fc")"
    smoke=$("$compiler" run "$top/compiler/fxx/samples/hello.fplus" --cpu) &&
      print -r -- "$smoke" | awk '{for(i=1;i<=NF;i++) a[++n]=$i} END{exit !(n==6 && a[1]==0 && a[2]==1 && a[3]==3 && a[4]==5 && a[5]==31 && a[6]==2.25)}' &&
      good=1
  fi
  if (( good )); then
    print 'CPU compile and run: PASS'
  else
    print -ru2 -- "CPU compile and run: FAILED ($fc)"
  fi
  if command -v flang >/dev/null 2>&1 && [[ -x "$ll/llc" && -x "$ll/opt" ]]; then
    print 'LLVM tools: found'
  else
    print 'LLVM tools: optional, need flang and LLVM_BIN/{opt,llc}'
  fi
  if [[ -z "$meta" ]]; then
    bins=(/var/run/com.apple.security.cryptexd/mnt/*Metal*/Metal.xctoolchain/usr/bin(N))
    if (( ${#bins} == 1 )); then meta=$bins[1]; fi
  fi
  if [[ -n "$meta" && -x "$meta/metal" && -x "$meta/metallib" ]] ||
      { [[ -z "$meta" ]] && command -v xcrun >/dev/null 2>&1 && xcrun metal --version >/dev/null 2>&1; }; then
    print 'Metal tools: found (device not tested)'
  else
    print 'Metal tools: optional, need Xcode Metal tools or METAL_BIN'
  fi
  if command -v "$py" >/dev/null 2>&1 &&
      "$py" -IBc "import importlib.util as u; exit(0 if u.find_spec('coremltools') and u.find_spec('numpy') else 1)" >/dev/null 2>&1; then
    print "Core ML export modules: found in $py (device not tested)"
  else
    print 'Core ML export: optional, set CORE_PY to Python with coremltools and NumPy'
  fi
  (( good ))
}

migrate_source() {
  local legacy=0 standalone=0 source_file destination stage option
  [[ $# -ge 3 && $# -le 5 ]] || fail 'usage: fpp migrate SOURCE -o NEW [--preserve-1.3] [--self]'
  [[ $2 == -o && -f $1 && -n $3 ]] || fail 'expected SOURCE -o NEW'
  source_file=${1:A}
  destination=${3:a}
  shift 3
  for option in "$@";do
    case "$option" in
      --preserve-1.3) (( !legacy )) || fail 'duplicate migration option';legacy=1;;
      --self) (( !standalone )) || fail 'duplicate migration option';standalone=1;;
      *) fail 'unknown migration option';;
    esac
  done
  [[ ! -e $destination && ! -L $destination ]] || fail 'migration needs a new destination'
  # Check the result using the original import directory. Publish only a new
  # file with a hard link in the same directory, never replace an existing file.
  stage=$(mktemp -d "${destination:h}/.fpp-migrate.XXXXXXXX")
  {
    if (( standalone ));then
      "$compiler" self run "$top/compiler/fxx/tools/bootstrap/migrate.fplus" -- "$source_file" "$stage/checked.fplus" "$legacy"
    else
      "$compiler" run "$top/compiler/fxx/tools/migrate.fplus" --cpu -- "$source_file" "$stage/checked.fplus" "$legacy"
    fi
    FPLUS_MODULE_DIR="${source_file:h}" "$compiler" check "$stage/checked.fplus"
    ln "$stage/checked.fplus" "$destination"
  } always {
    rm -rf -- "$stage"
  }
}

cmd=${1:-help}
case "$cmd" in
  help|--help|-h) help_text ;;
  migrate) shift; migrate_source "$@" ;;
  init) shift; create_project "$@" ;;
  test) shift; project_tests "$@" ;;
  doctor) (( $# == 1 )) || fail 'usage: fpp doctor'; doctor ;;
  run|build|check)
    shift
    if (( $# == 0 )) || [[ "$1" == -* ]]; then
      [[ -f main.fplus ]] || fail "no main.fplus in $PWD; specify a file or run fpp init"
      if [[ "$cmd" == build && ${@[(Ie)-o]} == 0 ]]; then
        [[ ! -L build ]] || fail 'build must not be a symlink'
        mkdir -p build
        set -- "$@" -o "$PWD/build/main"
      fi
      set -- main.fplus "$@"
    fi
    exec "$compiler" "$cmd" "$@" ;;
  *) exec "$compiler" "$@" ;;
esac
