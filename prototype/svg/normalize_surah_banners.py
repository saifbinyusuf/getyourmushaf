#!/usr/bin/env python3
"""Normalize the 3 selected calligraphic Surah header SVGs into Option B2 (2-Row Hafezi Arch)
plus Option B1 (1-Row 3-Panel) fallbacks for Surahs without a Basmalah (e.g., Surah 9 At-Tawbah).

Outputs into prototype/svg/ornaments/:
  - surah-banner-1414h.svg           (863.429x175, KFGQPC Madinah 1414H, default)
  - surah-banner-1414h-1row.svg      (863.429x100, 1-row B1 fallback)
  - surah-banner-warsh.svg           (863.429x175, KFGQPC Warsh / Maghribi, <use> expanded)
  - surah-banner-warsh-1row.svg      (863.429x100, 1-row B1 fallback)
  - surah-banner-botanical.svg       (863.429x175, Open-Quran-View MIT Botanical Scroll Wide)
  - surah-banner-botanical-1row.svg  (863.429x100, 1-row B1 fallback)
  - surah-banners.json               (Manifest consumed by index.html, epub-exporter.js, mushaf.typ)

All SVGs use canonical ink token #111111 and paper token #FFFFFF so E-Ink / Sepia / Dark recolor cleanly.
"""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PROTO = ROOT / "prototype"
sys.path.insert(0, str(PROTO))
from pdf_engine import find_chromium_binary

SCRATCH = Path(
    "/Users/saifullahbinyusuf/.gemini/antigravity/brain/0e1a5484-c59f-4f4b-947c-18ec74456580/scratch/surah_banner_candidates"
)
RAW_DIR = SCRATCH / "raw"
ORNAMENTS_DIR = Path(__file__).parent / "ornaments"
OUT_JSON = ORNAMENTS_DIR / "surah-banners.json"
VERIFY_PNG = SCRATCH / "surah_banners_themes_verify.png"

VW = 863.429
H1 = 100.0
H2 = 175.0
CENTER_SLOT = (211.54, 651.89)  # exact 51.0% Warsh center slot

# Side cartouche boxes for 1414H & Warsh (leaves ~54-unit rich arabesque bridge to center slot)
SIDE_L_BOX = (12.0, 158.0)
SIDE_R_BOX = (VW - 158.0, VW - 12.0)
SIDE_Y = (14.0, 86.0)

# Side panel boxes for Botanical (compact outer scrolls x=0..64 & 799..863)
BOT_SIDE_L = (64.0, 202.0)
BOT_SIDE_R = (VW - 202.0, VW - 64.0)

