# GetYourMushaf

Configurable, Unicode-selectable **15-line Hafezi Qur'an** built with modular 9-slice SVG borders, HarfBuzz/Typst vector typesetting, and line-accurate layout metadata.

> **Status:** Early draft — 3-page vector emulation prototype (Pages 1–3 matching a traditional Bangladeshi Emdadia 15-line Hafezi layout).

## What's Inside (`prototype/`)

- **`prototype/svg/`** — Modular 9-slice SVG border packs (`classic-opening`, `classic-body`, `modern-islamic`) plus seam checks and ayah medallion ornament.
- **`prototype/typst/`** — Parametric Typst template (`mushaf.typ`) and build script (`build_pdfs.py`) generating device-sized vector PDFs with mirrored margins, PDF bookmarks, dynamic themes, and zero-wrap per-line Arabic justification.
- **`prototype/output/`** — Pre-compiled sample vector PDFs (Classic A5 in 3 fonts, Kindle Paperwhite 6.8", Smartphone 9:19.5 Sepia) and 200 DPI PNG previews.
- **`prototype/preview/index.html`** — Interactive browser configurator preview with live device/frame/font/theme/diacritics controls, RTL Spread 1–2 view, and clickable word-level `surah:ayah:word` inspection.
- **`prototype/data/`** — Verbatim Quran.com API v4 (`mushaf=6`) raw tokens plus an explicit Bangladeshi Emdadia line-override patch (`patches/emdadia_bd_pages_1_3.json`).
- **`prototype/fonts/`** — Vetted Indo-Pak Unicode fonts (`AlQuran IndoPak by QuranWBW`, `noorehuda`, `_PDMS_Saleem_QuranFont`, `Al Qalam Quran Majeed`).

## Quick Start

### Open the interactive HTML preview
```bash
python3 -m http.server 8765 --directory prototype
# Visit http://127.0.0.1:8765/preview/index.html
```

### Rebuild the sample vector PDFs
```bash
uv run --with typst --with pypdf python3 prototype/typst/build_pdfs.py
```

### Regenerate the 9-slice SVG border packs
```bash
python3 prototype/svg/generate_frames.py
```

## Notes & Findings

- **Qudratullah vs. Bangladeshi Emdadia:** QUL's `indopak-15-lines-layout-qudratullah` (`mushaf=6`) diverges from the Bangladeshi Emdadia scan starting on Pages 2–3 (`2:5` moves from Page 2 to Page 3 Line 1). The prototype isolates those differences inside `prototype/data/patches/emdadia_bd_pages_1_3.json`.
- **Font digit handling:** `AlQuran IndoPak`, `PDMS Saleem`, and `Al Qalam` require Extended Arabic-Indic digits (`U+06F0–06F9`, empty glyphs at `U+0660–0669`), whereas `noorehuda` uses `U+0660–0669` and normalized non-PUA text (`text_standard`).

## Attribution

- Quranic word data and `indopak-nastaleeq-waqf-lazim` font provided by **Quran Foundation / QUL (Tarteel AI)**.
- Check individual font and dataset license terms on [qul.tarteel.ai](https://qul.tarteel.ai/) before redistribution or commercial use.
