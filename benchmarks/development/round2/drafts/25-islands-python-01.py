import sys
with open(sys.argv[1]) as f:
    g = [list(map(int, s.split(","))) for s in f]
unseen = set(range(len(g)))
sizes = []
while unseen:
    todo = [unseen.pop()]
    for u in todo:
        for v, connected in enumerate(g[u]):
            if connected and v in unseen:
                unseen.remove(v)
                todo.append(v)
    sizes.append(len(todo))
print(len(sizes), max(sizes))
