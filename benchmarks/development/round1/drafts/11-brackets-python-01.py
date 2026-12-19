import sys
with open(sys.argv[1]) as f:
    text = iter(f.read())
depth = highest = 0
valid = True
quoted = False
for c in text:
    if c == '"':
        quoted = not quoted
    elif quoted:
        if c == '\\':
            next(text)
    else:
        depth += (c == '(') - (c == ')')
        highest = max(highest, depth)
        valid &= depth >= 0
print(int(valid and depth == 0), highest, depth)
