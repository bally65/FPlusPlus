import sys
from heapq import heappush, heappop
with open(sys.argv[1]) as f:
    graph = [list(map(int, line.split(","))) for line in f]
queue = [(0, 0)]
dist = {}
while queue:
    d, i = heappop(queue)
    if i in dist:
        continue
    dist[i] = d
    for j, w in enumerate(graph[i]):
        if w >= 0 and j not in dist:
            heappush(queue, (d+w, j))
print(len(dist), sum(dist.values()), max(dist.values()))
