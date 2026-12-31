"""Each test names the criterion of docs/SPEC.md that it covers."""
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from make import pdf, with_font

from printproof.checks import CHECKS
from printproof.proof import Unreadable, proof

FLYER = Path("src/printproof/bundled/flyer.pdf")


def got(data):
    r = proof(io.BytesIO(data))
    assert not r.skipped, r.skipped
    return {f.check for f in r.findings}


def run(*a):
    return subprocess.run([sys.executable, "-m", "printproof.cli", *map(str, a)], capture_output=True, text=True)


# 1. Faults of colour are found where the colour is used, however deep
RGB = "1 0 0 rg 0 0 9 9 re f"


def test_colour_needs_a_profile_of_the_same_kind():
    assert got(pdf(RGB)) == {"colour"}
    assert got(pdf(RGB, intent=b"RGB ")) == set()
    assert got(pdf(RGB, intent=b"CMYK")) == {"colour"}
    assert got(pdf("0 g 0 0 9 9 re f", intent=b"CMYK")) == set()


def test_colour_that_is_set_but_never_used_is_fine():
    assert got(pdf("1 0 0 rg")) == set()
    assert got(pdf("q 1 0 0 rg Q /Cs cs 0 0 9 9 re f", "/ColorSpace << /Cs [/ICCBased 5 0 R] >>")) == set()


def test_colour_two_drawings_deep():
    inner = ("/Type /XObject /Subtype /Form /BBox [0 0 9 9] /Resources << >>", RGB.encode())
    outer = ("/Type /XObject /Subtype /Form /BBox [0 0 9 9] /Resources << /XObject << /B 11 0 R >> >>", b"/B Do")
    assert got(pdf("/A Do", "/XObject << /A 10 0 R >>", more=[outer, inner])) == {"colour"}


def test_default_colour_space_must_be_in_the_drawing_itself():
    page = "/ColorSpace << /DefaultRGB [/ICCBased 5 0 R] >>"
    assert got(pdf(RGB, page)) == set()
    form = ("/Type /XObject /Subtype /Form /BBox [0 0 9 9] /Resources << >>", RGB.encode())
    assert got(pdf("/A Do", page + " /XObject << /A 10 0 R >>", more=[form])) == {"colour"}


def test_drawing_that_contains_itself_ends():
    form = ("/Type /XObject /Subtype /Form /BBox [0 0 9 9] /Resources << /XObject << /A 10 0 R >> >>", b"/A Do " + RGB.encode())
    assert got(pdf("/A Do", "/XObject << /A 10 0 R >>", more=[form])) == {"colour"}


def test_transparency_overprint_and_device():
    gs = lambda g: pdf("/G gs", f"/ExtGState << /G << {g} >> >>")
    assert got(gs("/ca 0.5")) == {"transparency"}
    assert got(gs("/ca 1 /BM /Normal")) == set()
    assert got(gs("/TR /Identity")) == {"device"}
    assert got(gs("/TR2 /Default")) == set()
    over = lambda on: pdf("/G gs /Cs cs 0 0 0 1 sc 0 0 9 9 re f", f"/ExtGState << /G << /op {on} /OPM 1 >> >> /ColorSpace << /Cs [/ICCBased 10 0 R] >>", more=[("/N 4", b"x")])
    assert got(over("true")) == {"overprint"}
    assert got(over("false")) == set()


def test_two_recipes_for_one_ink():
    ink = lambda n: f"[/Separation /Gold /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 1] /C1 [{n} 0 0] /N 1 >>]"
    two = lambda a, b: pdf("/A cs 1 sc 0 0 9 9 re f /B cs 1 sc 0 0 9 9 re f", f"/ColorSpace << /A {ink(a)} /B {ink(b)} >>", intent=b"RGB ")
    assert got(two("1", "0.5")) == {"spot"}
    assert got(two("1", "1.0")) == set()  # the same number, written in another way


# 2. Faults of letters are found from the font itself
def test_font_that_is_not_in_the_file():
    no = lambda mode: pdf(f"BT {mode} Tr /F 20 Tf (A) Tj ET", "/Font << /F << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >>", intent=b"RGB ")
    assert got(no(0)) == {"font"}
    assert got(no(3)) == set()  # invisible text, as in scanned pages


def test_letters_and_widths():
    assert got(with_font()) == set()
    assert got(with_font("(AB) Tj")) == {"letters"}  # the font has no B
    assert got(with_font(listed=601)) == set()
    assert got(with_font(listed=640)) == {"widths"}
    assert got(with_font(listed=640, mode=3)) == set()
    assert got(with_font("[(A) -20 <41>] TJ")) == set()


