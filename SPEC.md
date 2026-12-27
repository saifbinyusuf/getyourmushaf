# GetYourMushaf — Product & Engineering Specification (v1)

_Status: Draft v1.0 · Last updated: 2026-12-27_  
_Companion progress log: [`PROGRESS.md`](./PROGRESS.md)_

---

## 1. Overview & Product Goals

### Problem Statement
Quran apps displaying Indo-Pak Mushafs (such as the 15-line Hafezi Qur'an widely used in Bangladesh and South Asia) rely heavily on scanned PDF images rather than live Unicode text. Scanned Mushafs prevent word selection, word-by-word lookup/audio sync, font customization, theme adaptation, and study/diacritic toggles — while reflowing plain Unicode text breaks the exact page-and-line arrangement required for reading continuity and visual memorization (`hifz`).

### Solution & Core v1 Deliverables
GetYourMushaf solves this with fixed `page → line → word` coordinates paired with a parametric vector frame and HarfBuzz/Chromium page-fit layout engine, shipping two v1 deliverables:

1. **GetYourMushaf Web Configurator** — A static web app (Cloudflare Pages) backed by R2-cached presets and an on-demand serverless Chromium PDF pipeline, allowing readers to configure screen size, margins, borders, fonts, Basmalah calligraphy, themes, and study modes and download exact-size vector PDFs.
2. **Developer Dataset & Static CDN API** — An offline-first, versioned data bundle (SQLite + per-page/full JSON + modular SVG assets + JSON Schema + portable layout spec) enabling apps like GreenTech's GTAF to render selectable Unicode Mushaf views natively.

### Scope Boundaries

| Phase | Included |
| :--- | :--- |
| **v1.0 (Launch)** | Full 610-page 15-line Hafezi Mushaf (`indopak-15-hafezi-qudratullah`); QUL default `AlQuran IndoPak by QuranWBW` font only (additional fonts deferred post-pilot); authentic Hafezi ornamentation (ornamental Surah banners, calligraphic Basmalahs, full margin markers); interactive Cloudflare Pages configurator; exact-size vector PDF export (hybrid R2 presets + dynamic serverless Chromium); 3 study/diacritic modes (`full`, `no-waqf`, `hifz-blank`); versioned Developer Dataset & Static CDN API. |
| **v1.1** | Fixed-Layout RTL EPUB3 export (resolving Apple Books, Kindle, and Thorium Reader rendering fidelity). |
| **v2.0** | Additional vetted Arabic/Indo-Pak fonts, Tajweed color-coding (rule-annotated Unicode spans), and additional Mushaf editions plugged into the edition-agnostic schema (e.g., 13-line Indo-Pak, 15-line Madani/Uthmani). |

---

## 2. Edition-Agnostic Data Model & Schema (Hafezi-First)

Although v1 ships exclusively with the 15-line Hafezi edition, all schemas, endpoints, and renderer interfaces are keyed by `edition_id` so additional editions can be added without breaking API consumers.

### Primary v1 Edition
- **`edition_id`:** `indopak-15-hafezi-qudratullah`
- **Source dump:** QUL `indopak-qudratullah-json/{1..610}.json` + `info.json` (`Indopak 15 lines - Qudratullah`, `610` pages, `15` lines/page, `font_name: "indopak-nastaleeq"`).

### Page & Line Taxonomy (Observed Across All 610 Pages)

| Category | Pages | Raw Lines/Page | Notes |
| :--- | :--- | :--- | :--- |
| **Opening** | Pages 1–2 (2 pages) | 8 (`surah_name` + `basmallah`/Basmalah-ayah + 6 verse lines) | Thick ornate opening frame with centered 3-line Surah metadata block and side whitespace gutters. On Page 1, QUL's blank verse-end circle (`U+F61E`) on Al-Fatihah's Basmalah is omitted so Pages 1 and 2 display matching calligraphic Basmalahs. |
| **Standard Body** | Pages 3–609 (607 pages) | 15 | Composed of `ayah` (`8,905` total across the Mushaf), `surah_name` (`114` total; `112` mid-Mushaf), and `basmallah` (`112` total; Surah 1 is opening Basmalah, Surah 9 At-Tawbah has none). |
| **Final** | Page 610 (1 page) | 10 | Contains Surah 113 (`Al-Falaq`) and Surah 114 (`An-Nas`) with centered concluding lines (`alignment: "centered"` — `275` centered lines across all 610 pages, vs `8,856` justified lines). |

### Canonical JSON Schemas

#### `manifest.json`
```json
{
  "schema_version": "1.0.0",
  "edition_id": "indopak-15-hafezi-qudratullah",
  "title": "15-Line Hafezi Qur'an (QUL Qudratullah)",
  "direction": "rtl",
  "total_pages": 610,
  "lines_per_page": 15,
  "default_font_id": "indopak-nastaleeq",
  "fonts": [
    {
      "id": "indopak-nastaleeq",
      "label": "IndoPak Nastaleeq (QUL Default)",
      "family": "AlQuran IndoPak by QuranWBW",
      "file": "indopak-nastaleeq-waqf-lazim.ttf",
      "woff2": "indopak-nastaleeq-waqf-lazim.woff2",
      "text_field": "text_qul",
      "use_native_qul_glyphs": true
    }
  ],
  "bookmarks": [
    { "page": 1, "level": 1, "title": "Juz 1 — الجزء ۱" },
    { "page": 1, "level": 2, "title": "1. Surah Al-Fatihah — سورة الفاتحة" }
  ],
  "checksums": {
    "bundle_sqlite_sha256": "...",
    "full_json_gz_sha256": "..."
  }
}
```

#### Per-Page Object (`pages/{page_number}.json`)
```json
{
  "edition_id": "indopak-15-hafezi-qudratullah",
  "page_number": 3,
  "layout_kind": "body",
  "side": "right",
  "total_lines": 15,
  "juz_number": 1,
  "hizb_quarter": 1,
  "manzil_number": 1,
  "surah_numbers": [2],
  "header": { "right": "الٓمّٓ ١", "center": "٣", "left": "البقرة ٢" },
  "footer": "منزل ١",
  "surah_block": null,
  "basmalah": null,
  "margin_annotations": [
    {
      "type": "ruku_waqf",
      "line_anchor": 4.2,
      "ruku_tiers": ["١", "٧", "١"],
      "label": "ع",
      "note": "وقف لازم"
    }
  ],
  "lines": [
    {
      "line_number": 1,
      "line_type": "ayah",
      "is_centered": false,
      "first_word_id": 29,
      "last_word_id": 36,
      "first_location": "2:5:1",
      "last_location": "2:5:6",
      "words": [
        {
          "id": 29,
          "location": "2:5:1",
          "surah": 2,
          "ayah": 5,
          "word_index": 1,
          "char_type": "word",
          "text_qul": "...",
          "text_standard": "..."
        },
        {
          "id": 36,
          "location": "2:5:6",
          "surah": 2,
          "ayah": 5,
          "word_index": 6,
          "char_type": "end",
          "text_qul": "...",
          "text_standard": "...",
          "display_number": "۵",
          "ayah_number": 5,
          "ends_ruku": false,
          "has_waqf_lazim": false
        }
      ]
    }
  ]
}
```
- `layout_kind`: `"opening" | "body" | "final"`
- `line_type`: `"ayah" | "surah_name" | "basmallah"` (with `surah_number` populated on `surah_name` lines)
- Optional word fields: `inline_waqf_plain` (`"م"` or `"ع"` when stripped from inverted-box marks) and `text_qul_raw` (for end tokens where box markers were extracted)

### Text Normalization Rules
1. **Inverted-box waqf/ruku marks:** Strip `U+06D8` (waqf lazim `م` pill), `U+06E0` (ruku `ع` pill), and `U+F652` (tiny boxed `وقف لازم`) from `text_qul` and emit boolean flags (`ends_ruku`, `has_waqf_lazim`) or `inline_waqf_plain` so renderers draw crisp plain-ink marks.
2. **Standard Arabic fallback (`text_standard`):** Strip all PUA codepoints (`U+E000–U+F8FF`) and QUL's empty circle placeholder (`U+06DF`), then collapse whitespace.
3. **Full-Mushaf PUA audit:** Before v1 release, programmatically enumerate every unique PUA codepoint across Pages 1–610 (including additional marks such as `U+F650` and `U+F68F` observed on Page 610) and classify each explicitly (keep native glyph, convert to boolean flag + plain-ink mark, or strip in `text_standard`).
4. **OpenType waqf spacing trigger (`U+0020`):** Preserve ASCII spaces (`U+0020`) immediately preceding waqf/PUA marks (`U+0610, U+0614, U+0615, U+0617, U+065A, U+06D6–U+06DB, U+06E0, U+06E3, U+06E5, U+06E6, U+06E9–U+06EC`) in Chromium/HarfBuzz so `GSUB ccmp` Lookup 8 (`space -> glyph767`) and `GPOS kern` Lookups 3–6 (`XPlacement +350`, downward stacking `-600/-1200/-1500`) operate properly in `AlQuran IndoPak by QuranWBW`. Stripping these spaces breaks `glyph767`, pushing multi-waqf stacks upward through rulings and leaving `0.25–0.30em` phantom gaps before waqf marks.

### Optional Overlay Patch Layer
Base QUL data remains immutable and verbatim. Any verified discrepancy between Bangladeshi Emdadia Hafezi prints and QUL Qudratullah is applied via a declarative, auditable overlay file (`patches/<edition_id>.json`) rather than mutating the base dump.

---

## 3. Page Geometry, Borders & Authentic Hafezi Ornamentation

### Canvas & Margins
- **Centered-by-default:** Page frames are horizontally dead-centered. When side-margin annotations are enabled, symmetric outer strips (`sidePad = clamp(0.036 * page_w, 3.6mm, 5.2mm)`) reserve space snugly outside the frame.
- **Optional print binding gutter:** `mirror_binding_mm` (`0.0 mm` default; `4.0 mm` when toggled) offsets odd/even pages for duplex bookbinding.
- **Margin-as-zoom model:** `page_margin_mm` (`0.0–22.0 mm`; defaults: `7.0 mm` A5, `8.0 mm` iPad, `2.5 mm` Kindle & Phone) adjusts the outer margin directly so shrinking the margin zooms the Mushaf frame cleanly without clipping or breaking borders down to `0.0 mm`.

### Modular 9-Slice SVG Border System
All ornamental borders use 9-slice vector tiles (`corner.svg`, `edge-h.svg`, `edge-v.svg`) generated by `prototype/svg/generate_frames.py`:

| Frame Pack | `tileDivisor` | `ruleInset` | `textInset` | Usage |
| :--- | :--- | :--- | :--- | :--- |
| `classic-opening` | `6.4` | `0.97` | `1.04` | Opening Pages 1–2 (`frame_style: "classic"`) |
| `classic-body` | `14.2` | `0.72` | `0.94` | Body Pages 3–610 (`frame_style: "classic"`) |
| `modern-islamic` | `15.0` | `0.79` | `0.96` | All pages (`frame_style: "modern"`) |
| `minimal` | — | `0.6 mm` | `2.2 mm / 1.8 mm` | Double hairline border |
| `borderless` | — | `0 mm` | `0.5 mm` | Maximum text size |

**Mandatory rendering invariants:**
1. Every 9-slice SVG MUST declare `preserveAspectRatio="none"`.
2. Landscape/short-page guard: `approxTile = min(fw / tileDivisor, fh / 3.5)`, `nx = max(2, round((fw - 2 * approxTile) / approxTile))`, `tileW = fw / (nx + 2)`, `ny = max(1, round((fh - 2 * tileW) / tileW))`, `tileH = (fh - 2 * tileW) / ny`.
3. Render `edge-h` and `edge-v` tiles **before** the 4 `corner` tiles, with `0.6 px` edge overlap, to eliminate subpixel hairline seams across all margins and themes.

### Calligraphic Basmalahs
Four normalized monochrome SVGs (`prototype/svg/ornaments/basmalahs.json`) plus `Plain Font Text`:
- `basmalah-10` (default) — Sweeping (#10, CC0, aspect `4.038`)
- `basmalah-03` — Ornate Thuluth (#03, CC0, aspect `3.072`)
- `basmalah-16` — Curved (#16, CC BY-SA 3.0, aspect `3.308`)
- `basmalah-29` — Compact (#29, CC BY-SA 4.0, aspect `2.824`)

SVGs dynamically substitute `#111111` / `#FFFFFF` with the active theme's ink and background colors. On Opening Pages 1–2 they fill the dedicated Basmalah band; on mid-Mushaf Surah starts (Pages 3–610) they scale cleanly inside the 1-line `basmallah` slot without wrapping.

### Authentic Hafezi Body Ornamentation (v1 Full 610 Pages)
- **Mid-Mushaf Surah Banners:** Three curated, configurable monochrome vector banners built in **Option B2 (Full 2-Row Hafezi Arch — 3-Panel Top Band + Matching Carved Spandrels embracing the Basmalah)** with **1-row B1 fallbacks** (for Surahs without a Basmalah such as Surah 9 At-Tawbah), normalized via `prototype/svg/normalize_surah_banners.py` and indexed in `prototype/svg/ornaments/surah-banners.json` (plus 2-row/1-row `minimal` double-hairline and `none` plain-text modes):
  - `banner-1414h` (default) — `Madinah 1414H Arabesque` (`863.429 × 175` / `863.429 × 100` 1-row, `LicenseRef-KFGQPC`)
  - `banner-warsh` — `Maghribi / Warsh Lace` (`863.429 × 175` / `863.429 × 100` 1-row, `LicenseRef-KFGQPC`, `<use>` references expanded to explicit paths)
  - `banner-botanical` — `Botanical Scroll — Wide` (`863.429 × 175` / `863.429 × 100` 1-row, `MIT`, connected scroll brackets)
  - Unified `bnW × bnH` box places Row-1 panels (`ayahs_label` right | Surah `title_line` center | `rukus_label` left) and Row-2 calligraphic Basmalah inside `slots` / `slots_1row`. Regular calligraphic parentheses `(` / `)` (`U+0028` / `U+0029`, patched via Patch E in `prototype/fonts/patch_waqf_gpos.py`) enable uniform **`15.96 pt`** Surah title sizing on Classic A5. SVGs dynamically recolor across E-Ink, Sepia, and Dark themes.
- **Running Headers & Footers:** Top header (`right`: Juz name + number, `center`: page number, `left`: Surah name + number) and bottom footer (`Manzil` indicator), hugging the frame edge with safe Indo-Pak ascent headroom:
  - `headerReserve = clamp(0.034 * page_h, 4.6mm, 6.4mm)`
  - `footerReserve = clamp(0.028 * page_h, 4.0mm, 5.6mm)`
- **Side-Margin Annotations:** Complete traditional outer-margin apparatus — Juz (`الجزء`), Manzil (`المنزل`), Hizb quarters (Rub'/Nisf/Thuluth), 3-tier vertical Ruku stamp (`[surah_ruku, ayahs_in_ruku, juz_ruku]` around `ع`), Sajdah (`سجدة`), and `وقف لازم — ع`.
- **Plain-ink marks:** Waqf/Ruku indicators above ayah medallions render as plain monochrome ink (`ع` / `م`), never inverted white-in-black pills.

---

## 4. Typography, Two-Pass Uniform Page-Fit Engine & Themes

### Pilot Font (`prototype/fonts/`)

| Font ID | CSS Family | Text Field | Medallions | Digit Script | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `indopak-nastaleeq` | `AlQuran IndoPak by QuranWBW` | `text_qul` | Native PUA (`U+F500–F61E`) | `U+06F0–06F9` | QUL default (only font active in pilot). `upem=2048`, `hhea.ascent=1.318em`, `hhea.descent=-0.720em` (`2.04em` vertical span). |

> Additional fonts (`noorehuda`, `pdms-saleem`, `al-qalam-majeed`) were scrapped from the pilot and deferred to a later release so pagination, waqf positioning, and medallion rendering are perfected on QUL's default IndoPak Nastaleeq first.

### Two-Pass Uniform Page-Fit Algorithm
Every Mushaf line is strictly single-line (never wraps). All lines on a page — and both Opening Pages 1 & 2 together — share one uniform `pageSz`:

1. **Pass 1 — Uniform Size Discovery (`refSz = 20px`):**
   - Measure every `ayah` line's natural cluster width at `refSz = 20px` while preserving `U+0020` before waqf marks (for OpenType `glyph767` positioning/stacking) and applying overhanging waqf padding: `.has-overhang-waqf { padding-inline-end: 0.27em }` standard and `.has-overhang-waqf-wide { padding-inline-end: 0.36em }` for wide marks (`U+06D6, U+06E0, U+06E5, U+06E9, U+06EA, U+06EB`).
   - Compute per-line fit ratios:
     - `baseNeeded = rawW + max(0, n - 1) * refSz * baseGapRatio` → `minBaseFit = min(refSz * (baseW / baseNeeded) * 0.99)`
     - `activeNeeded = rawW + max(0, n - 1) * refSz * activeGapRatio` → `minActiveFit = min(refSz * (activeW / activeNeeded) * 0.97)`
   - Constants:
     - Opening pages: `baseGapRatio = 0.20`, `activeGapRatio = 0.20 - 0.09 * scaleT`, `slotCapFactor = 0.72`, `minScaleX = 0.84`
     - Body/final pages: `baseGapRatio = 0.12`, `activeGapRatio = 0.12 - 0.05 * scaleT`, `slotCapFactor = 0.74`, `minScaleX = 0.82`
     - `scaleT = clamp((fontScale - 1.0) / 0.30, 0.0, 1.0)`
   - Compute uniform font size:
     - `baseSz = min(minBaseFit * 1.02, slotHRef * slotCapFactor)`
     - `maxUniformSz = min(minActiveFit / minScaleX, actualSlotH * 0.90)`
     - `pageSz = min(baseSz * fontScale, maxUniformSz)`
   - Opening spread lock: `sharedSz = min(page1.pageSz, page2.pageSz)`.
2. **Pass 2 — Single-Line Layout & Optical Condensation:**
   - Apply `pageSz` to all lines, Surah metadata, and plain-text Basmalah.
   - Body horizontal inset relaxes smoothly as `fontScale` rises above `1.0`: `activeInsetX = lerp(textInsetX, tileW * (ruleInset + 0.12), scaleT)` (preserving safe rail clearance for medallions and overhanging waqf marks even at `130%`).
   - Opening gutter relaxes smoothly from `5.5%` to `2.2%` of `innerW` across `fontScale 1.0 → 1.3`.
   - Justified lines distribute remaining horizontal space evenly when `neededW <= activeW`, or apply `scaleX(clamp(activeW / neededW * 0.995, minScaleX, 1.0))` with `minGapPx = pageSz * activeGapRatio` when dense.
   - Centered lines stay centered with `centerGap = pageSz * 0.22` and optical `scaleX` only if wider than `activeW`.
3. **Decoupled Controls:** `font_scale` (`0.70–1.30`) scales typography smoothly; `line_tightness` (`0.80–1.15`) adjusts vertical slot packing without shrinking `slotHRef`.

### Themes & Study Modes

| Theme ID | Background (`bg`) | Ink (`ink`) | Rule (`rule`) | Muted (`muted`) |
| :--- | :--- | :--- | :--- | :--- |
| `eink` | `#FFFFFF` | `#111111` | `#222222` | `#333333` |
| `sepia` | `#F6EFE1` | `#241911` | `#6B5744` | `#5A4634` |
| `dark` | `#0B0D10` | `#EAE6DF` | `#4A4F57` | `#C4BEB3` |

| Study Mode ID | Behavior |
| :--- | :--- |
| `full` | All harakat, waqf pause marks, ruku/waqf caps, and ayah medallions. |
| `no-waqf` | Strips waqf/annotation marks (`U+0617`, `U+06D6–U+06DC`, `U+06E0–U+06E4`, `U+06E7–U+06E8`, `U+06EA–U+06ED`, `U+F620–U+F8FF`) while keeping core harakat and `U+F500–U+F61E` ayah medallions. |
| `hifz-blank` | Strips harakat and waqf marks (`U+0610–U+061A`, `U+064B–U+065F`, `U+0670`, plus waqf range above) to leave consonantal rasm with ayah medallions for memorization testing. |

---

## 5. Interactive Web Configurator Specification

Hosted statically on **Cloudflare Pages**:
- **Presets & Dimensions:** Classic Print A5 (`148 × 210 mm`), Kindle Paperwhite 6.8" (`107 × 142 mm`), iPad 11" (`166 × 238 mm`), Smartphone 9:19.5 (`68 × 148 mm`), plus custom width (`50–300 mm`), height (`80–400 mm`), margin (`0–22 mm`), and preview zoom (`60%–150%`).
- **Styling Controls:** Frame (`classic`, `modern`, `minimal`, `borderless`), Basmalah calligraphy selector, font size (`70%–130%`), line spacing (`80%–115%`), theme (`eink`, `sepia`, `dark`), study mode (`full`, `no-waqf`, `hifz-blank`), and layer toggles (horizontal line rules, running header/footer, side-margin markers, print binding gutter). Font selector is deferred post-pilot while IndoPak Nastaleeq is perfected.
- **Navigation & Inspection:** Single-page view, RTL 2-page spread (`flex-direction: row-reverse`), page jump / Surah & Juz navigator (v1 610-page build), and clickable word inspector displaying `surah:ayah:word`, page/line position, copy word, and copy ayah.
- **Flicker-Free Rendering:** Preload JSON/SVG/font assets once; coalesce slider updates with `requestAnimationFrame` running synchronous two-pass fitting in the same frame.
- **Export UX:** Clicking **Export PDF** checks if the normalized config matches a pre-built or cached R2 PDF (instant download); otherwise triggers an on-demand chunked build with live progress status. Falls back to browser Print-to-PDF when running purely offline/static.

---

## 6. Vector PDF Export Engine & Production Architecture

### Single-Engine Invariant
All official PDFs MUST be rendered by **Headless Chromium (`Page.printToPDF`)** from the exact configurator HTML/CSS/HarfBuzz DOM so PDF output is visually identical to the live preview. A separate parallel layout engine (such as Typst) is retained only as an optional local fallback when no Chromium binary is installed.

### Mandatory PDF Output Contract
Every exported PDF must satisfy all 6 invariants:
1. **Exact dimensions:** `MediaBox` and `CropBox` equal `page_width_mm × page_height_mm` within `±0.05 mm`, trimmed from PDF top-left origin `(0, top_y)` after rendering with `+0.002 in` paper slack to avoid blank overflow pages.
2. **100% pure vector:** `0` embedded raster images (vector SVG frames, calligraphic Basmalahs, embedded vector fonts).
3. **Full-bleed theme backgrounds:** `--print-bg` applied to `html, body` with `print-color-adjust: exact` (zero white edge slivers on Dark/Sepia themes, even at `0.0 mm` margin).
4. **RTL book spread direction:** `/ViewerPreferences << /Direction /R2L >>` set in the PDF catalog so viewers like macOS Preview and Acrobat open 2-up spreads in Arabic right-to-left order.
5. **Outline bookmarks:** Nested Juz + Surah PDF outline bookmarks (all 30 Juz + 114 Surahs in v1; 3 prototype entries on Pages 1–3).
6. **Clean selectable Unicode Arabic:** No duplicated/garbled glyphs when extracted via `pdftotext` or macOS `PDFKit`.

### Local Development / CLI Engine (`prototype/pdf_engine.py`, `prototype/serve.py`)
- Persistent warm Headless Chromium communicating strictly via anonymous OS pipes (`--remote-debugging-pipe` + local `Fetch.enable`; zero TCP debugging ports; zero mandatory Python deps beyond optional `pypdf`).
- Explicitly awaits `document.fonts.load(...)` for the selected + header fallback fonts and `img.decode()` for all SVGs before calling `Page.printToPDF`.
- Cold start `~0.56 s`; warm 3-page export `~90–125 ms`.
- Typst (`prototype/typst/mushaf.typ`) remains available solely as an automatic fallback when Chrome/Chromium/Edge/Brave is absent (or via `"engine": "typst"`).

### Production Web Architecture (Hybrid Cloudflare)
- **Static tier (zero compute):** Cloudflare Pages serves the configurator UI and preview assets. **Cloudflare R2** stores pre-generated popular 610-page preset PDFs (e.g., A5, Kindle 6.8", iPad 11", Phone × E-Ink/Sepia/Dark) for instant CDN downloads.
- **Dynamic tier (custom configs):**
  1. `POST /api/v1/export/pdf` validates config JSON and computes a canonical `SHA-256` config hash.
  2. Cache hit in R2 → return signed/public R2 download URL immediately.
  3. Cache miss → enqueue/run chunked Chromium rendering (`~30–50` pages per batch via Cloudflare Browser Rendering or containerized Chromium workers), stitch PDF chunks, attach bookmarks, set `/Direction /R2L`, trim exact `MediaBox`/`CropBox`, apply PDF object-stream compression & repeated SVG XObject deduplication (`pdf-lib` / `qpdf`), upload result to R2 with TTL, and stream job progress to the client.
- **File size target (610 pages):** `≤ 25 MB` standard, `≤ 15 MB` stretch goal after XObject deduplication and object-stream compression.

---

## 7. Developer Dataset & Static CDN API Contract

Designed for zero-backend, offline-first adoption by mobile and web Quran apps (e.g., GreenTech's GTAF).

### Distribution Channels
1. **GitHub Releases (`v1.x.y`):**
   - `mushaf-<edition_id>.sqlite` (primary mobile-ready bundle)
   - `mushaf-<edition_id>.json.gz` (full JSON archive)
   - `svg-assets.zip` (9-slice frames + normalized Basmalahs + ornaments)
   - `schema/*.json` (JSON Schema definitions)
2. **Cloudflare Pages / R2 Static CDN:**
   - `GET /api/v1/editions.json`
   - `GET /api/v1/editions/{edition_id}/manifest.json`
   - `GET /api/v1/editions/{edition_id}/pages/{1..610}.json`
   - `GET /api/v1/editions/{edition_id}/bundle.sqlite`
   - `GET /api/v1/assets/frames/{pack}/{corner,edge-h,edge-v}.svg`
   - `GET /api/v1/assets/ornaments/{basmalah-id}.svg`

### SQLite Schema Summary
```sql
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE pages (
  page_number INTEGER PRIMARY KEY,
  layout_kind TEXT NOT NULL,
  side TEXT NOT NULL,
  total_lines INTEGER NOT NULL,
  juz_number INTEGER NOT NULL,
  hizb_quarter INTEGER,
  manzil_number INTEGER,
  header_json TEXT,
  footer_text TEXT,
  surah_block_json TEXT,
  basmalah_json TEXT
);
CREATE TABLE lines (
  page_number INTEGER NOT NULL,
  line_number INTEGER NOT NULL,
  line_type TEXT NOT NULL,
  is_centered INTEGER NOT NULL DEFAULT 0,
  surah_number INTEGER,
  first_word_id INTEGER,
  last_word_id INTEGER,
  first_location TEXT,
  last_location TEXT,
  PRIMARY KEY (page_number, line_number)
);
CREATE TABLE words (
  id INTEGER PRIMARY KEY,
  page_number INTEGER NOT NULL,
  line_number INTEGER NOT NULL,
  seq_in_line INTEGER NOT NULL,
  location TEXT NOT NULL,
  surah INTEGER NOT NULL,
  ayah INTEGER NOT NULL,
  word_index INTEGER NOT NULL,
  char_type TEXT NOT NULL,
  text_qul TEXT NOT NULL,
  text_standard TEXT NOT NULL,
  display_number TEXT,
  ayah_number INTEGER,
  ends_ruku INTEGER NOT NULL DEFAULT 0,
  has_waqf_lazim INTEGER NOT NULL DEFAULT 0,
  inline_waqf_plain TEXT
);
CREATE INDEX idx_words_page_line ON words (page_number, line_number, seq_in_line);
CREATE INDEX idx_words_location ON words (surah, ayah, word_index);
CREATE TABLE margin_annotations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  page_number INTEGER NOT NULL,
  ann_type TEXT NOT NULL,
  line_anchor REAL NOT NULL,
  payload_json TEXT NOT NULL
);
CREATE TABLE bookmarks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  page_number INTEGER NOT NULL,
  level INTEGER NOT NULL,
  title TEXT NOT NULL
);
```

The developer release also ships a concise, platform-neutral pseudocode reference of Section 4's two-pass uniform page-fit algorithm so iOS (CoreText), Android (HarfBuzz/StaticLayout), and Flutter apps can reproduce exact line fidelity natively.

---

## 8. Quranic Text Integrity, Verification & Quality Gates

1. **Zero manual retyping:** Every Quranic Arabic word MUST be ingested programmatically verbatim from QUL source JSON. Manual edits to Arabic tokens are prohibited; verified edition variances belong exclusively in `patches/<edition_id>.json`.
2. **Automated 610-page data integrity suite:**
   - Assert exactly `610` pages, `114` `surah_name` lines, `112` `basmallah` lines, all `6,236` ayahs covered strictly in sequence with zero missing or duplicated words, and `len(tokens) == last_word_id - first_word_id + 1` on every `ayah` line.
   - Audit every unique Unicode codepoint and PUA glyph across all 610 pages and fail the build on unrecognized PUA characters.
3. **Automated PDF invariants & visual regression suite:**
   - Programmatically assert on every preset PDF: page count, `MediaBox`/`CropBox` within `±0.05 mm`, `images == 0`, expected bookmark count, `/ViewerPreferences << /Direction /R2L >>`, and clean `pdftotext` Arabic extraction.
   - Visually inspect rendered PNGs across: Opening Pages 1–2, dense/sparse body pages, multi-surah Page 610, `margin = 0.0 mm`, `font_scale = 70% / 100% / 130%`, and all 3 themes (`eink`, `sepia`, `dark`).

---

## 9. Licensing, Attribution & Delivery Roadmap

### Licensing & Attribution
- **Original source code & 9-slice SVG border packs:** MIT License.
- **Quranic layout, word data & default font:** Attributed to **Quranic Universal Library (QUL) by Tarteel AI / Quran Foundation** ([qul.tarteel.ai](https://qul.tarteel.ai/)). Verify individual font and dataset redistribution terms before bundling in public web deployments or release archives.
- **Calligraphic Basmalah SVGs (Wikimedia Commons):**
  - `basmalah-10.svg` — `File:Bismillah Calligraphy 2.svg` by Warraich Sahib (**CC0**)
  - `basmalah-03.svg` — `File:Bismillah Calligraphy.svg` by Asadwarraich / Mdktb (**CC0**)
  - `basmalah-16.svg` — `File:Bismillah Hir Rahman Nir Raheem.svg` by Warraich Sahib (**CC BY-SA 3.0**)
  - `basmalah-29.svg` — `File:Basmala-wiki.svg` by أسـامـة (**CC BY-SA 4.0**)
- **Mid-Mushaf Surah Banner SVGs:**
  - `surah-banner-1414h.svg` & `surah-banner-warsh.svg` — `quran-ws/quran-assets` (King Fahd Glorious Qur'an Printing Complex, **`LicenseRef-KFGQPC`** — permitted for digital and print use with attribution, **except printing or importing printed copies inside Saudi Arabia**).
  - `surah-banner-botanical.svg` — `adelpro/open-quran-view` (**MIT**, widened horizontally to span page width).

### Milestones

| Version | Target Scope | Status |
| :--- | :--- | :--- |
| **v0.1** | 3-page vector prototype, 9-slice frames, 4 Basmalahs, uniform page-fit engine, exact-parity Chromium PDF pipeline | Done |
| **v0.2** | Full 610-page data pipeline, PUA audit, mid-Mushaf Surah ornamental banners, complete margin markers (Juz/Manzil/Hizb/3-tier Ruku/Sajdah), automated integrity suite | Next |
| **v0.3** | Chunked 610-page Chromium PDF build, XObject deduplication & compression (`≤ 25 MB`), pre-built preset library + visual regression matrix | Planned |
| **v1.0** | Public Cloudflare Pages configurator + R2 preset cache + dynamic serverless PDF worker + GitHub Releases & CDN Developer Kit (SQLite/JSON/SVG/Schema) | Planned |
| **v1.1** | Fixed-Layout RTL EPUB3 fixes and testing across Apple Books, Kindle, Calibre, and Thorium Reader | Deferred |
| **v2.0** | Additional fonts + Tajweed color-coding + additional editions (`13-line Indo-Pak`, `15-line Madani/Uthmani`) | Future |
