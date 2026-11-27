#!/usr/bin/env python3
"""Customize pandoc's default reference.docx into a styled template.

Typography: IvyPresto Headline for the title, IvyStyle Sans everywhere else,
WashU red (#A51417) accents, tightened margins, styled captions and quotes.
"""
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

ACCENT = RGBColor(0xA5, 0x14, 0x17)  # WashU red
DARK = RGBColor(0x1A, 0x1A, 0x1A)
GRAY = RGBColor(0x59, 0x59, 0x59)
TITLE_FONT = "IvyPresto Headline"
BODY_FONT = "IvyStyle Sans"
HEAD_FONT = "IvyStyle Sans"

doc = Document("reference_default.docx")

# Page geometry
for section in doc.sections:
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.9)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

styles = doc.styles

def set_font(style, name=BODY_FONT, size=None, color=None, bold=None, italic=None):
    f = style.font
    f.name = name
    if size is not None:
        f.size = Pt(size)
    if color is not None:
        f.color.rgb = color
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic

# Body styles
for sname in ("Normal", "Body Text", "First Paragraph", "Compact"):
    if sname in [s.name for s in styles]:
        st = styles[sname]
        set_font(st, BODY_FONT, 10.5, DARK)
        pf = st.paragraph_format
        pf.space_after = Pt(8)
        pf.line_spacing = 1.15

# Title block
st = styles["Title"]
set_font(st, TITLE_FONT, 28, DARK, bold=False)
st.paragraph_format.space_after = Pt(2)

if "Subtitle" in [s.name for s in styles]:
    st = styles["Subtitle"]
    set_font(st, HEAD_FONT, 12, ACCENT, bold=False, italic=False)
    st.paragraph_format.space_after = Pt(4)

for sname in ("Author", "Date"):
    if sname in [s.name for s in styles]:
        set_font(styles[sname], HEAD_FONT, 10, GRAY)

# Headings
h1 = styles["Heading 1"]
set_font(h1, HEAD_FONT, 16, ACCENT, bold=True)
h1.paragraph_format.space_before = Pt(20)
h1.paragraph_format.space_after = Pt(6)

h2 = styles["Heading 2"]
set_font(h2, HEAD_FONT, 12.5, DARK, bold=True)
h2.paragraph_format.space_before = Pt(14)
h2.paragraph_format.space_after = Pt(4)

h3 = styles["Heading 3"]
set_font(h3, HEAD_FONT, 11, GRAY, bold=True, italic=False)
h3.paragraph_format.space_before = Pt(10)
h3.paragraph_format.space_after = Pt(3)

# Block quotes (pull quotes)
if "Block Text" in [s.name for s in styles]:
    bq = styles["Block Text"]
    set_font(bq, BODY_FONT, 11.5, GRAY, italic=True)
    bq.paragraph_format.space_before = Pt(10)
    bq.paragraph_format.space_after = Pt(10)
    bq.paragraph_format.left_indent = Inches(0.4)
    bq.paragraph_format.right_indent = Inches(0.4)

# Figure captions
for sname in ("Image Caption", "Caption", "Table Caption"):
    if sname in [s.name for s in styles]:
        st = styles[sname]
        set_font(st, HEAD_FONT, 8.5, GRAY, italic=False)
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        st.paragraph_format.space_before = Pt(4)
        st.paragraph_format.space_after = Pt(12)

# Center figures
if "Figure" in [s.name for s in styles]:
    fg = styles["Figure"]
    fg.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fg.paragraph_format.space_before = Pt(10)

doc.save("reference.docx")
print("reference.docx written")