# 3. Faults outside the drawing: images, notes, actions, protection
def test_blurry_counts_the_size_on_paper():
    img = [("/Type /XObject /Subtype /Image /Width 300 /Height 300 /ColorSpace /DeviceRGB /BitsPerComponent 8", bytes(270000))]
    at = lambda size, more="": pdf(f"q {size} 0 0 {size} 0 0 cm {more} /I Do Q", "/XObject << /I 10 0 R >>", more=img, intent=b"RGB ")
    assert got(at(144)) == set()  # 2 inches: exactly 150
    assert got(at(150)) == {"blurry"}
    assert got(at(100, "2 0 0 2 0 0 cm")) == {"blurry"}  # two enlargements
    assert got(at(100, "0 1 -1 0 0 0 cm")) == set()  # turned


def test_notes_and_scripts():
    note = lambda s: pdf(page=f"/Annots [<< /Type /Annot /Subtype {s} >>]", more=[("/Type /XObject /Subtype /Form /BBox [0 0 9 9]", b"")])
    assert got(note("/Square /F 4 /Rect [0 0 9 9] /AP << /N 10 0 R >>")) == set()
    assert got(note("/Square /F 6 /Rect [0 0 9 9] /AP << /N 10 0 R >>")) == {"hidden"}
    assert got(note("/Square /F 4 /Rect [0 0 9 9]")) == {"undrawn"}
    assert got(note("/Movie /F 4 /Rect [0 0 9 9] /AP << /N 10 0 R >>")) == {"media"}
    assert got(note("/Link /F 4 /Rect [0 0 9 9] /A << /S /URI /URI (x) >>")) == set()
    assert got(note("/Link /F 4 /Rect [0 0 9 9] /A << /S /URI /URI (x) /Next << /S /Launch >> >>")) == {"script"}


def test_actions_that_go_in_a_circle_end():
    assert got(pdf(root="/OpenAction 10 0 R", more=["<< /S /JavaScript /JS (x) /Next 10 0 R >>"])) == {"script"}


def test_locked(tmp_path):
    from pypdf import PdfReader, PdfWriter
    for password in ("", "secret"):
        w = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf(RGB))))
        w.encrypt(password, "owner", algorithm="RC4-128")
        b = io.BytesIO(); w.write(b)
        r = proof(b)
        assert "locked" in {f.check for f in r.findings}
        assert bool(r.skipped) == bool(password)  # says what it couldn't look at


# 4. Every finding says what, where, why and how to fix it
def test_flyer():
    r = proof(FLYER)
    assert {f.check for f in r.findings} == {"font", "colour", "transparency", "hidden", "undrawn", "script", "blurry"}
    for f in r.findings:
        d = f.json()
        assert d["what"] and d["why"] and d["fix"] and d["matters"] in ("print", "archive", "both")
        assert f.pages == ([] if f.check == "script" else [1])


# 5. The command line: exit code, JSON, purpose, damaged files
def test_cli(tmp_path):
    good, bad = tmp_path / "good.pdf", tmp_path / "bad\x1b[31m.pdf"
    good.write_bytes(pdf()); bad.write_bytes(b"not a pdf")
    assert (r := run(good)).returncode == 0 and "no faults found" in r.stdout
    assert (r := run(FLYER)).returncode == 1 and "Helvetica-Bold (page 1" in r.stdout
    assert "JavaScript" not in run(FLYER, "--for", "print").stdout
    r = run(bad, good, "--json")
    assert r.returncode == 1 and len(json.loads(r.stdout)) == 2 and "Traceback" not in r.stderr and "\x1b" not in r.stderr
    assert run(tmp_path / "none.pdf").returncode == 1


def test_damaged_files_never_crash():
    import random
    rnd, whole = random.Random(3), [FLYER.read_bytes(), with_font(), pdf(RGB, intent=b"CMYK")]
    for _ in range(600):
        b = bytearray(rnd.choice(whole))
        for _ in range(rnd.randint(1, 12)):
            b[rnd.randrange(len(b))] = rnd.randrange(256)
        try:
            proof(io.BytesIO(bytes(b)))
        except Unreadable:
            pass


# 6. The public score is the one that is shown
def test_score_figures_match():
    b = json.loads(Path("src/printproof/bundled/results.json").read_text())
    s = json.loads(Path("study/final.json").read_text()).values()
    assert b["total"]["found"] == sum(x["found"] for x in s) == sum(c["found"] for c in b["checks"])
    assert b["total"]["faults"] == sum(x["faults"] for x in s) and b["total"]["found"] > b["total"]["simple"]
    assert f"{b['total']['found']} of {b['total']['faults']}" in Path("README.md").read_text()


def test_demo_page_is_one_file(tmp_path):
    assert run("demo", "--out", tmp_path / "x.html").returncode == 0
    page = (tmp_path / "x.html").read_text()
    assert "{{" not in page and not re.search(r'(src|href)="(?!data:|https://github.com/veraPDF)', page)
