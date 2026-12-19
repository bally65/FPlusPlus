#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
if [[ $OSTYPE != darwin* || $(sysctl -n hw.optional.arm.FEAT_SME 2>/dev/null) != 1 ]]; then
  print 'SKIP Apple SME device not available'
  exit 0
fi
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
crt=$("$llvm/clang" -print-resource-dir)/lib/darwin/libclang_rt.osx.a
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
gfortran -O3 -fno-fast-math -ffp-contract=off -c tests/v14/sme_driver.f90 -o "$d/reference.o"
print 'm,k,n,transposed,dataset,different_from_ordered_fp32,max_abs_vs_fp64'
for dims in '32 16 32' '64 48 96' '96 256 64' '64 272 32' '128 128 128' '64 768 192' '32 1024 128' '128 512 256' '64 1040 64' '160 48 1088' '512 32 320' '32 512 2112';do
  parts=(${=dims})
  m=$parts[1]; k=$parts[2]; n=$parts[3]
  for trans in 0 1;do
    left="a = input($m,$k)"
    op=a
    if ((trans));then left="a = input($k,$m)";op='transpose(a)';fi
    print -r -- "$left" > "$d/main.fplus"
    print -r -- "b = input($k,$n)" >> "$d/main.fplus"
    print -r -- "export($op @ b)" >> "$d/main.fplus"
    if ((n>1024 && m<128));then
      FPP_SME_PANEL=256 FPP_SME_COLUMNS=512 FPP_SME_PACK_B=1 ./fpp object "$d/main.fplus" --sme -o "$d/source.obj"
    else
      ./fpp object "$d/main.fplus" --sme -o "$d/source.obj"
    fi
    cp "$d/source.obj" "$d/kernel.o"
    "$llvm/llvm-objdump" --mattr=+sme -d "$d/kernel.o" > "$d/instructions"
    grep -q 'fmopa' "$d/instructions"
    gfortran "$d/reference.o" "$d/kernel.o" "$crt" -o "$d/replay"
    "$d/replay" "$m" "$k" "$n" "$trans"
  done
done
print 'a=input(33,32)\nb=input(32,32)\nexport(a@b)' > "$d/unsupported.fplus"
if ./fpp object "$d/unsupported.fplus" --sme -o "$d/wrong.o" >"$d/err" 2>&1;then exit 1;fi
grep -q 'SME needs multiples' "$d/err"
print 'SME tests PASS' >&2
print 'x=input(64,48)\ny=input(48,96)\nexport(x@y)' > "$d/strided.fplus"
FPP_SME_PACK_B=1 FPP_SME_PANEL=16 FPP_SME_COLUMNS=64 ./fpp object "$d/strided.fplus" --sme-strided -o "$d/strided.o"
gfortran -O3 -fno-fast-math -ffp-contract=off tests/v14/sme_stride.f90 "$d/strided.o" "$crt" -o "$d/leading"
"$d/leading" >&2
