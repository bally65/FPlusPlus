#!/bin/zsh -f
emulate -LR zsh
setopt errexit pipefail nounset
here=${0:A:h}
repo=${here:h:h}
llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
out=${1:a}
shift
mkdir "$out"
tmp=$(mktemp -d "$out/temp.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
cd "$here"
if [[ ${FPP_VENDOR_THREADS:-system} == system ]]; then
  unset OMP_NUM_THREADS VECLIB_MAXIMUM_THREADS
else
  export OMP_NUM_THREADS=$FPP_VENDOR_THREADS VECLIB_MAXIMUM_THREADS=$FPP_VENDOR_THREADS
fi
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
flrt=$(flang -print-file-name=libflang_rt.runtime.a)
trials=${FPP_TRIALS:-10}
shapes=("$@")
if (( $#shapes==0 ));then
  shapes=(32x32 64x64 128x128 256x256 512x512 1024x1024 2048x2048 4096x4096 4096x31 4096x1)
fi
{
  sysctl -n machdep.cpu.brand_string
  sw_vers
  "$repo/fpp" --version
  for fc in gfortran flang;do "$fc" --version|sed -n '1p';done
  print "OMP_NUM_THREADS=${OMP_NUM_THREADS:-system} VECLIB_MAXIMUM_THREADS=${VECLIB_MAXIMUM_THREADS:-system} trials=$trials"
} > "$out/system.txt"
print 'n,cols,trial,mode,method,repeats,us,checked,different_bits,max_abs_diff,max_abs_diff_over_peak,checksum' > "$out/raw.csv"
for shape in $shapes;do
  [[ $shape == <->x<-> ]] || exit 2
  n=${shape%x*}
  cols=${shape#*x}
  (( n>=2 && n<=4096 && (n & (n-1))==0 && cols>=1 && cols<=4096 )) || exit 2
  print "integer,parameter::n=$n,cols=$cols" > "$tmp/size.inc"
  print "a = input64($n)\nb = input64($n,$cols)\nexport(xor_matmul64(a,b))" > "$tmp/test.fplus"
  "$repo/fpp" kernel "$tmp/test.fplus" -o "$tmp/kernel.f90"
  sed 's/subroutine fplus(/subroutine gnu_xor(/' "$tmp/kernel.f90" > "$tmp/x.f90"
  "$repo/fpp" object "$tmp/test.fplus" -o "$tmp/x.obj"
  "$llvm/llvm-objcopy" --redefine-sym _fplus=_llvm_xor "$tmp/x.obj" "$tmp/x.o"
  print "a = input64($n,$n)\nb = input64($n,$cols)\nexport(xor_or_ordered64(a,b))" > "$tmp/guard.fplus"
  "$repo/fpp" kernel "$tmp/guard.fplus" -o "$tmp/guard-kernel.f90"
  sed 's/subroutine fplus(/subroutine guarded_xor(/' "$tmp/guard-kernel.f90" > "$tmp/guard.f90"
  gfortran -O3 -mcpu=native -ffp-contract=off -fno-fast-math -I"$tmp" compare.f90 "$tmp/guard.f90" "$tmp/x.f90" "$tmp/x.o" "$flrt" -framework Accelerate -o "$tmp/run"
  for i in {1..$trials};do "$tmp/run" "$i" >>"$out/raw.csv";done
  print "PASS $shape"
done
"$repo/fpp" run "$here/summarize.fplus" --std=m1 --cpu --cache --deny-unsafe -- "$out"
