"""What an embedded font can draw: for each code in the text, is there a shape, and how wide is it?"""
from __future__ import annotations

import io
import re

from fontTools import agl
from fontTools.cffLib import CFFFontSet
from fontTools.encodings.MacRoman import MacRoman
from fontTools.encodings.StandardEncoding import StandardEncoding
from fontTools.misc.psCharStrings import T2WidthExtractor
from fontTools.pens.basePen import NullPen
from fontTools.t1Lib import T1Font
from fontTools.ttLib import TTFont

WIN = [agl.UV2AGL.get(ord(bytes([i]).decode("cp1252", "replace")), ".notdef") for i in range(256)]
WIN[0xA0], WIN[0xAD] = "space", "hyphen"
NAMED = {"/WinAnsiEncoding": WIN, "/MacRomanEncoding": list(MacRoman), "/StandardEncoding": list(StandardEncoding)}
get = lambda o: o.get_object() if hasattr(o, "get_object") else o


class Program:
    """An embedded font program: glyph names or numbers, and widths in thousandths."""

    def __init__(self, data: bytes, kind: str):
        self.tt = self.cff = self.t1 = None
        if kind == "t1" and not data[:4] in (b"\0\1\0\0", b"OTTO", b"true"):
            f = T1Font.__new__(T1Font)
            f.data, f.encoding = clear_type1(data), "ascii"
            f.parse()
            self.t1, self.names = f, set(f["CharStrings"])
            m = f.font.get("FontMatrix")
            self.scale = (m[0] if m else .001) * 1000
            return
        if data[:4] in (b"\0\1\0\0", b"OTTO", b"true"):
            self.tt = TTFont(io.BytesIO(data), lazy=True, fontNumber=0)
            if "CFF " not in self.tt:
                self.count = self.tt["maxp"].numGlyphs
                self.upem = self.tt["head"].unitsPerEm
                return
            self.cff = self.tt["CFF "].cff
        else:
            self.cff = CFFFontSet()
            self.cff.decompile(io.BytesIO(data), None, isCFF2=False)
        self.top = self.cff[self.cff.fontNames[0]]
        self.order = list(self.top.charset)
        self.count, self.names = len(self.order), set(self.order)
        self.is_cid = hasattr(self.top, "ROS")
        self.scale = (self.top.FontMatrix[0] if getattr(self.top, "FontMatrix", None) else .001) * 1000

    def width(self, glyph) -> float | None:
        """`glyph` is a number for TrueType and a name for the others."""
        if self.t1:
            c = self.t1["CharStrings"][glyph]
            c.draw(NullPen())
            return c.width * self.scale
        if self.cff:
            c = self.top.CharStrings[glyph]
            c.decompile()
            private = c.private
            x = T2WidthExtractor(getattr(private, "Subrs", []), c.globalSubrs, private.nominalWidthX, private.defaultWidthX)
            x.execute(c)
            return x.width * self.scale
        h = self.tt["hmtx"].metrics
        return h[self.tt.getGlyphName(glyph)][0] * 1000 / self.upem


def clear_type1(data: bytes) -> bytes:
    """Type 1 programs in PDF files keep their middle part in binary; fontTools wants to see plain sections."""
    if data[:1] == b"\x80":
        out, at = b"", 0
        while at + 6 <= len(data) and data[at] == 0x80 and data[at + 1] in (1, 2):
            n = int.from_bytes(data[at + 2: at + 6], "little")
            out, at = out + data[at + 6: at + 6 + n], at + 6 + n
        data = out
    return data


