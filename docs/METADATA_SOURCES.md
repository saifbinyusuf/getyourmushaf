# Hafezi 15-Line Metadata Sources & Provenance

_Edition ID: `indopak-15-hafezi-qudratullah` · Schema Version: `1.0.0` · Last updated: 2026-12-31_

This document records the authoritative upstream sources, SHA-256 digests, licensing terms, cross-source reconciliation findings, and regeneration workflow behind [`data/metadata/hafezi-15-line-metadata.json`](../data/metadata/hafezi-15-line-metadata.json).

---

## 1. Pinned Upstream Sources

| Source | Role | Version / License | Upstream URL | Local Snapshot | SHA-256 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **QUL — Indopak 15 lines - Qudratullah** | Primary page/line/word dump (`610` pages, `15` lines/page); source of `U+06E0` + combined Ruku marks, `U+F650` Juz ends, `U+F64C–U+F64F` quarters, and Sajdah PUA markers | Quranic Universal Library (Tarteel AI / Quran Foundation); verify terms on qul.tarteel.ai before redistribution | https://qul.tarteel.ai/ | `indopak-qudratullah-json/{info,1..610}.json` | `info.json`: `f8d95de6ea860b5383d44722897176f36314c6f07892ea881696c2f769780330` |
| **Tanzil Project — Quran Metadata XML** | Cross-verification for 114 Surahs (`ayas`, `type`, `order`, `name`), 7 Manzils, 15 Sajdahs, 240 Hizb quarters (including Juz 27 Q215 fill), and Tanzil Juz/Ruku baseline | `v1.0` · `© 2008-2009 Tanzil.info` · **CC BY 3.0** (`https://tanzil.net/docs/text_license`) | https://tanzil.net/res/text/metadata/quran-data.xml | [`data/metadata/sources/tanzil-quran-data.xml`](../data/metadata/sources/tanzil-quran-data.xml) | `8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a` |
| **Quran Foundation Content API v4 (`/chapters`)** | Independent cross-verification of all 114 Surahs (`name_arabic`, `name_simple`, `translated_name`, `verses_count`, `revelation_place`, `revelation_order`, `bismillah_pre`); spot-check source confirming **558** Rukus (`114:6` → `ruku_number: 558`) | Quran Foundation Content API v4 (public endpoint) | https://api.quran.com/api/v4/chapters | [`data/metadata/sources/quran-foundation-chapters.json`](../data/metadata/sources/quran-foundation-chapters.json) | `ff6ef5aadcc7710271179c0f9c1519c89ae613b11c8ba3265873c6c4fc6aed0b` |
| **AlQuran IndoPak by QuranWBW** | Font `cmap` validation (`missing_glyphs == 0`) for every emitted Arabic/Indo-Pak label | `v4.2.1` (patched via `prototype/fonts/patch_waqf_gpos.py`) | https://verses.quran.foundation/fonts/quran/hafs/nastaleeq/indopak/ | `prototype/fonts/indopak-nastaleeq-waqf-lazim.ttf` | — |

### Compiled Artifact
- **Output:** [`data/metadata/hafezi-15-line-metadata.json`](../data/metadata/hafezi-15-line-metadata.json) (`424,479` bytes)
- **SHA-256:** `b149e0ec2213b8fe25d18ead17556cfdbc6f8f8071ca5d1784d9d321bb5dc501`
- **Generator:** [`data/metadata/build_hafezi_metadata.py`](../data/metadata/build_hafezi_metadata.py) (zero third-party dependencies; Python 3 stdlib only)

---

## 2. Verified Counts Summary

