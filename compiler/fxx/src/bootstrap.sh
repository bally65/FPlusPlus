# Only the first translation uses the day-to-day compiler. Later stages
# exchange Fortran source using their F++ predecessor with an empty PATH.
fpp_bootstrap() (
  emulate -LR zsh
  setopt errexit nounset pipefail
  local keep="" tmp="" seed="$here/tools/bootstrap" compiler
  local -a flags
  flags=(-std=f2018 -ffp-contract=off -ffree-line-length-none -frecursive -fcheck=all -ftrapv)
  if (( $# ));then
    [[ $# == 2 && "$1" == --keep && -n "$2" ]] || {
      print -ru2 'usage: fpp bootstrap [--keep NEW_DIRECTORY]'
      exit 2
    }
    keep=${2:a}
    [[ ! -e "$keep" && ! -L "$keep" && -d "${keep:h}" ]] || {
      print -ru2 'fpp bootstrap needs a new folder under an existing directory'
      exit 2
    }
  fi
  tmp=$(mktemp -d "${TMPDIR:-/tmp}/fpp-seed.XXXXXXXX")
  tmp=${tmp:A}
  trap 'rm -rf -- "$tmp"' EXIT ZERR
  # Pin both F++ sources and the runtime for the entire bootstrap.
  cp "$seed/seed.fplus" "$seed/scanner.fplus" "$seed/runtime.f90" "$seed/stage0.f90" "$tmp/"
  unset FPLUS_MODULE_DIR FPLUS_CELL FPLUS_LSP_OVERLAY FPLUS_PACKAGE_DIR
  "$here/fpp" build "$tmp/seed.fplus" --cpu -o "$tmp/stage1"
  compiler=$(command -v "$fc")
  compiler=${compiler:a}
  (
    cd "$tmp"
    "$compiler" "$flags[@]" -O2 -c runtime.f90 -o runtime.o
    PATH=/no-tools ./stage1 seed.fplus first.f90
    "$compiler" "$flags[@]" -O0 first.f90 runtime.o -o stage2
    PATH=/no-tools ./stage2 seed.fplus second.f90
    cmp first.f90 second.f90
    "$compiler" "$flags[@]" -O2 second.f90 runtime.o -o stage3
    PATH=/no-tools ./stage3 seed.fplus third.f90
    cmp first.f90 third.f90
    cmp first.f90 stage0.f90
    if command -v sha256sum >/dev/null;then
      sha256sum seed.fplus scanner.fplus first.f90 second.f90 third.f90
    elif command -v shasum >/dev/null;then
      shasum -a 256 seed.fplus scanner.fplus first.f90 second.f90 third.f90
    else
      openssl dgst -sha256 -r seed.fplus scanner.fplus first.f90 second.f90 third.f90
    fi
    if [[ -n "$keep" ]];then
      mkdir -m 700 "$keep"
      cp -p seed.fplus scanner.fplus runtime.f90 first.f90 second.f90 third.f90 stage1 stage2 stage3 "$keep/"
    fi
  )
  print 'PASS F++ bootstrap subset, identical source from three generations'
)
