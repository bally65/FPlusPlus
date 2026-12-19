# Host tools are independent of user objects. An old flat build/v1/fplus can
# still belong to a 1.3 checkout, so never execute or overwrite that file.
# Use one native digest invocation for the complete input list. Include the
# compiler executable bytes as well as its resolved name. Empty input is
# never a successful identity. Only use paths relative to the source tree
# for bundled files so that identical copies can share the compiled tools.
fpp_digest_list() {
  if [[ -x /usr/bin/openssl ]];then
    /usr/bin/openssl dgst -sha256 -r "$@"
  elif (( $+commands[sha256sum] ));then
    command sha256sum "$@"
  else
    command shasum -a 256 "$@"
  fi
}

fpp_tool_id() {
  emulate -L zsh
  setopt nounset pipefail
  local role=$1 tool resolved result
  local -a inputs compilers external
  inputs=("$here/fpp" "$here/src/"{build_cache,tool_cache}.sh)
  case $role in
    fplus)
      inputs+=("$here"/src/{tree,parser,lower,llvm,main}.f90 "$here"/src/*.inc "$here"/src/runtime/*.inc);;
    repl)
      inputs+=("$here"/src/repl.f90);;
    fpp-package)
      inputs+=("$here"/src/packages.sh "$here"/src/packages/*.(f90|inc));;
    language-server)
      inputs+=("$here"/tools/lsp/*.(fplus|f90) "$here"/stdlib/*.fplus "$here"/src/*.(f90|inc|sh)
               "$here"/src/runtime/*.inc "$here"/src/system/*.(inc|c|h));;
    *) print -ru2 'fpp: unknown host tool';return 2;;
  esac
  compilers=("$fc")
  if [[ $role == language-server ]];then compilers+=("${CC:-cc}");fi
  for tool in "$compilers[@]";do
    if [[ $tool == */* ]];then resolved="$tool";else resolved=${commands[$tool]:-};fi
    [[ -x "$resolved" && -f "$resolved" ]] || return 2
    external+=("${resolved:A}")
  done
  result=$({
    printf '%s\0' fpp-host-v2 "$role" "$OSTYPE" "$MACHTYPE" "${FPP_FRONT_CHECKS:-0}"
    if [[ $role == fplus ]];then printf '%s\0' "${FPP_FRONT_JOBS:-auto}";fi
    printf '%s\0' "${MACOSX_DEPLOYMENT_TARGET:-}" "${SDKROOT:-}" "${LIBRARY_PATH:-}" \
      "${CPATH:-}" "${GCC_EXEC_PREFIX:-}" "${COMPILER_PATH:-}" "${DEVELOPER_DIR:-}" "${SOURCE_DATE_EPOCH:-}" \
      "${FPP_TOOL_SALT:-}" "$compilers[@]" "$external[@]"
    if [[ $role == language-server ]];then printf '%s\0' "$here";fi
    cd "$here" || return 2
    LC_ALL=C fpp_digest_list "${inputs[@]#"$here"/}" "$external[@]"
  } | fpp_digest_list) || return 2
  REPLY=${result[1,64]}
  [[ ${#REPLY} == 64 && $REPLY != *[^0-9a-f]* ]]
}

fpp_tool_hit() {
  local binary=$1 saved actual
  [[ -f "$binary" && -x "$binary" && -O "$binary" && ! -L "$binary" &&
     -f "$binary.sha256" && -O "$binary.sha256" && ! -L "$binary.sha256" ]] || return 1
  saved=$(<"$binary.sha256")
  [[ ${#saved} == 64 && $saved != *[^0-9a-f]* ]] || return 1
  actual=$(fpp_digest_list "$binary") || return 1
  actual=${actual[1,64]}
  [[ "$saved" == "$actual" ]]
}

# GNU can publish module interfaces without generating object code.
# Generate those once, and give each writer a separate module directory.
# A single outer lock still protects the final executable and its digest.
fpp_parallel_front() {
  emulate -L zsh
  setopt nounset pipefail
  local stage=$1 saved=$PWD unit pid failure=0
  local -a flags pids
  flags=(-O2 -ffp-contract=off -std=f2018)
  mkdir "$stage"/{interfaces,lower,parser,other} || return 1
  {
    # A project-local .mod must not participate in compiler construction.
    builtin cd -q -- "$stage" || return 1
    "$fc" "$flags[@]" -fsyntax-only -J interfaces "$here"/src/{tree,parser,lower,llvm}.f90 || return 1
    for unit in lower parser;do
      "$fc" "$flags[@]" -I interfaces -J "$unit" -c "$here/src/$unit.f90" -o "$unit.o" &
      pids+=($!)
    done
    for unit in tree main llvm;do
      "$fc" "$flags[@]" -I interfaces -J other -c "$here/src/$unit.f90" -o "$unit.o" || { failure=1;break; }
    done
    for pid in "$pids[@]";do
      wait "$pid" || failure=1
    done
    (( failure == 0 )) || return 1
    "$fc" "$flags[@]" tree.o parser.o lower.o llvm.o main.o -o "$stage/fplus" || return 1
  } always {
    builtin cd -q -- "$saved" || return 1
  }
}

fpp_tool_build() {
  local role=$1 stage=$2
  local -a opts
  case "$role" in
    fplus)
      local jobs=${FPP_FRONT_JOBS:-auto}
      if [[ $jobs == auto ]];then
        jobs=1
        if [[ $OSTYPE == darwin* && $(uname -m) == (arm64|aarch64) && ${fc:t} == (gfortran|gfortran-<->) ]];then
          jobs=3
        fi
      fi
      if [[ $jobs == 3 && ${FPP_FRONT_CHECKS:-0} == 0 ]];then
        fpp_parallel_front "$stage"
        return $?
      fi
      opts=(-O2)
      if [[ ${FPP_FRONT_CHECKS:-0} == 1 ]];then opts=(-O0 -g -fcheck=all -ftrapv);fi
      "$fc" "$opts[@]" -ffp-contract=off -std=f2018 -J "$stage" \
        "$here"/src/{tree,parser,lower,llvm,main}.f90 -o "$stage/fplus";;
    repl)
      "$fc" -std=f2018 -O2 "$here/src/repl.f90" -o "$stage/repl";;
    fpp-package)
      "$fc" -std=f2018 -O2 -fno-fast-math -J "$stage" \
        "$here"/src/packages/{digest,manifest,archive,resolve,cli}.f90 -o "$stage/fpp-package";;
    language-server)
      "$fc" -O2 -std=f2018 -J "$stage" -c "$here/tools/lsp/transport.f90" -o "$stage/transport.o" || return 1
      "$here/fpp" build "$here/tools/lsp/main.fplus" --cpu --system --link "$stage/transport.o" -o "$stage/$role";;
    *) return 2;;
  esac
}

