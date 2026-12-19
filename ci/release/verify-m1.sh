#!/bin/sh
# Verify all published subjects with the GitHub Actions identity and expected source.
set -eu
if [ "$#" != 3 ]; then
  echo 'usage: ci/release/verify-m1.sh ARTIFACT_DIRECTORY SOURCE_COMMIT main|m1-validation' >&2
  exit 2
fi
dir=$1
revision=$2
branch=$3
case "$branch" in main|m1-validation) ;; *) exit 2;;esac
printf '%s\n' "$revision" | grep -Eq '^[a-f0-9]{40}$' || exit 2
cd "$dir"
repo=bally65/FPlusPlus
verify() {
  gh attestation verify "$1" --repo "$repo" --source-ref "refs/heads/$branch" \
     --source-digest "$revision" --deny-self-hosted-runners \
     --signer-workflow "$repo/.github/workflows/verify-preview.yml" \
     --predicate-type "$2" </dev/null
  echo "PASS M1 verified $1 $2"
}
for asset in FPlusPlus-m1-experimental.zip build.json fplus-linux-x86_64 source.spdx.json; do
  verify "$asset" https://slsa.dev/provenance/v1
done
verify FPlusPlus-m1-experimental.zip https://spdx.dev/Document/v2.3