def cmap_of(enc) -> tuple[list, dict, bool] | None:
    """Code lengths and code to CID of an Encoding of a composite font. None when it isn't known here."""
    enc = get(enc)
    if enc in ("/Identity-H", "/Identity-V"):
        return [(2, 0, 0xFFFF)], {}, True
    if not hasattr(enc, "get_data") or "/UseCMap" in enc:
        return None
    text = enc.get_data().decode("latin-1")
    spaces, cids = [], {}
    for body in re.findall(r"begincodespacerange(.*?)endcodespacerange", text, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f ]+)>\s*<([0-9A-Fa-f ]+)>", body):
            spaces.append((len(a.replace(" ", "")) // 2, int(a.replace(" ", ""), 16), int(b.replace(" ", ""), 16)))
    for body in re.findall(r"begincidrange(.*?)endcidrange", text, re.S):
        for a, b, c in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\d+)", body):
            for i in range(min(int(b, 16) - int(a, 16) + 1, 65536)):
                cids[len(a) // 2, int(a, 16) + i] = int(c) + i
    for body in re.findall(r"begincidchar(.*?)endcidchar", text, re.S):
        for a, c in re.findall(r"<([0-9A-Fa-f]+)>\s*(\d+)", body):
            cids[len(a) // 2, int(a, 16)] = int(c)
    return spaces or [(2, 0, 0xFFFF)], cids, False


class Font:
    def __init__(self, d):
        self.d = d
        self.type = str(d.get("/Subtype", ""))
        self.name = re.sub("^[A-Z]{6}[+]", "", str(get(d.get("/BaseFont", "/unnamed"))).lstrip("/"))
        self.low = get(get(d["/DescendantFonts"])[0]) if self.type == "/Type0" else d
        self.desc = get(self.low.get("/FontDescriptor")) or {}
        self.file = next(((k, get(self.desc[k])) for k in ("/FontFile", "/FontFile2", "/FontFile3") if k in self.desc), None)
        self.embedded = self.file is not None or self.type == "/Type3"
        self.program, self.trouble, self.memo = None, None, {}
        if self.file:
            try:
                self.program = Program(self.file[1].get_data(), "t1" if self.file[0] == "/FontFile" else "")
            except Exception as e:
                self.trouble = type(e).__name__
        self.cmap = cmap_of(d.get("/Encoding")) if self.type == "/Type0" else None
        self.names = self.encoding() if self.type in ("/Type1", "/MMType1", "/TrueType") else None

    def encoding(self) -> list | None:
        enc, base = get(self.d.get("/Encoding")), None
        self.named = enc is not None
        if isinstance(enc, str):
            return NAMED.get(enc)
        if enc and "/BaseEncoding" in enc:
            base = NAMED.get(str(enc["/BaseEncoding"]))
        names = list(base) if base else self.built_in()
        self.differ = {}
        at = 0
        for x in get(enc.get("/Differences", [])) if enc else []:
            x = get(x)
            if isinstance(x, (int, float)):
                at = int(x)
            else:
                if at < 256:
                    names[at] = self.differ[at] = str(x)[1:]
                at += 1
        return names

    def built_in(self) -> list:
        p = self.program
        try:
            if p and p.t1:
                e = p.t1["Encoding"]
                return list(StandardEncoding) if isinstance(e, str) else [str(x) for x in e]
            if p and p.cff and not p.is_cid:
                e = p.top.Encoding
                return list(StandardEncoding) if isinstance(e, str) else list(e)
        except Exception:
            pass
        return list(StandardEncoding)

    def codes(self, text: bytes):
        if self.type != "/Type0":
            yield from ((1, c) for c in text)
            return
        spaces = self.cmap[0]
        at = 0
        while at < len(text):
            for n in sorted({s[0] for s in spaces}):
                c = int.from_bytes(text[at: at + n])
                if at + n <= len(text) and any(s[0] == n and s[1] <= c <= s[2] for s in spaces):
                    break
            else:
                n = min(s[0] for s in spaces)
                c = int.from_bytes(text[at: at + n])
            yield n, c
            at += n

    def look(self, n: int, c: int) -> tuple[bool | None, float | None, float | None]:
        """(has a shape, width in the list, width in the font). None where it can't be told."""
        if (n, c) not in self.memo:
            try:
                self.memo[n, c] = self.look_type0(n, c) if self.type == "/Type0" else self.look_simple(c)
            except Exception as e:
                self.trouble = type(e).__name__
                self.memo[n, c] = (None, None, None)
        return self.memo[n, c]

    def look_type0(self, n, c):
        p = self.program
        cid = c if self.cmap[2] else self.cmap[1].get((n, c), 0)
        listed = self.cid_widths().get(cid, float(get(self.low.get("/DW", 1000))))
        if p.cff:
            glyph = f"cid{cid:05d}" if p.is_cid else p.order[cid] if cid < p.count else None
            if p.is_cid and cid == 0:
                glyph = ".notdef"
            if glyph not in p.names or cid == 0:
                return False, None, None
            return True, listed, p.width(glyph)
        to = get(self.low.get("/CIDToGIDMap"))
        gid = cid
        if hasattr(to, "get_data"):
            if not hasattr(self, "togid"):
                self.togid = to.get_data()
            gid = int.from_bytes(self.togid[2 * cid: 2 * cid + 2])
        if gid == 0 or gid >= p.count:
            return False, None, None
        return self.cut_out(gid, listed)

    def cut_out(self, gid, listed):
        """Programs that shrink a font keep the number of a letter they drop, with an empty shape. An empty shape
        whose width is also off was dropped; a real space has the right width."""
        p = self.program
        real = p.width(gid)
        if listed is not None and abs(listed - real) > 1 and "glyf" in p.tt and p.tt["glyf"][p.tt.getGlyphName(gid)].numberOfContours == 0:
            return False, None, None
        return True, listed, real

    def cid_widths(self) -> dict:
        if not hasattr(self, "_w"):
            self._w, w, i = {}, [get(x) for x in get(self.low.get("/W", []))], 0
            while i + 1 < len(w):
                if isinstance(w[i + 1], list):
                    self._w.update((int(w[i]) + k, float(get(x))) for k, x in enumerate(w[i + 1]))
                    i += 2
                else:
                    if i + 2 < len(w):
                        self._w.update((k, float(w[i + 2])) for k in range(int(w[i]), min(int(w[i + 1]), 65535) + 1))
                    i += 3
        return self._w

    def look_simple(self, c):
        p = self.program
        first, ws = int(get(self.d.get("/FirstChar", 0))), get(self.d.get("/Widths"))
        listed = None
        if ws is not None:
            listed = float(get(ws[c - first])) if 0 <= c - first < len(ws) else float(get(self.desc.get("/MissingWidth", 0)))
        if p.tt and not p.cff:
            gid = self.truetype_glyph(c)
            return self.cut_out(gid, listed) if gid else (False, None, None)
        name = self.names[c] if self.names else None
        if name is None:
            return None, None, None
        if name == ".notdef" or name not in p.names:
            return False, None, None
        return True, listed, p.width(name)

    def truetype_glyph(self, c) -> int:
        tt = self.program.tt
        maps = {(t.platformID, t.platEncID): t.cmap for t in tt["cmap"].tables} if "cmap" in tt else {}
        gid = lambda name: tt.getGlyphID(name) if name else 0
        symbolic = int(get(self.desc.get("/Flags", 0))) & 4
        if self.named and not symbolic or self.named and (3, 1) in maps and (3, 0) not in maps:
            name = self.names[c] if self.names else None
            if name and name != ".notdef":
                uni = agl.toUnicode(name)
                if (3, 1) in maps and len(uni) == 1 and (g := maps[3, 1].get(ord(uni))):
                    return gid(g)
                if (1, 0) in maps and name in MacRoman and (g := maps[1, 0].get(list(MacRoman).index(name))):
                    return gid(g)
                if name in tt.getReverseGlyphMap():
                    return gid(name)
        if (3, 0) in maps:
            for base in (0, 0xF000, 0xF100, 0xF200):
                if g := maps[3, 0].get(base + c):
                    return gid(g)
        if (1, 0) in maps and (g := maps[1, 0].get(c)):
            return gid(g)
        if symbolic and (3, 1) in maps and (g := maps[3, 1].get(c)):
            return gid(g)
        return 0