_SVG_TOKEN_RE = re.compile(r"[A-Za-z]|[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _fmt_coord(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _strip_meta_and_normalize_color(raw: str) -> str:
    raw = re.sub(r"<\?xml[^>]*\?>", "", raw)
    raw = re.sub(r"<!DOCTYPE[^>]*>", "", raw, flags=re.S)
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    raw = re.sub(r"<metadata\b[^>]*>.*?</metadata>", "", raw, flags=re.S)
    raw = re.sub(r"\bcurrentColor\b", "#111111", raw)
    raw = re.sub(r"#216961", "#111111", raw, flags=re.I)
    return raw.strip()


def _remap_path_x_1414h(d: str, map_x) -> str:
    """Convert M/m/L/l/C/c/z path to absolute M/L/C/Z while remapping x via map_x(x)."""
    tokens = _SVG_TOKEN_RE.findall(d)
    cx = cy = sx = sy = 0.0
    cmd = None
    i = 0
    out: list[str] = []

    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in ("z", "Z"):
                out.append("Z")
                cx, cy = sx, sy
                continue
        if cmd == "M":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            sx, sy = cx, cy
            i += 2
            cmd = "L"
            out.append(f"M{_fmt_coord(map_x(cx))} {_fmt_coord(cy)}")
        elif cmd == "m":
            cx += float(tokens[i])
            cy += float(tokens[i + 1])
            sx, sy = cx, cy
            i += 2
            cmd = "l"
            out.append(f"M{_fmt_coord(map_x(cx))} {_fmt_coord(cy)}")
        elif cmd == "L":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            i += 2
            out.append(f"L{_fmt_coord(map_x(cx))} {_fmt_coord(cy)}")
        elif cmd == "l":
            cx += float(tokens[i])
            cy += float(tokens[i + 1])
            i += 2
            out.append(f"L{_fmt_coord(map_x(cx))} {_fmt_coord(cy)}")
        elif cmd == "C":
            x1, y1 = float(tokens[i]), float(tokens[i + 1])
            x2, y2 = float(tokens[i + 2]), float(tokens[i + 3])
            ex, ey = float(tokens[i + 4]), float(tokens[i + 5])
            i += 6
            out.append(
                f"C{_fmt_coord(map_x(x1))} {_fmt_coord(y1)} "
                f"{_fmt_coord(map_x(x2))} {_fmt_coord(y2)} "
                f"{_fmt_coord(map_x(ex))} {_fmt_coord(ey)}"
            )
            cx, cy = ex, ey
        elif cmd == "c":
            x1, y1 = cx + float(tokens[i]), cy + float(tokens[i + 1])
            x2, y2 = cx + float(tokens[i + 2]), cy + float(tokens[i + 3])
            ex, ey = cx + float(tokens[i + 4]), cy + float(tokens[i + 5])
            i += 6
            out.append(
                f"C{_fmt_coord(map_x(x1))} {_fmt_coord(y1)} "
                f"{_fmt_coord(map_x(x2))} {_fmt_coord(y2)} "
                f"{_fmt_coord(map_x(ex))} {_fmt_coord(ey)}"
            )
            cx, cy = ex, ey
        else:
            raise ValueError(f"Unhandled SVG path command in 1414H: {cmd!r}")

    return " ".join(out)


def _side_cartouche_path(x0: float, x1: float, y0: float, y1: float, point_side: str, tip_ext: float = 9.0, r_outer: float = 8.0) -> str:
    """Traditional Hafezi lobed cartouche with flat top/bottom, concave/convex shoulder, and pointed inner tip."""
    ym = (y0 + y1) / 2.0
    hh = (y1 - y0) / 2.0
    sh = min(16.0, hh * 0.44)
    if point_side == "right":
        return (
            f"M{x0 + r_outer:.2f},{y0:.2f} "
            f"L{x1 - sh:.2f},{y0:.2f} "
            f"C{x1 - sh * 0.35:.2f},{y0:.2f} {x1 - 2.0:.2f},{y0 + hh * 0.38:.2f} {x1 + tip_ext:.2f},{ym:.2f} "
            f"C{x1 - 2.0:.2f},{y1 - hh * 0.38:.2f} {x1 - sh * 0.35:.2f},{y1:.2f} {x1 - sh:.2f},{y1:.2f} "
            f"L{x0 + r_outer:.2f},{y1:.2f} "
            f"Q{x0:.2f},{y1:.2f} {x0:.2f},{y1 - r_outer:.2f} "
            f"L{x0:.2f},{y0 + r_outer:.2f} "
            f"Q{x0:.2f},{y0:.2f} {x0 + r_outer:.2f},{y0:.2f} Z"
        )
    return (
        f"M{x1 - r_outer:.2f},{y0:.2f} "
        f"L{x0 + sh:.2f},{y0:.2f} "
        f"C{x0 + sh * 0.35:.2f},{y0:.2f} {x0 + 2.0:.2f},{y0 + hh * 0.38:.2f} {x0 - tip_ext:.2f},{ym:.2f} "
        f"C{x0 + 2.0:.2f},{y1 - hh * 0.38:.2f} {x0 + sh * 0.35:.2f},{y1:.2f} {x0 + sh:.2f},{y1:.2f} "
        f"L{x1 - r_outer:.2f},{y1:.2f} "
        f"Q{x1:.2f},{y1:.2f} {x1:.2f},{y1 - r_outer:.2f} "
        f"L{x1:.2f},{y0 + r_outer:.2f} "
        f"Q{x1:.2f},{y0:.2f} {x1 - r_outer:.2f},{y0:.2f} Z"
    )


def _side_cartouche_svg(x0: float, x1: float, y0: float, y1: float, point_side: str, style: str = "1414h") -> str:
    tip_ext = 9.0 if style == "1414h" else 11.0
    halo_d = _side_cartouche_path(x0 - 1.8, x1 + 1.8, y0 - 2.0, y1 + 2.0, point_side, tip_ext=tip_ext + 2.2, r_outer=9.5)
    outer_d = _side_cartouche_path(x0, x1, y0, y1, point_side, tip_ext=tip_ext, r_outer=8.0)
    inner_d = _side_cartouche_path(x0 + 3.0, x1 - 3.0, y0 + 3.0, y1 - 3.0, point_side, tip_ext=max(4.0, tip_ext - 3.0), r_outer=5.6)
    sw_outer = "1.7" if style == "1414h" else "1.5"
    sw_inner = "0.8" if style == "1414h" else "0.75"
    return (
        f'<path d="{halo_d}" fill="#FFFFFF" stroke="none"/>'
        f'<path d="{outer_d}" fill="#FFFFFF" stroke="#111111" stroke-width="{sw_outer}" stroke-linejoin="round"/>'
        f'<path d="{inner_d}" fill="none" stroke="#111111" stroke-width="{sw_inner}" stroke-linejoin="round"/>'
    )


def _build_b2_framed(id_prefix: str, top_inner: str, spandrel_source_inner: str, spandrel_scale_y: float = 0.80, spandrel_ty: float = 95.5) -> str:
    """Unified 2-row Option B2 Hafezi Arch SVG (863.429 x 175) with carved real-calligraphy spandrels."""
    l_sp_d = "M3.4,97.5 L204.0,97.5 C200.0,124.0 156.0,136.0 116.0,171.6 L3.4,171.6 Z"
    r_sp_d = f"M{VW - 3.4:.2f},97.5 L{VW - 204.0:.2f},97.5 C{VW - 200.0:.2f},124.0 {VW - 156.0:.2f},136.0 {VW - 116.0:.2f},171.6 L{VW - 3.4:.2f},171.6 Z"
    l_arch_outer = "M204.0,97.5 C200.0,124.0 156.0,136.0 116.0,171.6"
    r_arch_outer = f"M{VW - 204.0:.2f},97.5 C{VW - 200.0:.2f},124.0 {VW - 156.0:.2f},136.0 {VW - 116.0:.2f},171.6"
    l_arch_inner = "M208.5,97.5 C204.5,127.0 159.5,139.0 121.0,171.6"
    r_arch_inner = f"M{VW - 208.5:.2f},97.5 C{VW - 204.5:.2f},127.0 {VW - 159.5:.2f},139.0 {VW - 121.0:.2f},171.6"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VW} {H2}" width="{VW}" height="{H2}" preserveAspectRatio="none" shape-rendering="geometricPrecision">\n'
        f'<defs>\n'
        f'  <clipPath id="{id_prefix}-top"><rect x="3.2" y="3.0" width="{VW - 6.4:.2f}" height="93.2"/></clipPath>\n'
        f'  <clipPath id="{id_prefix}-spl"><path d="{l_sp_d}"/></clipPath>\n'
        f'  <clipPath id="{id_prefix}-spr"><path d="{r_sp_d}"/></clipPath>\n'
        f'</defs>\n'
        f'<rect x="0" y="0" width="{VW}" height="{H2}" fill="#FFFFFF"/>\n'
        f'<g clip-path="url(#{id_prefix}-top)">\n{top_inner}\n</g>\n'
        f'<g clip-path="url(#{id_prefix}-spl)"><g transform="translate(0,{spandrel_ty}) scale(1.06,{spandrel_scale_y})">\n{spandrel_source_inner}\n</g></g>\n'
        f'<g clip-path="url(#{id_prefix}-spr)"><g transform="translate({VW * -0.06:.2f},{spandrel_ty}) scale(1.06,{spandrel_scale_y})">\n{spandrel_source_inner}\n</g></g>\n'
        f'<path d="{l_arch_outer}" fill="none" stroke="#FFFFFF" stroke-width="5.2" stroke-linecap="round"/>\n'
        f'<path d="{r_arch_outer}" fill="none" stroke="#FFFFFF" stroke-width="5.2" stroke-linecap="round"/>\n'
        f'<path d="{l_arch_outer}" fill="none" stroke="#111111" stroke-width="1.9"/>\n'
        f'<path d="{r_arch_outer}" fill="none" stroke="#111111" stroke-width="1.9"/>\n'
        f'<path d="{l_arch_inner}" fill="none" stroke="#111111" stroke-width="0.95"/>\n'
        f'<path d="{r_arch_inner}" fill="none" stroke="#111111" stroke-width="0.95"/>\n'
        f'<rect x="3.2" y="94.8" width="{VW - 6.4:.2f}" height="3.8" fill="#FFFFFF"/>\n'
        f'<line x1="3.2" y1="95.0" x2="{VW - 3.2:.2f}" y2="95.0" stroke="#111111" stroke-width="1.7"/>\n'
        f'<line x1="3.2" y1="98.3" x2="{VW - 3.2:.2f}" y2="98.3" stroke="#111111" stroke-width="1.15"/>\n'
        f'<rect x="0.9" y="0.9" width="{VW - 1.8:.2f}" height="{H2 - 1.8:.2f}" fill="none" stroke="#111111" stroke-width="2.1"/>\n'
        f'<rect x="3.8" y="3.8" width="{VW - 7.6:.2f}" height="{H2 - 7.6:.2f}" fill="none" stroke="#111111" stroke-width="1.0"/>\n'
        f'</svg>\n'
    )


