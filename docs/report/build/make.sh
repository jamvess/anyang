#!/bin/sh
# Build the progress report. Run from the repo root on Windows (Git Bash):  sh docs/report/build/make.sh
# Needs: Node, Microsoft Word, apps/api/.venv (pymupdf), and the font TH SarabunPSK for the page count.
set -e
B=docs/report/build
O=$B/out
PY=apps/api/.venv/Scripts/python.exe
LAYOUT_FONT="${LAYOUT_FONT:-TH SarabunPSK}"   # font used to lay out and count pages
FINAL_FONT="TH Sarabun New"                  # font written into the final docx
mkdir -p $O
[ -d $B/node_modules/docx ] || (cd $B && npm install --silent)
$PY $B/render_figs.py "$(pwd)"
node $B/build.js "$(pwd)" "$O/raw.docx" "$LAYOUT_FONT"
PYTHONIOENCODING=utf-8 $PY $B/inject.py "$O/raw.docx" "$O/raw.docx" "$LAYOUT_FONT"
powershell -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -aw $B/finish.ps1)" \
  -In "$(cygpath -aw $O/raw.docx)" -OutDocx "$(cygpath -aw $O/preview.docx)" -OutPdf "$(cygpath -aw $O/preview.pdf)"
PYTHONIOENCODING=utf-8 $PY $B/split.py "$O/preview.pdf"
$PY $B/finalize.py "$O/preview.docx" docs/report/progress-report-draft.docx "$LAYOUT_FONT" "$FINAL_FONT"
