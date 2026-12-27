#!/usr/bin/env python3
"""Build 5-page vector PDFs (Pages 1–3 & 50–51) + 200 DPI PNG previews across device presets and verify strict invariants.

Uses Headless Chromium (`prototype/pdf_engine.py`) so exported PDFs match the HTML preview identically
with pure vectors, exact W×H mm MediaBox/CropBox, RTL `/Direction /R2L`, bookmarks, and clean Arabic text.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pypdf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pdf_engine import ChromiumPdfRenderer

OUT_DIR = ROOT / "output"
PREVIEW_DIR = OUT_DIR / "rendered_previews"

PRESETS = [
    {
        "name": "hafezi-classic-print",
        "config": {
            "page_width_mm": 148,
            "page_height_mm": 210,
            "page_margin_mm": 7.0,
            "mirror_binding_mm": 0.0,
            "frame_style": "classic",
            "font_family": "AlQuran IndoPak by QuranWBW",
            "text_field": "text_qul",
            "use_native_qul_glyphs": True,
            "theme": "eink",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "basmalah_style": "basmalah-10",
            "surah_banner_style": "banner-1414h",
            "font_scale": 1.0,
            "line_tightness": 1.0,
        },
    },
    {
        "name": "hafezi-kindle-6.8",
        "config": {
            "page_width_mm": 107,
            "page_height_mm": 142,
            "page_margin_mm": 2.5,
            "mirror_binding_mm": 0.0,
            "frame_style": "classic",
            "font_family": "AlQuran IndoPak by QuranWBW",
            "text_field": "text_qul",
            "use_native_qul_glyphs": True,
            "theme": "eink",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "basmalah_style": "basmalah-10",
            "surah_banner_style": "banner-warsh",
            "font_scale": 1.0,
            "line_tightness": 1.0,
        },
    },
    {
        "name": "hafezi-phone-sepia",
        "config": {
            "page_width_mm": 68,
            "page_height_mm": 148,
            "page_margin_mm": 2.5,
            "mirror_binding_mm": 0.0,
            "frame_style": "modern",
            "font_family": "AlQuran IndoPak by QuranWBW",
            "text_field": "text_qul",
            "use_native_qul_glyphs": True,
            "theme": "sepia",
            "show_line_rules": True,
            "show_headers": True,
            "show_margins": True,
            "diacritics_mode": "full",
            "basmalah_style": "basmalah-10",
            "surah_banner_style": "banner-botanical",
            "font_scale": 1.0,
            "line_tightness": 1.0,
        },
    },
]


def extract_pdftotext(pdf_path: Path) -> str:
    proc = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.stdout


def count_arabic_chars(text: str) -> int:
    return sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    pdftoppm_bin = shutil.which("pdftoppm")
    pdftotext_bin = shutil.which("pdftotext")
    if not pdftoppm_bin:
        raise RuntimeError("pdftoppm is required to render preview PNGs")
    if not pdftotext_bin:
        raise RuntimeError("pdftotext is required to verify selectable Arabic text")

    renderer = ChromiumPdfRenderer(ROOT)
    try:
        for preset in PRESETS:
            name = preset["name"]
            cfg = preset["config"]
            pdf_path = OUT_DIR / f"{name}.pdf"

            pdf_bytes = renderer.render_pdf(cfg)
            pdf_path.write_bytes(pdf_bytes)

            with tempfile.TemporaryDirectory(prefix="mushaf_ppm_") as tmpdir:
                prefix = Path(tmpdir) / name
                subprocess.run(
                    [pdftoppm_bin, "-png", "-r", "200", str(pdf_path), str(prefix)],
                    check=True,
                )
                for idx, p_num in enumerate((1, 2, 3, 50, 51), start=1):
                    src = Path(tmpdir) / f"{name}-{idx}.png"
                    dst = PREVIEW_DIR / f"{name}-p{p_num}.png"
                    assert src.is_file(), f"{name}: missing rendered PNG for page {p_num} (index {idx})"
                    shutil.move(str(src), str(dst))

            reader = pypdf.PdfReader(str(pdf_path))
            page_count = len(reader.pages)
            assert page_count == 5, f"{name}: expected 5 pages, got {page_count}"

            expected_w = float(cfg["page_width_mm"])
            expected_h = float(cfg["page_height_mm"])
            mb = reader.pages[0].mediabox
            actual_w = float(mb.width) * 25.4 / 72.0
            actual_h = float(mb.height) * 25.4 / 72.0
            assert abs(actual_w - expected_w) <= 0.05, f"{name}: width {actual_w:.2f} != {expected_w:.2f} mm"
            assert abs(actual_h - expected_h) <= 0.05, f"{name}: height {actual_h:.2f} != {expected_h:.2f} mm"

            img_count = sum(len(list(p.images)) for p in reader.pages)
            assert img_count == 0, f"{name}: expected 0 raster images (pure vector), got {img_count}"

            outlines = len(reader.outline) if reader.outline else 0
            assert outlines == 5, f"{name}: expected 5 bookmarks, got {outlines}"

            vp = reader.trailer["/Root"].get("/ViewerPreferences")
            direction = str(vp.get("/Direction")) if vp else None
            assert direction == "/R2L", f"{name}: expected /Direction /R2L, got {direction!r}"

            extracted = extract_pdftotext(pdf_path)
            arabic_chars = count_arabic_chars(extracted)
            assert arabic_chars > 1200, f"{name}: expected >1200 selectable Arabic chars, found {arabic_chars}"
            assert ("عِمْرٰنَ" in extracted) or ("الْقَیُّوْمُ" in extracted) or ("آل عمران" in extracted), (
                f"{name}: expected Surah Ale Imran text in extracted PDF text"
            )

            size_kb = pdf_path.stat().st_size / 1024
            print(
                f"OK  {pdf_path.name:34s} {size_kb:6.1f} KB | "
                f"{actual_w:.2f}x{actual_h:.2f}mm | pages={page_count} | "
                f"images={img_count} | outlines={outlines} | R2L={direction} | "
                f"arabic_chars={arabic_chars}"
            )
    finally:
        renderer.close()


if __name__ == "__main__":
    main()