def _extract_1414h_raw_inner() -> str:
    src = RAW_DIR / "qws__mushaf-hafs-madinah-mumtaza-1414__mono.svg"
    txt = _strip_meta_and_normalize_color(src.read_text(encoding="utf-8"))
    txt = re.sub(r'<g[^>]*data-part="slot"[^>]*>.*?</g>', "", txt, flags=re.S)
    vb_m = re.search(r'viewBox="([^"]+)"', txt)
    assert vb_m, "Missing viewBox in 1414H SVG"
    _, _, orig_vw, _ = (float(x) for x in vb_m.group(1).split())
    inner = re.sub(r"^<svg[^>]*>|</svg>\s*$", "", txt, flags=re.S).strip()

    # Monotone piecewise x-remap widening 1414H to match Warsh (863.429 x 100, slot.w = 0.510)
    scale = 0.525486
    orig_w = orig_vw / scale
    new_w = VW / scale
    b_l = 6.41
    b_r = 1417.19
    f_l0 = 456.36
    f_r0 = 967.24
    f_l1 = 392.0
    f_r1 = new_w - 392.0

    def map_x(x: float) -> float:
        if x <= b_l:
            return x
        if x <= f_l0:
            return b_l + (x - b_l) * (f_l1 - b_l) / (f_l0 - b_l)
        if x < f_r0:
            return f_l1 + (x - f_l0) * (f_r1 - f_l1) / (f_r0 - f_l0)
        if x < b_r:
            return (new_w - b_l) - (b_r - x) * (f_l1 - b_l) / (f_l0 - b_l)
        return new_w - (orig_w - x)

    return re.sub(
        r'(<path\b[^>]*\bd=")([^"]+)(")',
        lambda m: m.group(1) + _remap_path_x_1414h(m.group(2), map_x) + m.group(3),
        inner,
    )