| Division | Count | Verification Status |
| :--- | ---: | :--- |
| Pages | `610` | `indopak-qudratullah-json/info.json` (`1..610.json`) |
| Surahs | `114` | 100% match across Tanzil, Quran Foundation v4, and QUL (`name_arabic`, `verses_count`, `revelation_place`, `revelation_order`) |
| Ayahs | `6,236` | Exact sum across all 114 Surahs (`sum(verses_count) == 6236`) |
| Juzs | `30` | Derived from QUL `U+F650` end-of-Juz markers (exact 7-point diff vs Tanzil documented below) |
| Quarter-Juz marks | `120` | `4` per Juz × `30` (`119` from QUL PUAs + `1` Tanzil Q215 fill for Juz 27 ¾) |
| Manzils | `7` | Exact match across Tanzil `<manzils>` and Quran Foundation v4 |
| Rukus (Hafezi / QUL) | `558` | `552` `U+06E0` + `6` combined PUA end tokens; matches Quran Foundation v4 (`114:6 → 558`) |
| Rukus (Tanzil baseline) | `556` | Exact 4-point diff vs QUL documented below |
| Sajdahs | `15` | 100% set match Tanzil == QUL (`14` Hanafi wajib + `1` Shafi'i `22:77`) |
| Missing font glyphs | `0` | Every non-ASCII char in all emitted Arabic/Indo-Pak labels verified against `indopak-nastaleeq-waqf-lazim.ttf` `cmap` |

---

## 3. Cross-Source Reconciliation Findings

### A. Rukus: 558 (QUL Qudratullah & Quran Foundation v4) vs 556 (Tanzil v1.0)
QUL Qudratullah and Quran Foundation API v4 both yield **558** Rukus. In QUL, `552` Ruku ends carry `U+06E0` and **6** are folded into combined special end glyphs (visually verified against `indopak-nastaleeq-waqf-lazim.ttf`):

| Ruku # | Ayah | Page / Line | QUL PUA | 3-Tier Stamp (`[surah, ayahs, juz]`) |
| ---: | :--- | :--- | :--- | :--- |
| 58 | `3:171` | p. 72 L12 | `U+F63C` | `['١٧', '١٦', '٨']` |
| 145 | `7:206` | p. 176 L15 | `U+F68E` | `['٢٤', '١٨', '١٤']` |
| 229 | `16:50` | p. 272 L11 | `U+F688` | `['٦', '١٠', '١٢']` |
| 314 | `25:60` | p. 365 L5 | `U+F68A` | `['٥', '١٦', '٣']` |
| 464 | `53:62` | p. 528 L11 | `U+F68C` | `['٣', '٣٠', '٧']` |
| 540 | `96:19` | p. 604 L1 | `U+F683` | `['١', '١٩', '٢١']` |

Exact diff against Tanzil's `556` Ruku ends:
- **QUL-only ends (4):** `26:51`, `26:68`, `28:82`, `31:30`
- **Tanzil-only ends (2):** `26:52`, `26:69`
- **Net Surah count differences:** Surah 28 (`Al-Qasas`): QUL `9` vs Tanzil `8`; Surah 31 (`Luqman`): QUL `4` vs Tanzil `3`.
- **Note on Quran Foundation v4:** Verified directly against `api.quran.com/api/v4/verses/by_key/...` — `26:51` (`318`), `26:68` (`319`), `28:82` (`341`), `31:30` (`358`), and `114:6` (`558`).

### B. Juz 1 3-Tier Ruku Counter Convention
In traditional Hafezi prints, Surah Al-Fatihah (`1:7`) carries `juz_ruku = ١`, and Surah Al-Baqarah's `16` Rukus within Juz 1 reset to `١..١٦`. Both values are preserved in `rukus[]`:
- `juz_ruku` — Hafezi print convention (`1` for `1:7`, `1..16` for `2:7..2:141`, sequential `1..N` in Juz 2–30). Used to build `ruku_tiers_eastern`.
- `juz_ruku_inclusive` — Sequential `1..17` in Juz 1 (identical to `juz_ruku` in Juz 2–30).
- Verified against the scanned Hafezi prototype: `3:9` (p. 51 L2) produces `['١', '٩', '٩']`.

### C. Juz Boundaries: 7 Divergent Starts (QUL Qudratullah vs Tanzil v1.0)
All 30 Juz boundaries are derived from QUL's `U+F650` end-of-Juz markers so headers match the exact 15-line page breaks. **7** Juzs differ from Tanzil (where Tanzil follows standard Madani/Uthmani splits):

| Juz | QUL Qudratullah Start (Page / Line) | Tanzil Start |
| ---: | :--- | :--- |
| 4 | `3:92` (p. 62 L1) | `3:93` |
| 7 | `5:83` (p. 122 L1) | `5:82` |
| 11 | `9:94` (p. 202 L1) | `9:93` |
| 14 | `15:2` (p. 262 L1) | `15:1` |
| 20 | `27:60` (p. 382 L1) | `27:56` |
| 21 | `29:45` (p. 402 L1) | `29:46` |
| 23 | `36:22` (p. 442 L1) | `36:28` |

### D. Quarter-Juz Markers (`120` total)
- `119` markers extracted directly from QUL PUAs: `30` `U+F64C` (`rub` / `ربع`), `30` `U+F64D` (`nisf` / `نصف`), `28` `U+F64E` (`thalatha` / `ثلاثة`), `1` `U+F64F` (Juz 7 mid-ayah `thalatha` at `6:73`, p. 136 L14), and `30` `U+F650` (`juz_end`).
- **1 documented fill:** Juz 27 `thalatha` (¾) is omitted in QUL and populated at `56:74` (p. 536 L14, end of Ruku immediately preceding Tanzil Hizb Quarter `215` at `56:75`), tagged `"source": "tanzil_hizb_quarter:215"`.

### E. Manzils (`7` total)
Matches Tanzil `<manzils>` exactly:

| Manzil | Range | Pages | Footer / Margin Label |
| ---: | :--- | :--- | :--- |
| 1 | `1:1`–`4:176` | pp. 1–106 | `منزل ١` / `المنزل ١` |
| 2 | `5:1`–`9:129` | pp. 106–207 | `منزل ٢` / `المنزل ٢` |
| 3 | `10:1`–`16:128` | pp. 208–281 | `منزل ٣` / `المنزل ٣` |
| 4 | `17:1`–`25:77` | pp. 282–366 | `منزل ٤` / `المنزل ٤` |
| 5 | `26:1`–`36:83` | pp. 366–445 | `منزل ٥` / `المنزل ٥` |
| 6 | `37:1`–`49:18` | pp. 445–517 | `منزل ٦` / `المنزل ٦` |
| 7 | `50:1`–`114:6` | pp. 518–610 | `منزل ٧` / `المنزل ٧` |

### F. Sajdahs (`15` total)
100% set equality between Tanzil `<sajdas>` and QUL `SAJDAH_CPS`. `U+F693` (`22:77`) visually renders `عند الشافعی` (`hanafi_wajib: false`, `shafii_only: true`); the other 14 carry `hanafi_wajib: true`.

| # | Ayah | Page / Line | QUL PUA | Tanzil Type | Hanafi Wajib | Shafi'i Only |
| ---: | :--- | :--- | :--- | :--- | :---: | :---: |
| 1 | `7:206` | p. 176 L15 | `U+F68E` | `recommended` | Yes | No |
| 2 | `13:15` | p. 251 L5 | `U+F681` | `recommended` | Yes | No |
| 3 | `16:50` | p. 272 L11 | `U+F688` | `recommended` | Yes | No |
| 4 | `17:109` | p. 292 L11 | `U+F68D` | `recommended` | Yes | No |
| 5 | `19:58` | p. 309 L9 | `U+F689` | `recommended` | Yes | No |
| 6 | `22:18` | p. 334 L8 | `U+F692` | `recommended` | Yes | No |
| 7 | `22:77` | p. 341 L10 | `U+F693` | `recommended` | No | Yes |
| 8 | `25:60` | p. 365 L5 | `U+F68A` | `recommended` | Yes | No |
| 9 | `27:26` | p. 378 L15 | `U+F686` | `recommended` | Yes | No |
| 10 | `32:15` | p. 416 L8 | `U+F681` | `obligatory` | Yes | No |
| 11 | `38:24` | p. 454 L10 | `U+F685` | `recommended` | Yes | No |
| 12 | `41:38` | p. 480 L15 | `U+F687` | `obligatory` | Yes | No |
| 13 | `53:62` | p. 528 L11 | `U+F68C` | `obligatory` | Yes | No |
| 14 | `84:21` | p. 594 L15 | `U+F684` | `recommended` | Yes | No |
| 15 | `96:19` | p. 604 L1 | `U+F683` | `obligatory` | Yes | No |

### G. Traditional Indo-Pak Alternate Surah Titles
All `114` Surahs use vocalized Indo-Pak orthography (`سُوْرَۃُ`, `مَکِّیَّۃٌ`, `مَدَنِیَّۃٌ`, `اٰیَاتُہَا`, `رُکُوْعُہَا` / `رُکُوْعَاتُہَا`) matching `prototype/data/pages_prototype.json` verbatim on Surahs 1–3. Seven Surahs additionally carry `indopak_traditional_name_vocalized` / `indopak_traditional_name_arabic` for optional Hafezi print title display:
- **17** (`Al-Isra`): `سُوْرَۃُ بَنِیْ اِسْرَآئِیْلَ` (`بني إسرائيل`)
- **40** (`Ghafir`): `سُوْرَۃُ الْمُؤْمِنِ` (`المؤمن`)
- **41** (`Fussilat`): `سُوْرَۃُ حٰمٓ السَّجْدَۃِ` (`حٰمٓ السجدة`)
- **76** (`Al-Insan`): `سُوْرَۃُ الدَّہْرِ` (`الدهر`)
- **94** (`Ash-Sharh`): `سُوْرَۃُ اَلَمْ نَشْرَحْ` (`ألم نشرح`)
- **99** (`Az-Zalzalah`): `سُوْرَۃُ الزِّلْزَالِ` (`الزلزال`)
- **111** (`Al-Masad`): `سُوْرَۃُ اللَّہَبِ` (`اللهب`)

---

## 4. Schema Overview (`hafezi-15-line-metadata.json`)

Top-level keys:
- `schema_version` (`"1.0.0"`), `edition_id`, `generated_at_utc`
- `counts` — verified summary counts across all divisions
- `sources` — upstream citations, URLs, licenses, snapshot paths, and SHA-256 digests
- `reconciliation_notes` — concise human-readable reconciliation summary
- `surahs` (`114`) — canonical & vocalized Indo-Pak titles, optional traditional alternate titles, revelation place/order, `verses_count`, `rukus_hafezi`, `rukus_tanzil`, `bismillah_pre`, `has_basmalah_line_in_qul`, `start_page`/`start_line`/`end_page`, `header_label`, `ayahs_label`, `rukus_label`, `title_line`
- `juzs` (`30`) — `name_header`, `name_vocalized`, `name_translit`, `header_label`, start/end `surah`/`ayah`/`page`/`line`, `ruku_count`, `opening_words_qul`, `tanzil_start`, `differs_from_tanzil`
- `juz_quarters` (`120`) — `quarter_index`, `juz`, `quarter_kind` (`rub`/`nisf`/`thalatha`/`juz_end`), `margin_label`, `surah`/`ayah`/`page`/`line`, `is_mid_ayah`, `qul_pua`, `source`
- `manzils` (`7`) — `manzil_number`, start/end `surah`/`ayah`/`page`, `label_footer`, `label_margin`
- `rukus` (`558`) — `ruku_number`, `surah`, `juz`, start/end `surah`/`ayah`, `end_page`/`end_line`, `surah_ruku`, `ayahs_in_ruku`, `juz_ruku`, `juz_ruku_inclusive`, `ruku_tiers_eastern`, `marker_source`, `marker_codepoint`
- `sajdahs` (`15`) — `index`, `surah`/`ayah`/`page`/`line`, `qul_pua`, `tanzil_type`, `hanafi_wajib`, `shafii_only`, `margin_label`, `margin_sublabel`

---

## 5. Regeneration & Verification

```bash
python3 data/metadata/build_hafezi_metadata.py
```

The script exits non-zero if any upstream cross-verification check, contiguity check, prototype parity check, or font `cmap` glyph check fails.
