"""Draw the flyer of the demo, a PDF with faults put in on purpose, and its picture."""
import math, subprocess, zlib
from pathlib import Path

W, H, w, h = 420, 595, 66, 44
px = bytearray()
for y in range(h):  # a low, blocky picture: sun over hills
    for x in range(w):
        sky = (250 - y * 2, 196 - y, 120 + y)
        c = (255, 236, 150) if math.hypot(x - 46, y - 15) < 8 else sky
        if y > 27 + 5 * math.sin(x / 9): c = (92, 128, 74)
        if y > 33 + 4 * math.sin(x / 6 + 2): c = (54, 92, 60)
        px += bytes(c)
draw = f"""0.98 0.95 0.88 rg 0 0 {W} {H} re f
q 380 0 0 253 20 322 cm /Im Do Q
0.75 0.22 0.17 rg 20 262 380 74 re f
1 1 1 rg BT /F1 44 Tf 36 283 Td (Open garden day) Tj ET
0.2 0.16 0.13 rg BT /F1 19 Tf 36 218 Td (Saturday 14 March, 9 to 12) Tj 0 -28 Td (Seeds, soup and a plant swap) Tj 0 -28 Td (Bring a pot and a friend) Tj ET
q /Half gs 0.16 0.38 0.55 rg 330 92 m 330 131 298 163 259 163 c 220 163 188 131 188 92 c 188 53 220 21 259 21 c 298 21 330 53 330 92 c f Q
q /Half gs 0.95 0.7 0.1 rg 400 92 m 400 131 368 163 329 163 c 290 163 258 131 258 92 c 258 53 290 21 329 21 c 368 21 400 53 400 92 c f Q
0.2 0.16 0.13 rg BT /F1 14 Tf 36 40 Td (Free entry) Tj ET
""".encode()
z = lambda d, b: b"<< " + d.encode() + b" /Filter /FlateDecode /Length %d >>\nstream\n" % len(zlib.compress(b)) + zlib.compress(b) + b"\nendstream"
objs = [b"<< /Type /Catalog /Pages 2 0 R /OpenAction 8 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Contents 4 0 R /Annots [7 0 R] /Resources << /Font << /F1 5 0 R >> /XObject << /Im 6 0 R >> /ExtGState << /Half << /ca 0.7 >> >> >> >>".encode(),
        z("", draw), b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
        z(f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceRGB /BitsPerComponent 8", bytes(px)),
        b"<< /Type /Annot /Subtype /Text /Rect [150 36 170 56] /Contents (Is this still right?) >>", b"<< /S /JavaScript /JS (app.beep\\(0\\);) >>"]
out, at = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n", []
for i, o in enumerate(objs, 1):
    at.append(len(out)); out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
x = len(out)
out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
base = Path("src/printproof/bundled"); (base / "flyer.pdf").write_bytes(out)
subprocess.run(["pdftoppm", "-r", "110", "-png", "-singlefile", "-hide-annotations", base / "flyer.pdf", base / "flyer"], check=True)
