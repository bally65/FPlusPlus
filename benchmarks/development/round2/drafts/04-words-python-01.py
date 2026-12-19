import sys
from collections import Counter
with open(sys.argv[1], encoding="utf-8") as f:
    counts = Counter(f.read().split())
print(counts.total(), len(counts), sum(n == 1 for n in counts.values()), max(counts.values(), default=0))
