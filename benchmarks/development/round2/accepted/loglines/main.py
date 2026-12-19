import sys
with open(sys.argv[1], encoding="utf-8") as f:
    hits = [(i, len(s.rstrip('\n'))) for i, s in enumerate(f) if s.startswith("ERROR ")]
print(len(hits), max((n for _, n in hits), default=0), hits[0][0] if hits else -1)
