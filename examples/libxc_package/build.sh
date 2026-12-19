#!/bin/zsh -f
# Import just the audited F++ translation from its separate MPL-2.0 archive.
# No network, installation hooks, or writes to the original package.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $# == 2 || $# == 3 ]] || { print -ru2 'usage: build.sh LIBXC_ZIP NEW_DIRECTORY [--prepare-only]';exit 2; }
[[ ${3:-} == '' || ${3:-} == --prepare-only ]] || exit 2
archive=${1:a}
out=${2:a}
compiler="${0:A:h:h:h}/fpp"
hash() {
  if command -v sha256sum >/dev/null;then sha256sum "$1"|awk '{print $1}'
  else shasum -a 256 "$1"|awk '{print $1}';fi
}
test -f "$archive" && test ! -L "$archive" || exit 2
[[ $(hash "$archive") == e9f6ec043ea336b908d515470a46bdf41d3f2bce07a8ab8317c1f6dc4721cb92 ]] || {
  print -ru2 'expected the separately supplied 7.2.1 translation'
  exit 1
}
mkdir -m 700 "$out"
cd "$out"
export FPLUS_BUILD_DIR="$out/compiler"
export FPP_MAX_NODES=10000000 FPP_MAX_STEPS=8000000 FPP_MAX_MODULES=1024
unset FPLUS_LSP_OVERLAY FPLUS_PACKAGE_DIR FPLUS_MODULE_DIR FPP_DENY_UNSAFE
unzip -q "$archive" -d dependency
lib=dependency/FPlusPlus-Libxc-7.2.1
(
 cd "$lib"
 if command -v sha256sum >/dev/null;then sha256sum -c MANIFEST.sha256
 else shasum -a 256 -c MANIFEST.sha256;fi
) > dependency-check.log
print 'PASS verified external archive and all source checksums'
mkdir app helpers registry
cat "$lib"/{NOTICE,COPYING,AUTHORS} > helpers/LICENSE
cp "$lib"/{COPYING,NOTICE,AUTHORS,CITATION.cff,provenance.tsv} helpers/
cp "$lib"/fpp/unit<->.fplus helpers/
files=(helpers/unit<->.fplus)
(( $#files == 111 ))
{
  print 'package libxc_helpers 7.2.1'
  print 'license MPL-2.0'
  print 'require xc_primitives 1.0.0'
  for module in "$files[@]";do print "module ${module:t:r}";done
} > helpers/fpp.pkg
primitive=8f57a9377212e5a59aed1ae4dd4d180102f1c8faeaca0435d1771ed842a3e7c1
cp "$lib/demo/store/$primitive.fpk" registry/xc_primitives-1.0.0.fpk
[[ $(hash registry/xc_primitives-1.0.0.fpk) == "$primitive" ]] || exit 1
"$compiler" pack helpers --registry registry
"$compiler" pack helpers --registry second
cmp registry/libxc_helpers-7.2.1.fpk second/libxc_helpers-7.2.1.fpk
print "PASS 111 modules, two identical packets $(hash registry/libxc_helpers-7.2.1.fpk)"
cp "$lib/fpp/main.fplus" app/
cp "$lib"/{COPYING,NOTICE} app/
printf 'package xc_eval 1.0.0\nlicense MPL-2.0\nrequire libxc_helpers 7.2.1\n' > app/fpp.pkg
"$compiler" lock app --registry registry
mkdir fresh
cp app/{fpp.pkg,fpp.lock,main.fplus,NOTICE,COPYING} fresh/
"$compiler" vendor fresh --registry registry
mv registry detached
mv helpers source-only
"$compiler" verify fresh
cmp app/fpp.lock fresh/fpp.lock
[[ -z $(find fresh -name 'unit*.fplus' -print -quit) ]] || exit 1
print 'PASS locked and restored both packages without copying unpacked modules into the application'
# The primitives package uses native libm functions. Confirm the declaration
# is still detected behind two dependency edges before a normal trusted build.
if "$compiler" check fresh/main.fplus --offline --locked --deny-unsafe >policy.log 2>&1;then exit 1;fi
grep -q FPP1404 policy.log
print 'PASS opt-in native boundary rejected the transitive math declarations'
if [[ ${3:-} == --prepare-only ]];then exit 0;fi
flags=(--locked --offline --incremental --jobs 4 --cache --stats)
"$compiler" build fresh/main.fplus "$flags[@]" -o evaluate 2>build.log || { tail -14 build.log >&2;exit 1; }
"$compiler" build fresh/main.fplus "$flags[@]" -o cached 2>reuse.log
grep -q 'project cache hit' reuse.log
cmp evaluate cached
./evaluate "$lib/demo/test101.csv" > obtained.txt
cmp obtained.txt "$lib/demo/expected.txt"
print 'PASS offline build, verified project cache and 2,115 functions with 28,444 FP64 outputs'
print "Result SHA-256 $(hash obtained.txt)"
