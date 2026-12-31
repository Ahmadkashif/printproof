"""Walk through every page as a printer would, and collect faults."""
from __future__ import annotations

import hashlib
import logging
import math
from dataclasses import dataclass, field

from pypdf import PdfReader
from pypdf.generic import ContentStream, DictionaryObject, NameObject, StreamObject

from .checks import CHECKS
from .fonts import Font, get

logging.getLogger("pypdf").setLevel(logging.CRITICAL)
logging.getLogger("fontTools").setLevel(logging.CRITICAL)
DEVICE = {"/DeviceRGB": "RGB", "/RGB": "RGB", "/DeviceCMYK": "CMYK", "/CMYK": "CMYK", "/DeviceGray": "Gray", "/G": "Gray"}
SAID = {"RGB": "RGB (screen) colours", "CMYK": "CMYK (ink) colours", "Gray": "black and grey"}
BLENDS = {"/" + x for x in "Normal Compatible Multiply Screen Overlay Darken Lighten ColorDodge ColorBurn HardLight SoftLight Difference Exclusion Hue Saturation Color Luminosity".split()}
KNOWN = {"/" + x for x in "Text Link FreeText Line Square Circle Polygon PolyLine Highlight Underline Squiggly StrikeOut Stamp Caret Ink Popup FileAttachment Widget PrinterMark TrapNet Watermark Redact".split()}
STILL = {"/" + x for x in "GoTo GoToR GoToE Thread URI Named SubmitForm".split()}
PROCESS = {"/Cyan", "/Magenta", "/Yellow", "/Black", "/None", "/All"}
LOW_DPI, OPERATIONS = 150, 400_000


@dataclass
class Finding:
    check: str
    what: str
    pages: list[int] = field(default_factory=list)  # empty: the whole file
    matters: str = ""  # print, archive or both; the check's own unless this case is milder

    def json(self) -> dict:
        c = CHECKS[self.check]
        return {"check": self.check, "title": c.title, "what": self.what, "pages": self.pages, "why": c.why, "fix": c.fix, "matters": self.matters or c.matters, "clause": c.clause}


@dataclass
class Report:
    findings: list[Finding]
    pages: int = 0
    skipped: list[str] = field(default_factory=list)  # what could not be looked at
    claim: str | None = None  # what the file says about itself


class State:
    """The part of the graphics state that the checks need."""

    def __init__(self, other: "State | None" = None):
        if other:
            self.__dict__.update(other.__dict__)
        else:
            self.fill = self.stroke = "/DeviceGray"
            self.fill_pattern = self.stroke_pattern = None
            self.mode, self.font, self.ctm = 0, None, (1, 0, 0, 1, 0, 0)
            self.op = self.OP = False
            self.opm = 0


def times(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3], a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def same(o, depth: int = 0) -> str:
    """A text that is equal for equal objects, whatever their numbers or packing."""
    o = get(o)
    if depth > 12:
        return "..."
    if isinstance(o, StreamObject):
        rest = {k: v for k, v in o.items() if k not in ("/Length", "/Filter", "/DecodeParms")}
        return hashlib.sha256(o.get_data()).hexdigest() + str(sorted((k, same(v, depth + 1)) for k, v in rest.items()))
    if isinstance(o, dict):
        return str(sorted((k, same(v, depth + 1)) for k, v in o.items()))
    if isinstance(o, list):
        return str([same(v, depth + 1) for v in o])
    return str(float(o)) if isinstance(o, (int, float)) and not isinstance(o, bool) else str(o)


