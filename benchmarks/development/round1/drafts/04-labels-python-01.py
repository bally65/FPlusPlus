import sys
from collections import Counter
with open(sys.argv[1], encoding="utf-8") as f:
    labels = [line[:-1] for line in f]
counts = Counter(labels)
winner, frequency = counts.most_common(1)[0]
print(len(counts), frequency, labels.index(winner), len(winner))