def normalize_1414h() -> dict:
    raw_inner = _extract_1414h_raw_inner()
    left_c = _side_cartouche_svg(SIDE_L_BOX[0], SIDE_L_BOX[1], SIDE_Y[0], SIDE_Y[1], "right", style="1414h")
    right_c = _side_cartouche_svg(SIDE_R_BOX[0], SIDE_R_BOX[1], SIDE_Y[0], SIDE_Y[1], "left", style="1414h")
    b1_inner = raw_inner + "\n" + left_c + "\n" + right_c

    out_1row = ORNAMENTS_DIR / "surah-banner-1414h-1row.svg"
    svg_1row = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VW} {H1}" '
        f'width="{VW}" height="{H1}" preserveAspectRatio="none" shape-rendering="geometricPrecision">\n'
        + b1_inner
        + "\n</svg>\n"
    )
    out_1row.write_text(svg_1row, encoding="utf-8")

    out_2row = ORNAMENTS_DIR / "surah-banner-1414h.svg"
    svg_2row = _build_b2_framed("b2-1414", b1_inner, raw_inner, spandrel_scale_y=0.80, spandrel_ty=95.5)
    out_2row.write_text(svg_2row, encoding="utf-8")

    print(f"OK  {out_2row.name:32s} {len(svg_2row):7,d} B | 1row={len(svg_1row):7,d} B")
    return {
        "id": "banner-1414h",
        "file": out_2row.name,
        "file_1row": out_1row.name,
        "label": "Madinah 1414H Arabesque (KFGQPC)",
        "aspect_ratio": round(VW / H2, 3),
        "aspect_ratio_1row": round(VW / H1, 3),
        "width": VW,
        "height": H2,
        "height_1row": H1,
        "slot": {"x": 0.245, "y": 0.063, "w": 0.510, "h": 0.446},
        "slots": {
            "center": {"x": 0.245, "y": 0.063, "w": 0.510, "h": 0.446},
            "right": {"x": 0.817, "y": 0.097, "w": 0.169, "h": 0.377},
            "left": {"x": 0.014, "y": 0.097, "w": 0.169, "h": 0.377},
            "basmalah": {"x": 0.220, "y": 0.566, "w": 0.560, "h": 0.414},
        },
        "slots_1row": {
            "center": {"x": 0.245, "y": 0.110, "w": 0.510, "h": 0.780},
            "right": {"x": 0.817, "y": 0.170, "w": 0.169, "h": 0.660},
            "left": {"x": 0.014, "y": 0.170, "w": 0.169, "h": 0.660},
        },
        "source": "quran-ws/quran-assets (King Fahd Complex 1414H, Option B2 3-panel Hafezi arch)",
        "license": "LicenseRef-KFGQPC",
    }


