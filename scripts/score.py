"""Score the corpus files. `score.py design` prints mistakes; `score.py final` scores the files set aside."""
import json, logging, sys, time, warnings
from pathlib import Path
sys.path.insert(0, "scripts")
from printproof.proof import proof
logging.disable(50); warnings.simplefilter("ignore")
# clause of ISO 19005-2 (and 19005-1 for the other sets), topic numbers in the corpus (None: all), checks that may answer
TWO = [("6.1.3", {2}, "locked"), ("6.2.4.2", {2}, "overprint"), ("6.2.4.3", None, "colour"), ("6.2.4.5", None, "colour"), ("6.2.4.4", {1}, "colour"), ("6.2.4.4", {2, 3}, "spot"), ("6.2.5", {1, 2, 3}, "device"), ("6.2.8.1", None, "image"),
       ("6.2.9.1", None, "outside"), ("6.2.9.2", None, "outside"), ("6.2.9.3", None, "outside"), ("6.2.10", None, "transparency colour"), ("6.2.11.4.1", {1}, "font"), ("6.2.11.4.1", {2}, "letters"), ("6.2.11.5", None, "widths"),
       ("6.2.11.8", None, "letters"), ("6.3.1", None, "media"), ("6.3.2", None, "hidden"), ("6.3.3", None, "undrawn"), ("6.4.1", None, "script undrawn"), ("6.4.2", None, "script"), ("6.5.1", None, "script"), ("6.5.2", None, "script")]


ONE = [("6.1.3", None, "locked"), ("6.2.3.3", None, "colour"), ("6.2.3.4", None, "colour"), ("6.2.4", {1, 2, 3}, "image"), ("6.2.5", None, "outside"), ("6.2.6", None, "outside"), ("6.2.7", None, "outside"), ("6.2.8", {1, 2}, "device"),
       ("6.3.4", None, "font"), ("6.3.5", {1}, "letters"), ("6.3.6", None, "widths"), ("6.5.2", None, "media"), ("6.5.3", {2}, "hidden"), ("6.5.3", {4}, "undrawn"), ("6.6.1", None, "script"), ("6.6.2", None, "script"), ("6.9", {1}, "undrawn"), ("6.9", {2}, "script")]
# Where the two part 1 sets number their topics in another way than the rules
FIX = {("PDF_A-1b", "6.1.3"): None, ("PDF_A-1b", "6.5.3", 1): "undrawn", ("Isartor test files", "6.2.2", 1): "colour"}


def wanted(x):
    key = (x["set"], x["clause"], x["t"])
    if x["set"] == "Isartor test files" and x["clause"] == "6.1.3" and x["t"] != 2:
        return None
    for k in (key, key[:2]):
        if k in FIX:
            return FIX[k].split() if FIX[k] else None
    for clause, topics, checks in TWO if x["set"] == "PDF_A-2b" else ONE:
        if x["clause"] == clause and (topics is None or x["t"] in topics):
            return checks.split()
    return None


def look(x):
    try:
        r = proof(x["path"])
        return sorted({f.check for f in r.findings if f.check != "blurry"}), [f"{f.check}: {f.what}" for f in r.findings if f.check != "blurry"], r.skipped, r.claim
    except Exception as e:
        return None, [f"{type(e).__name__}: {e}"[:150]], [], None


if __name__ == "__main__":
    from simple import scan
    final = sys.argv[1] == "final"
    rows = [x for x in json.load(open("data/index.json")) if (x["part"] != "design") == final and not (x["set"] != "PDF_A-2b" and x["clause"].startswith("6.4"))]
    res, t0 = {}, time.time()
    for x in rows:
        want = wanted(x) if x["fail"] else None
        got, what, skipped, claim = look(x)
        easy = scan(x["path"])
        name = Path(x["path"]).stem.replace("veraPDF test suite ", "")
        r = res.setdefault(x["set"], {"files": 0, "not opened": 0, "partly read": 0, "faults": 0, "found": 0, "simple found": 0, "claim says fine": 0, "other files": 0, "other flagged": 0, "simple other flagged": 0, "by check": {}, "mistakes": [], "extra": []})
        r["files"] += 1; r["not opened"] += got is None; r["partly read"] += bool(skipped)
        got = got or []
        if want:
            ok, ok2 = bool(set(got) & set(want)), bool(set(easy) & set(want))
            r["faults"] += 1; r["found"] += ok; r["simple found"] += ok2; r["claim says fine"] += bool(claim)
            c = r["by check"].setdefault(want[0], [0, 0, 0]); c[0] += 1; c[1] += ok; c[2] += ok2
            if not ok: r["mistakes"].append([name, "missed " + " or ".join(want), what, skipped, x["note"][-160:]])
            more = [w for w in what if w.split(":")[0] not in want]
            if more: r["extra"].append([name, *more])
        else:
            r["other files"] += 1; r["other flagged"] += bool(got); r["simple other flagged"] += bool(easy)
            if got: r["mistakes"].append([name, "pass" if not x["fail"] else "fails another rule", what, skipped, x["note"][-160:]])
    for k, r in res.items():
        print(k, {a: b for a, b in r.items() if a not in ("mistakes", "extra", "by check")}); print("  ", r["by check"])
        for m in r["mistakes"]: print("   ", m)
        for m in r["extra"]: print("    also:", m)
    if final:
        for r in res.values():
            for m in r["mistakes"]: m.pop()
        Path("study/final.json").write_text(json.dumps(res, indent=1))
    print(round(time.time() - t0, 1), "s")
