import sys
total = empty = width = 0
with open(sys.argv[1], encoding="utf-8") as f:
    for line in f:
        fields = line.rstrip("\n").split("::")
        total += len(fields)
        empty += fields.count("")
        width = max(width, len(fields))
print(total, empty, width)