class Proof:
    def __init__(self, reader: PdfReader):
        self.r, self.found, self.fonts, self.spots = reader, {}, {}, {}
        self.skipped: list[str] = []
        self.page = 0
        self.root = get(reader.trailer["/Root"])
        self.left = OPERATIONS
        self.stack: list = []
        self.see_through = False

    def add(self, check: str, what: str, matters: str = "") -> None:
        f = self.found.setdefault((check, what), Finding(check, what, matters=matters or CHECKS[check].matters))
        if self.page and self.page not in f.pages:
            f.pages.append(self.page)

    def skip(self, what: str) -> None:
        if what not in self.skipped:
            self.skipped.append(what)

    # The file as a whole
    def run(self) -> Report:
        self.intent = None
        for part, what in ((self.output_intent, "the colour profile of the file"), (self.actions_of_file, "the actions and forms of the file")):
            try:
                part()
            except Exception as e:  # a damaged file: say so and go on
                self.skip(f"{what} could not be read ({type(e).__name__})")
        for n, page in enumerate(self.r.pages, 1):
            self.page, self.see_through = n, False
            try:
                self.one_page(page)
            except RecursionError:
                self.skip(f"page {n} is nested too deeply")
            except Exception as e:
                self.skip(f"page {n} could not be read to the end ({type(e).__name__})")
        order = list(CHECKS)
        return Report(sorted(self.found.values(), key=lambda f: (order.index(f.check), f.pages, f.what)), self.page, self.skipped, claim(self.root))

    def output_intent(self) -> None:
        """Set the kind of colour the file is made for: RGB, CMYK or Gray."""
        for o in get(self.root.get("/OutputIntents")) or []:
            o = get(o)
            if o.get("/S") not in ("/GTS_PDFA1", "/GTS_PDFX"):
                continue
            p = get(o.get("/DestOutputProfile"))
            if p is not None:
                kind = p.get_data()[16:20]
                self.intent = {b"RGB ": "RGB", b"CMYK": "CMYK", b"GRAY": "Gray"}.get(kind)
                return
            if o.get("/S") == "/GTS_PDFX" and "/OutputConditionIdentifier" in o:
                self.intent = "CMYK"  # a named printing condition
                return

    def actions_of_file(self) -> None:
        self.page = 0
        self.action(self.root.get("/OpenAction"), "when the file is opened")
        if "/AA" in self.root:
            self.add("script", "actions of the whole file")
        names = get(self.root.get("/Names")) or {}
        if "/JavaScript" in names:
            self.add("script", "JavaScript in the file")
        form = get(self.root.get("/AcroForm"))
        if form:
            if "/XFA" in form or get(self.root.get("/NeedsRendering")) == True:  # noqa: E712
                self.add("script", "a form that is built by script (XFA)")
            if get(form.get("/NeedAppearances")) == True:  # noqa: E712
                self.add("undrawn", "the form asks each program to draw its fields")
            seen, todo = set(), list(get(form.get("/Fields")) or [])
            while todo:
                f = get(todo.pop())
                if id(f) in seen or not isinstance(f, dict):
                    continue
                seen.add(id(f))
                todo += get(f.get("/Kids")) or []
                self.triggers(f, "a form field")
        seen, todo = set(), [get(self.root.get("/Outlines"))]
        while todo:
            o = todo.pop()
            if not isinstance(o, dict) or id(o) in seen:
                continue
            seen.add(id(o))
            self.action(o.get("/A"), "in the bookmarks")
            todo += [get(o.get(k)) for k in ("/First", "/Next") if k in o]

    def triggers(self, o, who: str) -> None:
        if "/AA" in o:
            self.add("script", f"{who} acts by itself")

    def action(self, a, where: str, depth: int = 0) -> None:
        a = get(a)
        if isinstance(a, list):
            for x in a if depth else []:
                self.action(x, where, depth + 1)
            return
        if not isinstance(a, dict) or depth > 20:
            return
        kind = str(get(a.get("/S")))
        if kind not in STILL:
            self.add("script", f"{'JavaScript' if kind == '/JavaScript' else kind.lstrip('/') + ' action'} {where}")
        elif kind == "/Named" and get(a.get("/N")) not in ("/NextPage", "/PrevPage", "/FirstPage", "/LastPage"):
            self.add("script", f"a command of one certain program {where}")
        self.action(a.get("/Next"), where, depth + 1)

    # One page
    def one_page(self, page) -> None:
        if "/AA" in page:
            self.add("script", "the page acts by itself")
        res = get(page.get("/Resources")) or DictionaryObject()
        group = get(page.get("/Group")) or {}
        if "/CS" in group:
            self.colour(group["/CS"], res, "to mix see-through parts")
        content = page.get("/Contents")
        if content is not None:
            self.content(get(content), res, State())
        for a in get(page.get("/Annots")) or []:
            a = get(a)
            if isinstance(a, dict):
                self.note(a, res)
        if self.see_through and not self.intent and "/CS" not in group:
            self.add("transparency", "see-through parts on a page without a colour space to mix them in")

    def note(self, a, res) -> None:
        kind = str(get(a.get("/Subtype")))
        name = "a form field" if kind == "/Widget" else f"a {kind.lstrip('/')} note"
        if kind not in KNOWN:
            self.add("media", {"/3D": "a 3D model", "/Sound": "a sound", "/Movie": "a film", "/Screen": "a media player"}.get(kind, name))
        flags = get(a.get("/F"))
        if kind != "/Popup" and (flags is None or not int(flags) & 4) or flags is not None and int(flags) & (1 | 2 | 32 | 256):
            self.add("hidden", f"{name} is {'not marked for printing' if not flags or not int(flags) & 4 else 'marked as hidden or changing'}", "archive" if kind == "/Link" else "")
        look = get(a.get("/AP"))
        rect = [float(get(x)) for x in get(a.get("/Rect")) or [0, 0, 1, 1]]
        if look is None:
            if kind not in ("/Popup", "/Link") and not (rect[0] == rect[2] and rect[1] == rect[3]):
                self.add("undrawn", f"{name} has no drawing of its own")
        else:
            normal = get(look.get("/N"))
            button = kind == "/Widget" and self.field_type(a) == "/Btn"
            stream = isinstance(normal, StreamObject)
            if set(look) - {"/N"}:
                self.add("undrawn", f"{name} looks different when it is touched", "archive")
            elif normal is None or button == stream:
                self.add("undrawn", f"{name} has a drawing of the wrong kind")
            for s in [normal] if stream else list((normal or {}).values()):
                s = get(s)
                if isinstance(s, StreamObject):
                    self.form(s, res, State())
        if kind == "/Widget" and ("/A" in a or "/AA" in a):
            self.add("script", "a form field acts by itself")
        else:
            self.triggers(a, name)
            self.action(a.get("/A"), f"in {name}")

    def field_type(self, a) -> str | None:
        for _ in range(20):
            if "/FT" in a:
                return get(a["/FT"])
            if "/Parent" not in a:
                return None
            a = get(a["/Parent"])

    # Colours
    def colour(self, cs, res, use: str, depth: int = 0) -> None:
        cs = get(cs)
        if depth > 8 or cs is None:
            return
        name = str(get(cs[0])) if isinstance(cs, list) and cs else str(cs)
        spaces = get(res.get("/ColorSpace")) or {}
        if name in DEVICE:
            kind = DEVICE[name]
            default = get(spaces.get("/Default" + kind))
            if default is not None and depth < 8:
                if default != cs and not (isinstance(default, str) and default in DEVICE):
                    return self.colour(default, DictionaryObject(), use, depth + 1)
            if self.intent != kind and not (kind == "Gray" and self.intent):
                self.add("colour", f"{SAID[kind]} {use}, " + ("but the file is made for " + self.intent if self.intent else "with no colour profile to go by"),
                         "both" if kind == "RGB" or kind == "CMYK" and self.intent else "archive")  # printers expect plain ink colours and black
        elif isinstance(cs, str):
            if name in spaces and get(spaces[name]) != cs:
                self.colour(spaces[name], res, use, depth + 1)
        elif name in ("/Indexed", "/I", "/Pattern"):
            if len(cs) > 1:
                self.colour(cs[1], res, use, depth + 1)
        elif name in ("/Separation", "/DeviceN"):
            self.spot(cs, name)
            self.colour(cs[2], res, use, depth + 1)

    def spot(self, cs, name: str) -> None:
        if name == "/Separation":
            ink = str(get(cs[1]))
            recipe = same(cs[2]) + same(cs[3])
            if self.spots.setdefault(ink, recipe) != recipe:
                self.add("spot", f"the ink {ink.lstrip('/')} has two recipes")
            return
        more = (get(cs[4]) if len(cs) > 4 else None) or {}
        recipes = get(more.get("/Colorants")) or {}
        process = {str(get(x)) for x in get((get(more.get("/Process")) or {}).get("/Components")) or []}
        for ink in map(str, map(get, get(cs[1]))):
            if ink not in recipes and ink not in PROCESS | process:
                self.add("spot", f"the ink {ink.lstrip('/')} has no recipe")
        for r in recipes.values():
            r = get(r)
            if isinstance(r, list) and len(r) > 3:
                self.spot(r, str(get(r[0])))

    def is_icc_cmyk(self, cs, res) -> bool:
        cs = get(cs)
        spaces = get(res.get("/ColorSpace")) or {}
        if isinstance(cs, str) and cs in spaces:
            cs = get(spaces[cs])
        elif cs in ("/DeviceCMYK", "/CMYK") and "/DefaultCMYK" in spaces:
            cs = get(spaces["/DefaultCMYK"])
        return isinstance(cs, list) and get(cs[0]) == "/ICCBased" and get(get(cs[1]).get("/N")) == 4

    def paint(self, s: State, res, fill: bool, stroke: bool, what: str) -> None:
        for on, cs, pattern, over in ((fill, s.fill, s.fill_pattern, s.op), (stroke, s.stroke, s.stroke_pattern, s.OP)):
            if not on:
                continue
            if pattern is not None:
                self.pattern(pattern, cs, res, s, what)
            else:
                self.colour(cs, res, what)
            if over and s.opm == 1 and self.is_icc_cmyk(cs, res):
                self.add("overprint", "overprint mode with CMYK colours that have a profile")

    def pattern(self, p, cs, res, s: State, what: str) -> None:
        if get(p.get("/PatternType")) == 2:
            if "/ExtGState" in p:
                self.settings(get(p["/ExtGState"]), State(s), res)
            sh = get(p.get("/Shading")) or {}
            self.colour(sh.get("/ColorSpace"), res, "in a blend")
            return
        if get(p.get("/PaintType")) == 2:
            self.colour(cs, res, what)
        self.form(p, res, State(), pattern=True)

    # Content
    def settings(self, g, s: State, res) -> None:
        """A graphics state dictionary."""
        num = lambda k: float(get(g[k]))
        if "/TR" in g or "/TR2" in g and get(g["/TR2"]) != "/Default":
            self.add("device", "tone curves (a transfer function)")
        if "/HTP" in g:
            self.add("device", "its own screen position")
        self.halftone(get(g.get("/HT")))
        for k in ("/CA", "/ca"):
            if k in g and num(k) < 1:
                self.see_through = True
        if "/BM" in g:
            modes = get(g["/BM"])
            modes = [get(m) for m in modes] if isinstance(modes, list) else [modes]
            for m in modes:
                if m not in BLENDS:
                    self.add("transparency", f"an unknown way to mix colours ({str(m).lstrip('/')})")
            if any(m not in ("/Normal", "/Compatible") for m in modes[:1]):
                self.see_through = True
        mask = get(g.get("/SMask"))
        if isinstance(mask, dict):
            self.see_through = True
            if isinstance(get(mask.get("/G")), StreamObject):
                self.form(get(mask["/G"]), res, State())
        if "/OP" in g:
            s.OP = get(g["/OP"]) == True  # noqa: E712
            s.op = s.OP
        if "/op" in g:
            s.op = get(g["/op"]) == True  # noqa: E712
        if "/OPM" in g:
            s.opm = int(get(g["/OPM"]))
        if "/Font" in g:
            s.font = get(get(g["/Font"])[0])

    def halftone(self, h) -> None:
        if not isinstance(h, dict):
            return
        kind = get(h.get("/HalftoneType"))
        if kind not in (1, 5) or "/HalftoneName" in h:
            self.add("device", "its own printing screen (halftone)")
        elif kind == 5:
            for k, x in h.items():
                if isinstance(get(x), dict):
                    self.halftone(get(x))

    def form(self, f, res, s: State, pattern: bool = False) -> None:
        if any(f is x for x in self.stack) or len(self.stack) > 25:
            return
        if not pattern:
            if "/OPI" in f or "/PS" in f or get(f.get("/Subtype2")) == "/PS":
                self.add("outside", "PostScript code or a stand-in for another file inside a drawing")
            if "/Ref" in f:
                self.add("outside", "a page of another file")
            group = get(f.get("/Group"))
            if isinstance(group, dict) and get(group.get("/S")) == "/Transparency":
                self.see_through = True
                if "/CS" in group:
                    self.colour(group["/CS"], res, "to mix see-through parts")
        m = [float(get(x)) for x in get(f.get("/Matrix")) or (1, 0, 0, 1, 0, 0)]
        s.ctm = times(m, s.ctm)
        self.stack.append(f)
        try:
            self.content(f, get(f["/Resources"]) if "/Resources" in f else res, s)
        finally:
            self.stack.pop()

    def image(self, d, res, s: State, inline: bool = False) -> None:
        val = lambda *ks: next((get(d[k]) for k in ks if k in d), None)
        if "/Alternates" in d:
            self.add("image", "an image has a stand-in version")
        if "/OPI" in d:
            self.add("image", "an image stands in for another file")
        if val("/Interpolate", "/I") == True:  # noqa: E712
            self.add("image", "an image asks to be smoothed")
        mask = val("/ImageMask", "/IM") == True  # noqa: E712
        if mask:
            self.paint(s, res, True, False, "in an image")
        elif (cs := val("/ColorSpace", "/CS")) is not None:
            self.colour(cs, res, "in an image")
            if s.op and s.opm == 1 and self.is_icc_cmyk(cs, res):
                self.add("overprint", "overprint mode with CMYK colours that have a profile")
        soft = val("/SMask")
        if isinstance(soft, StreamObject) or val("/SMaskInData") in (1, 2):
            self.see_through = True
        if isinstance(soft, StreamObject) and get(soft.get("/Interpolate")) == True:  # noqa: E712
            self.add("image", "an image asks to be smoothed")
        w, h = val("/Width", "/W"), val("/Height", "/H")
        a, b, c, e = s.ctm[:4]
        wide, high = math.hypot(a, b) / 72, math.hypot(c, e) / 72
        if w and h and wide * high >= 1:  # smaller than a square inch doesn't matter much
            dpi = min(w / wide, h / high)
            if dpi < LOW_DPI:
                self.add("blurry", f"an image of {w} by {h} pixels is {wide:.1f} by {high:.1f} inches large, {dpi:.0f} pixels an inch")

    def text(self, parts, s: State) -> None:
        if s.font is None:
            return
        if id(s.font) not in self.fonts:
            self.fonts[id(s.font)] = Font(s.font)
        f = self.fonts[id(s.font)]
        raw = [getattr(p, "original_bytes", None) or (p if isinstance(p, bytes) else str(p).encode("latin-1", "replace")) for p in parts if isinstance(p, (str, bytes))]
        if f.type == "/Type3":
            self.type3(f.d, b"".join(raw), s)
            return
        seen = s.mode != 3
        if not f.embedded:
            if seen and any(raw):
                self.add("font", f.name)
            return
        if f.program is None or f.type == "/Type0" and f.cmap is None:
            self.skip(f"the letters of the font {f.name}")
            return
        for p in raw:
            for n, c in f.codes(p):
                there, listed, real = f.look(n, c)
                if there is False:
                    self.add("letters", f"{f.name}")
                elif seen and listed is not None and real is not None and abs(listed - real) > 1:
                    self.add("widths", f"{f.name}")
        if f.trouble:
            self.skip(f"some letters of the font {f.name}")

    def type3(self, d, raw: bytes, s: State) -> None:
        if any(d is x for x in self.stack):
            return
        procs, names, at = get(d.get("/CharProcs")) or {}, {}, 0
        for x in get((get(d.get("/Encoding")) or {}).get("/Differences")) or []:
            x = get(x)
            if isinstance(x, (int, float)):
                at = int(x)
            else:
                names[at], at = str(x), at + 1
        self.stack.append(d)
        try:
            for c in sorted(set(raw)):
                proc = get(procs.get(names.get(c)))
                if isinstance(proc, StreamObject) and not any(proc is x for x in self.stack):
                    self.stack.append(proc)
                    self.content(proc, get(d.get("/Resources")) or DictionaryObject(), State(s))
                    self.stack.pop()
        finally:
            self.stack.pop()

    def content(self, stream, res, s: State) -> None:
        keep: list[State] = []
        part = lambda kind, name: get((get(res.get(kind)) or {}).get(name))
        for args, op in ContentStream(stream, self.r).operations:
            self.left -= 1
            if self.left < 0:
                self.skip("the end of the file, because it draws too much")
                return
            op = op.decode("latin-1") if isinstance(op, bytes) else op
            if op == "q":
                keep.append(State(s))
            elif op == "Q":
                if keep:
                    s = keep.pop()
            elif op == "cm" and len(args) == 6:
                s.ctm = times([float(x) for x in args], s.ctm)
            elif op == "gs":
                g = part("/ExtGState", args[0])
                if isinstance(g, dict):
                    self.settings(g, s, res)
            elif op in ("g", "rg", "k", "G", "RG", "K"):
                cs = {"g": "/DeviceGray", "rg": "/DeviceRGB", "k": "/DeviceCMYK"}[op.lower()]
                if op.islower():
                    s.fill, s.fill_pattern = cs, None
                else:
                    s.stroke, s.stroke_pattern = cs, None
            elif op == "cs":
                s.fill, s.fill_pattern = args[0], None
            elif op == "CS":
                s.stroke, s.stroke_pattern = args[0], None
            elif op in ("scn", "SCN", "sc", "SC") and args and isinstance(args[-1], NameObject):
                p = part("/Pattern", args[-1])
                if op.islower():
                    s.fill_pattern = p
                else:
                    s.stroke_pattern = p
            elif op in ("f", "F", "f*", "b", "b*", "B", "B*", "S", "s"):
                self.paint(s, res, op not in "Ss", op not in ("f", "F", "f*"), "in a drawing")
            elif op == "sh":
                sh = part("/Shading", args[0])
                if sh:
                    self.colour(sh.get("/ColorSpace"), res, "in a blend")
            elif op == "Tr":
                s.mode = int(args[0])
            elif op == "Tf":
                s.font = part("/Font", args[0])
            elif op in ("Tj", "'", '"', "TJ"):
                parts = list(args[0]) if op == "TJ" else [args[-1]]
                if any(isinstance(p, (str, bytes)) and len(p) for p in parts):
                    self.paint(s, res, s.mode in (0, 2, 4, 6), s.mode in (1, 2, 5, 6), "in text")
                    self.text(parts, s)
            elif op == "INLINE IMAGE":
                self.image(args["settings"], res, s, True)
            elif op == "ri":
                pass
            elif op == "Do":
                x = part("/XObject", args[0])
                if not isinstance(x, dict):
                    continue
                kind = get(x.get("/Subtype"))
                if kind == "/Image":
                    self.image(x, res, s)
                elif kind == "/PS":
                    self.add("outside", "PostScript code")
                elif kind == "/Form":
                    self.form(x, res, State(s))


