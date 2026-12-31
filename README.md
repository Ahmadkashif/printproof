# printproof

A PDF can look right on your screen and still come out wrong at the print shop, or years later from an archive: another font, other colours, a missing note. printproof reads the file, says in plain words what can go wrong, and how to fix it.

![A flyer with seven numbered marks, next to a list of the faults](demo/screenshot.png)

## Quick start

```sh
uv run printproof flyer.pdf               # all faults
uv run printproof flyer.pdf --for print   # only what matters on paper; or --for archive
uv run printproof *.pdf --json            # for other programs
uv run printproof demo                    # proofs the flyer above, writes demo/index.html
```

The exit code is 0 when nothing was found and everything could be read, and 1 otherwise. The file stays on your computer.

## How it works

It walks through each page as a printer would, keeping track of the colour, font, size and settings in force at each step, and goes into nested drawings, patterns, masks and notes. So it reports a colour that is used, not one that is only mentioned. For letters, it opens the font in the file and looks up each letter shown: is there a shape, and is it as wide as the file says?

There are 16 checks. Fifteen follow rules for archive files (PDF/A-2, ISO 19005-2), which we read on veraPDF's public rule pages, because the ISO text isn't free. The sixteenth, for blurry images, is our own: it reports images below 150 pixels an inch when they are larger than a square inch.

The rules and the walk through the page are ordinary code. No language model is used.

## Results

The veraPDF and Isartor projects publish small PDFs that each break one known rule. The checks were built on half of veraPDF's files for part 2 of the standard. The rest was set aside for the score.

| Files set aside | Known faults | printproof | Simple search | Good files | Wrongly flagged | By simple search |
|---|---|---|---|---|---|---|
| veraPDF, part 2 | 98 | 91 | 63 | 190 | 0 | 6 |
| veraPDF, part 1 | 34 | 31 | 10 | 260 | 0 | 10 |
| Isartor, part 1 | 115 | 106 | 83 | none | | |
| **Together** | **247** | **228** | **156** | **450** | **0** | **16** |

It found 228 of 247. The simple search looks through every object in the file for telling entries, such as `/JavaScript` or a font without its data. The file's own word is no help: 246 of the 247 faulty files say that they follow the standard.

Only faults that belong to one of the 15 checks are counted as known faults. The same sets hold files that break other rules, and printproof says nothing about most of those.

What it missed: colour of text in an unusual drawing mode (4 files), note types that only part 1 forbids (6), widths (4), and 5 single cases. In two of the width files it did report the font, but as missing letters. `study/final.json` lists every miss.

About the score:

- The first run read the clause number wrongly for some Isartor files, so none of them counted. We corrected the index and scored again. The tool was the same in both runs.
- To match part 1 rule numbers to checks, we read the one-line descriptions of those files before the score.
- After the score we changed how damaged files are handled. The results stayed the same, file by file.
- These are small files made for testing. They show whether a rule is applied well, not how often real files have these faults.

We also damaged files at random 10,000 times: each time the tool gave an answer or a plain refusal (`study/fuzz.txt`).

## Limits

- **It is not a full print check.** Bleed, trim, ink limits, thin lines and PDF/X are not checked. The public files with known answers are about archives, and those rules only partly overlap with print.
- It is not a certificate. For PDF/A, use [veraPDF](https://verapdf.org), which is made for that.
- Many everyday PDFs have no colour profile, and it will say so for each of them. Many print shops accept plain CMYK and black, so with `--for print` those are left out when the file names no profile.
- The blurry check has no public answers. It is tested only on files of our own, and the limit of 150 is our choice.
- It gives the page of a fault, not the spot. The marks in the demo were placed by hand.
- Widths of fonts whose letters are drawn as pictures (Type 3) are not checked. A few old fonts can't be read; it then says what it didn't check.
- About half of the badly damaged files in the random test could not be opened at all.

## Data

The test files are not in this repo. `sh scripts/fetch.sh` downloads them, and then `uv run python scripts/score.py final` repeats the score. See [DATA_LICENSES.md](DATA_LICENSES.md).

MIT licence for the code.
