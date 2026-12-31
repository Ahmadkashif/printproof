"""The simple method to compare with: look at every object in the file for telling entries, without drawing the pages."""
import re
from pypdf import PdfReader
from pypdf.generic import StreamObject
from printproof.fonts import get
from printproof.proof import KNOWN, STILL


def scan(path) -> set:
    out = set()
    try:
        r = PdfReader(path, strict=False)
        if r.is_encrypted: return {"locked"}
        ids = {(n, g) for g, t in r.xref.items() for n in t} | {(n, 0) for n in r.xref_objStm}
        todo = [get(r.trailer["/Root"])]
        for n, g in sorted(ids):
            try: todo.append(get(r.get_object(n)))
            except Exception: pass
    except Exception:
        return out
    seen, dicts, text = set(), [], ""
    while todo:
        o = todo.pop()
        if id(o) in seen: continue
        seen.add(id(o))
        if isinstance(o, dict):
            dicts.append(o); todo += [v for v in o.values() if isinstance(v, (dict, list))]
            text += " " + " ".join(str(v) for v in o.values() if isinstance(v, str))
            if isinstance(o, StreamObject) and o.get("/Subtype") != "/Image" and "/Length1" not in o:
                try: text += "\n" + o.get_data()[:20000].decode("latin-1")
                except Exception: pass
        elif isinstance(o, list):
            todo += [v for v in o if isinstance(v, (dict, list))]; text += " " + " ".join(str(v) for v in o if isinstance(v, str))
    intent = any(d.get("/S") == "/GTS_PDFA1" for d in dicts)
    if not intent and (re.search(r"/Device(RGB|CMYK|Gray)", text) or re.search(r"(?m)[\d.]\s+(rg|RG|k|K|g|G)\s", text)): out.add("colour")
    for d in dicts:
        sub, has = str(get(d.get("/Subtype"))), lambda *k: any(x in d for x in k)
        if d.get("/Type") == "/Font" and sub in ("/Type1", "/TrueType", "/MMType1") and not any(k in (get(d.get("/FontDescriptor")) or {}) for k in ("/FontFile", "/FontFile2", "/FontFile3")): out.add("font")
        if has("/TR", "/HTP") or "/TR2" in d and get(d["/TR2"]) != "/Default" or "/HalftoneType" in d and get(d["/HalftoneType"]) not in (1, 5): out.add("device")
        if sub == "/Image" and (has("/Alternates", "/OPI") or str(get(d.get("/Interpolate"))) == "True"): out.add("image")
        if sub == "/PS" or sub == "/Form" and (has("/PS", "/Ref", "/OPI") or d.get("/Subtype2") == "/PS"): out.add("outside")
        if not intent and (sub == "/Image" and has("/SMask") or any(k in d and float(get(d[k])) < 1 for k in ("/ca", "/CA")) or has("/BM") and get(d["/BM"]) != "/Normal"): out.add("transparency")
        if get(d.get("/OPM")) == 1 and any(str(get(d.get(k))) == "True" for k in ("/op", "/OP")): out.add("overprint")
        if "/Rect" in d and "/Subtype" in d:
            if sub not in KNOWN: out.add("media")
            f = get(d.get("/F"))
            if sub != "/Popup" and (f is None or not int(f) & 4 or int(f) & 291): out.add("hidden")
            if "/AP" not in d and sub not in ("/Popup", "/Link"): out.add("undrawn")
            elif "/AP" in d and set(get(d["/AP"])) - {"/N"}: out.add("undrawn")
        if str(get(d.get("/NeedAppearances"))) == "True": out.add("undrawn")
        if has("/AA", "/XFA") or "/S" in d and str(get(d["/S"])) in {"/" + x for x in "Launch Sound Movie ResetForm ImportData Hide SetOCGState Rendition Trans GoTo3DView JavaScript set-state no-op".split()}: out.add("script")
    if re.search(r"/(DeviceN|Separation)", text):
        inks = {}
        for d in dicts:
            for v in d.values():
                v = get(v)
                if isinstance(v, list) and v and get(v[0]) == "/Separation" and inks.setdefault(str(get(v[1])), str(v[2:])) != str(v[2:]): out.add("spot")
    return out
