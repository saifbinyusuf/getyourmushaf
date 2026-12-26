#!/usr/bin/env python3
"""Build normalized prototype/data/pages_1_3.json from verbatim Quran.com API v4 tokens + Emdadia BD patch."""

from __future__ import annotations

import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).parent
RAW_DIR = DATA_DIR / "raw"
PATCH_PATH = DATA_DIR / "patches" / "emdadia_bd_pages_1_3.json"
OUT_PATH = DATA_DIR / "pages_1_3.json"

EASTERN_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

# In raw Quran.com API indopak text, these invisible marks or PUA marks appear.
# We keep text_raw verbatim (cleaned only of stray BOM/RLM/ZWSP formatting artifacts where safe)
# and also emit text_standard for fonts like Noorehuda that lack PUA/swash codepoints.
INVISIBLE_CLEAN_RE = re.compile("[\ufeff\u200f\u200b]+")
PUA_WAQF_RE = re.compile("[\ue000-\uf8ff]+")


def clean_raw(text: str) -> str:
    return INVISIBLE_CLEAN_RE.sub("", text).strip()


def to_standard_arabic(text: str) -> str:
    t = clean_raw(text)
    t = PUA_WAQF_RE.sub("", t)
    # Normalize Indo-Pak swash kaf & dotless yeh-with-hamza for Noorehuda compatibility
    t = t.replace("\u06aa", "\u0643")  # ڪ -> ك
    t = t.replace("\u066e", "\u0626")  # ٮ -> ئ (only appears in اولئك here)
    t = t.replace("\u0654\u0626", "\u0626")
    t = t.replace("\u0626\u0654", "\u0626")
    t = t.replace("\u0626\u0655", "\u0626")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def load_word_index() -> tuple[list[dict], dict[str, int]]:
    ordered: list[dict] = []
    seen: set[str] = set()
    for p in (1, 2, 3):
        raw = json.loads((RAW_DIR / f"page_{p}.json").read_text(encoding="utf-8"))
        for v in raw["verses"]:
            for w in v["words"]:
                loc = w["location"]
                if loc in seen:
                    continue
                seen.add(loc)
                s, a, wi = [int(x) for x in loc.split(":")]
                raw_txt = w.get("text_indopak") or w.get("text_indopak_nastaleeq") or ""
                ordered.append(
                    {
                        "id": len(ordered) + 1,
                        "api_word_id": w.get("id"),
                        "location": loc,
                        "surah": s,
                        "ayah": a,
                        "word_index": wi,
                        "char_type": w.get("char_type_name", "word"),
                        "text_raw": clean_raw(raw_txt),
                        "text_standard": to_standard_arabic(raw_txt),
                        "qul_page_number": w.get("page_number"),
                        "qul_line_number": w.get("line_number"),
                    }
                )
    loc_map = {item["location"]: idx for idx, item in enumerate(ordered)}
    return ordered, loc_map


def slice_words(ordered: list[dict], loc_map: dict[str, int], start_loc: str, end_loc: str) -> list[dict]:
    i0 = loc_map[start_loc]
    i1 = loc_map[end_loc]
    assert i0 <= i1, f"Invalid range {start_loc}..{end_loc}"
    return ordered[i0 : i1 + 1]


