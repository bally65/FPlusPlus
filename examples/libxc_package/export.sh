#!/bin/zsh -f
# Create an offline source-only registry archive from the verified build tree.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $# == 2 ]] || { print -ru2 'export.sh PREPARED_DIRECTORY NEW_ARCHIVE.zip';exit 2; }
src=${1:a}
output=${2:a}
here=${0:A:h}
[[ -d "$src" && -d ${output:h} && ! -e "$output" && ! -L "$output" && $output == *.zip ]] || exit 2
d=$(mktemp -d "${output:h}/libxc.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
base=FPlusPlus-Libxc-Registry-7.2.1
lib="$src/dependency/FPlusPlus-Libxc-7.2.1"
root="$d/$base"
mkdir "$root" "$root/app" "$root/demo" "$root/registry" "$root/source"
cp -p "$here/run.sh" "$root/"
cp "$here/REGISTRY.md" "$root/README.md"
cp "$lib"/{AUTHORS,CITATION.cff,COPYING,NOTICE,functions.tsv,provenance.tsv,project.json,fields.json} "$root/"
cp "$src"/detached/{libxc_helpers-7.2.1,xc_primitives-1.0.0}.fpk "$root/registry/"
cp "$src"/source-only/{fpp.pkg,LICENSE,unit<->.fplus} "$root/source/"
cp "$lib/fpp/primitives.fplus" "$root/source/"
cp "$src"/app/{fpp.pkg,fpp.lock,main.fplus,NOTICE,COPYING} "$root/app/"
cp "$lib"/demo/{test101.csv,expected.txt} "$root/demo/"
(
  cd "$root"
  # The manifest covers each included source and packet, with no local paths.
  files=(**/*(.))
  if command -v sha256sum >/dev/null;then
    sha256sum "$files[@]" > MANIFEST.sha256
    sha256sum -c MANIFEST.sha256 > "$d/trial"
  else
    shasum -a 256 "$files[@]" > MANIFEST.sha256
    shasum -a 256 -c MANIFEST.sha256 > "$d/trial"
  fi
  cd "$d"
  zip -X -9 -q -r archive.zip "$base"
)
ln "$d/archive.zip" "$output"
print "PASS exported a source-only registry and application"