def _extract_warsh_raw_inner() -> str:
    src = RAW_DIR / "qws__mushaf-warsh__mono.svg"
    txt = _strip_meta_and_normalize_color(src.read_text(encoding="utf-8"))
    root = ET.fromstring(txt)

    inner_tf = ""
    ink_paths: list[str] = []
    for g in root.iter():
        if g.tag.split("}")[-1] == "g" and g.attrib.get("id"):
            inner_tf = g.attrib.get("transform", "")
            for sub in g:
                if sub.tag.split("}")[-1] == "g" and (sub.attrib.get("data-part") == "ink" or sub.attrib.get("class") == "ink"):
                    for p in sub:
                        if p.tag.split("}")[-1] == "path" and p.attrib.get("d"):
                            fr = f' fill-rule="{p.attrib["fill-rule"]}"' if p.attrib.get("fill-rule") else ""
                            ink_paths.append(f'<path d="{p.attrib["d"]}"{fr}/>')
    assert ink_paths, "Failed to extract ink paths from Warsh SVG"

    quad_transforms = [el.attrib.get("transform", "") for el in root if el.tag.split("}")[-1] == "use"]
    assert len(quad_transforms) == 4, f"Expected 4 <use> quadrants, got {len(quad_transforms)}"

    inner_group = f'<g transform="{inner_tf}">' + "".join(ink_paths) + "</g>" if inner_tf else "".join(ink_paths)
    groups = []
    for qt in quad_transforms:
        tf_attr = f' transform="{qt}"' if qt else ""
        groups.append(f'<g fill="#111111"{tf_attr}>{inner_group}</g>')
    return "\n".join(groups)


def normalize_warsh() -> dict:
    raw_inner = _extract_warsh_raw_inner()
    left_c = _side_cartouche_svg(SIDE_L_BOX[0], SIDE_L_BOX[1], SIDE_Y[0], SIDE_Y[1], "right", style="warsh")
    right_c = _side_cartouche_svg(SIDE_R_BOX[0], SIDE_R_BOX[1], SIDE_Y[0], SIDE_Y[1], "left", style="warsh")
    b1_inner = raw_inner + "\n" + left_c + "\n" + right_c

    out_1row = ORNAMENTS_DIR / "surah-banner-warsh-1row.svg"
    svg_1row = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VW} {H1}" '
        f'width="{VW}" height="{H1}" preserveAspectRatio="none" shape-rendering="geometricPrecision">\n'
        + b1_inner
        + "\n</svg>\n"
    )
    out_1row.write_text(svg_1row, encoding="utf-8")

    out_2row = ORNAMENTS_DIR / "surah-banner-warsh.svg"
    svg_2row = _build_b2_framed("b2-warsh", b1_inner, raw_inner, spandrel_scale_y=0.80, spandrel_ty=95.5)
    out_2row.write_text(svg_2row, encoding="utf-8")

    print(f"OK  {out_2row.name:32s} {len(svg_2row):7,d} B | 1row={len(svg_1row):7,d} B (4 <use> expanded)")
    return {
        "id": "banner-warsh",
        "file": out_2row.name,
        "file_1row": out_1row.name,
        "label": "Maghribi / Warsh Lace (KFGQPC)",
        "aspect_ratio": round(VW / H2, 3),
        "aspect_ratio_1row": round(VW / H1, 3),
        "width": VW,
        "height": H2,
        "height_1row": H1,
        "slot": {"x": 0.245, "y": 0.063, "w": 0.510, "h": 0.446},
        "slots": {
            "center": {"x": 0.245, "y": 0.063, "w": 0.510, "h": 0.446},
            "right": {"x": 0.817, "y": 0.097, "w": 0.169, "h": 0.377},
            "left": {"x": 0.014, "y": 0.097, "w": 0.169, "h": 0.377},
            "basmalah": {"x": 0.220, "y": 0.566, "w": 0.560, "h": 0.414},
        },
        "slots_1row": {
            "center": {"x": 0.245, "y": 0.110, "w": 0.510, "h": 0.780},
            "right": {"x": 0.817, "y": 0.170, "w": 0.169, "h": 0.660},
            "left": {"x": 0.014, "y": 0.170, "w": 0.169, "h": 0.660},
        },
        "source": "quran-ws/quran-assets (King Fahd Complex Warsh, Option B2 3-panel Hafezi arch)",
        "license": "LicenseRef-KFGQPC",
    }


