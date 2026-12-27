# GetYourMushaf

Configurable, Unicode-selectable **15-line Hafezi Qur'an** built with modular 9-slice SVG borders, Chromium/HarfBuzz exact-parity vector PDF export (with Typst fallback), and line-accurate layout metadata.

> **Status:** Early draft — 3-page vector emulation prototype (Pages 1–3 sourced directly from QUL's `indopak-qudratullah-json/`).

## What's Inside (`prototype/`)

- **`prototype/svg/`** — Modular 9-slice SVG border packs (`classic-opening`, `classic-body`, `modern-islamic`), seam checks, ayah medallion ornament, and 4 normalized calligraphic Basmalah vectors (`ornaments/basmalah-{10,03,16,29}.svg` + `basmalahs.json` via `normalize_basmalahs.py`).
- **`prototype/pdf_engine.py`** — Zero-dependency Headless Chromium PDF renderer over CDP pipes (`--remote-debugging-pipe`) + optional `pypdf` post-processor for exact `W×H mm` MediaBox/CropBox trimming, outline bookmarks, and RTL `/ViewerPreferences << /Direction /R2L >>` book spreads.
- **`prototype/typst/`** — Preset PDF builder (`build_pdfs.py`, using `pdf_engine.py`) and fallback parametric Typst template (`mushaf.typ`) for environments without Chrome/Chromium.
- **`prototype/output/`** — Pre-compiled sample vector PDFs (Classic A5, Kindle Paperwhite 6.8", Smartphone 9:19.5 Sepia — IndoPak Nastaleeq) and 200 DPI PNG previews.
- **`prototype/preview/index.html`** — Interactive browser configurator preview with live device/frame/theme/diacritics controls, RTL Spread 1–2 view, and clickable word-level `surah:ayah:word` inspection.
- **`prototype/data/`** — Normalized `pages_1_3.json` built directly from QUL's `indopak-qudratullah-json/{1,2,3}.json` (including native PUA ayah-end medallions; Page 1 omits QUL's blank Basmalah circle to match Hafezi Qur'an prints).
- **`prototype/fonts/`** — QUL default IndoPak Nastaleeq font (`AlQuran IndoPak by QuranWBW`: `indopak-nastaleeq-waqf-lazim.woff2` / `.ttf`; additional fonts deferred post-pilot).

## Quick Start

### Open the interactive HTML preview (with live exact-parity PDF + EPUB3 export)
```bash
uv run --with pypdf python3 prototype/serve.py
# Visit http://127.0.0.1:8765/preview/index.html
```
Uses local Chrome/Chromium/Edge/Brave via `prototype/pdf_engine.py` so exported PDFs match the HTML preview identically (pure vector, exact page dimensions, RTL book spread order, bookmarks, and clean selectable Unicode Arabic). Falls back to Typst if no Chromium binary is found (`uv run --with typst --with pypdf python3 prototype/serve.py`).
*(Or serve statically with `python3 -m http.server 8765 --directory prototype` — 1-click Fixed-Layout RTL EPUB3 export still works client-side, and **Export PDF** falls back to browser Print-to-PDF.)*

### Rebuild the sample vector PDFs
```bash
uv run --with pypdf python3 prototype/typst/build_pdfs.py
```

### Regenerate the 9-slice SVG border packs
```bash
python3 prototype/svg/generate_frames.py
```

## Notes & Findings

- **QUL `indopak-qudratullah-json` matches Hafezi pagination on Pages 1–3:** Page 1 renders a matching calligraphic Basmalah without QUL's blank `U+F61E` circle (matching Hafezi Qur'an prints), Page 2 ends cleanly after Al-Baqarah `2:4`, and Page 3 runs `2:5–2:15` (15/15 lines). Earlier confusion came from Quran.com API v4 `mushaf=6` returning a different line break set than QUL's downloadable Qudratullah JSON dump.
- **Font glyph handling:** The pilot uses QUL's default `AlQuran IndoPak by QuranWBW` (`indopak-nastaleeq-waqf-lazim`) exclusively, which natively renders QUL's `U+F500–F61E` ayah medallions, `U+06F0–06F9` numerals, and stacked waqf marks (`U+F64A`, `U+F652`). Additional fonts are deferred post-pilot.

## Attribution

- Quranic layout, word data & `indopak-nastaleeq-waqf-lazim` font provided by **Quranic Universal Library (QUL) by Tarteel AI / Quran Foundation**.
- Calligraphic Basmalah vectors (`prototype/svg/ornaments/`, normalized with `normalize_basmalahs.py`) sourced from Wikimedia Commons:
  - `basmalah-10.svg` (default) — `File:Bismillah Calligraphy 2.svg` by Warraich Sahib (**CC0**)
  - `basmalah-03.svg` — `File:Bismillah Calligraphy.svg` by Asadwarraich / Mdktb (**CC0**)
  - `basmalah-16.svg` — `File:Bismillah Hir Rahman Nir Raheem.svg` by Warraich Sahib (**CC BY-SA 3.0**)
  - `basmalah-29.svg` — `File:Basmala-wiki.svg` by أسـامـة (**CC BY-SA 4.0**)
- Check individual font and dataset license terms on [qul.tarteel.ai](https://qul.tarteel.ai/) before redistribution or commercial use.
