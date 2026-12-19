import sys
from bisect import bisect_left
tails = []
with open(sys.argv[1]) as f:
    for x in map(int, f):
        i = bisect_left(tails, x)
        if i == len(tails):
            tails.append(x)
        else:
            tails[i] = x
print(len(tails))
