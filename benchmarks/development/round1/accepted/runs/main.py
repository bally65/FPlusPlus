import sys
count = length = best = 0
start = -1
with open(sys.argv[1]) as f:
    for i, line in enumerate(f):
        if int(line) <= 10:
            length = 0
            continue
        count += length == 0
        length += 1
        if length > best:
            best, start = length, i + 1 - length
print(count, best, start)
