#!/usr/bin/env python3
"""Build normalized prototype/data/pages_prototype.json directly from QUL indopak-qudratullah-json/{1,2,3,50,51}.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
QUL_DIR = ROOT / "indopak-qudratullah-json"
OUT_PATH = Path(__file__).parent / "pages_prototype.json"

URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
PUA_RE = re.compile(r"[\uE000-\uF8FF]+")
# In QUL indopak-nastaleeq tokens, U+06DF (empty circle stub) precedes U+F500..F61E inside end tokens.
# U+06E0 (ruku ع pill), U+06D8 (waqf lazim م pill), U+F651 (word-attached boxed وقف لازم),
# and U+F652 (end-token tiny boxed وقف لازم) render as white-in-black boxes, so we extract them
# as boolean flags / inline_waqf_plain and strip them from text_qul so renderers draw crisp plain-ink marks.
END_HINT_RE = re.compile(r"[\uF500-\uF61E]")
INVERTED_BOX_RE = re.compile(r"[\u06D8\u06E0\uF651\uF652]")

SURAH_BANNERS = {
    3: {
        "ayahs_label": "اٰیَاتُہَا ٢٠٠",
        "title_line": "(٣) سُوْرَۃُ اٰلِ عِمْرٰنَ مَدَنِیَّۃٌ (٨٩)",
        "rukus_label": "رُکُوْعَاتُہَا ٢٠",
    },
}

# Static frame metadata (headers, footers, Surah intro blocks, side-margin annotations)
PAGE_META = {
    1: {
        "layout_kind": "opening",
        "side": "right",
        "juz_number": 1,
        "surah_number": 1,
        "surah_block": {
            "ayahs_label": "اٰیَاتُہَا ٧",
            "title_line": "(١) سُوْرَۃُ الْفَاتِحَۃِ مَکِّیَّۃٌ (٥)",
            "rukus_label": "رُکُوْعُہَا ١",
        },
        "header": None,
        "footer": None,
        "margin_annotations": [
            {"type": "manzil", "line_anchor": 3.2, "text": "المنزل ١"},
            {"type": "ruku", "line_anchor": 5.8, "ruku_tiers": ["١", "٧", "١"], "label": "ع"},
        ],
        "basmalah_is_first_ayah_line": True,
    },
    2: {
        "layout_kind": "opening",
        "side": "left",
        "juz_number": 1,
        "surah_number": 2,
        "surah_block": {
            "ayahs_label": "اٰیَاتُہَا ٢٨٦",
            "title_line": "(٢) سُوْرَۃُ الْبَقَرَۃِ مَدَنِیَّۃٌ (٨٧)",
            "rukus_label": "رُکُوْعَاتُہَا ٤٠",
        },
        "header": None,
        "footer": None,
        "margin_annotations": [
            {"type": "juz", "line_anchor": 3.2, "text": "الجزء ١"},
        ],
        "basmalah_is_first_ayah_line": False,
    },
    3: {
        "layout_kind": "body",
        "side": "right",
        "juz_number": 1,
        "surah_number": 2,
        "surah_block": None,
        "header": {
            "right": "الٓمّٓ ١",
            "center": "٣",
            "left": "البقرة ٢",
        },
        "footer": "منزل ١",
        "margin_annotations": [
            {"type": "ruku_waqf", "line_anchor": 4.2, "ruku_tiers": ["١", "٧", "١"], "label": "ع", "note": "وقف لازم"},
        ],
        "basmalah_is_first_ayah_line": False,
    },
    50: {
        "layout_kind": "body",
        "side": "left",
        "juz_number": 3,
        "surah_number": 3,
        "surah_block": None,
        "header": {
            "right": "تلك الرسل ٣",
            "center": "٥٠",
            "left": "آل عمران ٣",
        },
        "footer": "منزل ١",
        "margin_annotations": [
            {"type": "waqf_note", "line_anchor": 12.0, "note": "وقف لازم"},
        ],
        "basmalah_is_first_ayah_line": False,
    },
    51: {
        "layout_kind": "body",
        "side": "right",
        "juz_number": 3,
        "surah_number": 3,
        "surah_block": None,
        "header": {
            "right": "تلك الرسل ٣",
            "center": "٥١",
            "left": "آل عمران ٣",
        },
        "footer": "منزل ١",
        "margin_annotations": [
            {"type": "ruku", "line_anchor": 2.0, "ruku_tiers": ["١", "٩", "٩"], "label": "ع"},
        ],
        "basmalah_is_first_ayah_line": False,
    },
}

DEFAULT_BASMALAH_QUL = "بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِیْمِ"


def to_standard_arabic(token: str) -> str:
    t = PUA_RE.sub("", token)
    t = t.replace("\u06df", "")  # Remove invisible QUL end-circle placeholder
    t = re.sub(r"\s+", " ", t).strip()
    return t


def strip_inverted_boxes(token: str) -> str:
    return INVERTED_BOX_RE.sub("", token)


def parse_end_token(token: str) -> dict | None:
    m = END_HINT_RE.search(token)
    if not m:
        return None
    cp = ord(m.group(0))
    is_blank = cp == 0xF61E
    ayah_num = None if is_blank else (cp - 0xF500 + 1)
    ends_ruku = "\u06e0" in token
    has_waqf_lazim = ("\u06d8" in token) or ("\uf651" in token) or ("\uf652" in token)
    return {
        "is_blank_end": is_blank,
        "display_number": "" if is_blank else str(ayah_num).translate(URDU_DIGITS),
        "ayah_number": ayah_num,
        "ends_ruku": ends_ruku,
        "has_waqf_lazim": has_waqf_lazim,
    }


def main() -> None:
    info = json.loads((QUL_DIR / "info.json").read_text(encoding="utf-8"))
    pages_out: list[dict] = []

    current_surah = 1
    current_ayah = 1
    current_word_idx = 0

    for pnum in (1, 2, 3, 50, 51):
        raw = json.loads((QUL_DIR / f"{pnum}.json").read_text(encoding="utf-8"))
        meta = PAGE_META[pnum]
        is_opening = meta["layout_kind"] == "opening"
        raw_lines = [raw["lines"][k] for k in sorted(raw["lines"].keys(), key=int)]

        basmalah_obj = None
        lines_out: list[dict] = []
        slot_counter = 0

        for rl in raw_lines:
            ltype = rl["type"]
            if ltype == "surah_name":
                current_surah = rl["surah_number"]
                current_ayah = 0
                current_word_idx = 0
                if not is_opening:
                    slot_counter += 1
                    lines_out.append(
                        {
                            "line_number": slot_counter,
                            "line_type": "surah_name",
                            "is_centered": True,
                            "surah_number": rl["surah_number"],
                            "surah_banner": SURAH_BANNERS[rl["surah_number"]],
                            "words": [],
                        }
                    )
                continue

            if ltype == "basmallah":
                if is_opening:
                    basmalah_obj = {
                        "text_qul": DEFAULT_BASMALAH_QUL,
                        "text_standard": DEFAULT_BASMALAH_QUL,
                        "has_blank_end": False,
                        "end_qul": None,
                    }
                else:
                    slot_counter += 1
                    lines_out.append(
                        {
                            "line_number": slot_counter,
                            "line_type": "basmallah",
                            "is_centered": True,
                            "text_qul": DEFAULT_BASMALAH_QUL,
                            "text_standard": DEFAULT_BASMALAH_QUL,
                            "words": [],
                        }
                    )
                current_ayah = 1
                current_word_idx = 0
                continue

            if ltype == "ayah":
                tokens = rl["data"]
                first_wid = rl["first_word_id"]
                last_wid = rl["last_word_id"]
                assert len(tokens) == (last_wid - first_wid + 1), f"Word count mismatch on page {pnum}"

                # On Page 1, QUL puts Surah Al-Fatihah's Basmalah (with blank circle U+F61E) as line 2.
                # Hafezi Qur'an prints omit the blank verse-end circle so Pages 1 and 2 share matching Basmalahs.
                if pnum == 1 and meta["basmalah_is_first_ayah_line"] and basmalah_obj is None:
                    words_tok = tokens[:-1]
                    b_qul = " ".join(words_tok)
                    b_std = " ".join(to_standard_arabic(t) for t in words_tok)
                    basmalah_obj = {
                        "text_qul": b_qul,
                        "text_standard": b_std,
                        "has_blank_end": False,
                        "end_qul": None,
                    }
                    # Advance tracking: Al-Fatihah numbered verses start at 1 on the next line
                    current_ayah = 1
                    current_word_idx = 0
                    continue

                if current_ayah == 0:
                    current_ayah = 1

                slot_counter += 1
                words_out: list[dict] = []
                for offset, tok in enumerate(tokens):
                    wid = first_wid + offset
                    end_info = parse_end_token(tok)
                    if end_info is not None:
                        current_word_idx += 1
                        loc = f"{current_surah}:{current_ayah}:{current_word_idx}"
                        words_out.append(
                            {
                                "id": wid,
                                "location": loc,
                                "surah": current_surah,
                                "ayah": end_info["ayah_number"] or current_ayah,
                                "word_index": current_word_idx,
                                "char_type": "end",
                                "text_qul": strip_inverted_boxes(tok),
                                "text_qul_raw": tok,
                                "text_standard": to_standard_arabic(tok),
                                "is_blank_end": end_info["is_blank_end"],
                                "display_number": end_info["display_number"],
                                "ayah_number": end_info["ayah_number"],
                                "ends_ruku": end_info["ends_ruku"],
                                "has_waqf_lazim": end_info["has_waqf_lazim"],
                            }
                        )
                        if end_info["ayah_number"] is not None:
                            current_ayah = end_info["ayah_number"] + 1
                        else:
                            current_ayah += 1
                        current_word_idx = 0
                    else:
                        current_word_idx += 1
                        loc = f"{current_surah}:{current_ayah}:{current_word_idx}"
                        plain_cap = (
                            "م"
                            if ("\u06d8" in tok or "\uf651" in tok or "\uf652" in tok)
                            else ("ع" if "\u06e0" in tok else None)
                        )
                        cleaned_qul = strip_inverted_boxes(tok)
                        word_obj = {
                            "id": wid,
                            "location": loc,
                            "surah": current_surah,
                            "ayah": current_ayah,
                            "word_index": current_word_idx,
                            "char_type": "word",
                            "text_qul": cleaned_qul,
                            "text_standard": to_standard_arabic(tok),
                        }
                        if cleaned_qul != tok:
                            word_obj["text_qul_raw"] = tok
                        if plain_cap:
                            word_obj["inline_waqf_plain"] = plain_cap
                        words_out.append(word_obj)

                lines_out.append(
                    {
                        "line_number": slot_counter,
                        "line_type": "ayah",
                        "is_centered": rl.get("alignment") == "centered" and not is_opening,
                        "first_word_id": first_wid,
                        "last_word_id": last_wid,
                        "first_location": words_out[0]["location"],
                        "last_location": words_out[-1]["location"],
                        "words": words_out,
                    }
                )

        pages_out.append(
            {
                "page_number": pnum,
                "layout_kind": meta["layout_kind"],
                "total_lines": len(lines_out),
                "side": meta["side"],
                "juz_number": meta["juz_number"],
                "surah_number": meta["surah_number"],
                "surah_block": meta["surah_block"],
                "basmalah": basmalah_obj,
                "header": meta["header"],
                "footer": meta["footer"],
                "margin_annotations": meta["margin_annotations"],
                "lines": lines_out,
            }
        )

    # Structural assertions for the 5-page prototype (Pages 1–3 & 50–51)
    assert [pg["page_number"] for pg in pages_out] == [1, 2, 3, 50, 51]
    by_num = {pg["page_number"]: pg for pg in pages_out}

    p50 = by_num[50]
    assert p50["total_lines"] == 15
    assert p50["lines"][0]["line_type"] == "surah_name" and p50["lines"][0]["surah_number"] == 3
    assert p50["lines"][1]["line_type"] == "basmallah"
    assert p50["lines"][2]["first_location"] == "3:1:1"
    p50_l12_words = p50["lines"][11]["words"]
    assert any(w.get("inline_waqf_plain") == "م" for w in p50_l12_words), "Missing inline_waqf_plain='م' on Page 50 L12"
    assert all(
        ("\uf651" not in w["text_qul"] and "\u06d8" not in w["text_qul"])
        for w in p50_l12_words
    ), "Unstripped U+F651 or U+06D8 found on Page 50 L12"
    assert p50["lines"][14]["last_location"].startswith("3:8:")

    p51 = by_num[51]
    assert p51["total_lines"] == 15
    assert p51["lines"][0]["first_location"] == "3:9:1"
    assert any(
        w.get("ends_ruku") is True and w.get("ayah_number") == 9
        for w in p51["lines"][1]["words"]
    ), "Missing ruku end on Page 51 L2 (ayah 9)"
    assert p51["lines"][14]["last_location"].startswith("3:15:")

    output = {
        "meta": {
            "title": "15-Line Hafezi Qur'an — QUL Qudratullah Vector Prototype (Pages 1–3 & 50–51, Surah Ale Imran)",
            "edition": "indopak-15-lines-qudratullah",
            "source": f"QUL {info['name']} ({info['number_of_pages']} pages, {info['lines_per_page']} lines/page) — indopak-qudratullah-json/{{1,2,3,50,51}}.json",
            "attribution": "Quranic layout, word data & IndoPak Nastaleeq Waqf Lazim font provided by Quranic Universal Library (QUL) by Tarteel AI / Quran Foundation.",
            "total_pages_in_mushaf": info["number_of_pages"],
            "lines_per_page": info["lines_per_page"],
            "total_pages_in_prototype": len(pages_out),
            "fonts": [
                {
                    "id": "indopak-nastaleeq",
                    "label": "IndoPak Nastaleeq (QUL Default)",
                    "family": "AlQuran IndoPak by QuranWBW",
                    "file": "indopak-nastaleeq-waqf-lazim.ttf",
                    "woff2": "indopak-nastaleeq-waqf-lazim.woff2",
                    "text_field": "text_qul",
                    "use_native_qul_glyphs": True,
                },
            ],
            "bookmarks": [
                {"page": 1, "level": 1, "title": "Juz 1 — الجزء ۱"},
                {"page": 1, "level": 2, "title": "1. Surah Al-Fatihah — سورة الفاتحة"},
                {"page": 2, "level": 2, "title": "2. Surah Al-Baqarah — سورة البقرة"},
                {"page": 50, "level": 1, "title": "Juz 3 — الجزء ۳"},
                {"page": 50, "level": 2, "title": "3. Surah Ale Imran — سورة آل عمران"},
            ],
        },
        "pages": pages_out,
    }

    OUT_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")
    for pg in pages_out:
        bm_info = f"basmalah(blank_end={pg['basmalah']['has_blank_end']})" if pg["basmalah"] else "no page-level basmalah"
        print(f"\nPage {pg['page_number']} ({pg['layout_kind']}, {pg['total_lines']} lines, side={pg['side']}, {bm_info})")
        for ln in pg["lines"]:
            if ln["line_type"] == "surah_name":
                print(f"  L{ln['line_number']:02d} [surah_name] surah={ln['surah_number']}: {ln['surah_banner']['title_line']}")
            elif ln["line_type"] == "basmallah":
                print(f"  L{ln['line_number']:02d} [basmallah]  {ln['text_standard']}")
            else:
                preview = " ".join(
                    (f"({' ' if w['is_blank_end'] else w['display_number']})" if w["char_type"] == "end" else w["text_standard"])
                    for w in ln["words"]
                )
                print(f"  L{ln['line_number']:02d} [{ln['first_location']}..{ln['last_location']}] ({len(ln['words']):2d} tok): {preview}")


if __name__ == "__main__":
    main()
