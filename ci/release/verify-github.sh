#!/bin/sh
# Verify the public Actions identity, exact workflow revision and each downloaded subject.
set -eu
if [ "$#" -ne 1 ] || [ ! -d "$1" ]; then
    echo 'usage: ci/release/verify-github.sh DIRECTORY_WITH_PREVIEW_12_DOWNLOADS' >&2
    exit 2
fi
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
repo=bally65/FPlusPlus
revision=78b59b768305f1042d29ed27ceda676a2491fccf
verify() {
    gh attestation verify "$1" --repo "$repo" \
        --signer-workflow "$repo/.github/workflows/verify-preview.yml" \
        --source-ref refs/heads/main --source-digest "$revision" \
        --deny-self-hosted-runners --predicate-type "$2" </dev/null
    echo "PASS $(basename "$1") $2"
}
cd -- "$1"
while read -r digest name; do
    test -n "$digest" && test -f "$name"
    verify "$name" "https://github.com/$repo/attestations/release-verification/v1"
done < "$here/preview12.sha256"
verify FPlusPlus-1.4.0-preview12.zip https://spdx.dev/Document/v2.3
