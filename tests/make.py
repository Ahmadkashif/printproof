"""Build small PDFs and fonts for the tests, so that no one else's file is needed."""
import io
import zlib

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


def icc(kind=b"RGB "):
    """The first 128 bytes of a profile are all that the check reads."""
    b = bytearray(132)
    b[12:16], b[16:20], b[36:40] = b"prtr", kind, b"acsp"
    return bytes(b)


def ttf(width=600, blank=False):
    """A font with the letter A, 1000 units to the em; `blank` leaves its shape out, as a bad font trimmer would."""
    pen = TTGlyphPen(None)
    if not blank:
        pen.moveTo((50, 0)); pen.lineTo((300, 700)); pen.lineTo((550, 0)); pen.closePath()
    f = FontBuilder(1000, isTTF=True)
    f.setupGlyphOrder([".notdef", "A"])
    f.setupCharacterMap({65: "A"})
    f.setupGlyf({".notdef": TTGlyphPen(None).glyph(), "A": pen.glyph()})
    f.setupHorizontalMetrics({".notdef": (500, 0), "A": (width, 0)})
    f.setupHorizontalHeader(ascent=800, descent=-200)
    f.setupNameTable({"familyName": "Test"}); f.setupOS2(); f.setupPost()
    out = io.BytesIO(); f.save(out)
    return out.getvalue()


def pdf(draw="", res="", page="", root="", more=(), intent=None):
    """One page. `more` gives objects from number 10 on: text, or (text, bytes) for a stream."""
    if intent:
        root += " /OutputIntents [<< /Type /OutputIntent /S /GTS_PDFA1 /OutputConditionIdentifier (x) /DestOutputProfile 5 0 R >>]"
    objs = {1: f"<< /Type /Catalog /Pages 2 0 R {root} >>", 2: "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            3: f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Contents 4 0 R /Resources << {res} >> {page} >>", 4: ("", draw.encode("latin-1")), 5: ("/N 3", icc(intent or b"RGB "))}
    objs.update(enumerate(more, 10))
    out, at = b"%PDF-1.7\n", {}
    for n, o in objs.items():
        at[n] = len(out)
        if isinstance(o, tuple):
            z = zlib.compress(o[1])
            o = f"<< {o[0]} /Filter /FlateDecode /Length {len(z)} >>\nstream\n".encode() + z + b"\nendstream"
        out += b"%d 0 obj\n" % n + (o if isinstance(o, bytes) else o.encode("latin-1")) + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 1\n0000000000 65535 f \n" + b"".join(b"%d 1\n%010d 00000 n \n" % (n, a) for n, a in at.items())
    return out + b"trailer\n<< /Size 99 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % x


def with_font(text="(A) Tj", mode=0, listed=600, **k):
    font = [f"<< /Type /Font /Subtype /TrueType /BaseFont /Test /FirstChar 65 /LastChar 65 /Widths [{listed}] /Encoding /WinAnsiEncoding /FontDescriptor 11 0 R >>",
            "<< /Type /FontDescriptor /FontName /Test /Flags 32 /FontFile2 12 0 R >>", ("", ttf(**k))]
    return pdf(f"BT {mode} Tr /F 20 Tf 50 50 Td {text} ET", "/Font << /F 10 0 R >>", more=font, intent=b"RGB ")
