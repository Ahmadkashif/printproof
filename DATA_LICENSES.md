# Data and licences

All fetched on 2026-12-31. No third-party file is in this repo.

| Source | Used for | Terms, as read | In the repo |
|---|---|---|---|
| veraPDF corpus, https://github.com/veraPDF/veraPDF-corpus, commit `bb75f4f0073d9350dfd058c0162a367e6fadf25e`, by `git clone` | Building (half of the PDF/A-2b files) and scoring (the rest, and PDF/A-1b) | "This work is licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0)" (its README) | No. Counts and file names only |
| Isartor test suite, inside the same repo, by the PDF Association | Scoring only | Its manual, page 13, grants "The right to use the Isartor test suite to check PDF validation software." and says "Redistributing all or parts of the Isartor test suite is also not allowed." It may not be used to certify products | No. Counts and file names only |
| veraPDF's rule pages, https://github.com/veraPDF/veraPDF-validation-profiles/wiki, two pages from raw.githubusercontent.com | Learning what each rule asks | "This work is licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0)" (README of the repo that the wiki belongs to; the wiki pages state no licence themselves) | No. The explanations here are in our own words |

The flyer in `src/printproof/bundled/` was drawn by `scripts/make_flyer.py`. The PDFs and the font in the tests are built by `tests/make.py`.

The picture `flyer.png` was made by poppler, which drew the text with a stand-in font of the machine, because the flyer has no font in it.

Libraries, installed and not copied: pypdf (BSD-3-Clause), fontTools (MIT).
