import sys
d = [0] + [99]*60
with open(sys.argv[1]) as f:
    for coin in map(int, f):
        for i in range(coin, 61):
            d[i] = min(d[i], d[i-coin]+1)
print(d[60] if d[60] <= 60 else -1)
