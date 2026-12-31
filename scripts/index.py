"""List the corpus files with rule, expected result and the note inside the file. Splits them by a hash of the name."""
import hashlib, json, re, sys
from pathlib import Path
from pypdf import PdfReader
import logging; logging.disable(50)
out = []
for p in sorted(Path("data/corpus").rglob("*.pdf")):
    m = re.search(r"([\d-]+?)-t0*(\d+)-(pass|fail)-(\w+)", p.name)
    top = p.parts[2]
    if not m or top not in ("PDF_A-1b", "PDF_A-2b", "Isartor test files"): continue
    try:
        r = PdfReader(p); note = " | ".join(str(o.title) for o in sum(([x] if not isinstance(x, list) else x for x in r.outline), []) if hasattr(o, "title"))
    except Exception as e: note = "?" + type(e).__name__
    part = "design" if top == "PDF_A-2b" and hashlib.sha256(("printproof" + p.name).encode()).digest()[0] % 2 == 0 else "test" if top == "PDF_A-2b" else "other"
    out.append({"path": str(p), "set": top, "clause": m[1].strip("-").replace("-", "."), "t": int(m[2]), "fail": m[3] == "fail", "note": note, "part": part})
Path("data/index.json").write_text(json.dumps(out, indent=1))
import collections; print(collections.Counter((x["set"], x["part"], x["fail"]) for x in out))
