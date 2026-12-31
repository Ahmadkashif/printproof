"""The demo: proof the flyer that comes with the tool and write a page about it."""
from __future__ import annotations

import base64
import html
import json
import time
from pathlib import Path

from .checks import CHECKS
from .proof import proof

HERE = Path(__file__).parent / "bundled"
# Where to put the marks on the picture, in percent. The tool gives the page, not the place, so these are set by hand.
PLACE = {"font": (5, 51), "blurry": (46, 36), "colour": (84, 85), "transparency": (70, 85), "hidden": (42, 91), "undrawn": (34, 91), "script": (95, 4)}


def write(out: Path) -> None:
    t = time.time()
    r = proof(HERE / "flyer.pdf")
    took = time.time() - t
    kinds = [c for c in CHECKS if any(f.check == c for f in r.findings)]
    e = html.escape
    marks, items = "", ""
    for n, k in enumerate(kinds, 1):
        c, mine = CHECKS[k], [f for f in r.findings if f.check == k]
        x, y = PLACE[k]
        marks += f'<button class="mark" data-k="{k}" style="left:{x}%;top:{y}%" aria-label="Mark {n}: {e(c.title)}" aria-pressed="false">{n}</button>'
        what = "".join(f"<li>{e(f.what[0].upper() + f.what[1:])}</li>" for f in mine)
        items += (f'<li class="fault" data-k="{k}" data-for="{c.matters}"><button class="head" aria-expanded="false"><b>{n}</b><span>{e(c.title)}</span></button>'
                  f'<div class="more"><ul>{what}</ul><p>{e(c.why)}</p><p><strong>Fix:</strong> {e(c.fix)}</p></div></li>')
        print(f"{n}. {c.title}: " + "; ".join(f.what for f in mine))
    d = json.loads((HERE / "results.json").read_text())
    tot = d["total"]
    bars = "".join(f'<tr><th scope="row">{e(c["title"])}</th><td class="bar"><i style="width:{100 * c["found"] / c["faults"]:.0f}%"></i><s style="width:{100 * c["simple"] / c["faults"]:.0f}%"></s></td>'
                   f'<td>{c["found"]}</td><td>{c["simple"]}</td><td>{c["faults"]}</td></tr>' for c in d["checks"])
    img = base64.b64encode((HERE / "flyer.png").read_bytes()).decode()
    page = (HERE / "page.html").read_text()
    for k, v in {"IMG": img, "MARKS": marks, "ITEMS": items, "BARS": bars, "KINDS": len(kinds), "FAULTS": tot["faults"], "FOUND": tot["found"], "SIMPLE": tot["simple"], "GOOD": tot["good"],
                 "GOODFLAG": tot["good_flagged"], "SIMPLEFLAG": tot["simple_good_flagged"], "CLAIM": tot["claim"]}.items():
        page = page.replace("{{" + k + "}}", str(v))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print(f"\n{len(kinds)} kinds of fault in the flyer, found in {took:.2f} s.")
    print(f"On {tot['faults']} public test files set aside, each with one known fault: {tot['found']} found, a simple search {tot['simple']}.")
    print(f"On {tot['good']} good files: {tot['good_flagged']} wrongly flagged, by the simple search {tot['simple_good_flagged']}.\nPage: {out}")
