import sys
with open(sys.argv[1]) as f:
    values = map(int, f)
    best = current = next(values)
    for x in values:
        current = max(x, current + x)
        best = max(best, current)
print(best)
