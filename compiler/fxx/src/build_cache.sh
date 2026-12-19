# Local, opt-in CPU executable cache. The language front end still runs, so
# imports, shapes, value checks and diagnostics are always evaluated afresh.
# Use an owner-controlled FPLUS_BUILD_DIR. Cached programs are executable code.
fpp_sha256() {
  local output row
  output=$(fpp_digest_list "$@") || return 1
  for row in "${(@f)output}";do
    local digest_value=${row[1,64]}
    [[ ${#digest_value} == 64 && $digest_value != *[^0-9a-f]* ]] || return 1
    print -r -- "$digest_value"
  done
}

fpp_compile_identity() {
  local tool=$1 resolved
  if [[ $tool == "$fc" && -n ${verified_fc_id:-} ]];then
    # The host fingerprint already includes the compiler executable bytes.
    print -r -- "fpp-fc-sha256 $verified_fc_id"
    return 0
  fi
  resolved=$(command -v "$tool") || return 1
  print -r -- "tool:${resolved:A}"
  "$tool" --version
  # Include the executable's inode, modification time and size.
  if [[ $OSTYPE == darwin* ]]; then
    stat -f '%i %m %z' "${resolved:A}"
  else
    stat -c '%i %Y %s' "${resolved:A}"
  fi
}

fpp_cache_key() {
  {
    print -r -- "fpp-cpu-objects-v2 $jit $debug ${FPP_M1:-0} ${FPP_VERIFY_EACH:-0}"
    if ((jit)); then
      fpp_compile_identity flang
      fpp_compile_identity "$llvm_bin/opt"
      fpp_compile_identity "$llvm_bin/llc"
    else
      fpp_compile_identity "$fc"
    fi
    uname -smr
    print -rl -- "${MACOSX_DEPLOYMENT_TARGET:-}" "${SDKROOT:-}" "${LIBRARY_PATH:-}" \
      "${CPATH:-}" "${GCC_EXEC_PREFIX:-}" "${COMPILER_PATH:-}" "${DEVELOPER_DIR:-}"
    print -rl -- "$system_libs[@]"
    if (( $#link_files ));then print -rl -- "${link_files[@]#$tmp/}";fpp_sha256 "$link_files[@]";fi
    fpp_sha256 "$here/fpp" "$here/src/optimize.sh" "$here/src/build_cache.sh" "$host"
  } | fpp_sha256
}

fpp_load_app() {
  (( use_cache )) || return 0
  if [[ -s "$device" ]]; then
    print -ru2 'fpp: cache bypass for Metal bundles'
    return 0
  fi
  local id
  local dir="$cache/host-cache"
  [[ ! -L "$dir" ]] || { print -ru2 'fpp: cache directory cannot be a symlink'; return 2; }
  ( umask 077; mkdir -p "$dir" )
  [[ -O "$dir" && -d "$dir" ]] || { print -ru2 'fpp: expected an owned cache directory'; return 2; }
  id=$(fpp_cache_key)
  [[ ${#id} == 64 && "$id" != *[^0-9a-f]* ]] || { print -ru2 'fpp: cache key failed'; return 2; }
  cache_file="$dir/$id"
  fpp_restore_cached_app
  if ((stats)); then
    if ((cache_hit));then print -ru2 "fpp: cache hit $id"
    else print -ru2 "fpp: cache miss $id"
    fi
  fi
}

fpp_restore_cached_app() {
  local actual recorded
  if [[ -f "$cache_file" && -x "$cache_file" && ! -L "$cache_file" &&
        -f "$cache_file.sha256" && ! -L "$cache_file.sha256" ]]; then
    # Verify the private copy to avoid using a file modified after the check.
    cp "$cache_file" "$tmp/cache-copy"
    actual=$(fpp_sha256 "$tmp/cache-copy")
    recorded=$(<"$cache_file.sha256")
    if [[ "$recorded" == "$actual" && ${#actual} == 64 ]]; then
      mv "$tmp/cache-copy" "$tmp/app"
      cache_hit=1
    fi
  fi
}

fpp_save_app() {
  [[ -n $cache_file ]] || return 0
  if [[ -L $cache_file || -d $cache_file || -L "$cache_file.sha256" || -d "$cache_file.sha256" ]]; then
    print -ru2 'fpp: unsafe cache slot'
    return 2
  fi
  cp "$tmp/app" "$tmp/cache-new"
  chmod 700 "$tmp/cache-new"
  fpp_sha256 "$tmp/cache-new" > "$tmp/cache-new.sha256"
  mv -f "$tmp/cache-new" "$cache_file"
  mv -f "$tmp/cache-new.sha256" "$cache_file.sha256"
}

# This receipt covers only a successful, completely silent GNU syntax pass.
# The F++ checker, transitive imports, budgets and template audit run on every
# request. No object or module from a prior syntax-only invocation is loaded.
fpp_syntax_check() {
  emulate -L zsh
  setopt nounset pipefail
  local dir="${exe:h}/syntax" id proof rc
  if (( !use_cache ));then
    "$fc" -fsyntax-only -J "$tmp" "$host"
    return $?
  fi
  if [[ ! -d "$dir" ]];then (umask 077; mkdir -p "$dir") || return 2;fi
  [[ ! -L "$dir" && -d "$dir" && -O "$dir" ]] || {
    print -ru2 'fpp: expected an owned syntax cache';return 2; }
  id=$(fpp_digest_list "$host") || return 2
  id=${id[1,64]}
  [[ ${#id} == 64 && "$id" != *[^0-9a-f]* ]] || return 2
  proof="$dir/$id.ok"
  [[ ! -L "$proof" && ( ! -e "$proof" || ( -f "$proof" && -O "$proof" ) ) ]] || {
    print -ru2 'fpp: unexpected syntax receipt';return 2; }
  if [[ -f "$proof" && "$(<"$proof")" == "fpp-syntax-v1 ${exe:h:t} $id" ]];then
    if ((stats));then print -ru2 -- "fpp: syntax hit $id";fi
    return 0
  fi
  if ((stats));then print -ru2 -- "fpp: syntax miss $id";fi
  rc=0
  "$fc" -fsyntax-only -J "$tmp" "$host" > "$tmp/syntax.out" 2> "$tmp/syntax.err" || rc=$?
  if [[ -s "$tmp/syntax.out" || -s "$tmp/syntax.err" ]];then
    cat "$tmp/syntax.out"
    cat "$tmp/syntax.err" >&2
  elif (( !rc ));then
    print -r -- "fpp-syntax-v1 ${exe:h:t} $id" > "$tmp/syntax.receipt" || return 2
    mv -f "$tmp/syntax.receipt" "$proof" || return 2
  fi
  return $rc
}
