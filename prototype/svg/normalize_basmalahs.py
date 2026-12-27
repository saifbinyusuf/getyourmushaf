#!/usr/bin/env python3
"""Normalize selected Basmalah calligraphy SVGs (#10, #03, #16, #29) for crisp multi-theme rendering.

Reads verified downloads from the conversation scratch directory, strips unused bloat,
normalizes ink colors to #111111 so Typst and HTML can retheme cleanly (E-Ink / Sepia / Dark),
tightly crops each SVG viewBox using pixel bounds rendered via Typst, writes basmalahs.json,
and renders a multi-theme visual verification strip.
"""

from __future__ import annotations

import json
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import typst

SCRATCH_SVGS = Path(
    "/Users/saifullahbinyusuf/.gemini/antigravity/brain/ad7a8e6d-654f-40d5-a37f-f8f605f0b422/scratch/basmalah_svgs"
)
ORNAMENTS_DIR = Path(__file__).parent / "ornaments"
OLD_BASMALAH = ORNAMENTS_DIR / "basmalah.svg"
OUT_JSON = ORNAMENTS_DIR / "basmalahs.json"
VERIFY_PNG = Path(
    "/Users/saifullahbinyusuf/.gemini/antigravity/brain/ad7a8e6d-654f-40d5-a37f-f8f605f0b422/scratch/basmalah_themes_verify.png"
)

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

ITEMS = [
    {
        "id": "basmalah-10",
        "src": "Bismillah_Calligraphy_2.svg",
        "file": "basmalah-10.svg",
        "label": "Calligraphic — Sweeping (#10 · CC0)",
        "wiki_file": "File:Bismillah Calligraphy 2.svg",
        "artist": "Warraich Sahib",
        "license": "CC0",
        "source": "Wikimedia Commons",
    },
    {
        "id": "basmalah-03",
        "src": "Bismillah_Calligraphy.svg",
        "file": "basmalah-03.svg",
        "label": "Calligraphic — Ornate Thuluth (#03 · CC0)",
        "wiki_file": "File:Bismillah Calligraphy.svg",
        "artist": "Asadwarraich / Mdktb",
        "license": "CC0",
        "source": "Wikimedia Commons",
    },
    {
        "id": "basmalah-16",
        "src": "Bismillah_Hir_Rahman_Nir_Raheem.svg",
        "file": "basmalah-16.svg",
        "label": "Calligraphic — Curved (#16 · CC BY-SA)",
        "wiki_file": "File:Bismillah Hir Rahman Nir Raheem.svg",
        "artist": "Warraich Sahib",
        "license": "CC BY-SA 3.0",
        "source": "Wikimedia Commons",
    },
    {
        "id": "basmalah-29",
        "src": "Basmala-wiki.svg",
        "file": "basmalah-29.svg",
        "label": "Calligraphic — Compact (#29 · CC BY-SA)",
        "wiki_file": "File:Basmala-wiki.svg",
        "artist": "أسـامـة",
        "license": "CC BY-SA 4.0",
        "source": "Wikimedia Commons",
    },
]


def decode_png_bbox(png_bytes: bytes) -> tuple[int, int, int, int, int, int]:
    """Minimal stdlib PNG decoder returning (img_w, img_h, x0, y0, x1, y1) of non-white ink pixels."""
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: list[bytes] = []
    while pos < len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        cdata = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", cdata)
        elif ctype == b"IDAT":
            idat_chunks.append(cdata)
        elif ctype == b"IEND":
            break

    assert bit_depth == 8, f"unsupported bit depth {bit_depth}"
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    raw = zlib.decompress(b"".join(idat_chunks))
    stride = width * bpp

    prev = bytearray(stride)
    rows_pos = 0

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        return b if pb <= pc else c

    x0, y0, x1, y1 = width, height, -1, -1
    for y in range(height):
        ftype = raw[rows_pos]
        rows_pos += 1
        row = bytearray(raw[rows_pos : rows_pos + stride])
        rows_pos += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                ul = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + paeth(left, up, ul)) & 0xFF
        prev = row

        for x in range(width):
            idx = x * bpp
            if bpp == 4:
                r, g, b, a = row[idx], row[idx + 1], row[idx + 2], row[idx + 3]
                is_ink = a > 12 and (r < 245 or g < 245 or b < 245)
            elif bpp == 3:
                r, g, b = row[idx], row[idx + 1], row[idx + 2]
                is_ink = r < 245 or g < 245 or b < 245
            elif bpp == 2:
                v, a = row[idx], row[idx + 1]
                is_ink = a > 12 and v < 245
            else:
                is_ink = row[idx] < 245
            if is_ink:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y

    if x1 < x0 or y1 < y0:
        raise RuntimeError("No ink pixels detected while computing SVG bounding box")
    return width, height, x0, y0, x1, y1


