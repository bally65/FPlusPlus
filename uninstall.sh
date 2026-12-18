#!/bin/zsh -f
set -eu
exec "${0:A:h}/install.sh" --uninstall "$@"