def main() -> None:
    ordered, loc_map = load_word_index()
    patch = json.loads(PATCH_PATH.read_text(encoding="utf-8"))

    pages_out: list[dict] = []
    for pnum_str in sorted(patch["pages"].keys(), key=int):
        pnum = int(pnum_str)
        spec = patch["pages"][pnum_str]
        ayah_overrides = spec.get("ayah_display_overrides", {})

        basmalah_words = None
        if spec.get("basmalah_range"):
            s, e = spec["basmalah_range"]
            basmalah_words = slice_words(ordered, loc_map, s, e)

        lines_out = []
        for lspec in spec["lines"]:
            s, e = lspec["range"]
            raw_slice = slice_words(ordered, loc_map, s, e)
            words_out = []
            for w in raw_slice:
                item = dict(w)
                if item["char_type"] == "end":
                    ayah_key = f"{item['surah']}:{item['ayah']}"
                    disp = ayah_overrides.get(ayah_key, item["text_raw"])
                    item["display_number"] = disp
                    item["ayah_number"] = item["ayah"]
                    # Track whether this ayah closes a ruku (for Page 1 line 7)
                    if ayah_key in ("1:7",):
                        item["ends_ruku"] = True
                words_out.append(item)
            lines_out.append(
                {
                    "line_number": lspec["line_number"],
                    "is_centered": lspec["is_centered"],
                    "first_location": s,
                    "last_location": e,
                    "words": words_out,
                }
            )

        pages_out.append(
            {
                "page_number": pnum,
                "layout_kind": spec["layout_kind"],
                "total_lines": spec["total_lines"],
                "side": spec["side"],
                "juz_number": spec["juz_number"],
                "surah_number": spec["surah_number"],
                "surah_block": spec["surah_block"],
                "basmalah": (
                    {
                        "text_raw": " ".join(w["text_raw"] for w in basmalah_words),
                        "text_standard": " ".join(w["text_standard"] for w in basmalah_words),
                    }
                    if basmalah_words
                    else None
                ),
                "header": spec["header"],
                "footer": spec["footer"],
                "margin_annotations": spec["margin_annotations"],
                "lines": lines_out,
            }
        )

    output = {
        "meta": {
            "title": "15-Line Hafezi Qur'an (Bangladeshi Emdadia Prototype, Pages 1–3)",
            "edition": patch["edition"],
            "source": "Quran Foundation / Quran.com API v4 (mushaf=6, Indo-Pak 15 lines Qudratullah) + Bangladeshi Emdadia pages 1–3 line-override patch",
            "attribution": "Quranic text & IndoPak Nastaleeq Waqf Lazim font provided by Quran Foundation / QUL (Tarteel AI).",
            "mushaf_id_base": 6,
            "total_pages_in_prototype": len(pages_out),
            "patch_notes": patch["notes"],
            "fonts": [
                {
                    "id": "indopak-nastaleeq",
                    "label": "IndoPak Nastaleeq (QUL Default)",
                    "family": "AlQuran IndoPak by QuranWBW",
                    "file": "indopak-nastaleeq-waqf-lazim.ttf",
                    "woff2": "indopak-nastaleeq-waqf-lazim.woff2",
                    "text_field": "text_raw",
                },
                {
                    "id": "al-qalam-majeed",
                    "label": "Al Qalam Quran Majeed (Bold Naskh)",
                    "family": "Al Qalam Quran Majeed",
                    "file": "al-qalam-quran-majeed.ttf",
                    "text_field": "text_raw",
                },
                {
                    "id": "pdms-saleem",
                    "label": "PDMS Saleem QuranFont",
                    "family": "_PDMS_Saleem_QuranFont",
                    "file": "pdms-saleem.ttf",
                    "text_field": "text_raw",
                },
                {
                    "id": "noorehuda",
                    "label": "Noorehuda (Classic Bold Naskh)",
                    "family": "noorehuda",
                    "file": "noorehuda.ttf",
                    "text_field": "text_standard",
                },
            ],
            "bookmarks": [
                {"page": 1, "level": 1, "title": "Juz 1 — الجزء ١"},
                {"page": 1, "level": 2, "title": "1. Surah Al-Fatihah — سورة الفاتحة"},
                {"page": 2, "level": 2, "title": "2. Surah Al-Baqarah — سورة البقرة"},
            ],
        },
        "pages": pages_out,
    }

    OUT_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")
    for pg in pages_out:
        print(f"\nPage {pg['page_number']} ({pg['layout_kind']}, {pg['total_lines']} lines, side={pg['side']})")
        for ln in pg["lines"]:
            preview = " ".join(
                (f"({w['display_number']})" if w["char_type"] == "end" else w["text_standard"])
                for w in ln["words"]
            )
            print(f"  L{ln['line_number']:02d} [{ln['first_location']}..{ln['last_location']}] ({len(ln['words']):2d} tok): {preview}")


if __name__ == "__main__":
    main()
