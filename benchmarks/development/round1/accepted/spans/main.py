import sys
spans = []
with open(sys.argv[1]) as f:
    for line in f:
        l, r = map(int, line.split(","))
        if spans and l <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], r)
        else:
            spans.append([l, r])
sizes = [r-l for l, r in spans]
print(len(sizes), sum(sizes), max(sizes))
