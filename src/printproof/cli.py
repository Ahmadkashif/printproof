from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checks import CHECKS
from .proof import Report, Unreadable, proof

FOR = {"print": "on paper", "archive": "in an archive", "both": "on paper and in an archive"}


def clean(s: str) -> str:
    return "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in s)


def pages(p: list[int]) -> str:
    if not p:
        return "whole file"
    return ("page " if len(p) == 1 else "pages ") + ", ".join(map(str, p[:6])) + (f" and {len(p) - 6} more" if len(p) > 6 else "")


def show(name: str, r: Report, purpose: str | None) -> bool:
    found = [f for f in r.findings if purpose is None or f.matters in (purpose, "both")]
    print(f"{clean(name)}: {'no faults found' if not found else f'{len(found)} faults' if len(found) > 1 else '1 fault'}, {r.pages} page{'s' * (r.pages != 1)}")
    last = None
    for f in found:
        c = CHECKS[f.check]
        if f.check != last:
            print(f"  {c.title}\n      {c.why} {c.fix}")
        last = f.check
        print(f"    - {clean(f.what)} ({pages(f.pages)}; matters {FOR[f.matters]})")
    for s in r.skipped:
        print(f"  Not checked: {clean(s)}")
    return bool(found or r.skipped)


def main() -> None:
    ap = argparse.ArgumentParser(prog="printproof", description="Finds faults that make a PDF come out wrong on paper or in an archive.")
    ap.add_argument("files", nargs="+", metavar="FILE", help="PDF files, or the word demo")
    ap.add_argument("--for", dest="purpose", choices=["print", "archive"], help="show only what matters there")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="demo/index.html", help="where demo writes the page")
    a = ap.parse_args()
    if a.files == ["demo"]:
        from .demo import write
        write(Path(a.out))
        return
    bad, rows = False, []
    for name in a.files:
        try:
            r = proof(name)
        except (OSError, Unreadable) as e:
            print(f"printproof: cannot read {clean(name)}: {getattr(e, 'strerror', None) or e}", file=sys.stderr)
            rows.append({"file": name, "error": type(e).__name__})
            bad = True
            continue
        if a.json:
            found = [f for f in r.findings if a.purpose is None or f.matters in (a.purpose, "both")]
            rows.append({"file": name, "pages": r.pages, "says_it_is": r.claim, "faults": [f.json() for f in found], "not_checked": r.skipped})
            bad |= bool(found or r.skipped)
        else:
            bad |= show(name, r, a.purpose)
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
    sys.exit(int(bad))


if __name__ == "__main__":
    main()