def claim(root) -> str | None:
    """What the file says it is, from its own description."""
    import re
    try:
        x = get(root["/Metadata"]).get_data().decode("utf-8", "replace")
    except Exception:
        return None
    part = re.search(r"pdfaid:part\s*(?:=\s*[\"']|>)\s*(\d)", x)
    level = re.search(r"pdfaid:conformance\s*(?:=\s*[\"']|>)\s*(\w)", x)
    return f"PDF/A-{part[1]}{level[1].lower() if level else ''}" if part else None


class Unreadable(ValueError):
    """The file is no PDF, or it is damaged too badly to open."""


def proof(source) -> Report:
    """`source` is a path or an open binary file. Raises Unreadable, or OSError for a file that isn't there."""
    try:
        return _proof(source)
    except OSError:
        raise
    except Exception as e:  # a damaged file can make the PDF library fail in many ways
        raise Unreadable(f"this is not a PDF that can be opened ({type(e).__name__})") from e


def _proof(source) -> Report:
    r = PdfReader(source, strict=False)
    if r.is_encrypted:
        locked = Finding("locked", "the file is encrypted", matters="both")
        try:
            if not r.decrypt(""):
                return Report([locked], 0, ["everything else, because the file needs a password"])
            rep = Proof(r).run()
        except Exception as e:
            return Report([locked], 0, [f"everything else, because this protection can't be opened here ({type(e).__name__})"])
        rep.findings.append(locked)
        return rep
    return Proof(r).run()
