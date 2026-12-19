#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
./fpp --version
print '1. Text, measurements and exact 64-bit identifiers'
./fpp run examples/observations.fplus --cpu --deny-unsafe -- examples/observations.json
print '2. Unicode and JSON Pointer'
./fpp run examples/json_inspect.fplus --cpu -- examples/profile.json
print '3. Types and expression order'
./fpp run examples/check_expression.fplus --cpu -- 'f64(count) * (weight + 2)'
print '4. Runtime matrix shape from a numeric CSV'
./fpp run examples/runtime_data.fplus --cpu -- examples/numeric.csv
print '5. Tensor coefficient checks'
./fpp run examples/tensor_certificate.fplus --cpu
print '6. Matrix product identities'
./fpp run examples/matrix.fplus --cpu
ll=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
print '7. Standalone F++ compiler rebuild'
./fpp self verify
if [[ $OSTYPE == darwin* && -x $ll/clang && -x $ll/opt && -x $ll/llc && $(sysctl -n hw.optional.arm.FEAT_SME 2>/dev/null) == 1 ]]; then
  print '8. Explicit SME with exactly representable inputs'
  ./fpp run examples/matrix.fplus --sme --stats
fi
