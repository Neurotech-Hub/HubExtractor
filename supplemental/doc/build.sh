#!/bin/bash
# Build "Supplemental Information.docx" from supplemental.md.
# Regenerate reference.docx first if make_reference.py changed:
#   .venv/bin/python make_reference.py
set -e
cd "$(dirname "$0")"
pandoc supplemental.md \
  --reference-doc=reference.docx \
  --from markdown+implicit_figures \
  --to docx \
  -o "Supplemental Information.docx"
echo "Built: Supplemental Information.docx"
