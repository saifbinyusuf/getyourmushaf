# Project Progress — GetYourMushaf (Unicode 15-Line Hafezi Qur'an)

_Last updated: 2026-12-31_

## 1. Project Vision & Goal

Build a configurable, word-selectable Unicode **15-line Hafezi Qur'an** (Bangladeshi Emdadia / QUL Qudratullah pagination) serving two deliverables:

1. **Web Configurator (e.g., Cloudflare Pages):** Readers customize screen size (Kindle, iPad, phone, A5 print), margins, ornamental borders, fonts, themes, Basmalah calligraphy, and diacritic/study modes, then download exact-size vector PDFs or Fixed-Layout EPUBs.
2. **Developer Dataset / API:** A clean, canonical `page → line → word` schema (preserving `surah:ayah:word` indices) so Quran apps such as GreenTech's GTAF can render word-selectable Unicode Mushaf views instead of scanned PDFs.

**Current scope:** **v0.2 Complete — Full 610-Page 15-Line Hafezi Qur'an (`indopak-15-hafezi-qudratullah`)!** The full normalized edition JSON (`data/editions/indopak-15-hafezi-qudratullah/`), authoritative cross-verified metadata (`data/metadata/hafezi-15-line-metadata.json`), 610-page lazy preview configurator, and chunked 610-page vector PDF export (`prototype/output/hafezi-classic-print-610.pdf`, `26.34 MB`, `12.0s` render) are built and verified.

---

## 2. Completed Milestones

