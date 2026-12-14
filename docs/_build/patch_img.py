import io, re
p = "build_prep.py"
s = io.open(p, encoding="utf-8").read()

if "def r_image" not in s:
    s = s.replace(
        'RENDER = {\n    "title": r_title,',
        'def r_image(doc, payload):\n'
        '    path, caption = payload\n'
        '    pic = doc.add_paragraph()\n'
        '    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER\n'
        '    pic.paragraph_format.space_before = Pt(4)\n'
        '    pic.paragraph_format.space_after = Pt(2)\n'
        '    pic.add_run().add_picture(path, width=Cm(17.0))\n'
        '    cap = doc.add_paragraph()\n'
        '    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER\n'
        '    cap.paragraph_format.space_after = Pt(10)\n'
        '    r = cap.add_run(caption)\n'
        '    r.italic = True\n'
        '    r.font.size = Pt(9)\n'
        '    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)\n\n\n'
        'RENDER = {\n    "title": r_title,', 1)
    s = s.replace('"spacer": r_spacer, "pagebreak": r_pagebreak,',
                  '"spacer": r_spacer, "pagebreak": r_pagebreak, "image": r_image,', 1)
    io.open(p, "w", encoding="utf-8").write(s)
    print("renderer added")
else:
    print("renderer already present")

# confirm the imports the renderer needs are there
for need in ("WD_ALIGN_PARAGRAPH", "RGBColor", "Cm", "Pt"):
    print(need, "import ok" if re.search(r"import.*\b%s\b" % need, s) else "MISSING")
