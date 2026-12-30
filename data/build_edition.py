#!/usr/bin/env python3
"""Build the complete 610-page 15-Line Hafezi Qur'an edition bundle
(`data/editions/indopak-15-hafezi-qudratullah/`) from:
  - indopak-qudratullah-json/{info,1..610}.json
  - data/metadata/hafezi-15-line-metadata.json

Emits:
  - data/editions/indopak-15-hafezi-qudratullah/manifest.json
  - data/editions/indopak-15-hafezi-qudratullah/pages/{1..610}.json

Zero third-party Python dependencies (standard library only).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
QUL_DIR = ROOT / "indopak-qudratullah-json"
META_JSON = Path(__file__).resolve().parent / "metadata" / "hafezi-15-line-metadata.json"
OUT_DIR = Path(__file__).resolve().parent / "editions" / "indopak-15-hafezi-qudratullah"
PAGES_DIR = OUT_DIR / "pages"

EDITION_ID = "indopak-15-hafezi-qudratullah"
DEFAULT_BASMALAH_QUL = "بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِیْمِ"

URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
EASTERN_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

# ---------------------------------------------------------------------------
# Exhaustive, strictly disjoint PUA allowlist across all 610 QUL JSON pages
# ---------------------------------------------------------------------------
MED_RANGE = set(range(0xF500, 0xF61F))  # Standard ayah medallions + U+F61E blank end circle (p.1 L2)

# All 27 distinct non-F500..F61E combined ayah-end glyphs (28 occurrences across 610 pages)
def _sp(
    *,
    is_sajdah: bool = False,
    shafii_only: bool = False,
    ends_ruku: bool = False,
    has_waqf_lazim: bool = False,
    has_embedded_cap: bool = False,
) -> dict[str, bool]:
    return {
        "is_sajdah": is_sajdah,
        "shafii_only": shafii_only,
        "ends_ruku": ends_ruku,
        "has_waqf_lazim": has_waqf_lazim,
        "has_embedded_cap": has_embedded_cap,
    }

SPECIAL_END_MAP: dict[int, dict[str, bool]] = {
    0xF631: _sp(has_waqf_lazim=True, has_embedded_cap=True),  # 40:6 (waqf lazim م baked in)
    0xF632: _sp(),                                             # 91:11
    0xF633: _sp(),                                             # 32:18
    0xF634: _sp(),                                             # 5:31
    0xF636: _sp(),                                             # 44:44
    0xF637: _sp(),                                             # 51:54
    0xF638: _sp(),                                             # 25:58
    0xF639: _sp(),                                             # 33:60
    0xF63A: _sp(),                                             # 40:69
    0xF63C: _sp(ends_ruku=True, has_embedded_cap=True),        # 3:171 (ع baked in)
    0xF63D: _sp(),                                             # 26:208
    0xF681: _sp(is_sajdah=True),                               # 13:15 & 32:15
    0xF683: _sp(is_sajdah=True, ends_ruku=True, has_embedded_cap=True),  # 96:19
    0xF684: _sp(is_sajdah=True),                               # 84:21
    0xF685: _sp(is_sajdah=True),                               # 38:24
    0xF686: _sp(is_sajdah=True),                               # 27:26
    0xF687: _sp(is_sajdah=True),                               # 41:38
    0xF688: _sp(is_sajdah=True, ends_ruku=True, has_embedded_cap=True),  # 16:50
    0xF689: _sp(is_sajdah=True),                               # 19:58
    0xF68A: _sp(is_sajdah=True, ends_ruku=True, has_embedded_cap=True),  # 25:60
    0xF68C: _sp(is_sajdah=True, ends_ruku=True, has_embedded_cap=True),  # 53:62
    0xF68D: _sp(is_sajdah=True),                               # 17:109
    0xF68E: _sp(is_sajdah=True, ends_ruku=True, has_embedded_cap=True),  # 7:206
    0xF690: _sp(),                                             # 6:36
    0xF691: _sp(),                                             # 7:91
    0xF692: _sp(is_sajdah=True),                               # 22:18
    0xF693: _sp(is_sajdah=True, shafii_only=True),             # 22:77 (عند الشافعی)
}

SP_END_CPS = set(SPECIAL_END_MAP.keys())
BOX_WAQF_STRIP = {0xF651, 0xF652, 0xF662, 0xF663}
QUARTER_STRIP = {0xF64C, 0xF64D, 0xF64E, 0xF64F, 0xF650}
ANNO_PUA_STUDY_STRIP = {
    0xF63E, 0xF64A, 0xF654, 0xF65B, 0xF65D,
    0xF66A, 0xF66B, 0xF66D, 0xF68F, 0xF697, 0xF699,
}
LETTER_WORD_PUA = {
    0xF61F, 0xF64B, 0xF653, 0xF657, 0xF658, 0xF65E,
    0xF664, 0xF665, 0xF666, 0xF667, 0xF668, 0xF669,
}

_PUA_SETS = [MED_RANGE, SP_END_CPS, BOX_WAQF_STRIP, QUARTER_STRIP, ANNO_PUA_STUDY_STRIP, LETTER_WORD_PUA]
for _i in range(len(_PUA_SETS)):
    for _j in range(_i + 1, len(_PUA_SETS)):
        assert not (_PUA_SETS[_i] & _PUA_SETS[_j]), f"PUA sets {_i} & {_j} overlap!"
ALL_KNOWN_PUA = set().union(*_PUA_SETS)

MED_RE = re.compile(r"[\uF500-\uF61E]")
INVERTED_BOX_RE = re.compile(r"[\u06D8\u06E0\uF651\uF652\uF662\uF663]")
QUARTER_STRIP_RE = re.compile(r"[\uF64C-\uF650]")
PUA_ANY_RE = re.compile(r"[\uE000-\uF8FF]")

QUARTER_CHAR_TO_KIND = {
    "\uf64c": "rub",
    "\uf64d": "nisf",
    "\uf64e": "thalatha",
    "\uf64f": "thalatha",
    "\uf650": "juz_end",
}

MARGIN_PRIORITY = {
    "juz": 1,
    "manzil": 2,
    "hizb_quarter": 3,
    "sajdah": 4,
    "ruku": 5,
    "waqf_note": 6,
}


def to_eastern(n: int) -> str:
    return str(n).translate(EASTERN_DIGITS)


def to_standard_arabic(token: str) -> str:
    """Losslessly convert a QUL IndoPak token into standard Unicode Arabic (0 PUA chars)."""
    s = token

    # Specific multi-character sequences first
    s = s.replace("\u0649\uf657", "\u0626\u064d")  # امْرِئٍ (52:21)
    s = s.replace("\uf65e\u0646\u064f\u0640\u062c\u0650\u06cc", "\u0646\u064f\u0640\u06e8\u062c\u0650\u06cc")  # نُـۨجِی (21:88)

    # Whole words / missing base letters encoded by QUL as PUA glyphs
    s = s.replace("\uf61f", "\u0627")  # 54x leading Alef (e.g. الْوَصِیَّةُ)
    s = s.replace("\uf658", "وَلْیَتَلَطَّفْ")  # 18:19 bold middle word of Qur'an
    s = s.replace("\uf666", "ثُلُثَیِ")  # 73:20
    s = s.replace("\uf664", "نْثٰی")  # 17x وَالْاُنْثٰی etc.
    s = s.replace("\uf665", "نْثٰیۤ")  # 92:3 وَالْاُنْثٰیۤ
    s = s.replace("\uf667", "لّٰٓئِیْ")  # 65:4 وَالّٰٓئِیْ
    s = s.replace("\uf668", "فّٰی")  # 53:37 وَفّٰی
    s = s.replace("\uf669", "كّٰی")  # 80:3 یَزَّكّٰی

    # Small high yeh + fatha (5x e.g. وَلِیَِّۧ, لِّنُحْیَِۧ, اٰتٰىنَِۧ, یُّحْیَِۧ)
    s = re.sub(r" *\uf653", "\u06e7\u064e", s)

    # Empty thin-spacer glyph
    s = s.replace("\uf64b", "")

    # Iqlab small high / low meem PUAs -> standard U+06E2 / U+06ED
    for cp in ("\uf64a", "\uf65b", "\uf65d", "\uf66a"):
        s = s.replace(cp, "\u06e2")
    s = re.sub(r"\u06e2+", "\u06e2", s)
    for cp in ("\uf66b", "\uf66d"):
        s = s.replace(cp, "\u06ed")
    s = re.sub(r"\u06ed+", "\u06ed", s)

    # Strip remaining annotation/medallion/box/quarter PUAs and QUL's invisible end-circle stub
    s = PUA_ANY_RE.sub("", s)
    s = s.replace("\u06df", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def clean_qul_display(token: str) -> str:
    return QUARTER_STRIP_RE.sub("", INVERTED_BOX_RE.sub("", token))


def detect_end_token(token: str, current_ayah: int) -> dict[str, Any] | None:
    m_med = MED_RE.search(token)
    sp_cps = [ord(c) for c in token if ord(c) in SPECIAL_END_MAP]
    is_special_end = bool(sp_cps) and ("\u06df" in token)
    if not m_med and not is_special_end:
        return None

    is_blank = False
    ayah_num: int | None
    if m_med:
        cp = ord(m_med.group(0))
        if cp == 0xF61E:
            is_blank = True
            ayah_num = None
        else:
            ayah_num = cp - 0xF500 + 1
    else:
        ayah_num = current_ayah

    is_sajdah = False
    shafii_only = False
    ends_ruku = "\u06e0" in token
    has_waqf_lazim = ("\u06d8" in token) or ("\uf651" in token) or ("\uf652" in token) or ("\uf662" in token) or ("\uf663" in token)
    has_embedded_cap = False

    for sc in sp_cps:
        flags = SPECIAL_END_MAP[sc]
        if flags["is_sajdah"]:
            is_sajdah = True
        if flags["shafii_only"]:
            shafii_only = True
        if flags["ends_ruku"]:
            ends_ruku = True
        if flags["has_waqf_lazim"]:
            has_waqf_lazim = True
        if flags["has_embedded_cap"]:
            has_embedded_cap = True

    juz_quarter = None
    for ch, qk in QUARTER_CHAR_TO_KIND.items():
        if ch in token:
            juz_quarter = qk
            break

    return {
        "is_blank_end": is_blank,
        "display_number": "" if is_blank else str(ayah_num).translate(URDU_DIGITS),
        "ayah_number": ayah_num,
        "ends_ruku": ends_ruku,
        "has_waqf_lazim": has_waqf_lazim,
        "is_sajdah": is_sajdah,
        "shafii_only": shafii_only,
        "has_embedded_cap": has_embedded_cap,
        "juz_quarter": juz_quarter,
    }


def main() -> None:
    meta = json.loads(META_JSON.read_text(encoding="utf-8"))
    info = json.loads((QUL_DIR / "info.json").read_text(encoding="utf-8"))
    total_pages = int(info["number_of_pages"])
    assert total_pages == 610, f"Expected 610 pages, got {total_pages}"

    surah_by_num = {int(s["surah_number"]): s for s in meta["surahs"]}
    juz_by_num = {int(j["juz_number"]): j for j in meta["juzs"]}
    manzil_by_num = {int(m["manzil_number"]): m for m in meta["manzils"]}

    # Build lookup maps from authoritative metadata for per-page margin annotations
    meta_anns_by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)

    # Opening pages 1 & 2 match prototype layout verbatim
    meta_anns_by_page[1].append(
        {"type": "manzil", "line_anchor": 3.2, "text": "المنزل ١"}
    )
    meta_anns_by_page[1].append(
        {"type": "ruku", "line_anchor": 6.0, "ruku_tiers": ["١", "٧", "١"], "label": "ع"}
    )
    meta_anns_by_page[2].append(
        {"type": "juz", "line_anchor": 3.2, "text": "الجزء ١"}
    )

    for j in meta["juzs"]:
        jn = int(j["juz_number"])
        if jn >= 2:
            meta_anns_by_page[int(j["start_page"])].append(
                {"type": "juz", "line_anchor": float(j["start_line"]), "text": f"الجزء {to_eastern(jn)}"}
            )

    for m in meta["manzils"]:
        mn = int(m["manzil_number"])
        if mn >= 2:
            start_s = surah_by_num[int(m["start_surah"])]
            meta_anns_by_page[int(m["start_page"])].append(
                {"type": "manzil", "line_anchor": float(start_s["start_line"]), "text": m["label_margin"]}
            )

    for r in meta["rukus"]:
        ep = int(r["end_page"])
        if ep >= 3:
            meta_anns_by_page[ep].append(
                {
                    "type": "ruku",
                    "line_anchor": float(r["end_line"]),
                    "ruku_tiers": r["ruku_tiers_eastern"],
                    "label": "ع",
                }
            )

    for sj in meta["sajdahs"]:
        meta_anns_by_page[int(sj["page"])].append(
            {
                "type": "sajdah",
                "line_anchor": float(sj["line"]),
                "text": sj["margin_label"],
                "subtext": sj["margin_sublabel"],
                "shafii_only": bool(sj["shafii_only"]),
            }
        )

    for q in meta["juz_quarters"]:
        if q["quarter_kind"] != "juz_end":
            meta_anns_by_page[int(q["page"])].append(
                {
                    "type": "hizb_quarter",
                    "line_anchor": float(q["line"]),
                    "quarter_kind": q["quarter_kind"],
                    "text": q["margin_label"],
                }
            )

    # Precompute page -> juz_number (from authoritative Juz boundaries; assert unambiguous per page)
    page_to_juz: dict[int, int] = {}
    for j in meta["juzs"]:
        jn = int(j["juz_number"])
        sp, ep = int(j["start_page"]), int(j["end_page"])
        for p in range(sp, ep + 1):
            assert p not in page_to_juz, f"Page {p} overlaps Juz {page_to_juz[p]} and {jn}!"
            page_to_juz[p] = jn
    assert len(page_to_juz) == 610

    # Precompute page -> manzil_number (if a new manzil starts on page p, show that manzil in footer)
    manzil_start_on_page: dict[int, int] = {}
    for m in meta["manzils"]:
        manzil_start_on_page[int(m["start_page"])] = int(m["manzil_number"])

    page_to_manzil: dict[int, int] = {}
    active_manzil = 1
    for p in range(1, total_pages + 1):
        if p in manzil_start_on_page:
            active_manzil = manzil_start_on_page[p]
        page_to_manzil[p] = active_manzil

    PAGES_DIR.mkdir(parents=True, exist_ok=True)

    # Tracking stats for integrity gate
    unknown_pua: Counter[int] = Counter()
    total_surah_lines = 0
    total_basmallah_lines = 0
    total_ayah_lines = 0
    total_tokens = 0
    total_ruku_ends = 0
    total_sajdah_ends = 0
    total_waqf_lazim_lines = 0
    std_pua_violations = 0
    qul_unstripped_violations = 0
    found_18_19_word = False

    current_surah = 1
    current_ayah = 1
    current_word_idx = 0

    for pnum in range(1, total_pages + 1):
        raw = json.loads((QUL_DIR / f"{pnum}.json").read_text(encoding="utf-8"))
        raw_lines = [raw["lines"][k] for k in sorted(raw["lines"].keys(), key=int)]

        layout_kind = "opening" if pnum in (1, 2) else ("final" if pnum == 610 else "body")
        is_opening = layout_kind == "opening"
        grid_lines = 6 if is_opening else 15
        side = "right" if (pnum % 2 == 1) else "left"
        juz_num = page_to_juz[pnum]
        manzil_num = page_to_manzil[pnum]

        # Determine primary header surah: first surah_name if on L1, else surah active entering the page
        if raw_lines[0]["type"] == "surah_name":
            header_surah = int(raw_lines[0]["surah_number"])
        else:
            header_surah = current_surah

        surah_numbers_on_page: list[int] = []
        if raw_lines[0]["type"] != "surah_name":
            surah_numbers_on_page.append(current_surah)

        basmalah_obj = None
        lines_out: list[dict[str, Any]] = []
        waqf_lazim_lines_on_page: set[int] = set()
        slot_counter = 0

        for rl in raw_lines:
            ltype = rl["type"]
            if ltype == "surah_name":
                total_surah_lines += 1
                current_surah = int(rl["surah_number"])
                current_ayah = 0
                current_word_idx = 0
                if current_surah not in surah_numbers_on_page:
                    surah_numbers_on_page.append(current_surah)
                if not is_opening:
                    smeta = surah_by_num[current_surah]
                    slot_counter += 1
                    lines_out.append(
                        {
                            "line_number": slot_counter,
                            "line_type": "surah_name",
                            "is_centered": True,
                            "surah_number": current_surah,
                            "surah_banner": {
                                "ayahs_label": smeta["ayahs_label"],
                                "title_line": smeta["title_line"],
                                "rukus_label": smeta["rukus_label"],
                            },
                            "words": [],
                        }
                    )
                continue

            if ltype == "basmallah":
                total_basmallah_lines += 1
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
                total_ayah_lines += 1
                tokens = rl["data"]
                first_wid = int(rl["first_word_id"])
                last_wid = int(rl["last_word_id"])
                assert len(tokens) == (last_wid - first_wid + 1), f"Word count mismatch on page {pnum}"
                total_tokens += len(tokens)

                # Exhaustive PUA check on raw input tokens
                for tok in tokens:
                    for ch in tok:
                        cp = ord(ch)
                        if 0xE000 <= cp <= 0xF8FF and cp not in ALL_KNOWN_PUA:
                            unknown_pua[cp] += 1

                # On Page 1 Line 2, QUL stores Al-Fatihah's Basmalah (1:1) with blank circle U+F61E.
                # Hafezi Qur'an prints omit the blank verse-end circle so Pages 1 and 2 match.
                if pnum == 1 and basmalah_obj is None:
                    words_tok = tokens[:-1]
                    b_qul = " ".join(words_tok)
                    b_std = " ".join(to_standard_arabic(t) for t in words_tok)
                    basmalah_obj = {
                        "text_qul": b_qul,
                        "text_standard": b_std,
                        "has_blank_end": False,
                        "end_qul": None,
                    }
                    current_ayah = 1
                    current_word_idx = 0
                    continue

                if current_ayah == 0:
                    current_ayah = 1

                slot_counter += 1
                words_out: list[dict[str, Any]] = []
                for offset, tok in enumerate(tokens):
                    wid = first_wid + offset
                    end_info = detect_end_token(tok, current_ayah)
                    cleaned_qul = clean_qul_display(tok)
                    std_txt = to_standard_arabic(tok)

                    if any(0xE000 <= ord(ch) <= 0xF8FF for ch in std_txt):
                        std_pua_violations += 1
                    if INVERTED_BOX_RE.search(cleaned_qul) or QUARTER_STRIP_RE.search(cleaned_qul):
                        qul_unstripped_violations += 1

                    if end_info is not None:
                        current_word_idx += 1
                        loc_ayah = end_info["ayah_number"] or current_ayah
                        loc = f"{current_surah}:{loc_ayah}:{current_word_idx}"

                        if end_info["ends_ruku"]:
                            total_ruku_ends += 1
                        if end_info["is_sajdah"]:
                            total_sajdah_ends += 1
                        if end_info["has_waqf_lazim"]:
                            waqf_lazim_lines_on_page.add(slot_counter)

                        end_obj: dict[str, Any] = {
                            "id": wid,
                            "location": loc,
                            "surah": current_surah,
                            "ayah": loc_ayah,
                            "word_index": current_word_idx,
                            "char_type": "end",
                            "text_qul": cleaned_qul,
                            "text_standard": std_txt,
                            "is_blank_end": end_info["is_blank_end"],
                            "display_number": end_info["display_number"],
                            "ayah_number": end_info["ayah_number"],
                            "ends_ruku": end_info["ends_ruku"],
                            "has_waqf_lazim": end_info["has_waqf_lazim"],
                            "is_sajdah": end_info["is_sajdah"],
                            "shafii_only": end_info["shafii_only"],
                            "has_embedded_cap": end_info["has_embedded_cap"],
                            "juz_quarter": end_info["juz_quarter"],
                        }
                        if cleaned_qul != tok:
                            end_obj["text_qul_raw"] = tok
                        words_out.append(end_obj)

                        if end_info["ayah_number"] is not None:
                            current_ayah = end_info["ayah_number"] + 1
                        else:
                            current_ayah += 1
                        current_word_idx = 0
                    else:
                        current_word_idx += 1
                        loc = f"{current_surah}:{current_ayah}:{current_word_idx}"
                        if pnum == 295 and current_surah == 18 and current_ayah == 19 and "وَلْیَتَلَطَّفْ" in std_txt:
                            found_18_19_word = True

                        has_word_waqf = any(c in tok for c in "\u06d8\uf651\uf662\uf663")
                        plain_cap = (
                            "م"
                            if has_word_waqf
                            else ("ع" if "\u06e0" in tok else None)
                        )
                        if has_word_waqf:
                            waqf_lazim_lines_on_page.add(slot_counter)

                        word_obj: dict[str, Any] = {
                            "id": wid,
                            "location": loc,
                            "surah": current_surah,
                            "ayah": current_ayah,
                            "word_index": current_word_idx,
                            "char_type": "word",
                            "text_qul": cleaned_qul,
                            "text_standard": std_txt,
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
                        "is_centered": (rl.get("alignment") == "centered") and not is_opening,
                        "first_word_id": first_wid,
                        "last_word_id": last_wid,
                        "first_location": words_out[0]["location"],
                        "last_location": words_out[-1]["location"],
                        "words": words_out,
                    }
                )
                continue

            raise ValueError(f"Unknown line type {ltype!r} on page {pnum}")

        # Build margin annotations list (add waqf_note for every unique Waqf Lazim line on body/final pages)
        page_anns = list(meta_anns_by_page.get(pnum, []))
        if not is_opening:
            for wl in sorted(waqf_lazim_lines_on_page):
                page_anns.append({"type": "waqf_note", "line_anchor": float(wl), "note": "وقف لازم"})
                total_waqf_lazim_lines += 1

        page_anns.sort(key=lambda a: (float(a["line_anchor"]), MARGIN_PRIORITY.get(a["type"], 99)))

        surah_block = None
        if is_opening:
            smeta = surah_by_num[header_surah]
            surah_block = {
                "ayahs_label": smeta["ayahs_label"],
                "title_line": smeta["title_line"],
                "rukus_label": smeta["rukus_label"],
            }

        header_obj = None
        footer_str = None
        if not is_opening:
            jmeta = juz_by_num[juz_num]
            smeta = surah_by_num[header_surah]
            mmeta = manzil_by_num[manzil_num]
            header_obj = {
                "right": jmeta["header_label"],
                "center": to_eastern(pnum),
                "left": smeta["header_label"],
            }
            footer_str = mmeta["label_footer"]

        page_obj = {
            "edition_id": EDITION_ID,
            "page_number": pnum,
            "layout_kind": layout_kind,
            "side": side,
            "total_lines": len(lines_out),
            "grid_lines": grid_lines,
            "juz_number": juz_num,
            "manzil_number": manzil_num,
            "surah_number": header_surah,
            "surah_numbers": surah_numbers_on_page,
            "surah_block": surah_block,
            "basmalah": basmalah_obj,
            "header": header_obj,
            "footer": footer_str,
            "margin_annotations": page_anns,
            "lines": lines_out,
        }
        (PAGES_DIR / f"{pnum}.json").write_text(
            json.dumps(page_obj, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    # -----------------------------------------------------------------------
    # Build manifest.json with compact surahs/juzs and nested Juz->Surah bookmarks
    # -----------------------------------------------------------------------
    bookmarks: list[dict[str, Any]] = []
    # Map every surah to the juz of its start_page
    surah_juz_map = {int(s["surah_number"]): page_to_juz[int(s["start_page"])] for s in meta["surahs"]}
    events: list[tuple[int, int, int, int, dict[str, Any]]] = []
    for j in meta["juzs"]:
        jn = int(j["juz_number"])
        events.append(
            (
                int(j["start_page"]),
                int(j["start_line"]),
                0,
                jn,
                {
                    "page": int(j["start_page"]),
                    "level": 1,
                    "juz_number": jn,
                    "title": f"Juz {jn} — {j['name_header']}",
                },
            )
        )
    for s in meta["surahs"]:
        sn = int(s["surah_number"])
        jn = surah_juz_map[sn]
        events.append(
            (
                int(s["start_page"]),
                int(s["start_line"]),
                1,
                sn,
                {
                    "page": int(s["start_page"]),
                    "level": 2,
                    "parent_juz": jn,
                    "surah_number": sn,
                    "title": f"{sn}. {s['name_simple']} — {s['name_arabic']}",
                },
            )
        )
    events.sort(key=lambda t: (t[0], t[2], t[1], t[3]))
    bookmarks = [ev[4] for ev in events]

    manifest = {
        "schema_version": "1.0.0",
        "edition_id": EDITION_ID,
        "title": "15-Line Hafezi Qur'an (QUL Qudratullah)",
        "direction": "rtl",
        "total_pages": total_pages,
        "lines_per_page": int(info["lines_per_page"]),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": f"QUL {info['name']} ({info['number_of_pages']} pages, {info['lines_per_page']} lines/page)",
        "attribution": (
            "Quranic layout, word data & IndoPak Nastaleeq Waqf Lazim font provided by "
            "Quranic Universal Library (QUL) by Tarteel AI / Quran Foundation. "
            "Structural metadata cross-verified against Tanzil Project v1.0 (CC BY 3.0) and Quran Foundation API v4."
        ),
        "default_font_id": "indopak-nastaleeq",
        "fonts": [
            {
                "id": "indopak-nastaleeq",
                "label": "IndoPak Nastaleeq (QUL Default)",
                "family": "AlQuran IndoPak by QuranWBW",
                "file": "indopak-nastaleeq-waqf-lazim.ttf",
                "woff2": "indopak-nastaleeq-waqf-lazim.woff2",
                "text_field": "text_qul",
                "use_native_qul_glyphs": True,
            }
        ],
        "counts": meta["counts"],
        "surahs": [
            {
                "surah_number": s["surah_number"],
                "name_arabic": s["name_arabic"],
                "name_simple": s["name_simple"],
                "start_page": s["start_page"],
                "verses_count": s["verses_count"],
                "rukus_hafezi": s["rukus_hafezi"],
                "juz_number": surah_juz_map[int(s["surah_number"])],
            }
            for s in meta["surahs"]
        ],
        "juzs": [
            {
                "juz_number": j["juz_number"],
                "name_header": j["name_header"],
                "name_translit": j["name_translit"],
                "start_page": j["start_page"],
                "end_page": j["end_page"],
            }
            for j in meta["juzs"]
        ],
        "bookmarks": bookmarks,
    }
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # -----------------------------------------------------------------------
    # Automated 610-Page Data Integrity Suite
    # -----------------------------------------------------------------------
    assert not unknown_pua, f"Unknown PUA codepoints found: {[f'U+{cp:04X}' for cp in sorted(unknown_pua)]}"
    assert total_surah_lines == 114, f"Expected 114 surah_name lines, got {total_surah_lines}"
    assert total_basmallah_lines == 112, f"Expected 112 basmallah lines, got {total_basmallah_lines}"
    assert total_ayah_lines == 8905, f"Expected 8905 ayah lines, got {total_ayah_lines}"
    assert total_tokens == 83668, f"Expected 83668 tokens, got {total_tokens}"
    assert total_ruku_ends == 558, f"Expected 558 ruku ends, got {total_ruku_ends}"
    assert total_sajdah_ends == 15, f"Expected 15 sajdah ends, got {total_sajdah_ends}"
    assert total_waqf_lazim_lines == 88, f"Expected 88 waqf lazim lines, got {total_waqf_lazim_lines}"
    assert std_pua_violations == 0, f"Found {std_pua_violations} PUA chars in text_standard!"
    assert qul_unstripped_violations == 0, f"Found {qul_unstripped_violations} unstripped box/quarter marks in text_qul!"
    assert found_18_19_word, "Missing lossless وَلْیَتَلَطَّفْ expansion on Page 295 (18:19)!"

    # Spot-check critical structural edge pages
    p187 = json.loads((PAGES_DIR / "187.json").read_text(encoding="utf-8"))
    assert p187["lines"][0]["line_type"] == "surah_name" and p187["lines"][0]["surah_number"] == 9
    assert p187["lines"][1]["line_type"] == "ayah", "Surah 9 must NOT have a basmallah line!"

    p608 = json.loads((PAGES_DIR / "608.json").read_text(encoding="utf-8"))
    p608_surahs = [ln["surah_number"] for ln in p608["lines"] if ln["line_type"] == "surah_name"]
    assert p608_surahs == [106, 107, 108, 109], f"Unexpected p.608 surahs: {p608_surahs}"

    p610 = json.loads((PAGES_DIR / "610.json").read_text(encoding="utf-8"))
    assert p610["layout_kind"] == "final" and p610["total_lines"] == 10 and p610["grid_lines"] == 15

    # Check total output disk size
    pages_bytes = sum((PAGES_DIR / f"{p}.json").stat().st_size for p in range(1, 611))
    manifest_bytes = (OUT_DIR / "manifest.json").stat().st_size
    print(f"OK  Built {OUT_DIR.relative_to(ROOT)}")
    print(f"    pages=610 ({pages_bytes / (1024 * 1024):.2f} MB) | manifest={manifest_bytes:,} B")
    print(f"    surah_name={total_surah_lines} | basmallah={total_basmallah_lines} | ayah_lines={total_ayah_lines} | tokens={total_tokens}")
    print(f"    rukus={total_ruku_ends} | sajdahs={total_sajdah_ends} | waqf_lazim_lines={total_waqf_lazim_lines}")
    print(f"    unknown_pua=0 | std_pua_violations=0 | qul_unstripped_violations=0 | 18:19_lossless=True")
    print(f"    bookmarks: {sum(1 for b in bookmarks if b['level']==1)} Juz + {sum(1 for b in bookmarks if b['level']==2)} Surah")


if __name__ == "__main__":
    main()
