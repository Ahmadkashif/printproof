"""The checks: what each one looks for, why it matters, what to do. Words are ours, clause numbers are of ISO 19005-2."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Check:
    key: str
    title: str
    why: str
    fix: str
    matters: str  # "print", "archive" or "both"
    clause: str


CHECKS = {c.key: c for c in [
    Check("font", "A font is not in the file", "Another machine will use a different font, and lines can move or letters can change.", "Export again with all fonts embedded.", "both", "6.2.11.4.1"),
    Check("letters", "Some letters have no shape", "The font in the file lacks these letters, so they come out as empty boxes or gaps.", "Embed the whole font, or type these letters in another font.", "both", "6.2.11.4.1, 6.2.11.8"),
    Check("widths", "Letter widths don't match the font", "One program goes by the list of widths and another by the font, so the spacing differs.", "Export the file again from its source. If it stays, use another copy of the font.", "both", "6.2.11.5"),
    Check("colour", "Colours are not defined", "The numbers for red, green and blue, or for the inks, mean something else on every device.", "Export with a colour profile (an output intent) of the same kind as the colours.", "both", "6.2.4.3, 6.2.4.4"),
    Check("transparency", "See-through parts have no colour space to mix in", "Each program picks its own way to mix the colours, so shadows and overlaps can shift.", "Set a blending colour space for the page, add an output intent, or flatten the see-through parts.", "both", "6.2.10"),
    Check("overprint", "Overprinting may drop colours", "Inks are set to print over each other in a way that programs treat differently.", "Turn off overprint mode, or keep these colours in plain CMYK.", "print", "6.2.4.2"),
    Check("spot", "Spot colours don't agree", "The same ink name has two recipes, or no recipe, so its stand-in colour is unsure.", "Give each spot colour one definition in the whole file.", "both", "6.2.4.4"),
    Check("device", "The file changes the printer's own settings", "It carries tone curves or screens made for one certain printer.", "Export without transfer functions and custom halftones.", "print", "6.2.5"),
    Check("image", "An image may be swapped or smoothed", "The image has a stand-in version, or asks the program to smooth it, and programs do that differently.", "Place the final image, and export without image interpolation.", "both", "6.2.8"),
    Check("outside", "Part of the page comes from elsewhere", "It needs another file, or code that only some printers run.", "Place the content itself in the file.", "both", "6.2.9"),
    Check("hidden", "A note or field won't print", "It is not marked for printing, or it is hidden, so it is missing on paper.", "Mark it for printing, or remove it.", "both", "6.3.2"),
    Check("undrawn", "A note or field has no fixed look", "The file doesn't say how it is drawn, so each program draws it differently or not at all.", "Flatten notes and form fields before you export.", "both", "6.3.3, 6.4.1"),
    Check("media", "It has sound, film or 3D", "This can't be printed, and old players stop working.", "Replace it with a picture.", "archive", "6.3.1"),
    Check("script", "It runs actions or scripts", "The page can change by itself when it is opened or clicked.", "Remove the actions, scripts and script-driven forms.", "archive", "6.5.1, 6.5.2, 6.4.2"),
    Check("locked", "The file is locked or encrypted", "A printer or an archive may not be able to open it, now or later.", "Save a copy without protection.", "both", "6.1.3"),
    Check("blurry", "An image has too few pixels for its size", "It will look soft or blocky on paper.", "Place a larger version of the image, or print it smaller.", "print", "none, our own check"),
]}
