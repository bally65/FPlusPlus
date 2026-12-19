# A verified, opt-in fast path for an unchanged local CPU project. Call
# only after lockfile validation and extraction. A miss still uses the
# independent per-module cache and fully parses the frozen sources.
fpp_project_inputs() {
  emulate -L zsh
  setopt extendedglob nounset pipefail
  local dir="$tmp/project" role from file name
  local -a inputs
  mkdir -p "$dir"/{app,stdlib,runtime} || return 1
  cp "$exe" "$dir/front" || return 1
  for role in app stdlib runtime;do
    case $role in
      app) from=${src:h};inputs=("$from"/(#i)*.fplus(ND));;
      stdlib) from=$FPLUS_STDLIB;inputs=("$from"/(#i)*.fplus(ND));;
      runtime) from=$FPLUS_RUNTIME;inputs=("$from"/*.inc(ND));;
    esac
    # Unusual roots, links and names may require normal module resolution.
    (( $#inputs > 0 && $#inputs <= 4096 )) || return 1
    for file in "$inputs[@]";do
      name=${file:t}
      [[ -f "$file" && -r "$file" && ! -L "$file" && "$name" != *[[:cntrl:]]* ]] || return 1
      (( ${#file} < 1024 && ${#dir}+${#name}+12 < 1024 )) || return 1
    done
    cp "$inputs[@]" "$dir/$role/" || return 1
  done
  [[ -f "$dir/app/${src:t}" ]] || return 1
}

fpp_project_key() {
  emulate -L zsh
  setopt pipefail nounset
  local item file
  local -a parts digests
  parts=("$tmp"/project/{front,app/*(DN),stdlib/*(DN),runtime/*(DN)} "$tmp"/deps/*.fplus(N))
  if ((locked));then parts+=("${src:h}/fpp.pkg" "${src:h}/fpp.lock");fi
  parts+=("$here/fpp" "$here/src/"{units,compile_unit,project_cache,build_cache}.sh)
  # Every name, even that of a new sibling shadowing a library, contributes
  # to the key. Never reuse the project if a file could not be digested.
  digests=("${(@f)$(fpp_sha256 "$parts[@]")}") || return 1
  (( $#digests == $#parts )) || return 1
  for item in "$digests[@]";do [[ ${#item} == 64 && "$item" != *[^0-9a-f]* ]] || return 1;done
  {
    printf '%s\0' fpp-project-v1 "$src" "$lto" "$locked" "$backend" "$here"
    printf '%s\0' "${MACOSX_DEPLOYMENT_TARGET:-}" "${SDKROOT:-}" "${LIBRARY_PATH:-}" \
      "${CPATH:-}" "${GCC_EXEC_PREFIX:-}" "${COMPILER_PATH:-}" "${DEVELOPER_DIR:-}" "${SOURCE_DATE_EPOCH:-}"
    for item in ${(ok)parameters};do
      if [[ $item == FPP_MAX_* || $item == FPP_DENY_UNSAFE || $item == FPP_ARRAY_PREVIEW || $item == FPP_STABLE_OUTPUT || $item == FPP_BORROW_CHECK || $item == FPP_M1 || $item == FPP_DISABLE_I32_LOOPS || $item == FPP_UNROLL ]];then
        printf '%s\0%s\0' "$item" "${(P)item}"
      fi
    done
    for file in "$parts[@]";do printf '%s\0' "${file#"$tmp"/}";done
    printf '%s\0' "$digests[@]"
    fpp_compile_identity "$fc" || return 1
    uname -smr
  } | fpp_sha256
}

fpp_project_run_front() {
  local dir="$tmp/project" row actual id
  cache_file=''
  if [[ $backend != units || $debug != 0 || $autodiff != 0 || $system_runtime != 0 || $#link_files != 0 ||
        -n ${FPLUS_CELL:-} || -n ${FPLUS_MODULE_DIR:-} || -n ${FPLUS_LSP_OVERLAY:-} ]] ||
     ! fpp_project_inputs || ! id=$(fpp_project_key) || [[ ${#id} != 64 || "$id" == *[^0-9a-f]* ]];then
    if ((stats));then print -ru2 'fpp: project cache bypass';fi
    "$exe" "$src" "$backend" "$host" "$device"
    return
  fi
  local shelf="$cache/projects"
  [[ ! -L "$shelf" ]] || { print -ru2 'fpp: project cache cannot be a symlink';return 2; }
  (umask 077; mkdir -p "$shelf")
  [[ -d "$shelf" && -O "$shelf" ]] || { print -ru2 'fpp: expected an owned project cache';return 2; }
  cache_file="$shelf/$id"
  fpp_restore_cached_app
  if ((cache_hit));then
    if ((stats));then
      print -ru2 -- "fpp: project cache hit $id"
      print -ru2 -- "fpp: compiled=0 reused=0 lto=$lto project=hit"
    fi
    return 0
  fi
  if ((stats));then print -ru2 -- "fpp: project cache miss $id";fi
  # The files actually read are the copies in the digest, even if the
  # editor writes a new version between hashing and translation.
  local rc=0
  FPLUS_STDLIB="$dir/stdlib" FPLUS_RUNTIME="$dir/runtime" \
    "$dir/front" "$dir/app/${src:t}" "$backend" "$host" "$device" 2>"$dir/messages" || rc=$?
  while IFS= read -r row;do
    if [[ "$row" == "$dir/app/"* ]];then row="${src:h}/${row#"$dir/app/"}";fi
    if [[ "$row" == "$dir/stdlib/"* ]];then row="$FPLUS_STDLIB/${row#"$dir/stdlib/"}";fi
    print -ru2 -- "$row"
  done <"$dir/messages"
  return "$rc"
}
