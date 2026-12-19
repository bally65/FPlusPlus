# Local-only package manager. Solve and validate in Fortran. This adapter
# handles private build folders, path policy and atomic file publication.
fpp_pkg_fail() { print -ru2 -- "fpp: $*";return 1; }

fpp_pkg_compiler() {
  fpp_host_tool fpp-package || return $?
  pkgtool="$REPLY"
}

fpp_pkg_regular() {
  [[ -f "$1" && ! -L "$1" ]] || fpp_pkg_fail "expected a regular file: $1"
}

fpp_pkg_directory() {
  [[ -d "$1" && ! -L "$1" ]] || fpp_pkg_fail "expected a directory: $1"
}

fpp_pkg_validate() {
  local folder=$1 file
  fpp_pkg_directory "$folder"
  fpp_pkg_regular "$folder/fpp.pkg"
  if [[ ${2:-} == source ]];then
    fpp_pkg_regular "$folder/LICENSE"
    for file in "$folder"/*.fplus(N);do fpp_pkg_regular "$file";done
  fi
}

fpp_pkg_check_store() {
  local folder=$1 file
  fpp_pkg_validate "$folder"
  fpp_pkg_regular "$folder/fpp.lock"
  fpp_pkg_directory "$folder/.fpp"
  fpp_pkg_directory "$folder/.fpp/store"
  for file in "$folder"/.fpp/store/*.fpk(N);do
    fpp_pkg_regular "$file"
  done
}

fpp_pkg_extract() {
  local folder=$1 file
  fpp_pkg_check_store "$folder"
  fpp_pkg_compiler || return $?
  mkdir "$tmp/deps"
  "$pkgtool" extract "$folder" "$tmp/deps"
  for file in "$tmp"/deps/*.fplus(N);do
    if [[ -e "$folder/${file:t}" || -L "$folder/${file:t}" || -e "$here/stdlib/${file:t}" ]];then
      fpp_pkg_fail "module name already exists: ${file:t}"
      return 1
    fi
  done
  export FPLUS_PACKAGE_DIR="$tmp/deps"
}

fpp_pkg_main() {
  setopt errexit nounset pipefail
  local op=$1 folder="" registry="" changed=0 file dst name
  shift
  while (( $# ));do
    case "$1" in
      --registry)
        [[ $# -gt 1 && -n "$2" ]] || fpp_pkg_fail 'missing registry folder'
        registry=${2:a};shift;;
      --update)
        [[ $op == lock ]] || fpp_pkg_fail '--update is only for lock'
        changed=1;;
      --offline|--locked) ;;
      -*) fpp_pkg_fail "unknown package option: $1";;
      *) [[ -z "$folder" && -n "$1" ]] || fpp_pkg_fail 'expected one project path'
         folder=${1:a};;
    esac
    shift
  done
  [[ -n "$folder" ]] || folder=$PWD
  if [[ $op != verify ]];then
    if [[ -z $registry ]];then registry=${FPP_REGISTRY:-$folder/registry}; fi
    registry=${registry:a}
  fi
  if [[ $op == verify ]];then
    fpp_pkg_extract "$folder"
    "$pkgtool" verify "$folder" "$tmp"
    return
  fi
  fpp_pkg_compiler || return $?
  if [[ $op == pack ]];then
    fpp_pkg_validate "$folder" source
    if [[ ! -e "$registry" && ! -L "$registry" ]];then mkdir -p "$registry";fi
    fpp_pkg_directory "$registry"
    stage=$(mktemp -d "$registry/.pack.XXXXXXXX")
    name=$("$pkgtool" pack "$folder" "$stage/output")
    [[ -n "$name" && "$name" != */* && "$name" == *.fpk ]] || fpp_pkg_fail 'bad archive name'
    dst="$registry/$name"
    if [[ -e "$dst" || -L "$dst" ]];then
      fpp_pkg_regular "$dst"
      cmp -s "$stage/output" "$dst" || fpp_pkg_fail "immutable release already exists: $name"
    else
      ln "$stage/output" "$dst"
    fi
    print -r -- "$name"
    return
  fi
  fpp_pkg_validate "$folder"
  fpp_pkg_directory "$registry"
  if [[ ! -e "$folder/.fpp" && ! -L "$folder/.fpp" ]];then mkdir "$folder/.fpp";fi
  fpp_pkg_directory "$folder/.fpp"
  if [[ ! -e "$folder/.fpp/store" && ! -L "$folder/.fpp/store" ]];then mkdir "$folder/.fpp/store";fi
  fpp_pkg_directory "$folder/.fpp/store"
  stage=$(mktemp -d "$folder/.fpp/.resolve.XXXXXXXX")
  : > "$stage/catalog"
  for file in "$registry"/*.fpk(N);do
    fpp_pkg_regular "$file"
    [[ "${file:t}" != *[^a-z0-9_.-]* ]] || fpp_pkg_fail 'invalid catalog filename'
    print -r -- "${file:t}" >> "$stage/catalog"
  done
  if [[ $op == lock ]];then
    "$pkgtool" lock "$folder" "$stage" "$registry" "$stage/catalog"
  else
    fpp_pkg_regular "$folder/fpp.lock"
    "$pkgtool" install "$folder" "$stage" "$registry"
  fi
  dst="$folder/fpp.lock"
  if [[ -e "$dst" || -L "$dst" ]];then
    fpp_pkg_regular "$dst"
    if ! cmp -s "$stage/fpp.lock" "$dst";then
      ((changed)) || fpp_pkg_fail 'lock would change, run fpp lock --update explicitly'
      [[ $(head -1 "$dst") == "FPP-LOCK 1" ]] || fpp_pkg_fail 'refusing to replace an unknown file'
    fi
  fi
  # Check every packet and module collision before publishing the lock.
  mkdir -p "$stage/project/.fpp"
  cp "$folder/fpp.pkg" "$stage/project/fpp.pkg"
  cp "$stage/fpp.lock" "$stage/project/fpp.lock"
  mkdir "$stage/project/.fpp/store"
  for file in "$stage"/*.fpk(N);do ln "$file" "$stage/project/.fpp/store/${file:t}";done
  mkdir "$stage/extracted"
  "$pkgtool" extract "$stage/project" "$stage/extracted"
  for file in "$stage"/extracted/*.fplus(N);do
    [[ ! -e "$folder/${file:t}" && ! -L "$folder/${file:t}" && ! -e "$here/stdlib/${file:t}" ]] ||
      fpp_pkg_fail "module name already exists: ${file:t}"
  done
  for file in "$stage"/*.fpk(N);do
    dst="$folder/.fpp/store/${file:t}"
    if [[ -e "$dst" || -L "$dst" ]];then
      fpp_pkg_regular "$dst"
      cmp -s "$file" "$dst" || fpp_pkg_fail "corrupted stored packet: ${file:t}"
    else
      ln "$file" "$dst"
    fi
  done
  dst="$folder/fpp.lock"
  if [[ ! -e "$dst" ]];then
    ln "$stage/fpp.lock" "$dst"
  elif ((changed));then
    mv -f "$stage/fpp.lock" "$dst"
  fi
}