def _build_botanical_scroll_and_bars() -> tuple[str, str, str]:
    txt = _strip_meta_and_normalize_color((RAW_DIR / "adelpro__surah-frame-fleural.svg").read_text(encoding="utf-8"))
    root = ET.fromstring(txt)

    def to_abs_ops(d: str):
        tokens = _SVG_TOKEN_RE.findall(d)
        cx = cy = sx = sy = 0.0
        cmd = None
        i = 0
        ops = []
        while i < len(tokens):
            t = tokens[i]
            if t.isalpha():
                cmd = t
                i += 1
                if cmd in ("z", "Z"):
                    ops.append(("Z",))
                    cx, cy = sx, sy
                    continue
            if cmd == "M":
                cx, cy = float(tokens[i]), float(tokens[i + 1]); sx, sy = cx, cy; i += 2; cmd = "L"
                ops.append(("M", cx, cy))
            elif cmd == "m":
                cx += float(tokens[i]); cy += float(tokens[i + 1]); sx, sy = cx, cy; i += 2; cmd = "l"
                ops.append(("M", cx, cy))
            elif cmd == "L":
                cx, cy = float(tokens[i]), float(tokens[i + 1]); i += 2
                ops.append(("L", cx, cy))
            elif cmd == "l":
                cx += float(tokens[i]); cy += float(tokens[i + 1]); i += 2
                ops.append(("L", cx, cy))
            elif cmd == "C":
                x1, y1, x2, y2, ex, ey = (float(tokens[i + k]) for k in range(6)); i += 6
                ops.append(("C", x1, y1, x2, y2, ex, ey))
                cx, cy = ex, ey
            elif cmd == "c":
                x1, y1 = cx + float(tokens[i]), cy + float(tokens[i + 1])
                x2, y2 = cx + float(tokens[i + 2]), cy + float(tokens[i + 3])
                ex, ey = cx + float(tokens[i + 4]), cy + float(tokens[i + 5])
                i += 6
                ops.append(("C", x1, y1, x2, y2, ex, ey))
                cx, cy = ex, ey
            else:
                raise ValueError(f"Unhandled SVG path command in Botanical: {cmd!r}")
        return ops

    def render_ops(ops, map_x, map_y) -> str:
        parts = []
        for op in ops:
            if op[0] == "Z":
                parts.append("Z")
            elif op[0] in ("M", "L"):
                parts.append(f"{op[0]}{_fmt_coord(map_x(op[1]))} {_fmt_coord(map_y(op[2]))}")
            elif op[0] == "C":
                parts.append(
                    f"C{_fmt_coord(map_x(op[1]))} {_fmt_coord(map_y(op[2]))} "
                    f"{_fmt_coord(map_x(op[3]))} {_fmt_coord(map_y(op[4]))} "
                    f"{_fmt_coord(map_x(op[5]))} {_fmt_coord(map_y(op[6]))}"
                )
        return " ".join(parts)

    sy = 94.0 / 1880.0
    map_y = lambda py: 50.0 - (py - 951.5) * sy
    sx_l = 62.0 / (2186.0 - 116.0)
    left_offset = 2.0
    right_end = VW - 2.0

    def map_x_band(px: float) -> float:
        if px <= 2186.0:
            return left_offset + (px - 116.0) * sx_l
        if px >= 4206.0:
            return right_end - (6259.0 - px) * sx_l
        t = (px - 2186.0) / (4206.0 - 2186.0)
        xl = left_offset + (2186.0 - 116.0) * sx_l
        xr = right_end - (6259.0 - 4206.0) * sx_l
        return xl + t * (xr - xl)

    band_paths: list[str] = []
    left_scroll_paths: list[str] = []
    right_scroll_paths: list[str] = []
    s_iso = 0.035

    for el in root.iter():
        if el.tag.split("}")[-1] == "path" and el.attrib.get("d"):
            ops = to_abs_ops(el.attrib["d"])
            band_paths.append(f'<path d="{render_ops(ops, map_x_band, map_y)}" fill="#111111" stroke="none"/>')
            xs = [op[1] for op in ops if op[0] in ("M", "L")] + [op[5] for op in ops if op[0] == "C"]
            if max(xs) < 2200:
                d_l = render_ops(ops, lambda px: (px - 116.0) * s_iso, lambda py: 50.0 - (py - 951.5) * s_iso)
                left_scroll_paths.append(f'<path d="{d_l}" fill="#111111" stroke="none"/>')
            elif min(xs) > 4200:
                d_r = render_ops(ops, lambda px: (px - 6259.0) * s_iso, lambda py: 50.0 - (py - 951.5) * s_iso)
                right_scroll_paths.append(f'<path d="{d_r}" fill="#111111" stroke="none"/>')

    return "\n".join(band_paths), "\n".join(left_scroll_paths), "\n".join(right_scroll_paths)


