# printproof: what it must do

**User:** someone about to send a PDF to a print shop or put it in an archive, who doesn't know the terms of the trade.

## Criteria

1. It finds colour, transparency, overprint, spot colour and printer-setting faults where they are used, also inside nested drawings, and leaves unused settings alone.
2. It finds fonts that are not in the file, letters without a shape and widths that don't match, by reading the font itself. Invisible text is exempt where the rule says so.
3. It finds images with too few pixels for their printed size, notes that won't print or have no drawing, media, scripts and protection.
4. Every fault comes with the page, the reason, the fix, and whether it matters for print, an archive or both.
5. The command line gives an exit code and JSON, and a damaged file gets a plain message, never a crash.
6. On public test files set aside, it finds more of the known faults than a simple search does, and flags fewer good files. The figures shown are those of the score.

## Out of scope

Certificates of conformity, PDF/X, bleed, trim, ink limits, thin lines, repairing the file, and showing the exact spot of a fault.
