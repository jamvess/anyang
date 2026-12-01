"""Copy the Word-finished preview to the final docx, renaming the font to TH Sarabun New.

The preview is laid out with TH SarabunPSK (installed on the build machine, same metrics),
so the page numbers in the tables of contents are computed with real glyph widths.
"""
import sys
import zipfile

src, dst, src_font, dst_font = sys.argv[1:5]
try:
    open(dst, "ab").close()
except PermissionError:
    sys.exit(f"ERROR: {dst} is open in Word. Close it and run make.sh again.")
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
    for it in zi.infolist():
        if it.filename.endswith("/"):
            continue
        data = zi.read(it.filename)
        if it.filename.endswith(".xml"):
            data = data.decode("utf-8").replace(src_font, dst_font).encode("utf-8")
        if it.filename == "word/settings.xml" and b"hideSpellingErrors" not in data:
            # Word's Thai proofing underlines many valid Thai words; hide the squiggles in this file only
            # (display only: nothing is printed or exported either way)
            data = data.replace(b'<w:displayBackgroundShape/>',
                                b'<w:displayBackgroundShape/><w:hideSpellingErrors/><w:hideGrammaticalErrors/>', 1)
        zo.writestr(it, data)
print("wrote", dst)
