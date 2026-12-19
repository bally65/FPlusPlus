import json
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    items = json.load(f)["items"]
numbers = [item["n"] for item in items if item["active"]]
print(len(numbers), sum(numbers), max(numbers, default=0))
