import sys
s = peak = total = 0.0
with open(sys.argv[1]) as f:
    for x in map(float, f):
        s = 0.75*s + 0.25*x
        peak = max(peak, abs(s))
        total += s*s
print(s, peak, total)
