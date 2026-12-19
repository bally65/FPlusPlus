#!/bin/zsh -f
# User-prefix installation. Only bin/fpp and lib/fplusplus belong to F++.
emulate -LR zsh
setopt errexit nounset pipefail
fail() { print -ru2 -- "F++: $1"; exit 2; }
action=install
if [[ ${1:-} == --upgrade ]]; then action=upgrade;shift;fi
if [[ ${1:-} == --uninstall ]]; then action=uninstall; shift; fi
if (( $# != 2 )) || [[ "$1" != --prefix || -z "$2" ]]; then
  fail "usage: ./$action.sh --prefix DIR"
fi
top=${0:A:h}
prefix=${2:a}
[[ "$prefix" != / ]] || fail 'use an explicit user-owned directory'
slot="$prefix/lib/fplusplus"
link="$prefix/bin/fpp"
relative='../lib/fplusplus/fpp'
for parent in "$prefix" "$prefix/bin" "$prefix/lib" "$slot"; do
  [[ ! -L "$parent" ]] || fail "refusing symbolic link $parent"
done

# Generate hashes over exactly the installed regular files. Any unfamiliar file
# or link will block removal. Compilers create only the cache paths listed here.
inventory() {
  local entry
  local -a names
  for entry in **/*(ND); do
    [[ ! -L "$entry" ]] || fail "unexpected symbolic link $entry"
    if [[ -d "$entry" ]]; then continue; fi
    [[ -f "$entry" ]] || fail "unexpected object $entry"
    case "$entry" in
      .fplus.sha256|compiler/fxx/build/v1/fplus|compiler/fxx/build/fxx|compiler/build/f2air_f|compiler/build/f2air_m.mod|compiler/build/fgnax_[0-9a-f]##.air)
        continue ;;
    esac
    names+=("$entry")
  done
  (( ${#names} )) || fail 'empty installation'
  shasum -a 256 -- "${names[@]}"
}

setopt extendedglob
if [[ $action == uninstall || $action == upgrade ]]; then
  [[ -f "$slot/.fplus.sha256" && -L "$link" && "$(readlink "$link")" == "$relative" ]] ||
    fail 'missing installation marker or launcher differs'
  # First collect and validate before changing any path.
  (cd "$slot"; inventory) | cmp -s - "$slot/.fplus.sha256" ||
    fail 'installed files changed; move added files or restore originals before uninstalling'
fi
if [[ $action == uninstall ]];then
  files=("$slot"/**/*(ND.))
  dirs=("$slot"/**/*(ND/))
  rm -- "$link" "${files[@]}"
  # Only remove empty directories, leaving the shared prefix, bin and lib in place.
  for (( i=${#dirs}; i>=1; i-- )); do rmdir -- "$dirs[i]"; done
  rmdir -- "$slot"
  print -r -- "F++ uninstalled from $prefix"
  exit 0
fi

if [[ $action != upgrade ]];then
  [[ ! -e "$link" && ! -L "$link" ]] || fail "refusing to overwrite $link"
  [[ ! -e "$slot" ]] || fail "refusing to overwrite $slot"
fi
mkdir -p "$prefix/bin" "$prefix/lib"
stage=$(mktemp -d "$prefix/lib/.fplus.XXXXXXXX")
trap '[[ ! -d "$stage" ]] || rm -rf -- "$stage"' EXIT
(
  cd "$top"
  # Whitelist source components so personal build files and models stay out.
  sources=(fpp install.sh uninstall.sh LICENSE THIRD_PARTY_NOTICES.md CLI.md CLI.zh-TW.md
           compiler/{fgpu,fgpu.inc,f2air.f90,objc_rt.f90,fgnax.metal}
           compiler/tests/kernels/*.f90(.)
           compiler/fxx/{fpp,fxx,fxx.f90,features.json}
           compiler/fxx/src/**/*.(f90|F90|inc|sh|py|c|h)(.)
           compiler/fxx/stdlib/*.fplus(.)
           compiler/fxx/tools/*.fplus(.)
           compiler/fxx/tools/lsp/*.(fplus|f90)(.)
           compiler/fxx/tools/bootstrap/*.(fplus|f90)(.)
           compiler/fxx/tools/bootstrap/{self.sh,KIT.md}
           compiler/fxx/samples/*.fplus(.))
  for file in "${sources[@]}"; do
    [[ -f "$file" && ! -L "$file" ]] || fail "invalid source $file"
    mkdir -p "$stage/${file:h}"
    cp -p "$file" "$stage/$file"
  done
)
(cd "$stage"; inventory >.fplus.sha256)
"$stage/fpp" doctor
# A successful doctor proves compilation works through the installed layout.
if [[ $action == upgrade ]];then
  [[ -L "$link" && "$(readlink "$link")" == "$relative" && ! -L "$slot" ]] || fail 'installation changed'
  (cd "$slot"; inventory) | cmp -s - "$slot/.fplus.sha256" || fail 'installation changed during build'
  backup=$(mktemp -d "$prefix/lib/.fpp-backup.XXXXXXXX")
  mv "$slot" "$backup/fplusplus"
  if ! mv "$stage" "$slot";then
    mv "$backup/fplusplus" "$slot"
    fail 'could not activate the new version, original restored'
  fi
  print -r -- "Previous installation saved in $backup/fplusplus"
else
  [[ ! -e "$slot" && ! -L "$slot" ]] || fail 'installation path changed'
  mv "$stage" "$slot"
  ln -s "$relative" "$link"
fi
print -r -- "Installed $link"
print -r -- 'For this shell:'
print -r -- "  export PATH=${(q)prefix}/bin:\"\$PATH\""