# A directory per input identity lets different checkouts run concurrently.
# The per-entry file lock covers a cold build and a repair. Warm readers
# verify the executable hash before use. The cache root is user-controlled.
fpp_host_tool() {
  emulate -L zsh
  setopt nounset pipefail
  local role=$1 key home entry binary item stage digest current fd
  [[ ${FPP_FRONT_CHECKS:-0} == (0|1) ]] || { print -ru2 'fpp: FPP_FRONT_CHECKS requires 0 or 1';return 2; }
  [[ ${FPP_FRONT_JOBS:-auto} == (auto|1|3) ]] || { print -u2 'fpp: FPP_FRONT_JOBS requires auto, 1 or 3';return 2; }
  fpp_tool_id "$role" || { print -ru2 "fpp: cannot identify $role";return 2; }
  key=$REPLY
  home="$cache/tools-v2"
  entry="$home/$key"
  binary="$entry/$role"
  for item in "$home" "$entry";do
    if [[ ! -d "$item" ]];then (umask 077; mkdir -p "$item") || return 2;fi
    [[ -d "$item" && -O "$item" && ! -L "$item" ]] || {
      print -ru2 "fpp: expected an owned host tool directory: $item";return 2; }
  done
  for item in "$binary" "$binary.sha256" "$entry/lock";do
    [[ ! -L "$item" && ( ! -e "$item" || ( -f "$item" && -O "$item" ) ) ]] || {
      print -ru2 "fpp: unexpected host cache entry: $item";return 2; }
  done
  if fpp_tool_hit "$binary";then REPLY="$binary";return 0;fi
  if ! zmodload zsh/system;then print -ru2 'fpp: zsh/system is required for the host tool lock';return 2;fi
  (umask 077; : >> "$entry/lock") || return 2
  zsystem flock -f fd "$entry/lock" || { print -ru2 'fpp: failed to lock the host tool';return 2; }
  {
    if ! fpp_tool_hit "$binary";then
      stage=$(mktemp -d "$tmp/tool.XXXXXXXX") || return 2
      fpp_tool_build "$role" "$stage" || return 1
      [[ -f "$stage/$role" && -x "$stage/$role" && ! -L "$stage/$role" ]] || return 1
      fpp_tool_id "$role" || return 2
      current=$REPLY
      [[ $key == "$current" ]] || { print -ru2 "fpp: $role inputs changed while compiling";return 2; }
      digest=$(fpp_sha256 "$stage/$role") || return 2
      [[ ${#digest} == 64 && $digest != *[^0-9a-f]* ]] || return 2
      print -r -- "$digest" > "$stage/proof" || return 2
      mv -f "$stage/$role" "$binary" || return 2
      mv -f "$stage/proof" "$binary.sha256" || return 2
    fi
    REPLY="$binary"
  } always {
    zsystem flock -u "$fd"
  }
}