### Full 610-Page Edition & Authoritative Metadata (v0.2 — `data/`, `docs/`)
- Built pinned upstream metadata snapshots & generator ([`data/metadata/build_hafezi_metadata.py`](file:///Users/saifullahbinyusuf/Desktop/Unicode%20Mushaf/data/metadata/build_hafezi_metadata.py)) → [`data/metadata/hafezi-15-line-metadata.json`](file:///Users/saifullahbinyusuf/Desktop/Unicode%20Mushaf/data/metadata/hafezi-15-line-metadata.json) (`424 KB`), documented with SHA-256 digests and reconciliation notes in [`docs/METADATA_SOURCES.md`](file:///Users/saifullahbinyusuf/Desktop/Unicode%20Mushaf/docs/METADATA_SOURCES.md):
  - `114` Surahs (`100%` agreement across Tanzil v1.0 CC BY 3.0, Quran Foundation API v4, and QUL), `6,236` ayahs, `30` Juzs (`U+F650`, 7 documented diffs vs Tanzil), `120` Quarter-Juz marks (`119` QUL + `1` Tanzil Q215 fill for Juz 27 ¾), `7` Manzils, `558` Rukus (`552 U+06E0 + 6 combined PUA`; matches Quran Foundation v4), `15` Sajdahs (`14` Hanafi wajib + `22:77` Shafi'i), `0` missing font glyphs.
- Built [`data/build_edition.py`](file:///Users/saifullahbinyusuf/Desktop/Unicode%20Mushaf/data/build_edition.py) → `data/editions/indopak-15-hafezi-qudratullah/` (`manifest.json` + `pages/1..610.json`, `15.08 MB`):
  - Exhaustive disjoint PUA allowlist gate (`unknown_pua=0`) handling all 28 special combined end tokens (`U+F631–F63D`, `U+F681–F693`), 6 folded Rukus, `has_embedded_cap` flags (preventing duplicate `.waqf-cap`), and expanded inverted-box stripping (`U+06D8/06E0/F651/F652/F662/F663` + `U+F64C–F650`).
  - Lossless `text_standard` expansion (0 PUA chars, verified `18:19` `وَلْیَتَلَطَّفْ`).
  - All integrity assertions passed: `610` pages, `114` `surah_name`, `112` `basmallah`, `8,905` `ayah` lines, `83,668` tokens, `558` rukus, `15` sajdahs, `88` waqf lazim lines, `30 Juz + 114 Surah` bookmarks.
- Fixed critical study-mode regex bug across `index.html`, `epub-exporter.js`, and `mushaf.typ`: replaced broad `[\uF620-\uF8FF]` strip with explicit non-letter annotation PUA allowlist so `full`, `no-waqf`, and `hifz-blank` preserve real Quranic letter/word PUAs (`U+F658`, `U+F664`, etc.) and special medallions (`U+F68E`, etc.).
- Upgraded all renderers for `layout_kind: "final"` (Page 610 anchored to canonical `15`-line grid with closing bottom rule), `sajdah` & `hizb_quarter` margin annotations, vertical collision-avoidance stacking (verified on p. 176 L15 and p. 567 L4), lazy 610-page UI navigator (page input, prev/next, Single/Spread RTL, Surah 1–114 & Juz 1–30 jump, Export Scope selector), and chunked Chromium PDF export (`32` pages/chunk) with two-pass nested `Juz → Surah` bookmarks & `pypdf` deduplication/compression.
- Rebuilt & strictly verified:
  - **`prototype/output/hafezi-classic-print-610.pdf`** — `26.34 MB` (`12.0s` render, `148.00 × 210.00 mm`, `610` pages, `images=0`, `30 Juz + 114 Surah` nested bookmarks, `/Direction /R2L`, clean `pdftotext` incl. `p.295` `U+F658`).
  - 9-page stress matrix (`[1, 2, 3, 50, 51, 176, 187, 608, 610]`) passed across Classic A5 (`1.64 MB`, `0.41s`), Kindle 6.8" (`735 KB`, `0.23s`), and Phone Sepia (`359 KB`, `0.15s`).

### Data Foundation (`prototype/data/`)
- Confirmed QUL's downloadable `indopak-qudratullah-json/` matches Bangladeshi Hafezi pagination on Pages 1–3 (Page 1 Al-Fatihah, Page 2 ends at Al-Baqarah `2:4`, Page 3 spans `2:5–2:15` across 15/15 lines).
- Built normalized `prototype/data/pages_1_3.json` via `prototype/data/build_pages_json.py`:
  - Preserves QUL native PUA glyphs (`U+F500–F61E` ayah medallions, `U+F64A`/`U+F652` stacked waqf marks) alongside stripped `text_standard` for fallback fonts.
  - Omitted QUL's blank Basmalah circle on Page 1 so Pages 1 and 2 display matching centered calligraphic Basmalahs (matching Hafezi prints).
  - Removed the obsolete `prototype/data/patches/emdadia_bd_pages_1_3.json` workaround.

### Modular 9-Slice Vector Frames (`prototype/svg/`)
- Generated 3 modular 9-slice SVG border packs (`classic-opening`, `classic-body`, `modern-islamic`) with `corner.svg`, `edge-h.svg`, and `edge-v.svg` via `prototype/svg/generate_frames.py`, plus `minimal` and `borderless` modes.
- Fixed border shattering below `7.0 mm` margin by emitting `preserveAspectRatio="none"` on all 9 frame tiles and adding landscape guards (`min(fw / divisor, fh / 3.5)`, `ny >= 1`).
- Eliminated subpixel tile seams in HTML/PDF by drawing edge tiles before corner tiles with `0.6 px` overlap.

### Calligraphic Basmalahs (`prototype/svg/ornaments/`)
- Curated and normalized 4 monochrome open-licensed Basmalah SVGs (selected from 89 candidates) via `prototype/svg/normalize_basmalahs.py` and indexed in `basmalahs.json`:
  - `basmalah-10.svg` (default) — CC0
  - `basmalah-03.svg` — CC0
  - `basmalah-16.svg` — CC BY-SA 3.0
  - `basmalah-29.svg` — CC BY-SA 4.0
- Added a `Plain Font Text` option; SVGs dynamically recolor across E-Ink, Sepia, and Dark themes.

### Two-Pass Uniform Page-Fit Typography & Authentic Details
- Replaced per-line shrinking with a two-pass uniform `pageSz` layout engine (shared across both opening pages 1 & 2):
  - Smooth `70%–130%` font size slider responsiveness.
  - Decoupled line spacing (`80%–115%`) so tightening spacing does not shrink font size unnecessarily.
  - Bounded horizontal optical condensation (`minScaleX`: `0.84` opening / `0.82` body).
  - Subtle horizontal inset relaxation as font scale increases above `100%`.
- Centered page layout by default (with optional mirrored book-binding gutter toggle), adjustable zoom-like page margin (`0–22 mm`), snug running headers/footers & margin annotations, plain-ink waqf/ruku caps (`ع` / `م` without black boxes, metric-aligned above native medallions with percentage offsets), overhanging waqf padding (`0.27em` standard / `0.36em` wide), and safe `ruleInset + 0.12` rail cushion.
- Pilot restricted to QUL's default **IndoPak Nastaleeq (`AlQuran IndoPak by QuranWBW`)** font (`indopak-nastaleeq-waqf-lazim.woff2` / `.ttf`, native QUL PUA glyphs & `U+06F0–06F9` numerals). Secondary fonts (`noorehuda`, `_PDMS_Saleem_QuranFont`, `Al Qalam Quran Majeed`) were removed from the pilot UI/manifest/presets and deferred for later.

### Interactive Browser Configurator (`prototype/preview/index.html`)
- Single-frame flicker-free `requestAnimationFrame` rendering from preloaded SVG/JSON/font assets.
- Device presets: Classic Print A5 (`148 × 210 mm`), Kindle Paperwhite 6.8" (`107 × 142 mm`), iPad 11" (`166 × 238 mm`), Smartphone 9:19.5 (`68 × 148 mm`), plus custom width/height/margin/zoom sliders.
- RTL Spread 1–2 view, E-Ink / Sepia / Dark themes, study modes (`Full Mushaf`, `Hide Waqf`, `Hifz Blank`), clickable word-level `surah:ayah:word` inspector, and live **Export PDF** / **Export EPUB** buttons.

### Mid-Mushaf Surah Banners & Ale Imran Sample (`Pages 50–51`)
- Extended `prototype/data/build_pages_json.py` to emit `prototype/data/pages_prototype.json` covering **Pages 1–3 & 50–51** (Surah Ale Imran start across both pages), including `line_type` (`"surah_name"`, `"basmallah"`, `"ayah"`), `surah_banner` metadata (`اٰیَاتُہَا ٢٠٠` | `﴾٣﴿ سُوْرَۃُ اٰلِ عِمْرٰنَ مَدَنِیَّۃٌ ﴾٨٩﴿` | `رُکُوْعَاتُہَا ٢٠`), `U+F651` inverted-box stripping with plain-ink `inline_waqf_plain` (`م`) on Page 50 Line 12, `waqf_note` (`وقف لازم`), and 3-tier Ruku stamp (`١ / ع / ٩ / — / ٩`) on Page 51 Line 2.
- Curated and normalized 3 real-vector calligraphic Surah banners in **Option B2 (Full 2-Row Hafezi Arch — 3-Panel Top Band + Matching Carved Spandrels embracing the Basmalah)** plus **1-row B1 fallbacks** (for Surahs without a Basmalah such as Surah 9 At-Tawbah) via `prototype/svg/normalize_surah_banners.py`, indexed in `prototype/svg/ornaments/surah-banners.json` (default `"banner-1414h"`), plus 2-row/1-row `minimal` (`Minimal Double Hairline`) and `none` (`Plain Text Only`):
  - `surah-banner-1414h.svg` (`863.429 × 175`, ratio `4.934`) & `surah-banner-1414h-1row.svg` (`863.429 × 100`) — `quran-ws/quran-assets` (**`LicenseRef-KFGQPC`**)
  - `surah-banner-warsh.svg` (`863.429 × 175`, ratio `4.934`, `<use>` tags expanded to explicit paths) & `surah-banner-warsh-1row.svg` (`863.429 × 100`) — `quran-ws/quran-assets` (**`LicenseRef-KFGQPC`**)
  - `surah-banner-botanical.svg` (`863.429 × 175`, ratio `4.934`, connected scroll brackets) & `surah-banner-botanical-1row.svg` (`863.429 × 100`) — `adelpro/open-quran-view` (**MIT**)
- Removed the superseded procedural generator (`prototype/preview/surah-banner.js`, `surah-banner-{classic,classic-compact,modern,minimal}.svg`, and `generate_surah_banners()` from `prototype/svg/generate_frames.py`).
- Added **Patch E** in `prototype/fonts/patch_waqf_gpos.py` populating empty `parenleft` (`U+0028`) and `parenright` (`U+0029`) with crisp calligraphic crescent parentheses (`adv=510`, `y=[-74, 1035]`, CW winding) in both `.ttf` and `.woff2`. Replaced all ornate `﴾`/`﴿` substitutions with regular `(` `)` across HTML, EPUB, and Typst — enlarging the uniform Surah title font size from **`13.92 pt` → `15.96 pt` (+14.7%)** on Classic A5.
- Unified Option B2 layout mounts all 3 Row-1 panels (`ayahs_label` right | Surah `title_line` center | `rukus_label` left) and Row-2 calligraphic Basmalah inside one `bnW × bnH` box driven by `slots` / `slots_1row` in `surah-banners.json`. All banners dynamically recolor across E-Ink, Sepia, and Dark themes.
- Synced `prototype/preview/index.html` (`<select id="surah-banner-select">`, defaulting to **50–51 (RTL)** spread with `banner-1414h`), `prototype/serve.py` (`ALLOWED_SURAH_BANNERS`), `prototype/preview/epub-exporter.js` (bundles `OEBPS/images/banner-*.svg` / `-1row.svg`, pure-CSS absolute Option B2 layout), `prototype/pdf_engine.py` (page-number-to-index bookmark mapping), `prototype/typst/mushaf.typ`, and `prototype/typst/build_pdfs.py`.
- Rebuilt and strictly verified all 3 preset 5-page vector PDFs (`pages=5`, exact mm `±0.05 mm`, `images=0`, `outlines=5`, `/Direction /R2L`, `3931` selectable Arabic chars), exercising all 3 Option B2 banners with uniform **`15.96 pt`** Surah title sizing on Classic A5 (`spread=0.00 pt`, zero ornate braces):
  - `hafezi-classic-print.pdf` (`banner-1414h`) — `792.7 KB` (`148.00 × 210.00 mm`)
  - `hafezi-kindle-6.8.pdf` (`banner-warsh`) — `497.2 KB` (`107.00 × 142.00 mm`, `12.17 pt` title)
  - `hafezi-phone-sepia.pdf` (`banner-botanical`) — `142.9 KB` (`68.00 × 148.00 mm`, `7.00 pt` title)
- Verified EPUB export (`hafezi-mushaf-a5-classic-eink.epub`, `239,237 B`, `19` entries, uncompressed entry-0 `mimetype`, bundles `OEBPS/images/banner-1414h.svg`, `page-50.xhtml`, `page-51.xhtml`).

### Exact-Parity Vector PDF Pipeline (`prototype/pdf_engine.py`, `prototype/serve.py`, `prototype/typst/build_pdfs.py`)
- Diagnosed why Typst 0.15.2 PDFs diverged from the HTML preview:
  1. Ascender-only baseline drop (`top-edge: "ascender"`, `bottom-edge: "baseline"`) pushed baselines onto/below horizontal rules.
  2. Oversized `page-sz` (+7% to +13% larger than HTML) amplified `AlQuran IndoPak`'s `2.04em` vertical ink span.
  3. Overhanging waqf marks overlapped adjacent text / crossed the left inner rail (`مَرَضًا ۚ`).
  4. Typst 0.15.2 / krilla produced duplicated/garbled copy-paste Arabic text in `pdftotext` and macOS `PDFKit`.
  5. Dual-engine drift + missing `/ViewerPreferences << /Direction /R2L >>` (LTR spreads in Preview).
- Switched primary PDF export to **Headless Chromium (`Page.printToPDF`)** in `prototype/pdf_engine.py`:
  - Zero-dependency persistent Chrome instance communicating strictly over anonymous OS pipes (`--remote-debugging-pipe` + local `Fetch.enable` serving `prototype/` directly from disk; zero TCP debugging ports).
  - Renders the exact same `prototype/preview/index.html` DOM/CSS/HarfBuzz layout as the preview (~0.56 s cold start, ~90–125 ms warm export).
  - Retries once with `--no-sandbox` if nested sandboxes block Chrome's own sandbox.
  - Optional `pypdf` post-processing trims `MediaBox`/`CropBox` (anchored to top-left origin) to exact `W.00 × H.00 mm`, attaches outline bookmarks from `pages_1_3.json`, sets `/ViewerPreferences << /Direction /R2L >>`, and writes PDF metadata.
- Updated `prototype/serve.py` to serve `ChromiumPdfRenderer` as the primary engine (`X-PDF-Engine: chromium`) with automatic Typst fallback (or selectable via `"engine": "typst"`).
- Rebuilt and strictly verified the 3 IndoPak Nastaleeq preset PDFs in `prototype/output/` via `prototype/typst/build_pdfs.py` (all passed: 3 pages, exact mm dimensions ±0.05 mm, 0 raster images / pure vectors, 3 bookmarks, `/Direction /R2L`, clean selectable Arabic text via `pdftotext` & macOS `PDFKit`):
  - `hafezi-classic-print.pdf` — `631.9 KB` (`148.00 × 210.00 mm`, `1733` Arabic chars)
  - `hafezi-kindle-6.8.pdf` — `432.6 KB` (`107.00 × 142.00 mm`, `1733` Arabic chars)
  - `hafezi-phone-sepia.pdf` — `79.9 KB` (`68.00 × 148.00 mm`, `1733` Arabic chars)
- Patched fallback `prototype/typst/mushaf.typ` (waqf-space stripping, ascender/descender edges, `-slot-h * 0.04` optical centering, `0.78` height cap, `0.97` Pass-1 safety factor, `rule-inset-ratio + 0.12` relaxed inset) and verified it compiles cleanly for environments without Chrome/Chromium.

### Client-Side Fixed-Layout RTL EPUB3 Prototype (`prototype/preview/epub-exporter.js`)
- Implemented browser-side EPUB 3.2 Fixed-Layout RTL builder with a Store ZIP writer, embedded fonts/SVGs, `com.apple.ibooks.display-options.xml`, cover page, and dual TOC (`nav.xhtml` + `toc.ncx`).
- Ported all 3 typography fixes (space-free waqf positioning via patched GPOS lookups, `0.27em`/`0.36em` overhanging waqf padding, and `%`-anchored plain-ink `ع`/`م` medallion caps) and added preview-parity uniform font sizing (`0.40em`/`2.5em` pure CSS inter-word space scaling synced to preview `pageSz` with 3% wrap-safety headroom).
- Verified visually and metrically across `kindle-6.8` (`+0.00%` to `+0.05%` vs preview), `a5-print` (`-0.12%` to `+0.05%`), `phone-6.1` (`-0.03%` to `+0.20%`), and `kindle-6.8-120` (unwrapped at `1.07–1.11×`), with zero nested `.cl` spans, zero `U+0020` before the 19 waqf marks, and `0.9999–1.0003` edge-to-edge justification fill.

---

## 3. Key Architecture & Technical Decisions

- **Single layout engine (HTML/CSS/HarfBuzz) for preview and PDF:** Using Headless Chromium `Page.printToPDF` eliminates dual-engine drift, guarantees 100% visual parity with the configurator preview, keeps Arabic copy-paste clean and selectable, outputs pure vector graphics (`images=0`), and aligns cleanly with future Cloudflare Pages/Workers deployment via Cloudflare Browser Rendering.
- **Font metric & OpenType realities (`AlQuran IndoPak by QuranWBW`):** `upem=2048`, `hhea.ascent=1.318em`, `hhea.descent=-0.720em`, total vertical box `2.04em`. Originally, ASCII `U+0020` before the 19 waqf marks fired `GSUB ccmp` Lookup 8 (`space` → zero-width `glyph767`) and `GPOS kern` Lookups 3–6 (`+350` X shift and downward stacking `-600/-1200/-1500`). **WebKit / Apple Books / Safari** intercepts `U+0020` at the layout-engine level before CoreText `GSUB ccmp`, keeping the full `604`-unit (`0.295em`) space width and skipping `+350` (shifting `لا` `0.466em` too far left). Fixed at the font level via the reproducible, idempotent [patch_waqf_gpos.py](file:///Users/saifullahbinyusuf/Desktop/Unicode%20Mushaf/prototype/fonts/patch_waqf_gpos.py) script (also invoked by `download_fonts.py`), which patches `.ttf`/`.woff2` so the 19 waqf marks position identically **without** a preceding `U+0020` (removing `uni0614` from Mark/MarkMark lookups `20, 21, 22, 24`, narrowing Lookups `7 & 8` upward stacking to `uni06DF` only, appending 4 `ChainContextPos` lookups for space-free word-end waqfs, and zeroing `hmtx['glyph767']`). `filterArabic` / `filter-arabic` in `epub-exporter.js`, `index.html`, and `mushaf.typ` now strip `U+0020` immediately before the 19 waqf marks while leaving `pages_1_3.json` and the space before `\uF64A` intact.
- **Pitfalls already solved:**
  - Waqf marks shooting above horizontal rules, extra space before waqf marks, and `ع`/`م` cap overlap with verse-ending circles: fixed by preserving `U+0020` before waqf/PUA marks (restoring `glyph767` positioning & downward stacking), applying overhang padding (`0.27em` / `0.36em`), and positioning plain-ink `ع`/`م` caps with `%`-based `bottom` offsets (`78%`/`70%` above native medallions).
  - 9-slice frame SVGs must emit `preserveAspectRatio="none"` to avoid gaps when `ny` changes at small margins.
  - Non-default fonts must be awaited via `document.fonts.load(...)` before measuring widths during headless PDF export (`applyConfigAndPreparePrint`).
  - PDF coordinates originate at bottom-left, so trimming Chromium's ceiling-rounded `MediaBox`/`CropBox` must anchor to `top_y = float(page.mediabox.top)`.
  - Full-bleed Dark/Sepia print pages require `--print-bg` on `html, body` with `print-color-adjust: exact` in `@media print`.
  - When mapping CDP pipes in `subprocess.Popen(..., preexec_fn=...)`, never call `os.closerange(5, ...)` because it closes Python's internal `errpipe_write` FD.

---

## 4. Repository & Workspace Status

```text
indopak-qudratullah-json/          # Local full 610-page QUL dump (1.json..610.json + info.json)
prototype/
  data/                            # build_pages_json.py, fetch_sample_pages.py, pages_1_3.json, pages_prototype.json, raw/
  fonts/                           # download_fonts.py + default IndoPak Nastaleeq TTF/WOFF2 (legacy test TTFs kept untouched on disk)
  output/                          # 3 verified 5-page Nastaleeq sample PDFs + rendered_previews/*.png (200 DPI)
  pdf_engine.py                    # Zero-dependency Chromium CDP pipe renderer + pypdf post-processor
  preview/
    index.html                     # Interactive configurator + print-parity export DOM
    epub-exporter.js               # Client-side Fixed-Layout RTL EPUB3 exporter (WIP)
  serve.py                         # Local preview server + POST /api/export/pdf (Chromium primary, Typst fallback)
  svg/
    frames/                        # classic-opening, classic-body, modern-islamic 9-slice packs
    ornaments/                     # ayah-medallion.svg, basmalah-{10,03,16,29}.svg, basmalahs.json, surah-banner-{1414h,warsh,botanical}{,-1row}.svg, surah-banners.json
    tests/                         # seam-*.svg verification sheets
    generate_frames.py
    normalize_basmalahs.py
    normalize_surah_banners.py
  typst/
    build_pdfs.py                  # Preset PDF builder + strict verification assertions
    mushaf.typ                     # Fallback parametric Typst template
README.md
PROGRESS.md                        # This file
```

- **Git status:** `origin/main` is still at initial commit `82de5ce`. All work since then (including `indopak-qudratullah-json/`, `pdf_engine.py`, `serve.py`, `epub-exporter.js`, normalized Basmalahs, rebuilt PDFs, `README.md`, and `PROGRESS.md`) is currently **uncommitted locally**.
- **Commands to resume:**
  ```bash
  # Start live preview + exact-parity Chromium PDF export (port 8765)
  uv run --with pypdf python3 prototype/serve.py
  # Open http://127.0.0.1:8765/preview/index.html

  # Rebuild and verify all 3 sample preset PDFs
  uv run --with pypdf python3 prototype/typst/build_pdfs.py

  # Regenerate modular 9-slice SVG border packs
  python3 prototype/svg/generate_frames.py
  ```
- **Reminder if the old server is still running:** Restart `prototype/serve.py` (`Ctrl+C`, then `uv run --with pypdf python3 prototype/serve.py`) and refresh the browser tab so it switches from the old Typst backend to the Chromium PDF engine.

---

## 5. Known Issues & Deferred Items

- **Kindle FXL dictionary lookup (deferred):** On physical Kindle Paperwhite 6.8" (after Amazon's FXL KFX conversion), long-pressing a standard Arabic word such as `خَتَمَ` selects a single letter instead of the whole word (whereas Apple Books selects and translates the whole word properly). Deferred while visuals were finalized.
- **Typst fallback (`prototype/typst/mushaf.typ`):** `render-end-token` sits slightly low relative to word text, and Typst 0.15.2 still emits duplicated Arabic glyphs on copy-paste. Only affects hosts without Chrome/Chromium/Edge/Brave.
- **610-page PDF file size / deduplication:** 3-page Chromium PDFs are `~80–650 KB` depending on border/font complexity. Scaling to 610 pages will benefit from XObject deduplication (`qpdf` / `pypdf` object compression) or lighter border encoding to keep full-Mushaf PDFs compact.

---

## 6. Recommended Next Steps

1. **Commit & push current prototype milestone** to `saifbinyusuf/getyourmushaf` (decide whether to commit `indopak-qudratullah-json/` directly or keep it gitignored / fetched by script).
2. **Fix Fixed-Layout EPUB rendering** specifically for Apple Books, and cross-test on Kindle, Calibre, and Thorium Reader.
3. **Scale the data pipeline from Pages 1–3 to all 610 pages** (`indopak-qudratullah-json/1.json`–`610.json`): handle mid-page Surah headers, Juz/Hizb/Manzil/Ruku/Sajdah markers across all 114 Surahs, and spot-check dense, sparse, and short-surah pages (e.g., Juz Amma).
4. **Optimize full 610-page PDF generation & file size:** benchmark build time, add streaming progress UI, deduplicate repeated border/font PDF objects, and design the Cloudflare Browser Rendering / worker pipeline.
5. **Package the Developer Kit / Open Dataset Schema:** publish the canonical `page → line → word` JSON format, minimal reference renderer, and clear license/attribution docs for apps like GreenTech's GTAF.