def _botanical_divider_svg(x_mid: float, y_top: float = 15.8, y_bot: float = 84.2) -> str:
    ym = (y_top + y_bot) / 2.0
    return (
        f'<g fill="#111111" stroke="#111111" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="M{x_mid:.2f},{y_top:.2f} L{x_mid:.2f},{ym - 14.5:.2f}" stroke-width="1.35" fill="none"/>'
        f'<path d="M{x_mid:.2f},{ym + 14.5:.2f} L{x_mid:.2f},{y_bot:.2f}" stroke-width="1.35" fill="none"/>'
        f'<path d="M{x_mid - 6.8:.2f},{y_top + 1.5:.2f} Q{x_mid - 0.8:.2f},{y_top + 12.0:.2f} {x_mid - 6.0:.2f},{ym:.2f} Q{x_mid - 0.8:.2f},{y_bot - 12.0:.2f} {x_mid - 6.8:.2f},{y_bot - 1.5:.2f}" stroke-width="1.05" fill="none"/>'
        f'<path d="M{x_mid + 6.8:.2f},{y_top + 1.5:.2f} Q{x_mid + 0.8:.2f},{y_top + 12.0:.2f} {x_mid + 6.0:.2f},{ym:.2f} Q{x_mid + 0.8:.2f},{y_bot - 12.0:.2f} {x_mid + 6.8:.2f},{y_bot - 1.5:.2f}" stroke-width="1.05" fill="none"/>'
        f'<path d="M{x_mid:.2f},{ym - 14.5:.2f} C{x_mid + 3.2:.2f},{ym - 6.0:.2f} {x_mid + 8.5:.2f},{ym - 3.0:.2f} {x_mid + 10.2:.2f},{ym:.2f} C{x_mid + 8.5:.2f},{ym + 3.0:.2f} {x_mid + 3.2:.2f},{ym + 6.0:.2f} {x_mid:.2f},{ym + 14.5:.2f} C{x_mid - 3.2:.2f},{ym + 6.0:.2f} {x_mid - 8.5:.2f},{ym + 3.0:.2f} {x_mid - 10.2:.2f},{ym:.2f} C{x_mid - 8.5:.2f},{ym - 3.0:.2f} {x_mid - 3.2:.2f},{ym - 6.0:.2f} {x_mid:.2f},{ym - 14.5:.2f} Z" fill="#FFFFFF" stroke-width="1.25"/>'
        f'<path d="M{x_mid:.2f},{ym - 6.5:.2f} L{x_mid + 4.4:.2f},{ym:.2f} L{x_mid:.2f},{ym + 6.5:.2f} L{x_mid - 4.4:.2f},{ym:.2f} Z" fill="#111111" stroke="none"/>'
        f'<circle cx="{x_mid:.2f}" cy="{y_top + 6.5:.2f}" r="2.2" fill="#111111" stroke="none"/>'
        f'<circle cx="{x_mid:.2f}" cy="{y_bot - 6.5:.2f}" r="2.2" fill="#111111" stroke="none"/>'
        f'</g>'
    )


def normalize_botanical_b2() -> dict:
    bot_band, bot_l_scroll, bot_r_scroll = _build_botanical_scroll_and_bars()
    b1_inner = (
        bot_band
        + "\n"
        + _botanical_divider_svg(206.0, 15.8, 84.2)
        + "\n"
        + _botanical_divider_svg(VW - 206.0, 15.8, 84.2)
    )

    out_1row = ORNAMENTS_DIR / "surah-banner-botanical-1row.svg"
    svg_1row = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VW} {H1}" '
        f'width="{VW}" height="{H1}" preserveAspectRatio="none" shape-rendering="geometricPrecision">\n'
        + b1_inner
        + "\n</svg>\n"
    )
    out_1row.write_text(svg_1row, encoding="utf-8")

    out_2row = ORNAMENTS_DIR / "surah-banner-botanical.svg"
    svg_2row = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VW} {H2}" '
        f'width="{VW}" height="{H2}" preserveAspectRatio="none" shape-rendering="geometricPrecision">\n'
        f'<g>{b1_inner}</g>\n'
        f'<g transform="translate(18,135.5) scale(1.25,1.02) translate(0,-50.0)">\n{bot_l_scroll}\n</g>\n'
        f'<g transform="translate({VW - 18:.2f},135.5) scale(1.25,1.02) translate(0,-50.0)">\n{bot_r_scroll}\n</g>\n'
        f'<line x1="94" y1="101.5" x2="{VW - 94:.2f}" y2="101.5" stroke="#111111" stroke-width="1.0" stroke-linecap="round"/>\n'
        f'<line x1="94" y1="169.5" x2="{VW - 94:.2f}" y2="169.5" stroke="#111111" stroke-width="1.25" stroke-linecap="round"/>\n'
        f'<circle cx="94" cy="101.5" r="2.0" fill="#111111"/>\n'
        f'<circle cx="{VW - 94:.2f}" cy="101.5" r="2.0" fill="#111111"/>\n'
        f'<circle cx="94" cy="169.5" r="2.2" fill="#111111"/>\n'
        f'<circle cx="{VW - 94:.2f}" cy="169.5" r="2.2" fill="#111111"/>\n'
        f'<path d="M126,135.5 L132,130.5 L138,135.5 L132,140.5 Z" fill="#111111"/>\n'
        f'<path d="M{VW - 126:.2f},135.5 L{VW - 132:.2f},130.5 L{VW - 138:.2f},135.5 L{VW - 132:.2f},140.5 Z" fill="#111111"/>\n'
        f'<circle cx="146" cy="135.5" r="1.8" fill="#111111"/>\n'
        f'<circle cx="{VW - 146:.2f}" cy="135.5" r="1.8" fill="#111111"/>\n'
        f'</svg>\n'
    )
    out_2row.write_text(svg_2row, encoding="utf-8")

    print(f"OK  {out_2row.name:32s} {len(svg_2row):7,d} B | 1row={len(svg_1row):7,d} B")
    return {
        "id": "banner-botanical",
        "file": out_2row.name,
        "file_1row": out_1row.name,
        "label": "Botanical Scroll — Wide (MIT)",
        "aspect_ratio": round(VW / H2, 3),
        "aspect_ratio_1row": round(VW / H1, 3),
        "width": VW,
        "height": H2,
        "height_1row": H1,
        "slot": {"x": 0.245, "y": 0.063, "w": 0.510, "h": 0.446},
        "slots": {
            "center": {"x": 0.245, "y": 0.063, "w": 0.510, "h": 0.446},
            "right": {"x": 0.766, "y": 0.097, "w": 0.160, "h": 0.377},
            "left": {"x": 0.074, "y": 0.097, "w": 0.160, "h": 0.377},
            "basmalah": {"x": 0.200, "y": 0.580, "w": 0.600, "h": 0.389},
        },
        "slots_1row": {
            "center": {"x": 0.245, "y": 0.110, "w": 0.510, "h": 0.780},
            "right": {"x": 0.766, "y": 0.170, "w": 0.160, "h": 0.660},
            "left": {"x": 0.074, "y": 0.170, "w": 0.160, "h": 0.660},
        },
        "source": "adelpro/open-quran-view (Option B2 3-panel Hafezi arch)",
        "license": "MIT",
    }


