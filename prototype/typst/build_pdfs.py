#!/usr/bin/env python3
"""Build 15-Line Hafezi Qur'an vector PDFs + 200 DPI PNG previews using Headless Chromium.

Usage:
  uv run --offline --with pypdf python3 prototype/typst/build_pdfs.py --sample
  uv run --offline --with pypdf python3 prototype/typst/build_pdfs.py --full
  uv run --offline --with pypdf python3 prototype/typst/build_pdfs.py --study-check
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pypdf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pdf_engine import ChromiumPdfRenderer

OUT_DIR = ROOT / "output"
PREVIEW_DIR = OUT_DIR / "rendered_previews"

STRESS_PAGES = [1, 2, 3, 50, 51, 176, 187, 608, 610]
INSPECT_PAGES = [1, 2, 176, 187, 608, 610]

PRESETS = [
    {
        "name": "hafezi-classic-print",
        "config": {
            "edition_id": "indopak-15-hafezi-qudratullah",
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
            "edition_id": "indopak-15-hafezi-qudratullah",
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
            "edition_id": "indopak-15-hafezi-qudratullah",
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


def extract_pdftotext(pdf_path: Path, first_page: int | None = None, last_page: int | None = None) -> str:
    cmd = ["pdftotext"]
    if first_page is not None:
        cmd.extend(["-f", str(first_page)])
    if last_page is not None:
        cmd.extend(["-l", str(last_page)])
    cmd.extend([str(pdf_path), "-"])
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.stdout


def normalize_arabic_skeleton(s: str) -> str:
    s = re.sub(
        r"[\s\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u200B-\u200F\u202A-\u202E\u2066-\u2069]",
        "",
        s,
    )
    return (
        s.replace("ی", "ي")
        .replace("ک", "ك")
        .replace("ہ", "ه")
        .replace("ۃ", "ة")
        .replace("آ", "ا")
        .replace("أ", "ا")
        .replace("إ", "ا")
        .replace("ٓ", "")
    )


def count_arabic_chars(text: str) -> int:
    return sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")


def count_outline_nodes(outline: list) -> tuple[int, int]:
    """Return (top_level_count, nested_children_count) for pypdf outline list."""
    top = 0
    children = 0
    for item in outline:
        if isinstance(item, list):
            children += sum(1 for x in item if not isinstance(x, list))
        else:
            top += 1
    return top, children


def verify_pdf_dims(reader: pypdf.PdfReader, expected_w: float, expected_h: float, indices: list[int], name: str) -> tuple[float, float]:
    actual_w = actual_h = 0.0
    for idx in indices:
        mb = reader.pages[idx].mediabox
        actual_w = float(mb.width) * 25.4 / 72.0
        actual_h = float(mb.height) * 25.4 / 72.0
        assert abs(actual_w - expected_w) <= 0.05, f"{name} idx={idx}: width {actual_w:.2f} != {expected_w:.2f} mm"
        assert abs(actual_h - expected_h) <= 0.05, f"{name} idx={idx}: height {actual_h:.2f} != {expected_h:.2f} mm"
    return actual_w, actual_h


def run_sample(renderer: ChromiumPdfRenderer, pdftoppm_bin: str) -> None:
    for preset in PRESETS:
        name = preset["name"]
        cfg = dict(preset["config"])
        pdf_path = OUT_DIR / f"{name}.pdf"

        t0 = time.time()
        pdf_bytes = renderer.render_pdf(cfg, page_numbers=STRESS_PAGES, chunk_size=32)
        elapsed = time.time() - t0
        pdf_path.write_bytes(pdf_bytes)

        with tempfile.TemporaryDirectory(prefix="mushaf_ppm_") as tmpdir:
            prefix = Path(tmpdir) / name
            subprocess.run([pdftoppm_bin, "-png", "-r", "200", str(pdf_path), str(prefix)], check=True)
            for idx, p_num in enumerate(STRESS_PAGES, start=1):
                src = Path(tmpdir) / f"{name}-{idx}.png"
                dst = PREVIEW_DIR / f"{name}-p{p_num}.png"
                assert src.is_file(), f"{name}: missing rendered PNG for page {p_num} (index {idx})"
                shutil.move(str(src), str(dst))

        reader = pypdf.PdfReader(str(pdf_path))
        page_count = len(reader.pages)
        assert page_count == len(STRESS_PAGES), f"{name}: expected {len(STRESS_PAGES)} pages, got {page_count}"

        actual_w, actual_h = verify_pdf_dims(
            reader, float(cfg["page_width_mm"]), float(cfg["page_height_mm"]), list(range(page_count)), name
        )

        img_count = sum(len(list(p.images)) for p in reader.pages)
        assert img_count == 0, f"{name}: expected 0 raster images (pure vector), got {img_count}"

        vp = reader.trailer["/Root"].get("/ViewerPreferences")
        direction = str(vp.get("/Direction")) if vp else None
        assert direction == "/R2L", f"{name}: expected /Direction /R2L, got {direction!r}"

        extracted = normalize_arabic_skeleton(extract_pdftotext(pdf_path))
        arabic_chars = count_arabic_chars(extract_pdftotext(pdf_path))
        assert arabic_chars > 2500, f"{name}: expected >2500 selectable Arabic chars, found {arabic_chars}"
        for expected_tok, desc in (
            ("القيوم", "Ale Imran"),
            ("براءة", "Surah 9"),
            ("الناس", "An-Nas"),
        ):
            assert expected_tok in extracted, f"{name}: missing {desc} text ({expected_tok!r})"

        top_bm, child_bm = count_outline_nodes(reader.outline or [])
        size_kb = pdf_path.stat().st_size / 1024
        print(
            f"OK  {pdf_path.name:34s} {size_kb:7.1f} KB | {elapsed:5.2f}s | "
            f"{actual_w:.2f}x{actual_h:.2f}mm | pages={page_count} | "
            f"images={img_count} | outlines={top_bm}+{child_bm} | R2L={direction} | "
            f"arabic_chars={arabic_chars}"
        )


def run_full(renderer: ChromiumPdfRenderer, pdftoppm_bin: str) -> None:
    preset = PRESETS[0]
    cfg = dict(preset["config"])
    pdf_path = OUT_DIR / "hafezi-classic-print-610.pdf"

    t0 = time.time()

    def _prog(ci: int, total: int, batch: list[int]) -> None:
        print(f"    chunk {ci:2d}/{total}: pages {batch[0]:3d}–{batch[-1]:3d} ({len(batch):2d} pages)...", flush=True)

    pdf_bytes = renderer.render_pdf(cfg, page_numbers=list(range(1, 611)), chunk_size=32, progress_cb=_prog)
    elapsed = time.time() - t0
    pdf_path.write_bytes(pdf_bytes)

    size_mb = pdf_path.stat().st_size / (1024 * 1024)
    print(f"    wrote {pdf_path.name}: {size_mb:.2f} MB in {elapsed:.1f}s")

    reader = pypdf.PdfReader(str(pdf_path))
    assert len(reader.pages) == 610, f"Expected 610 pages, got {len(reader.pages)}"

    actual_w, actual_h = verify_pdf_dims(
        reader, float(cfg["page_width_mm"]), float(cfg["page_height_mm"]), [0, 1, 175, 186, 607, 609], "full-610"
    )

    img_count = sum(len(list(p.images)) for p in reader.pages)
    assert img_count == 0, f"Expected 0 raster images across all 610 pages, got {img_count}"

    top_bm, child_bm = count_outline_nodes(reader.outline or [])
    assert top_bm == 30, f"Expected 30 top-level Juz bookmarks, got {top_bm}"
    assert child_bm == 114, f"Expected 114 nested Surah bookmarks, got {child_bm}"

    vp = reader.trailer["/Root"].get("/ViewerPreferences")
    direction = str(vp.get("/Direction")) if vp else None
    assert direction == "/R2L", f"Expected /Direction /R2L, got {direction!r}"

    # Verify clean selectable Arabic on key milestone pages
    for pnum, token, label in (
        (1, "الحمد", "Al-Fatihah"),
        (50, "القيوم", "Ale Imran"),
        (187, "براءة", "Surah 9"),
        (610, "الناس", "An-Nas"),
    ):
        txt = extract_pdftotext(pdf_path, first_page=pnum, last_page=pnum)
        assert count_arabic_chars(txt) > 50, f"Page {pnum} ({label}) has too few extracted Arabic chars"
        assert token in normalize_arabic_skeleton(txt), f"Page {pnum} ({label}) missing expected Arabic token {token!r}"

    # Check page 295 (Surah 18:19) extracts Arabic cleanly
    txt_295 = extract_pdftotext(pdf_path, first_page=295, last_page=295)
    assert count_arabic_chars(txt_295) > 200, "Page 295 (18:19) has too few extracted Arabic chars"

    # Render 200 DPI PNG previews for key stress pages
    for p_num in INSPECT_PAGES:
        dst_prefix = PREVIEW_DIR / f"hafezi-full610-p{p_num}"
        subprocess.run(
            [pdftoppm_bin, "-png", "-r", "200", "-f", str(p_num), "-l", str(p_num), "-singlefile", str(pdf_path), str(dst_prefix)],
            check=True,
        )

    print(
        f"OK  {pdf_path.name:34s} {size_mb:6.2f} MB | {elapsed:5.1f}s | "
        f"{actual_w:.2f}x{actual_h:.2f}mm | pages=610 | images={img_count} | "
        f"outlines={top_bm} Juz + {child_bm} Surah | R2L={direction}"
    )


def run_study_check(renderer: ChromiumPdfRenderer) -> None:
    expr = """(async () => {
      const H = window.__mushafExportHelpers;
      const p27 = await H.loadPage(27);
      const p176 = await H.loadPage(176);
      const p295 = await H.loadPage(295);
      const findChar = (pg, cpHex) => {
        const ch = String.fromCodePoint(parseInt(cpHex, 16));
        for (const ln of pg.lines) {
          for (const w of ln.words || []) {
            if ((w.text_qul || "").includes(ch)) return w.text_qul;
          }
        }
        return null;
      };
      const tests = [
        { name: "p.27 U+F664 (الْاُنْثٰی)", tok: findChar(p27, "F664"), expect: "\\uF664" },
        { name: "p.176 U+F68E (7:206 end)", tok: findChar(p176, "F68E"), expect: "\\uF68E" },
        { name: "p.295 U+F658 (18:19)", tok: findChar(p295, "F658"), expect: "\\uF658" },
      ];
      // Check both no-waqf and hifz-blank via temporary state override using applyConfigAndPreparePrint
      const results = {};
      for (const mode of ["full", "no-waqf", "hifz-blank"]) {
        await H.applyConfigAndPreparePrint({ diacritics_mode: mode }, [27, 176, 295]);
        results[mode] = tests.map((t) => {
          const filtered = H.filterArabic(t.tok || "");
          return { name: t.name, preserved: Boolean(t.tok) && filtered.includes(t.expect), tok: t.tok, filtered };
        });
        H.clearPrintPages();
      }
      return results;
    })()"""
    res = renderer.eval_js(expr, await_promise=True, timeout=60.0)
    for mode, checks in res.items():
        for c in checks:
            status = "OK  " if c["preserved"] else "FAIL"
            print(f"{status} [{mode:10s}] {c['name']} -> preserved={c['preserved']}")
            assert c["preserved"], f"Study mode {mode} stripped {c['name']}: raw={c['tok']!r} filtered={c['filtered']!r}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 15-Line Hafezi Qur'an vector PDFs")
    parser.add_argument("--sample", action="store_true", help="Build 9-page stress sample across all 3 device presets")
    parser.add_argument("--full", action="store_true", help="Build full 610-page Classic Print A5 vector PDF")
    parser.add_argument("--study-check", action="store_true", help="Verify study modes preserve letter/word & medallion PUAs")
    args = parser.parse_args()

    if not (args.sample or args.full or args.study_check):
        args.sample = True

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    pdftoppm_bin = shutil.which("pdftoppm")
    if not pdftoppm_bin:
        raise RuntimeError("pdftoppm is required to render preview PNGs")
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext is required to verify selectable Arabic text")

    renderer = ChromiumPdfRenderer(ROOT)
    try:
        if args.study_check:
            run_study_check(renderer)
        if args.sample:
            run_sample(renderer, pdftoppm_bin)
        if args.full:
            run_full(renderer, pdftoppm_bin)
    finally:
        renderer.close()


if __name__ == "__main__":
    main()
