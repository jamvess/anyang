"""Copy the Word-finished preview to the final docx, renaming the font to TH Sarabun New.

The preview is laid out with TH SarabunPSK (installed on the build machine, same metrics),
so the page numbers in the tables of contents are computed with real glyph widths.
"""
import sys
import zipfile

src, dst, src_font, dst_font = sys.argv[1:5]
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
    for it in zi.infolist():
        if it.filename.endswith("/"):
            continue
        data = zi.read(it.filename)
        if it.filename.endswith(".xml"):
            data = data.decode("utf-8").replace(src_font, dst_font).encode("utf-8")
        zo.writestr(it, data)
print("wrote", dst)
