#!/usr/bin/env python3
"""Compile 3-page vector PDFs + PNG preview images across device presets and verify assertions."""

from __future__ import annotations

import json
from pathlib import Path

import pypdf
import typst

ROOT = Path(__file__).parent.parent
TYP_FILE = Path(__file__).parent / "mushaf.typ"
FONTS_DIR = ROOT / "fonts"
OUT_DIR = ROOT / "output"
PREVIEW_DIR = OUT_DIR / "rendered_previews"

PRESETS = [
    {
        "name": "hafezi-classic-print",
        "config": {
            "page_width_mm": 148,
            "page_height_mm": 210,
            "margin_top_mm": 11,
            "margin_bottom_mm": 9,
            "margin_inner_mm": 8,
            "margin_outer_mm": 14,
            "mirror_margins": True,
            "frame_style": "classic",
            "font_family": "AlQuran IndoPak by QuranWBW",
            "text_field": "text_raw",
            "theme": "eink",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "font_scale": 1.0,
        },
    },
    {
        "name": "hafezi-classic-pdms-saleem",
        "config": {
            "page_width_mm": 148,
            "page_height_mm": 210,
            "margin_top_mm": 11,
            "margin_bottom_mm": 9,
            "margin_inner_mm": 8,
            "margin_outer_mm": 14,
            "mirror_margins": True,
            "frame_style": "classic",
            "font_family": "_PDMS_Saleem_QuranFont",
            "text_field": "text_raw",
            "theme": "eink",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "font_scale": 1.0,
        },
    },
    {
        "name": "hafezi-classic-noorehuda",
        "config": {
            "page_width_mm": 148,
            "page_height_mm": 210,
            "margin_top_mm": 11,
            "margin_bottom_mm": 9,
            "margin_inner_mm": 8,
            "margin_outer_mm": 14,
            "mirror_margins": True,
            "frame_style": "classic",
            "font_family": "noorehuda",
            "text_field": "text_standard",
            "theme": "eink",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "font_scale": 1.0,
        },
    },
    {
        "name": "hafezi-kindle-6.8",
        "config": {
            "page_width_mm": 107,
            "page_height_mm": 142,
            "margin_top_mm": 5.5,
            "margin_bottom_mm": 4.5,
            "margin_inner_mm": 3.5,
            "margin_outer_mm": 8.5,
            "mirror_margins": True,
            "frame_style": "classic",
            "font_family": "AlQuran IndoPak by QuranWBW",
            "text_field": "text_raw",
            "theme": "eink",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "font_scale": 1.0,
        },
    },
    {
        "name": "hafezi-phone-sepia",
        "config": {
            "page_width_mm": 68,
            "page_height_mm": 148,
            "margin_top_mm": 6,
            "margin_bottom_mm": 6,
            "margin_inner_mm": 3.5,
            "margin_outer_mm": 6.5,
            "mirror_margins": False,
            "frame_style": "modern",
            "font_family": "AlQuran IndoPak by QuranWBW",
            "text_field": "text_raw",
            "theme": "sepia",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "font_scale": 1.0,
        },
    },
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    for preset in PRESETS:
        name = preset["name"]
        cfg_json = json.dumps(preset["config"], ensure_ascii=False)
        pdf_path = OUT_DIR / f"{name}.pdf"

        typst.compile(
            str(TYP_FILE),
            output=str(pdf_path),
            root=str(ROOT),
            font_paths=[str(FONTS_DIR)],
            sys_inputs={"config": cfg_json},
        )

        # Render PNG previews of every page
        png_pattern = str(PREVIEW_DIR / f"{name}-p{{p}}.png")
        typst.compile(
            str(TYP_FILE),
            output=png_pattern,
            root=str(ROOT),
            font_paths=[str(FONTS_DIR)],
            sys_inputs={"config": cfg_json},
            format="png",
            ppi=200.0,
        )

        # Automated assertions
        reader = pypdf.PdfReader(str(pdf_path))
        page_count = len(reader.pages)
        assert page_count == 3, f"{name}: expected 3 pages, got {page_count}"

        full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        # Check presence of real Arabic letters & key substrings (diacritics may vary in extraction order)
        arabic_chars = sum(1 for ch in full_text if "\u0600" <= ch <= "\u06FF")
        assert arabic_chars > 200, f"{name}: expected selectable Arabic text, found only {arabic_chars} chars"

        size_kb = pdf_path.stat().st_size / 1024
        outlines = len(reader.outline) if reader.outline else 0
        print(
            f"OK  {pdf_path.name:34s} {size_kb:6.1f} KB | pages={page_count} | "
            f"arabic_chars={arabic_chars} | outline_entries={outlines}"
        )


if __name__ == "__main__":
    main()
