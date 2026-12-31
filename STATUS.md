# Status: done

- **Tests, from a clean copy:** `18 passed in 3.18s`
- **Demo:** `uv run printproof demo` (under 1 second, offline, same page from a clean copy)
- Run on 2026-12-31.

| Criterion | Evidence |
|---|---|
| 1. Colour and its relatives | `test_colour_*`, `test_default_colour_space_must_be_in_the_drawing_itself`, `test_transparency_overprint_and_device`, `test_two_recipes_for_one_ink` |
| 2. Letters | `test_font_that_is_not_in_the_file`, `test_letters_and_widths` |
| 3. Images, notes, actions, protection | `test_blurry_counts_the_size_on_paper`, `test_notes_and_scripts`, `test_locked` |
| 4. Reason and fix | `test_flyer` |
| 5. Command line and damaged files | `test_cli`, `test_damaged_files_never_crash`; 10,000 damaged files (`study/fuzz.txt`) |
| 6. Score | 228 of 247 known faults, simple search 156; 0 of 450 good files flagged, simple search 16 (`study/final.json`) |

## Known gaps

- The name promises a print check, but the public answers are archive rules. Bleed, ink limits and PDF/X are not checked.
- The blurry check has no public answers, only our own test files.
- Hardly tried on everyday PDFs: about a dozen that came with a Linux system.
- The score was run again after a fault in the index of the test files, and after a change for damaged files. The README explains both.
