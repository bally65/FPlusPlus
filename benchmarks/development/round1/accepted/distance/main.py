import sys
with open(sys.argv[1]) as f:
    x, y = f.read().splitlines()
row = list(range(len(y)+1))
for i, a in enumerate(x):
    next_row = [i+1]
    for j, b in enumerate(y):
        next_row.append(min(row[j]+(a != b), row[j+1]+1, next_row[j]+1))
    row = next_row
print(row[-1])
