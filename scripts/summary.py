"""Turn study/final.json into the figures of the page, and count the good files that the simple method flags."""
import json, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, "scripts")
from simple import scan
from printproof.checks import CHECKS

res = json.load(open("study/final.json"))
rows = [x for x in json.load(open("data/index.json")) if x["part"] != "design" and not x["fail"] and not (x["set"] != "PDF_A-2b" and x["clause"].startswith("6.4"))]
flag = Counter(x["set"] for x in rows if scan(x["path"]))
good = Counter(x["set"] for x in rows)
names = {"PDF_A-2b": "veraPDF, part 2 rules", "PDF_A-1b": "veraPDF, part 1 rules", "Isartor test files": "Isartor, part 1 rules"}
sets = [{"name": n, "faults": res[k]["faults"], "found": res[k]["found"], "simple": res[k]["simple found"], "claim": res[k]["claim says fine"], "good": good[k],
         "good_flagged": sum(m[1] == "pass" for m in res[k]["mistakes"]), "simple_good_flagged": flag[k], "partly": res[k]["partly read"], "files": res[k]["files"]} for k, n in names.items()]
checks = []
for c in CHECKS:
    v = [sum(res[k]["by check"].get(c, [0, 0, 0])[i] for k in names) for i in range(3)]
    if v[0]: checks.append({"check": c, "title": CHECKS[c].title, "faults": v[0], "found": v[1], "simple": v[2]})
total = {k: sum(s[k] for s in sets) for k in sets[0] if k != "name"}
Path("src/printproof/bundled/results.json").write_text(json.dumps({"total": total, "sets": sets, "checks": checks}, indent=1))
print(json.dumps(total)); [print(s) for s in sets]; [print(c) for c in checks]
