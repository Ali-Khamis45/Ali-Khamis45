#!/usr/bin/env python3
"""One-off helper: turn the Fraunces variable font into tools/glyphs.json.

SVGs shown in a GitHub README cannot load web fonts, so the display type is
drawn as outlines. This script stores the outlines, advances and kerning that
tools/build.py needs, so the build itself has no dependencies.

Needs: pip install fonttools uharfbuzz
Usage: extract_glyphs.py Fraunces.ttf Fraunces-Italic.ttf tools/glyphs.json

Fraunces is licensed under the SIL Open Font License 1.1
(https://github.com/undercasetype/Fraunces).
"""
import io
import json
import sys

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

CHARS = "".join(chr(c) for c in range(32, 127)) + "—–·’…×→↗"

FACES = {
    # name: (source index, axis location)
    "display": (0, {"wght": 600, "opsz": 144, "SOFT": 0, "WONK": 0}),
    "text": (0, {"wght": 500, "opsz": 36, "SOFT": 0, "WONK": 0}),
    "italic": (1, {"wght": 400, "opsz": 144, "SOFT": 0, "WONK": 0}),
}


def extract(path, location):
    font = instancer.instantiateVariableFont(TTFont(path), location)
    buf = io.BytesIO()
    font.save(buf)
    data = buf.getvalue()

    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]

    glyphs = {}
    for ch in CHARS:
        name = cmap.get(ord(ch))
        if not name:
            continue
        pen = SVGPathPen(glyph_set, ntos=lambda v: str(int(round(v))))
        # flip the y axis so the outlines are in SVG coordinates
        glyph_set[name].draw(TransformPen(pen, (1, 0, 0, -1, 0, 0)))
        glyphs[ch] = {"d": pen.getCommands(), "adv": hmtx[name][0]}

    hb_font = hb.Font(hb.Face(data))
    kern = {}
    present = list(glyphs)
    for a in present:
        for b in present:
            if a == " " or b == " ":
                continue
            buf2 = hb.Buffer()
            buf2.add_str(a + b)
            buf2.guess_segment_properties()
            hb.shape(hb_font, buf2, {"kern": True, "liga": False})
            if len(buf2.glyph_positions) != 2:
                continue
            delta = buf2.glyph_positions[0].x_advance - glyphs[a]["adv"]
            if delta:
                kern[a + b] = delta

    os2 = font["OS/2"]
    return {
        "upm": upm,
        "cap": getattr(os2, "sCapHeight", 700),
        "xh": getattr(os2, "sxHeight", 480),
        "glyphs": glyphs,
        "kern": kern,
    }


def main():
    roman, italic, out = sys.argv[1:4]
    sources = [roman, italic]
    faces = {name: extract(sources[i], loc) for name, (i, loc) in FACES.items()}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(faces, f, ensure_ascii=False, separators=(",", ":"))
    for name, face in faces.items():
        print(name, len(face["glyphs"]), "glyphs", len(face["kern"]), "kern pairs")


if __name__ == "__main__":
    main()
