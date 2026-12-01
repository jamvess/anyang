"""Render every SVG in docs/report/figures to a PNG fallback in docs/report/build/out/figpng."""
import sys
from pathlib import Path

import pymupdf

root = Path(sys.argv[1])
out = root / "docs/report/build/out/figpng"
out.mkdir(parents=True, exist_ok=True)
for svg in sorted((root / "docs/report/figures").glob("*.svg")):
    pymupdf.open(svg)[0].get_pixmap(dpi=200).save(out / (svg.stem + ".png"))
print("rendered", len(list(out.glob("*.png"))), "figures")