def tighten_viewbox(svg_bytes: bytes, orig_vb: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Render SVG directly at 1:1 viewBox proportion onto white canvas via Typst and crop tightly."""
    vx, vy, vw, vh = orig_vb
    render_w_pt = 600.0
    render_h_pt = render_w_pt * (vh / vw)
    src = f"""
#set page(width: {render_w_pt:.4f}pt, height: {render_h_pt:.4f}pt, margin: 0pt, fill: white)
#image(bytes({json.dumps(svg_bytes.decode("utf-8"))}), format: "svg", width: 100%, height: 100%, fit: "stretch")
"""
    png = typst.compile(src.encode("utf-8"), format="png", ppi=144.0)
    iw, ih, x0, y0, x1, y1 = decode_png_bbox(png)

    ink_x0 = vx + (x0 / iw) * vw
    ink_y0 = vy + (y0 / ih) * vh
    ink_x1 = vx + ((x1 + 1) / iw) * vw
    ink_y1 = vy + ((y1 + 1) / ih) * vh

    pad = max(ink_x1 - ink_x0, ink_y1 - ink_y0) * 0.015
    nx0 = ink_x0 - pad
    ny0 = ink_y0 - pad
    nw = (ink_x1 - ink_x0) + 2 * pad
    nh = (ink_y1 - ink_y0) + 2 * pad
    return round(nx0, 2), round(ny0, 2), round(nw, 2), round(nh, 2)


def normalize_svg(item: dict[str, str]) -> dict[str, object]:
    raw = (SCRATCH_SVGS / item["src"]).read_text(encoding="utf-8")
    # Strip DTD / Illustrator comments / XML declaration for clean compact output
    raw = re.sub(r"<!DOCTYPE[^>]*>", "", raw, flags=re.S)
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)

    root = ET.fromstring(raw)

    # Item-specific cleanup
    if item["id"] == "basmalah-16":
        # Remove unused 96 KB Polka_Dot_Pattern
        for parent in list(root.iter()):
            for child in list(parent):
                if child.tag.endswith("pattern") and child.attrib.get("id") == "Polka_Dot_Pattern":
                    parent.remove(child)
        # Replace green ink with canonical theme token #111111
        for el in root.iter():
            for attr in ("fill", "stroke"):
                v = el.attrib.get(attr, "")
                if v.lower() == "#016937":
                    el.attrib[attr] = "#111111"

    if item["id"] == "basmalah-29":
        # Replace teal #375a64 with #111111 & drop mix-blend-mode:multiply so dark mode works cleanly
        for el in root.iter():
            if el.tag.endswith("style") and el.text:
                st = el.text
                st = re.sub(r"#375a64", "#111111", st, flags=re.I)
                st = re.sub(r"mix-blend-mode\s*:\s*multiply\s*;?", "", st, flags=re.I)
                st = re.sub(r"opacity\s*:\s*0\.4\s*;?", "opacity:0.45;", st, flags=re.I)
                el.text = st
            for attr in ("fill", "stroke"):
                v = el.attrib.get(attr, "")
                if v.lower() == "#375a64":
                    el.attrib[attr] = "#111111"

    # Ensure explicit fill="#111111" on root <svg> so theme replacement works on #03, #10, #16
    if item["id"] in ("basmalah-03", "basmalah-10", "basmalah-16"):
        root.attrib["fill"] = "#111111"

    vb_str = root.attrib.get("viewBox", "")
    parts = [float(p) for p in re.split(r"[\s,]+", vb_str.strip()) if p]
    if len(parts) != 4:
        raise ValueError(f"{item['src']}: unexpected viewBox {vb_str!r}")
    orig_vb = (parts[0], parts[1], parts[2], parts[3])

    # Remove unneeded legacy attrs
    for attr in ("enable-background", "x", "y"):
        root.attrib.pop(attr, None)

    prelim_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=False)
    nx, ny, nw, nh = tighten_viewbox(prelim_bytes, orig_vb)
    root.attrib["viewBox"] = f"{nx} {ny} {nw} {nh}"
    root.attrib["width"] = f"{nw}"
    root.attrib["height"] = f"{nh}"

    # Remove any stray xlink namespace if unused
    out_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=False)
    out_text = out_bytes.decode("utf-8")
    # Ensure exact lowercase #111111 canonical token (ElementTree preserves case, double-check)
    out_text = re.sub(r"#111111", "#111111", out_text, flags=re.I)

    out_path = ORNAMENTS_DIR / item["file"]
    out_path.write_text(out_text + "\n", encoding="utf-8")

    ratio = round(nw / nh, 3)
    print(
        f"OK  {item['file']:16s} | {len(out_text):6,d} B | orig_vb={orig_vb} -> tight_vb=({nx}, {ny}, {nw}, {nh}) | ratio={ratio:.3f}"
    )
    return {
        "id": item["id"],
        "file": item["file"],
        "label": item["label"],
        "aspect_ratio": ratio,
        "width": nw,
        "height": nh,
        "wiki_file": item["wiki_file"],
        "artist": item["artist"],
        "license": item["license"],
        "source": item["source"],
    }


def render_theme_verify(entries: list[dict[str, object]]) -> None:
    themes = [
        ("E-Ink White", "#FFFFFF", "#111111"),
        ("Sepia", "#F6EFE1", "#241911"),
        ("AMOLED Dark", "#0B0D10", "#EAE6DF"),
    ]
    rows_typ = []
    for e in entries:
        raw = (ORNAMENTS_DIR / str(e["file"])).read_text(encoding="utf-8")
        cells = []
        for tname, bg, ink in themes:
            themed = raw.replace("#111111", ink).replace("#FFFFFF", bg)
            cells.append(
                f'box(width: 100%, height: 24mm, fill: rgb("{bg}"), stroke: 0.5pt + rgb("#888888"), inset: 2mm)['
                f'#align(center + horizon, image(bytes({json.dumps(themed)}), format: "svg", width: 100%, height: 100%, fit: "contain"))]'
            )
        rows_typ.append(
            f'[#text(size: 7.5pt, weight: "bold")["{e["id"]} (ratio {e["aspect_ratio"]})"] \\ #text(size: 6pt, fill: rgb("#555"))["{e["license"]}"]], '
            + ", ".join(cells)
        )
    src = f"""
#set page(width: 297mm, height: 132mm, margin: 6mm, fill: rgb("#f0f0ee"))
#set text(font: "Helvetica")
#grid(
  columns: (38mm, 1fr, 1fr, 1fr),
  gutter: 3mm,
  [*SVG*], [*E-Ink White (\\#111111)*], [*Sepia (\\#241911)*], [*AMOLED Dark (\\#EAE6DF)*],
  {", ".join(rows_typ)}
)
"""
    png = typst.compile(src.encode("utf-8"), format="png", ppi=140.0)
    data = png[0] if isinstance(png, list) else png
    VERIFY_PNG.write_bytes(data)
    print(f"[verify] wrote {VERIFY_PNG} ({len(data):,} B, pages={len(png) if isinstance(png, list) else 1})")


def main() -> None:
    ORNAMENTS_DIR.mkdir(parents=True, exist_ok=True)
    if OLD_BASMALAH.exists():
        OLD_BASMALAH.unlink()
        print(f"[clean] removed obsolete {OLD_BASMALAH.name}")

    entries = [normalize_svg(it) for it in ITEMS]
    meta = {
        "default": "basmalah-10",
        "items": entries,
    }
    OUT_JSON.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[meta] wrote {OUT_JSON.name}")
    render_theme_verify(entries)


if __name__ == "__main__":
    main()