def render_verify_strip(items: list[dict]) -> None:
    chrome = find_chromium_binary()
    pdftoppm = shutil.which("pdftoppm")
    assert chrome and pdftoppm

    themes = [
        ("E-Ink White", "#FFFFFF", "#111111"),
        ("Warm Sepia", "#F6EFE1", "#241911"),
        ("AMOLED Dark", "#0B0D10", "#EAE6DF"),
    ]
    rows = []
    for it in items:
        raw = (ORNAMENTS_DIR / it["file"]).read_text(encoding="utf-8")
        cells = []
        for _, bg, ink in themes:
            themed = raw.replace("#111111", ink).replace("#FFFFFF", bg)
            uri = "data:image/svg+xml;base64," + base64.b64encode(themed.encode("utf-8")).decode("ascii")
            cells.append(f'<div class="cell" style="background:{bg};"><img src="{uri}"/></div>')
        rows.append(
            f'<div class="row-lbl"><strong>{it["id"]}</strong><br>B2 2-row<br>ratio {it["aspect_ratio"]}<br>{it["license"]}</div>'
            + "".join(cells)
        )

    doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    @page {{ size: 297mm 122mm; margin: 5mm; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: ui-sans-serif, system-ui, sans-serif; background: #eeeeea; color: #111; }}
    .grid {{ display: grid; grid-template-columns: 38mm 1fr 1fr 1fr; gap: 3mm; align-items: center; }}
    .hdr {{ font-size: 8pt; font-weight: 700; text-align: center; padding-bottom: 1mm; }}
    .row-lbl {{ font-size: 7pt; line-height: 1.35; }}
    .cell {{ height: 32mm; border: 0.6px solid #888; border-radius: 2px; display: flex; align-items: center; justify-content: center; padding: 2mm 3mm; }}
    .cell img {{ width: 100%; height: 100%; object-fit: contain; }}
    </style></head><body><div class="grid">
      <div class="hdr">Banner (Option B2)</div><div class="hdr">E-Ink White</div><div class="hdr">Warm Sepia</div><div class="hdr">AMOLED Dark</div>
      {"".join(rows)}
    </div></body></html>"""
    html_f = SCRATCH / "surah_banners_themes_verify.html"
    pdf_f = SCRATCH / "surah_banners_themes_verify.pdf"
    html_f.write_text(doc, encoding="utf-8")
    subprocess.run([
        str(chrome), "--headless", "--no-sandbox", "--disable-gpu",
        "--disable-dev-shm-usage", "--no-pdf-header-footer",
        f"--user-data-dir={SCRATCH / '_chrome_verify'}",
        f"--print-to-pdf={pdf_f}", html_f.as_uri()
    ], check=True, capture_output=True)
    subprocess.run([pdftoppm, "-png", "-r", "180", "-singlefile", str(pdf_f), str(SCRATCH / "surah_banners_themes_verify")], check=True)
    print(f"OK  {VERIFY_PNG.name}")


def main() -> None:
    ORNAMENTS_DIR.mkdir(parents=True, exist_ok=True)
    items = [
        normalize_1414h(),
        normalize_warsh(),
        normalize_botanical_b2(),
    ]
    manifest = {
        "default": "banner-1414h",
        "items": items,
    }
    OUT_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"OK  {OUT_JSON.name}")
    render_verify_strip(items)


if __name__ == "__main__":
    main()
