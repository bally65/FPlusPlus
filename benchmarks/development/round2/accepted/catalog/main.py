import sys
import json
with open(sys.argv[1], encoding="utf-8") as f:
    products = json.load(f)["products"]
print(len(products), sum("quantity" not in p for p in products),
      sum(p["price"] * p.get("quantity", 1) for p in products))
