#!/bin/zsh -f
# Standalone F++ scalar compiler. The compiler sources are local to this script.
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
failure() { print -ru2 -- "fpp self: $*";exit 2; }
usage() {
  print -r -- 'F++ self — scalar CPU toolchain
  self.sh verify                       rebuild and compare two generations
  self.sh kit NEW_DIRECTORY            export a source-only standalone folder
  self.sh check SOURCE                 type-check and compile without running
  self.sh emit SOURCE -o NEW.f90       generate a standalone Fortran source
  self.sh build SOURCE -o NEW_FILE     generate a native application
  self.sh run SOURCE [-- ARGS...]      compile and run a trusted application'
}
action=${1:-help}
if (( $# ));then shift;fi
case "$action" in
  help|--help|-h) usage;exit 0;;
  --version) print 'F++ self 1.4.0-dev (self-hosted scalar subset)';exit 0;;
  kit)
    [[ $# == 1 && -n $1 && -d ${1:a:h} && ! -e $1 && ! -L $1 ]] || failure 'kit needs a new directory'
    destination=${1:a}
    license="$here/LICENSE"
    [[ -r "$license" ]] || license="${here:h:h:h:h}/LICENSE"
    [[ -f "$license" ]] || failure 'missing license'
    mkdir -m 700 "$destination"
    cp -p "$here"/{self.sh,seed.fplus,scanner.fplus,runtime.f90,stage0.f90,KIT.md,migrate.fplus,summary.fplus} "$license" "$destination/"
    print -r -- "F++ standalone sources copied to $destination"
    exit 0;;
  verify) [[ $# == 0 ]] || failure 'verify does not take arguments';;
  check|build|emit|run)
    [[ $# -ge 1 && -f "$1" ]] || failure 'missing input file'
    source_file=${1:A}
    shift
    if [[ "$action" == run ]];then
      if (( $# ));then [[ $1 == -- ]] || failure 'place -- before program arguments';shift;fi
    elif [[ "$action" == check ]];then
      [[ $# == 0 ]] || failure 'check expects one source'
    else
      [[ $# == 2 && $1 == -o && -n $2 ]] || failure 'use -o NEW_FILE'
      destination=${2:a}
      [[ -d ${destination:h} && ! -e "$destination" && ! -L "$destination" ]] || failure 'output must be a new file'
      shift 2
    fi;;
  *) usage >&2;exit 2;;
esac

compiler=${FC:-gfortran}
compiler=$(command -v "$compiler") || failure 'GNU Fortran unavailable'
compiler=${compiler:a}
fc_flags=(-std=f2018 -O2 -ffp-contract=off -fno-fast-math -ffree-line-length-none -frecursive -fcheck=all -ftrapv)
[[ -z ${destination:-} ]] && workroot=${TMPDIR:-/tmp} || workroot=${destination:h}
work=$(mktemp -d "$workroot/fpp-self.XXXXXXXX")
work=${work:A}
trap 'rm -rf -- "$work"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp -p "$here"/{seed.fplus,scanner.fplus,runtime.f90,stage0.f90} "$work/"
# Every translation is a direct executable call. A translator cannot find
# compilers or shell utilities via PATH. GNU Fortran is invoked only here.
translate() {
  PATH=/no-tools GFORTRAN_ERROR_BACKTRACE=0 "$1" "$2" "$3"
}
build_stage() {
  "$compiler" "$fc_flags[@]" -I "$work" -J "$work" "$1" "$work/runtime.o" -o "$2"
}
(
  cd "$work"
  "$compiler" "$fc_flags[@]" -J "$work" -c runtime.f90 -o runtime.o
  build_stage stage0.f90 stage0
  translate ./stage0 seed.fplus stage1.f90
  cmp stage0.f90 stage1.f90 || failure 'stage 0 does not match the F++ source'
  build_stage stage1.f90 stage1
  translate ./stage1 seed.fplus stage2.f90
  cmp stage1.f90 stage2.f90 || failure 'unstable compiler source'
)
if [[ $action == verify ]];then
  print 'PASS standalone seed, two regenerated translations match the supplied stage 0'
  exit 0
fi
translate "$work/stage1" "$source_file" "$work/program.f90"
case "$action" in
  check)
    "$compiler" "$fc_flags[@]" -I "$work" -J "$work" -fsyntax-only "$work/program.f90"
    print 'OK (self-hosted scalar subset)';;
  emit)
    cat "$work/runtime.f90" "$work/program.f90" > "$work/output"
    ln "$work/output" "$destination";;
  build)
    build_stage "$work/program.f90" "$work/application"
    ln "$work/application" "$destination";;
  run)
    build_stage "$work/program.f90" "$work/application"
    "$work/application" "$@";;
esac
