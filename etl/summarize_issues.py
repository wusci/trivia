from collections import Counter
import json

c = Counter()
total = 0

with open("out/issues.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        total += 1
        obj = json.loads(line)
        for p in obj.get("problems", []):
            c[p] += 1

print("Total issues:", total)
for k, v in c.most_common(30):
    print(f"{v:5d}  {k}")
