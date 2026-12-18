#!/bin/zsh
set -eu
cd ${0:A:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
./fpp --version
for sample in quick network gpu; do
  file=compiler/fxx/samples/$sample.fplus
  print "\n=== $file ==="
  cat "$file"
  print "\n=== Result ==="
  ./fpp "$file"
done
print '\nAll examples complete.'
