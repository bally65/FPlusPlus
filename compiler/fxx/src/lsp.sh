# Build on first use. The server itself is F++ with a Fortran stdio adapter.
fpp_language_server() (
  emulate -LR zsh
  setopt errexit nounset pipefail
  local directory=$PWD prepare=0 bin cache tmp input retry=0
  while (( $# ));do
    case "$1" in
      --stdio) ;;
      --build-only) prepare=1;;
      --root)
        (( $#>=2 )) && [[ -d "$2" ]] || { print -ru2 'fpp lsp: invalid --root';exit 2; }
        directory=${2:a};shift;;
      *) print -ru2 'usage: fpp lsp [--stdio] [--root DIR] [--build-only]';exit 2;;
    esac
    shift
  done
  cache=${FPLUS_BUILD_DIR:-$here/build/v1}
  cache=${cache:a}
  mkdir -p "$cache"
  tmp=$(mktemp -d "$cache/lsp.XXXXXXXX")
  # The compiler resolves its input path with :A. Resolve the temporary
  # overlay the same way so an aliased cache cannot change file identity.
  tmp=${tmp:A}
  trap 'rm -rf -- "$tmp"' EXIT ZERR
  unset FPLUS_MODULE_DIR FPLUS_LSP_OVERLAY FPLUS_PACKAGE_DIR FPLUS_CELL
  fpp_host_tool language-server || exit $?
  bin="$REPLY"
  if ((prepare));then print -r -- "$bin";exit 0;fi
  mkdir "$tmp/overlay"
  export FPLUS_MODULE_DIR="$directory" FPLUS_LSP_OVERLAY="$tmp/overlay"
  "$bin" "$here/fpp" "$tmp/overlay"
)
