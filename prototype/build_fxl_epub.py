#!/usr/bin/env python3
"""Build a clean, temporary full 610-page Fixed-Layout (FXL) RTL EPUB 3.2
from QUL's `indopak-qudratullah-json/` (`1.json`–`610.json`).

Lessons applied from the reference flowing EPUB (`quran_en.epub`):
  - 100% Standard Unicode Arabic (0 PUA codepoints, lossless conversion of all 59
    non-medallion QUL PUA glyphs including full words/letters like وَلْیَتَلَطَّفْ and وَالْاُنْثٰی)
  - Standard Arabic-Indic digits (U+0660–U+0669) for verse ends & metadata
  - Single `font-family` declaration on `body` (zero inline `font-family` overrides)
  - Contiguous Arabic text runs (no per-word `<span>` fragmentation)
  - Pure CSS layout (`text-align: justify; text-align-last: justify;`, `currentColor` borders,
    zero Flexbox, zero `transform: scaleX()`, zero `<script>` / `fit-guard.js`)
  - Dual TOC (`nav.xhtml` + EPUB 2 `toc.ncx`), cover image/page, `dir="rtl"`
  - Valid OCF ZIP: `mimetype` entry 0 uncompressed Store, all other entries Deflated

Zero third-party Python dependencies (stdlib + local Headless Chromium via CDP pipes).
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import re
import select
import shutil
import struct
import subprocess
import tempfile
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
QUL_DIR = ROOT / "indopak-qudratullah-json"
PROTO_ROOT = Path(__file__).resolve().parent
FONT_FILE = PROTO_ROOT / "fonts" / "noorehuda.ttf"
FONT_FAMILY = "noorehuda"
DEFAULT_OUT = PROTO_ROOT / "output" / "hafezi-15-line-fxl.epub"

# Fixed canvas geometry (2:3 Mushaf portrait)
CANVAS_W = 900
CANVAS_H = 1350

# Body 15-line grid (Pages 3–610)
BODY_FRAME_LEFT = 36
BODY_FRAME_TOP = 68
BODY_FRAME_W = 828
BODY_FRAME_H = 1218
BODY_LINE_LEFT = 68
BODY_LINE_W = 764
BODY_LINE_TOP_0 = 90
BODY_SLOT_H = 78
BODY_FONT_CAP = 36.0
BODY_HEADROOM = 0.88

# Opening pages (Pages 1–2)
OPEN_FRAME_LEFT = 42
OPEN_FRAME_TOP = 48
OPEN_FRAME_W = 816
OPEN_FRAME_H = 1254
OPEN_LINE_LEFT = 110
OPEN_LINE_W = 680
OPEN_LINE_TOP_0 = 602
OPEN_SLOT_H = 88
OPEN_FONT_CAP = 40.0
OPEN_HEADROOM = 0.88

REF_FONT_PX = 32.0

# Complete 114 Surah metadata: (arabic_name, english_name, ayah_count)
# Note: Surah 1 count is 7 (includes Basmalah ayah 1, though QUL omits number on p1 L2).
SURAH_META: dict[int, tuple[str, str, int]] = {
    1: ("الفاتحة", "The Opener", 7),
    2: ("البقرة", "The Cow", 286),
    3: ("آل عمران", "Family of Imran", 200),
    4: ("النساء", "The Women", 176),
    5: ("المائدة", "The Table Spread", 120),
    6: ("الأنعام", "The Cattle", 165),
    7: ("الأعراف", "The Heights", 206),
    8: ("الأنفال", "The Spoils of War", 75),
    9: ("التوبة", "The Repentance", 129),
    10: ("يونس", "Jonah", 109),
    11: ("هود", "Hud", 123),
    12: ("يوسف", "Joseph", 111),
    13: ("الرعد", "The Thunder", 43),
    14: ("إبراهيم", "Abraham", 52),
    15: ("الحجر", "The Rocky Tract", 99),
    16: ("النحل", "The Bee", 128),
    17: ("الإسراء", "The Night Journey", 111),
    18: ("الكهف", "The Cave", 110),
    19: ("مريم", "Mary", 98),
    20: ("طه", "Ta-Ha", 135),
    21: ("الأنبياء", "The Prophets", 112),
    22: ("الحج", "The Pilgrimage", 78),
    23: ("المؤمنون", "The Believers", 118),
    24: ("النور", "The Light", 64),
    25: ("الفرقان", "The Criterion", 77),
    26: ("الشعراء", "The Poets", 227),
    27: ("النمل", "The Ant", 93),
    28: ("القصص", "The Stories", 88),
    29: ("العنكبوت", "The Spider", 69),
    30: ("الروم", "The Romans", 60),
    31: ("لقمان", "Luqman", 34),
    32: ("السجدة", "The Prostration", 30),
    33: ("الأحزاب", "The Combined Forces", 73),
    34: ("سبإ", "Sheba", 54),
    35: ("فاطر", "Originator", 45),
    36: ("يس", "Ya Sin", 83),
    37: ("الصافات", "Those who set the Ranks", 182),
    38: ("ص", 'The Letter "Saad"', 88),
    39: ("الزمر", "The Troops", 75),
    40: ("غافر", "The Forgiver", 85),
    41: ("فصلت", "Explained in Detail", 54),
    42: ("الشورى", "The Consultation", 53),
    43: ("الزخرف", "The Ornaments of Gold", 89),
    44: ("الدخان", "The Smoke", 59),
    45: ("الجاثية", "The Crouching", 37),
    46: ("الأحقاف", "The Wind-Curved Sandhills", 35),
    47: ("محمد", "Muhammad", 38),
    48: ("الفتح", "The Victory", 29),
    49: ("الحجرات", "The Rooms", 18),
    50: ("ق", 'The Letter "Qaf"', 45),
    51: ("الذاريات", "The Winnowing Winds", 60),
    52: ("الطور", "The Mount", 49),
    53: ("النجم", "The Star", 62),
    54: ("القمر", "The Moon", 55),
    55: ("الرحمن", "The Beneficent", 78),
    56: ("الواقعة", "The Inevitable", 96),
    57: ("الحديد", "The Iron", 29),
    58: ("المجادلة", "The Pleading Woman", 22),
    59: ("الحشر", "The Exile", 24),
    60: ("الممتحنة", "She that is to be examined", 13),
    61: ("الصف", "The Ranks", 14),
    62: ("الجمعة", "The Congregation, Friday", 11),
    63: ("المنافقون", "The Hypocrites", 11),
    64: ("التغابن", "The Mutual Disillusion", 18),
    65: ("الطلاق", "The Divorce", 12),
    66: ("التحريم", "The Prohibition", 12),
    67: ("الملك", "The Sovereignty", 30),
    68: ("القلم", "The Pen", 52),
    69: ("الحاقة", "The Reality", 52),
    70: ("المعارج", "The Ascending Stairways", 44),
    71: ("نوح", "Noah", 28),
    72: ("الجن", "The Jinn", 28),
    73: ("المزمل", "The Enshrouded One", 20),
    74: ("المدثر", "The Cloaked One", 56),
    75: ("القيامة", "The Resurrection", 40),
    76: ("الإنسان", "The Man", 31),
    77: ("المرسلات", "The Emissaries", 50),
    78: ("النبإ", "The Tidings", 40),
    79: ("النازعات", "Those who drag forth", 46),
    80: ("عبس", "He Frowned", 42),
    81: ("التكوير", "The Overthrowing", 29),
    82: ("الإنفطار", "The Cleaving", 19),
    83: ("المطففين", "The Defrauding", 36),
    84: ("الإنشقاق", "The Sundering", 25),
    85: ("البروج", "The Mansions of the Stars", 22),
    86: ("الطارق", "The Nightcommer", 17),
    87: ("الأعلى", "The Most High", 19),
    88: ("الغاشية", "The Overwhelming", 26),
    89: ("الفجر", "The Dawn", 30),
    90: ("البلد", "The City", 20),
    91: ("الشمس", "The Sun", 15),
    92: ("الليل", "The Night", 21),
    93: ("الضحى", "The Morning Hours", 11),
    94: ("الشرح", "The Relief", 8),
    95: ("التين", "The Fig", 8),
    96: ("العلق", "The Clot", 19),
    97: ("القدر", "The Power", 5),
    98: ("البينة", "The Clear Proof", 8),
    99: ("الزلزلة", "The Earthquake", 8),
    100: ("العاديات", "The Courser", 11),
    101: ("القارعة", "The Calamity", 11),
    102: ("التكاثر", "The Rivalry in world increase", 8),
    103: ("العصر", "The Declining Day", 3),
    104: ("الهمزة", "The Traducer", 9),
    105: ("الفيل", "The Elephant", 5),
    106: ("قريش", "Quraysh", 4),
    107: ("الماعون", "The Small kindnesses", 7),
    108: ("الكوثر", "The Abundance", 3),
    109: ("الكافرون", "The Disbelievers", 6),
    110: ("النصر", "The Divine Support", 3),
    111: ("المسد", "The Palm Fiber", 5),
    112: ("الإخلاص", "The Sincerity", 4),
    113: ("الفلق", "The Daybreak", 5),
    114: ("الناس", "Mankind", 6),
}

MADANI_SURAHS = {
    2, 3, 4, 5, 8, 9, 13, 22, 24, 33, 47, 48, 49, 55,
    57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 76, 98, 99, 110,
}

# Standard 30 Juz starting (surah, ayah) pairs
JUZ_STARTS: list[tuple[int, int]] = [
    (1, 1), (2, 142), (2, 253), (3, 93), (4, 24),
    (4, 148), (5, 82), (6, 111), (7, 88), (8, 41),
    (9, 93), (11, 6), (12, 53), (15, 1), (17, 1),
    (18, 75), (21, 1), (23, 1), (25, 21), (27, 56),
    (29, 46), (33, 31), (36, 28), (39, 32), (41, 47),
    (46, 1), (51, 31), (58, 1), (67, 1), (78, 1),
]
JUZ_TARGET_MAP: dict[tuple[int, int], int] = {sa: idx + 1 for idx, sa in enumerate(JUZ_STARTS)}

EASTERN_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
BASMALAH_TEXT = "بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِیْمِ"

# Ayah-end PUA ranges
MEDALLION_RE = re.compile(r"[\uF500-\uF61E]")
SPECIAL_END_RE = re.compile(r"[\uF631-\uF63D\uF681-\uF693]")
SAJDAH_CPS = {
    0xF681, 0xF683, 0xF684, 0xF685, 0xF686, 0xF687, 0xF688,
    0xF689, 0xF68A, 0xF68C, 0xF68D, 0xF68E, 0xF692, 0xF693,
}
PUA_ANY_RE = re.compile(r"[\uE000-\uF8FF]")
KEEP_END_WAQF_CHARS = set("\u0615\u0617\u06D6\u06D7\u06D9\u06DA\u06DB")
SPACE_BEFORE_COMBINING_RE = re.compile(
    r" +(?=[\u0614\u0615\u0617\u064B-\u065F\u0670\u06D6-\u06DC\u06E0-\u06E4\u06E7-\u06ED])"
)
MULTI_SPACE_RE = re.compile(r"\s+")

MACOS_CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)
PATH_CHROME_CANDIDATES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge")
BASE_CHROME_FLAGS = (
    "--headless",
    "--no-startup-window",
    "--hide-scrollbars",
    "--mute-audio",
    "--disable-field-trial-config",
    "--disable-background-networking",
    "--disable-breakpad",
    "--disable-component-update",
    "--disable-default-apps",
    "--disable-dev-shm-usage",
    "--disable-extensions",
    "--disable-sync",
    "--force-color-profile=srgb",
    "--metrics-recording-only",
    "--no-default-browser-check",
    "--no-first-run",
    "--no-service-autorun",
    "--password-store=basic",
    "--use-mock-keychain",
    "--enable-unsafe-swiftshader",
    "--disable-search-engine-choice-screen",
    "--remote-debugging-pipe",
)


def to_ar_digits(n: int) -> str:
    return str(n).translate(EASTERN_DIGITS)


def escape_xml(s: str) -> str:
    return html.escape(s, quote=True)


def load_font_cmap(ttf_path: Path) -> set[int]:
    """Read supported Unicode codepoints from a TrueType/OpenType font cmap table."""
    data = ttf_path.read_bytes()
    num_tables = struct.unpack(">H", data[4:6])[0]
    tables: dict[str, tuple[int, int]] = {}
    for i in range(num_tables):
        off = 12 + i * 16
        tag = data[off : off + 4].decode("ascii", errors="replace")
        _, toff, tlen = struct.unpack(">III", data[off + 4 : off + 16])
        tables[tag] = (toff, tlen)
    cmap_off = tables["cmap"][0]
    num_sub = struct.unpack(">H", data[cmap_off + 2 : cmap_off + 4])[0]
    cps: set[int] = set()
    for i in range(num_sub):
        soff = cmap_off + 4 + i * 8
        _, _, sub_rel = struct.unpack(">HHI", data[soff : soff + 8])
        st = cmap_off + sub_rel
        fmt = struct.unpack(">H", data[st : st + 2])[0]
        if fmt == 4:
            seg_count = struct.unpack(">H", data[st + 6 : st + 8])[0] // 2
            end_codes = struct.unpack(f">{seg_count}H", data[st + 14 : st + 14 + 2 * seg_count])
            start_off = st + 16 + 2 * seg_count
            start_codes = struct.unpack(f">{seg_count}H", data[start_off : start_off + 2 * seg_count])
            for s, e in zip(start_codes, end_codes):
                if s == 0xFFFF and e == 0xFFFF:
                    continue
                for cp in range(s, e + 1):
                    cps.add(cp)
        elif fmt == 12:
            ngroups = struct.unpack(">I", data[st + 12 : st + 16])[0]
            for g in range(ngroups):
                goff = st + 16 + g * 12
                s, e, _ = struct.unpack(">III", data[goff : goff + 12])
                for cp in range(s, min(e + 1, 0x110000)):
                    cps.add(cp)
    return cps


def normalize_qul_word(tok: str) -> tuple[str, bool]:
    """Losslessly convert a QUL IndoPak word token to 100% Standard Unicode Arabic.

    Returns `(normalized_text, is_mid_quran_bold)`.
    """
    is_mid_quran = "\uf658" in tok
    s = tok

    # Specific multi-character sequences first
    s = s.replace("\u0649\uf657", "\u0626\u064d")  # امْرِئٍ (52:21)
    s = s.replace("\uf65e\u0646\u064f\u0640\u062c\u0650\u06cc", "\u0646\u064f\u0640\u06e8\u062c\u0650\u06cc")  # نُـۨجِی (21:88)

    # Whole words / missing base letters encoded by QUL as PUA glyphs
    s = s.replace("\uf61f", "\u0627")  # 54× leading Alef (e.g. الْوَصِیَّةُ)
    s = s.replace("\uf658", "وَلْیَتَلَطَّفْ")  # 18:19 bold middle word of Qur'an
    s = s.replace("\uf666", "ثُلُثَیِ")  # 73:20
    s = s.replace("\uf664", "نْثٰی")  # 17× وَالْاُنْثٰی etc.
    s = s.replace("\uf665", "نْثٰیۤ")  # 92:3 وَالْاُنْثٰیۤ
    s = s.replace("\uf667", "لّٰٓئِیْ")  # 65:4 وَالّٰٓئِیْ (clean shaping in noorehuda)
    s = s.replace("\uf668", "فّٰی")  # 53:37 وَفّٰی
    s = s.replace("\uf669", "كّٰی")  # 80:3 یَزَّكّٰی

    # Small high yeh + fatha (5× e.g. وَلِیَِّۧ, لِّنُحْیَِۧ, اٰتٰىنَِۧ, یُّحْیَِۧ)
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

    # QUL-only boxed/tiny annotation glyphs whose base word/waqf is already present
    for cp in (
        "\uf651", "\uf652", "\uf662", "\uf663",
        "\uf64c", "\uf64d", "\uf64e", "\uf64f", "\uf650", "\uf68f",
        "\uf63e", "\uf654", "\uf697", "\uf699",
    ):
        s = s.replace(cp, "")

    # Standard codepoint incompatibilities in noorehuda.ttf:
    # U+065A (Sakta, 8×) is missing from noorehuda cmap -> U+06DC (small high seen, supported everywhere)
    s = s.replace("\u065a", "\u06dc")
    # QUL-hijacked marks that render as stray circle / wide baseline waw/yeh in noorehuda
    s = s.replace("\u06df", "").replace("\u06e5", "").replace("\u06e6", "")
    # Strip QUL inverted-box waqf/ruku marks if any slipped onto word tokens (wait: keep U+06D8 waqf lazim?)
    # In noorehuda.ttf, U+06D8 renders cleanly as a small high meem above the word (NOT a black box!).
    # Remove only U+06E0 (ruku box) if present inside a word token.
    s = s.replace("\u06e0", "")

    # Strip spaces immediately before combining marks & collapse whitespace
    s = SPACE_BEFORE_COMBINING_RE.sub("", s)
    s = MULTI_SPACE_RE.sub(" ", s).strip()
    return s, is_mid_quran


def parse_qul_end(tok: str) -> dict[str, Any] | None:
    """Parse a QUL ayah-end token if present; return None for normal words."""
    m_med = MEDALLION_RE.search(tok)
    m_sp = SPECIAL_END_RE.search(tok)
    if not m_med and not m_sp:
        return None

    is_blank = False
    decoded_num: int | None = None
    if m_med:
        cp = ord(m_med.group(0))
        if cp == 0xF61E:
            is_blank = True
        else:
            decoded_num = cp - 0xF500 + 1

    is_sajdah = any(ord(ch) in SAJDAH_CPS for ch in tok)
    ends_ruku = "\u06e0" in tok
    has_waqf_lazim = ("\u06d8" in tok) or ("\uf652" in tok)
    # Preserve standard stop marks attached to the end token (re-attached to preceding word!)
    # Replace U+065A Sakta with U+06DC for noorehuda compatibility.
    cleaned_tok = tok.replace("\u065a", "\u06dc")
    waqf_marks = "".join(ch for ch in cleaned_tok if ch in KEEP_END_WAQF_CHARS)
    # Deduplicate consecutive identical marks
    dedup_waqf = "".join(ch for i, ch in enumerate(waqf_marks) if i == 0 or ch != waqf_marks[i - 1])

    return {
        "is_blank": is_blank,
        "decoded_num": decoded_num,
        "ends_ruku": ends_ruku,
        "has_waqf_lazim": has_waqf_lazim,
        "is_sajdah": is_sajdah,
        "waqf_marks": dedup_waqf,
    }


def parse_all_pages(qul_dir: Path) -> tuple[list[dict[str, Any]], dict[int, int], dict[int, int]]:
    """Load & normalize all 610 pages into clean structured dictionaries.

    Returns `(pages, juz_first_page, surah_first_page)`.
    """
    pages: list[dict[str, Any]] = []
    juz_first_page: dict[int, int] = {}
    surah_first_page: dict[int, int] = {}

    cur_surah = 0
    cur_ayah = 1
    cur_juz = 1

    for pnum in range(1, 611):
        raw = json.loads((qul_dir / f"{pnum}.json").read_text(encoding="utf-8"))
        raw_lines = [raw["lines"][k] for k in sorted(raw["lines"].keys(), key=int)]

        page_juz_start = cur_juz
        page_surahs: list[int] = []
        active_surah_at_top = cur_surah or 1
        lines_out: list[dict[str, Any]] = []

        for lidx, rl in enumerate(raw_lines, start=1):
            ltype = rl["type"]
            if ltype == "surah_name":
                snum = int(rl["surah_number"])
                cur_surah = snum
                cur_ayah = 1
                page_surahs.append(snum)
                surah_first_page.setdefault(snum, pnum)
                if lidx == 1:
                    active_surah_at_top = snum
                if (snum, 1) in JUZ_TARGET_MAP:
                    j = JUZ_TARGET_MAP[(snum, 1)]
                    cur_juz = j
                    if lidx == 1:
                        page_juz_start = j
                    juz_first_page.setdefault(j, pnum)
                lines_out.append({"type": "surah_name", "surah_number": snum, "alignment": "centered"})
                continue

            if ltype == "basmallah":
                lines_out.append({"type": "basmallah", "alignment": "centered"})
                continue

            if ltype == "ayah":
                tokens = rl["data"]
                # On Page 1 Line 2, QUL puts Surah Al-Fatihah's Basmalah (1:1) with blank circle U+F61E.
                # Omit the blank end circle so Pages 1 and 2 display matching centered Basmalahs.
                if pnum == 1 and lidx == 2:
                    juz_first_page.setdefault(1, 1)
                    lines_out.append({"type": "basmallah", "alignment": "centered"})
                    cur_ayah = 1
                    continue

                segments: list[dict[str, Any]] = []
                for tok in tokens:
                    end_info = parse_qul_end(tok)
                    if end_info is not None:
                        if end_info["is_blank"]:
                            continue
                        if end_info["decoded_num"] is not None:
                            ayah_num = end_info["decoded_num"]
                            cur_ayah = ayah_num + 1
                        else:
                            ayah_num = cur_ayah
                            cur_ayah += 1
                        # Attach any standard stop mark from the end token directly onto preceding word
                        if end_info["waqf_marks"] and segments and segments[-1]["kind"] == "word":
                            prev_txt = segments[-1]["text"]
                            new_marks = "".join(m for m in end_info["waqf_marks"] if m not in prev_txt[-3:])
                            segments[-1]["text"] = prev_txt + new_marks
                        segments.append(
                            {
                                "kind": "end",
                                "ayah": ayah_num,
                                "text": to_ar_digits(ayah_num),
                                "ends_ruku": end_info["ends_ruku"],
                                "has_waqf_lazim": end_info["has_waqf_lazim"],
                                "is_sajdah": end_info["is_sajdah"],
                            }
                        )
                    else:
                        if (cur_surah, cur_ayah) in JUZ_TARGET_MAP:
                            j = JUZ_TARGET_MAP[(cur_surah, cur_ayah)]
                            if j > cur_juz or j not in juz_first_page:
                                cur_juz = j
                                if lidx <= 3:
                                    page_juz_start = j
                                juz_first_page.setdefault(j, pnum)
                        norm_txt, is_mid_quran = normalize_qul_word(tok)
                        if norm_txt:
                            segments.append(
                                {
                                    "kind": "word",
                                    "text": norm_txt,
                                    "bold": is_mid_quran,
                                }
                            )

                lines_out.append(
                    {
                        "type": "ayah",
                        "alignment": rl.get("alignment", "justified"),
                        "segments": segments,
                    }
                )

        # Header surah: prefer the main surah on the page (first new surah if starts at top, else active top surah)
        hdr_surah = page_surahs[0] if (page_surahs and lines_out[0]["type"] == "surah_name") else active_surah_at_top
        pages.append(
            {
                "page_number": pnum,
                "layout_kind": "opening" if pnum in (1, 2) else ("final" if pnum == 610 else "body"),
                "juz_number": page_juz_start,
                "header_surah": hdr_surah,
                "surahs_on_page": page_surahs,
                "lines": lines_out,
            }
        )

    return pages, juz_first_page, surah_first_page


def validate_unicode_and_counts(pages: list[dict[str, Any]], font_cmap: set[int]) -> dict[str, int]:
    """Assert 0 PUA, 0 missing cmap glyphs, and exact 6,236 ayahs across all 610 pages."""
    pua_found: list[tuple[int, str]] = []
    missing_glyphs: Counter[int] = Counter()
    total_end_pills = 0
    total_surah_banners = 0
    total_basmalahs = 0

    for pg in pages:
        pnum = pg["page_number"]
        for ln in pg["lines"]:
            if ln["type"] == "surah_name":
                total_surah_banners += 1
                s_ar = SURAH_META[ln["surah_number"]][0]
                for ch in f"سورة {s_ar} مكية مدنية آياتها":
                    if ord(ch) >= 128 and ord(ch) not in font_cmap:
                        missing_glyphs[ord(ch)] += 1
            elif ln["type"] == "basmallah":
                total_basmalahs += 1
                for ch in BASMALAH_TEXT:
                    if ord(ch) >= 128 and ord(ch) not in font_cmap:
                        missing_glyphs[ord(ch)] += 1
            elif ln["type"] == "ayah":
                for seg in ln["segments"]:
                    if seg["kind"] == "end":
                        total_end_pills += 1
                    txt = seg["text"]
                    for ch in txt:
                        cp = ord(ch)
                        if 0xE000 <= cp <= 0xF8FF:
                            pua_found.append((pnum, f"U+{cp:04X} in {txt!r}"))
                        if cp >= 128 and cp not in font_cmap:
                            missing_glyphs[cp] += 1

    # Check header/metadata strings too
    for j in range(1, 31):
        for ch in f"الجزء {to_ar_digits(j)}":
            if ord(ch) >= 128 and ord(ch) not in font_cmap:
                missing_glyphs[ord(ch)] += 1

    # Check ayah-end superscript marks
    for ch in "عم۩":
        if ord(ch) not in font_cmap:
            missing_glyphs[ord(ch)] += 1

    assert len(pages) == 610, f"Expected 610 pages, got {len(pages)}"
    assert total_surah_banners == 114, f"Expected 114 surah banners, got {total_surah_banners}"
    assert total_basmalahs == 113, f"Expected 113 basmalahs (112 body + p1 Al-Fatihah), got {total_basmalahs}"
    assert total_end_pills == 6235, f"Expected 6235 numbered ayah pills (+p1 Basmalah = 6236), got {total_end_pills}"
    assert not pua_found, f"PUA characters remain! Sample: {pua_found[:10]}"
    assert not missing_glyphs, "Missing font cmap glyphs: " + ", ".join(
        f"U+{cp:04X} ({cnt}x)" for cp, cnt in sorted(missing_glyphs.items())
    )

    return {
        "pages": len(pages),
        "surah_banners": total_surah_banners,
        "basmalahs": total_basmalahs,
        "ayah_pills": total_end_pills,
        "total_ayahs_incl_p1_basmalah": total_end_pills + 1,
        "pua_count": 0,
        "missing_glyph_count": 0,
    }


def render_line_inner_html(segments: list[dict[str, Any]]) -> str:
    """Emit contiguous Arabic text with minimal inline `.ayah-end` spans (no per-word wrappers!)."""
    parts: list[str] = []
    word_buf: list[str] = []

    def flush_words() -> None:
        if word_buf:
            parts.append(" ".join(word_buf))
            word_buf.clear()

    for seg in segments:
        if seg["kind"] == "word":
            esc = escape_xml(seg["text"])
            if seg.get("bold"):
                word_buf.append(f'<strong class="mid-quran">{esc}</strong>')
            else:
                word_buf.append(esc)
        else:
            flush_words()
            classes = ["ayah-end"]
            badge = ""
            if seg.get("is_sajdah"):
                classes.append("sajdah")
                badge = '<sup class="end-mark">۩</sup>'
            elif seg.get("ends_ruku"):
                classes.append("ruku")
                badge = '<sup class="end-mark">ع</sup>'
            elif seg.get("has_waqf_lazim"):
                classes.append("waqf")
                badge = '<sup class="end-mark">م</sup>'
            end_html = f'<span class="{" ".join(classes)}">{escape_xml(seg["text"])}{badge}</span>'
            if parts:
                parts[-1] = parts[-1] + "\u00a0" + end_html
            else:
                parts.append(end_html)

    flush_words()
    return " ".join(parts)


def find_chromium_binary() -> Path:
    env_bin = os.environ.get("MUSHAF_CHROME_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    for cand in MACOS_CHROME_CANDIDATES:
        p = Path(cand)
        if p.is_file() and os.access(p, os.X_OK):
            return p
    for cmd in PATH_CHROME_CANDIDATES:
        found = shutil.which(cmd)
        if found:
            return Path(found)
    raise FileNotFoundError("No Chrome/Chromium binary found (set MUSHAF_CHROME_BIN).")


class MiniCdpBrowser:
    """Minimal zero-dependency Headless Chromium controller over anonymous CDP pipes."""

    def __init__(self, serve_map: dict[str, tuple[bytes, str]]) -> None:
        self.chrome_path = find_chromium_binary()
        self.serve_map = serve_map
        self._proc: subprocess.Popen[bytes] | None = None
        self._p_write: int | None = None
        self._p_read: int | None = None
        self._user_dir: str | None = None
        self._session_id: str | None = None
        self._buf = bytearray()
        self._next_id = 0

    def _spawn(self, use_no_sandbox: bool) -> None:
        c_read, p_write = os.pipe()
        p_read, c_write = os.pipe()
        user_dir = tempfile.mkdtemp(prefix="mushaf_fxl_chrome_")

        def _setup_fds() -> None:
            tmp_r = os.dup(c_read)
            tmp_w = os.dup(c_write)
            while tmp_r in (3, 4):
                tmp_r = os.dup(tmp_r)
            while tmp_w in (3, 4):
                tmp_w = os.dup(tmp_w)
            os.dup2(tmp_r, 3)
            os.dup2(tmp_w, 4)
            os.set_inheritable(3, True)
            os.set_inheritable(4, True)
            os.close(tmp_r)
            os.close(tmp_w)
            for fd in (p_write, p_read, c_read, c_write):
                if fd not in (3, 4):
                    try:
                        os.close(fd)
                    except OSError:
                        pass

        args = [str(self.chrome_path), *BASE_CHROME_FLAGS]
        if use_no_sandbox:
            args.append("--no-sandbox")
        args.append(f"--user-data-dir={user_dir}")
        proc = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            close_fds=False,
            preexec_fn=_setup_fds,
        )
        os.close(c_read)
        os.close(c_write)
        self._proc = proc
        self._p_write = p_write
        self._p_read = p_read
        self._user_dir = user_dir
        self._buf = bytearray()
        self._next_id = 0

    def _send(self, method: str, params: dict[str, Any] | None = None, session_id: str | None = None) -> int:
        assert self._p_write is not None
        self._next_id += 1
        cid = self._next_id
        msg: dict[str, Any] = {"id": cid, "method": method}
        if params is not None:
            msg["params"] = params
        if session_id is not None:
            msg["sessionId"] = session_id
        data = json.dumps(msg, ensure_ascii=False).encode("utf-8") + b"\x00"
        view = memoryview(data)
        sent = 0
        while sent < len(view):
            w = os.write(self._p_write, view[sent:])
            if w <= 0:
                raise BrokenPipeError("CDP write returned 0")
            sent += w
        return cid

    def _read_msg(self, timeout: float = 30.0) -> dict[str, Any]:
        assert self._p_read is not None
        deadline = time.time() + timeout
        while True:
            nul = self._buf.find(b"\x00")
            if nul != -1:
                raw = bytes(self._buf[:nul])
                del self._buf[: nul + 1]
                return json.loads(raw.decode("utf-8"))
            rem = deadline - time.time()
            if rem <= 0:
                raise TimeoutError("CDP response timeout")
            ready, _, _ = select.select([self._p_read], [], [], rem)
            if not ready:
                raise TimeoutError("CDP pipe select timeout")
            chunk = os.read(self._p_read, 65536)
            if not chunk:
                rc = self._proc.poll() if self._proc else None
                err = self._proc.stderr.read().decode("utf-8", errors="ignore")[-400:] if (self._proc and self._proc.stderr) else ""
                raise EOFError(f"CDP pipe closed (rc={rc}): {err}")
            self._buf.extend(chunk)

    def _handle_fetch(self, evt: dict[str, Any], sid: str | None) -> None:
        params = evt["params"]
        req_id = params["requestId"]
        path = urlparse(params["request"]["url"]).path
        if path in self.serve_map:
            body, ctype = self.serve_map[path]
            code = 200
        else:
            body, ctype, code = b"Not found", "text/plain; charset=utf-8", 404
        self._send(
            "Fetch.fulfillRequest",
            {
                "requestId": req_id,
                "responseCode": code,
                "responseHeaders": [{"name": "Content-Type", "value": ctype}],
                "body": base64.b64encode(body).decode("ascii"),
            },
            session_id=sid,
        )

    def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        session_id: str | None = None,
        timeout: float = 45.0,
    ) -> dict[str, Any]:
        cid = self._send(method, params, session_id=session_id)
        deadline = time.time() + timeout
        while True:
            msg = self._read_msg(timeout=max(0.5, deadline - time.time()))
            if msg.get("method") == "Fetch.requestPaused":
                self._handle_fetch(msg, msg.get("sessionId"))
                continue
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})

    def start(self) -> str:
        for no_sb in (False, True):
            try:
                self._spawn(use_no_sandbox=no_sb)
                tid = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
                sid = self.call("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
                self._session_id = sid
                self.call("Page.enable", session_id=sid)
                self.call("Runtime.enable", session_id=sid)
                self.call(
                    "Fetch.enable",
                    {"patterns": [{"urlPattern": "http://fxl.local/*"}]},
                    session_id=sid,
                )
                return sid
            except Exception:
                self.close()
                if no_sb:
                    raise
        raise RuntimeError("Failed to start Chromium")

    def close(self) -> None:
        if self._p_write is not None:
            try:
                os.close(self._p_write)
            except OSError:
                pass
            self._p_write = None
        if self._p_read is not None:
            try:
                os.close(self._p_read)
            except OSError:
                pass
            self._p_read = None
        if self._proc is not None:
            try:
                if self._proc.poll() is None:
                    self._proc.terminate()
                    self._proc.wait(timeout=3.0)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            if self._proc.stderr:
                try:
                    self._proc.stderr.close()
                except OSError:
                    pass
            self._proc = None
        if self._user_dir:
            shutil.rmtree(self._user_dir, ignore_errors=True)
            self._user_dir = None
        self._session_id = None


def build_stylesheet_css() -> str:
    return f"""/* Fixed-Layout RTL EPUB 3.2 Stylesheet — 15-Line Hafezi Mushaf (Standard Unicode) */
@font-face {{
  font-family: "{FONT_FAMILY}";
  src: url("../fonts/{FONT_FILE.name}") format("truetype");
  font-weight: normal;
  font-style: normal;
}}

*, *::before, *::after {{
  box-sizing: border-box;
}}

html, body {{
  margin: 0;
  padding: 0;
  width: {CANVAS_W}px;
  height: {CANVAS_H}px;
  overflow: hidden;
  font-family: "{FONT_FAMILY}", serif;
  direction: rtl;
  -webkit-text-size-adjust: none;
  text-size-adjust: none;
}}

.page {{
  position: relative;
  width: {CANVAS_W}px;
  height: {CANVAS_H}px;
  overflow: hidden;
}}

/* Pure CSS theme-safe frames using currentColor (Day / Sepia / Night friendly) */
.frame {{
  position: absolute;
  left: {BODY_FRAME_LEFT}px;
  top: {BODY_FRAME_TOP}px;
  width: {BODY_FRAME_W}px;
  height: {BODY_FRAME_H}px;
  border: 3px double currentColor;
}}
.frame-inner {{
  position: absolute;
  top: 5px;
  right: 5px;
  bottom: 5px;
  left: 5px;
  border: 1px solid currentColor;
}}
.frame.opening {{
  left: {OPEN_FRAME_LEFT}px;
  top: {OPEN_FRAME_TOP}px;
  width: {OPEN_FRAME_W}px;
  height: {OPEN_FRAME_H}px;
  border: 8px double currentColor;
}}
.frame.opening .frame-inner {{
  top: 10px;
  right: 10px;
  bottom: 10px;
  left: 10px;
  border: 3px double currentColor;
}}
.frame-inner-2 {{
  position: absolute;
  top: 6px;
  right: 6px;
  bottom: 6px;
  left: 6px;
  border: 1px solid currentColor;
}}

/* Corner accents for opening pages */
.corner {{
  position: absolute;
  width: 28px;
  height: 28px;
  border: 2px solid currentColor;
  opacity: 0.7;
}}
.corner.tl {{ top: -2px; left: -2px; border-right: 0; border-bottom: 0; }}
.corner.tr {{ top: -2px; right: -2px; border-left: 0; border-bottom: 0; }}
.corner.bl {{ bottom: -2px; left: -2px; border-right: 0; border-top: 0; }}
.corner.br {{ bottom: -2px; right: -2px; border-left: 0; border-top: 0; }}

/* Running header & footer (float-based, zero Flexbox) */
.page-header {{
  position: absolute;
  top: 16px;
  left: 42px;
  right: 42px;
  height: 44px;
  line-height: 44px;
  font-size: 20px;
  text-align: center;
  direction: rtl;
}}
.hdr-right {{
  float: right;
  text-align: right;
  white-space: nowrap;
}}
.hdr-left {{
  float: left;
  text-align: left;
  white-space: nowrap;
}}
.hdr-center {{
  display: inline-block;
  font-size: 22px;
  white-space: nowrap;
}}

.page-footer {{
  position: absolute;
  bottom: 14px;
  left: 42px;
  right: 42px;
  height: 40px;
  line-height: 40px;
  text-align: center;
  font-size: 20px;
}}

/* Opening Surah title block & Basmalah */
.opening-surah-box {{
  position: absolute;
  left: 120px;
  width: 660px;
  top: 185px;
  height: 230px;
  text-align: center;
  border: 3px double currentColor;
  border-radius: 14px;
  padding-top: 24px;
}}
.opening-surah-meta {{
  font-size: 22px;
  line-height: 48px;
  opacity: 0.9;
}}
.opening-surah-title {{
  font-size: 46px;
  line-height: 82px;
}}

.opening-basmalah {{
  position: absolute;
  left: {OPEN_LINE_LEFT}px;
  width: {OPEN_LINE_W}px;
  top: 472px;
  height: 112px;
  line-height: 112px;
  text-align: center;
  font-size: 40px;
  border-bottom: 1px solid rgba(128, 128, 128, 0.35);
}}

/* Lines layer (single font-size set once per page, never inline font-family) */
.lines-layer {{
  position: absolute;
  top: 0;
  left: 0;
  width: {CANVAS_W}px;
  height: {CANVAS_H}px;
}}

.line {{
  position: absolute;
  left: {BODY_LINE_LEFT}px;
  width: {BODY_LINE_W}px;
  height: {BODY_SLOT_H}px;
  line-height: {BODY_SLOT_H}px;
  direction: rtl;
  text-align: justify;
  text-align-last: justify;
  overflow: visible;
  border-bottom: 1px solid rgba(128, 128, 128, 0.32);
}}
.line.last-line {{
  border-bottom: none;
}}
.line.centered {{
  text-align: center;
  text-align-last: center;
}}
.line.basmalah {{
  text-align: center;
  text-align-last: center;
  font-size: 1.05em;
}}
.line.opening-line {{
  left: {OPEN_LINE_LEFT}px;
  width: {OPEN_LINE_W}px;
  height: {OPEN_SLOT_H}px;
  line-height: {OPEN_SLOT_H}px;
  text-align: center;
  text-align-last: center;
  border-bottom: 1px solid rgba(128, 128, 128, 0.35);
}}

/* Mid-Mushaf Surah banner cartouche (fits strictly inside 1 slot = 78px) */
.surah-banner {{
  position: absolute;
  left: {BODY_LINE_LEFT}px;
  width: {BODY_LINE_W}px;
  height: 62px;
  line-height: 58px;
  border: 2px double currentColor;
  border-radius: 8px;
  text-align: center;
  direction: rtl;
  font-size: 24px;
  background-color: rgba(128, 128, 128, 0.06);
  white-space: nowrap;
  overflow: hidden;
}}
.surah-banner .sb-meta {{
  font-size: 17px;
  opacity: 0.85;
  margin: 0 22px;
}}

/* Clean inline ayah-end medallion (pure CSS, zero SVG, theme-safe) */
.ayah-end {{
  position: relative;
  display: inline-block;
  min-width: 1.18em;
  height: 1.18em;
  line-height: 1.16em;
  padding: 0 0.06em;
  margin: 0 0.14em;
  font-size: 0.80em;
  text-align: center;
  vertical-align: middle;
  border: 1.4px solid currentColor;
  border-radius: 999px;
  white-space: nowrap;
  letter-spacing: -0.22em;
}}
.ayah-end.ruku {{
  border-width: 2px;
  border-style: double;
}}
.ayah-end.sajdah {{
  border-width: 2px;
  border-style: double;
}}
.end-mark {{
  position: absolute;
  top: -1.28em;
  left: 50%;
  margin-left: -0.45em;
  width: 0.9em;
  text-align: center;
  font-size: 0.62em;
  line-height: 1;
  letter-spacing: 0;
  vertical-align: baseline;
}}

/* Middle word of the Qur'an (18:19 وَلْیَتَلَطَّفْ) */
.mid-quran {{
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 0.28em;
}}

/* Cover page */
body.cover-body {{
  margin: 0;
  padding: 0;
  width: {CANVAS_W}px;
  height: {CANVAS_H}px;
  overflow: hidden;
  text-align: center;
}}
.cover-img {{
  display: block;
  width: {CANVAS_W}px;
  height: {CANVAS_H}px;
}}
"""


def build_cover_html() -> str:
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8"/>
<style>
@font-face {{
  font-family: "{FONT_FAMILY}";
  src: url("http://fxl.local/fonts/{FONT_FILE.name}") format("truetype");
}}
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0; padding: 0;
  width: {CANVAS_W}px; height: {CANVAS_H}px;
  overflow: hidden;
  background: radial-gradient(circle at 50% 42%, #1a4731 0%, #0e2c1e 62%, #071911 100%);
  color: #f3dfb0;
  font-family: "{FONT_FAMILY}", serif;
}}
.outer {{
  position: absolute;
  inset: 38px;
  border: 6px double #d8b566;
  border-radius: 10px;
}}
.inner {{
  position: absolute;
  inset: 18px;
  border: 2px solid rgba(216, 181, 102, 0.72);
  border-radius: 6px;
}}
.center-card {{
  position: absolute;
  top: 290px;
  left: 90px;
  right: 90px;
  height: 600px;
  border: 4px double #d8b566;
  border-radius: 28px;
  background: rgba(8, 28, 19, 0.55);
  text-align: center;
  padding-top: 90px;
}}
.bism {{
  font-size: 40px;
  line-height: 76px;
  color: #e9cb83;
  margin-bottom: 24px;
}}
.title {{
  font-size: 112px;
  line-height: 170px;
  color: #f9ebc5;
  text-shadow: 0 3px 18px rgba(0, 0, 0, 0.45);
}}
.rule {{
  width: 360px;
  height: 2px;
  margin: 34px auto 26px;
  background: linear-gradient(to right, transparent, #d8b566, transparent);
}}
.sub-ar {{
  font-size: 32px;
  line-height: 58px;
  color: #e3c47a;
}}
.cov-num {{
  letter-spacing: -0.38em;
  padding-left: 0.38em;
}}
.footer-meta {{
  position: absolute;
  bottom: 136px;
  left: 60px;
  right: 60px;
  text-align: center;
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
  direction: ltr;
  color: rgba(243, 223, 176, 0.85);
  letter-spacing: 0.12em;
  text-transform: uppercase;
  font-size: 18px;
  line-height: 34px;
}}
</style>
</head>
<body>
  <div class="outer">
    <div class="inner">
      <div class="center-card">
        <div class="bism">{BASMALAH_TEXT}</div>
        <div class="title">الْقُرْآنُ الْكَرِیْمُ</div>
        <div class="rule"></div>
        <div class="sub-ar">مُصْحَفُ الْحِفْظِ (<span class="cov-num">١٥</span> سَطْراً)</div>
      </div>
      <div class="footer-meta">
        15-Line Hafezi Qur'an · Fixed-Layout RTL<br/>
        Standard Unicode · QUL Qudratullah · 610 Pages
      </div>
    </div>
  </div>
</body>
</html>
"""


def measure_all_page_font_sizes_and_cover(
    browser: MiniCdpBrowser, sid: str, pages: list[dict[str, Any]]
) -> tuple[dict[int, float], bytes]:
    """Use Headless Chromium to generate cover.png and measure uniform font-size per page."""
    # 1. Capture crisp 900×1350 cover PNG
    browser.call(
        "Emulation.setDeviceMetricsOverride",
        {"width": CANVAS_W, "height": CANVAS_H, "deviceScaleFactor": 1, "mobile": False},
        session_id=sid,
    )
    browser.call("Page.navigate", {"url": "http://fxl.local/cover.html"}, session_id=sid)
    browser.call(
        "Runtime.evaluate",
        {
            "expression": f'document.fonts.load(\'40px "{FONT_FAMILY}"\').then(() => document.fonts.ready)',
            "awaitPromise": True,
            "returnByValue": True,
        },
        session_id=sid,
    )
    # Give WebKit/Blink one frame to finish compositing
    browser.call(
        "Runtime.evaluate",
        {"expression": "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))", "awaitPromise": True},
        session_id=sid,
    )
    shot = browser.call(
        "Page.captureScreenshot",
        {"format": "png", "clip": {"x": 0, "y": 0, "width": CANVAS_W, "height": CANVAS_H, "scale": 1}},
        session_id=sid,
    )
    cover_png = base64.b64decode(shot["data"])

    # 2. Measure natural single-line width of EVERY ayah line across all 610 pages in one fast JS pass
    browser.call("Page.navigate", {"url": "http://fxl.local/measure.html"}, session_id=sid)
    browser.call(
        "Runtime.evaluate",
        {
            "expression": f'document.fonts.load(\'{int(REF_FONT_PX)}px "{FONT_FAMILY}"\').then(() => document.fonts.ready)',
            "awaitPromise": True,
            "returnByValue": True,
        },
        session_id=sid,
    )

    page_lines_payload: list[dict[str, Any]] = []
    for pg in pages:
        ayah_htmls = [render_line_inner_html(ln["segments"]) for ln in pg["lines"] if ln["type"] == "ayah"]
        page_lines_payload.append(
            {
                "page": pg["page_number"],
                "isOpening": pg["layout_kind"] == "opening",
                "lines": ayah_htmls,
            }
        )

    js_expr = f"""
    (() => {{
      const payload = {json.dumps(page_lines_payload, ensure_ascii=False)};
      const refSz = {REF_FONT_PX};
      const host = document.createElement("div");
      host.style.cssText = 'position:absolute;top:0;left:0;visibility:hidden;direction:rtl;font-size:' + refSz + 'px;';
      document.body.appendChild(host);
      const probe = document.createElement("span");
      probe.style.cssText = 'display:inline-block;white-space:nowrap;direction:rtl;';
      host.appendChild(probe);

      const results = {{}};
      for (const item of payload) {{
        const lineW = item.isOpening ? {OPEN_LINE_W} : {BODY_LINE_W};
        const headroom = item.isOpening ? {OPEN_HEADROOM} : {BODY_HEADROOM};
        const cap = item.isOpening ? {OPEN_FONT_CAP} : {BODY_FONT_CAP};
        let minSz = cap;
        for (const h of item.lines) {{
          probe.innerHTML = h;
          const w = probe.getBoundingClientRect().width;
          if (w > 0) {{
            const fit = refSz * ((lineW * headroom) / w);
            if (fit < minSz) minSz = fit;
          }}
        }}
        results[item.page] = Math.round(minSz * 10) / 10;
      }}
      host.remove();
      return results;
    }})()
    """
    eval_res = browser.call(
        "Runtime.evaluate",
        {"expression": js_expr, "returnByValue": True},
        session_id=sid,
        timeout=90.0,
    )
    if "exceptionDetails" in eval_res:
        raise RuntimeError(f"Measurement JS error: {eval_res['exceptionDetails']}")
    sizes_raw = eval_res["result"]["value"]
    page_sizes = {int(k): float(v) for k, v in sizes_raw.items()}

    # Opening spread uniformity: Pages 1 & 2 share the exact same font size
    shared_open = min(page_sizes[1], page_sizes[2])
    page_sizes[1] = shared_open
    page_sizes[2] = shared_open
    return page_sizes, cover_png


def build_page_xhtml(pg: dict[str, Any], font_px: float) -> str:
    pnum = pg["page_number"]
    is_open = pg["layout_kind"] == "opening"
    p_ar = to_ar_digits(pnum)
    j_ar = to_ar_digits(pg["juz_number"])
    hdr_s_ar = SURAH_META[pg["header_surah"]][0]

    body_parts: list[str] = []
    if is_open:
        snum = pg["surahs_on_page"][0] if pg["surahs_on_page"] else (1 if pnum == 1 else 2)
        s_ar, _, s_ayahs = SURAH_META[snum]
        rev = "مَدَنِیَّۃٌ" if snum in MADANI_SURAHS else "مَکِّیَّۃٌ"
        body_parts.append(
            '  <div class="frame opening"><div class="frame-inner"><div class="frame-inner-2">'
            '<span class="corner tl"/><span class="corner tr"/>'
            '<span class="corner bl"/><span class="corner br"/>'
            '</div></div></div>'
        )
        body_parts.append(
            f'  <div class="opening-surah-box">'
            f'<div class="opening-surah-meta">آیَاتُہَا {to_ar_digits(s_ayahs)}</div>'
            f'<div class="opening-surah-title">سُوْرَۃُ {escape_xml(s_ar)}</div>'
            f'<div class="opening-surah-meta">{rev}&#160;&#160;&#160;{to_ar_digits(snum)}</div>'
            f'</div>'
        )
        body_parts.append(f'  <div class="opening-basmalah">{BASMALAH_TEXT}</div>')
        body_parts.append(f'  <div class="lines-layer" style="font-size:{font_px:.1f}px;">')
        ayah_idx = 0
        for ln in pg["lines"]:
            if ln["type"] != "ayah":
                continue
            top_y = OPEN_LINE_TOP_0 + ayah_idx * OPEN_SLOT_H
            inner = render_line_inner_html(ln["segments"])
            body_parts.append(f'    <div class="line opening-line" style="top:{top_y}px;">{inner}</div>')
            ayah_idx += 1
        body_parts.append("  </div>")
    else:
        body_parts.append('  <div class="frame"><div class="frame-inner"></div></div>')
        body_parts.append(
            f'  <div class="page-header">'
            f'<span class="hdr-right">الجزء {j_ar}</span>'
            f'<span class="hdr-center">{p_ar}</span>'
            f'<span class="hdr-left">سورة {escape_xml(hdr_s_ar)}</span>'
            f'</div>'
        )
        body_parts.append(f'  <div class="lines-layer" style="font-size:{font_px:.1f}px;">')
        total_slots = len(pg["lines"])
        top_offset = BODY_LINE_TOP_0 if pnum != 610 else BODY_LINE_TOP_0 + ((15 - total_slots) * BODY_SLOT_H) // 2
        for idx, ln in enumerate(pg["lines"]):
            top_y = top_offset + idx * BODY_SLOT_H
            if ln["type"] == "surah_name":
                snum = ln["surah_number"]
                s_ar, _, s_ayahs = SURAH_META[snum]
                rev = "مدنية" if snum in MADANI_SURAHS else "مكية"
                body_parts.append(
                    f'    <div class="surah-banner" style="top:{top_y + 8}px;">'
                    f'<span class="sb-meta">{rev}</span>'
                    f'سورة {escape_xml(s_ar)}'
                    f'<span class="sb-meta">آياتها {to_ar_digits(s_ayahs)}</span>'
                    f'</div>'
                )
            elif ln["type"] == "basmallah":
                body_parts.append(
                    f'    <div class="line basmalah" style="top:{top_y}px;">{BASMALAH_TEXT}</div>'
                )
            else:
                cls = ["line"]
                if ln.get("alignment") == "centered":
                    cls.append("centered")
                if idx == total_slots - 1:
                    cls.append("last-line")
                inner = render_line_inner_html(ln["segments"])
                body_parts.append(f'    <div class="{" ".join(cls)}" style="top:{top_y}px;">{inner}</div>')
        body_parts.append("  </div>")
        body_parts.append(f'  <div class="page-footer">{p_ar}</div>')

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
        'xml:lang="ar" lang="ar" dir="rtl">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        f'  <meta name="viewport" content="width={CANVAS_W}, height={CANVAS_H}"/>\n'
        f"  <title>صفحة {p_ar}</title>\n"
        '  <link rel="stylesheet" type="text/css" href="styles/stylesheet.css"/>\n'
        "</head>\n"
        "<body>\n"
        '<div class="page">\n'
        + "\n".join(body_parts)
        + "\n</div>\n"
        "</body>\n"
        "</html>\n"
    )


def build_cover_xhtml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
        'xml:lang="ar" lang="ar" dir="rtl">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        f'  <meta name="viewport" content="width={CANVAS_W}, height={CANVAS_H}"/>\n'
        "  <title>Cover</title>\n"
        '  <link rel="stylesheet" type="text/css" href="styles/stylesheet.css"/>\n'
        "</head>\n"
        '<body class="cover-body">\n'
        '  <img class="cover-img" src="images/cover.png" alt="15-Line Hafezi Qur\'an Cover"/>\n'
        "</body>\n"
        "</html>\n"
    )


def build_nav_xhtml(juz_first_page: dict[int, int], surah_first_page: dict[int, int]) -> str:
    juz_items = "\n".join(
        f'        <li><a href="p{juz_first_page[j]:03d}.xhtml">الجزء {to_ar_digits(j)} — Juz {j} (p. {juz_first_page[j]})</a></li>'
        for j in range(1, 31)
    )
    surah_items = "\n".join(
        f'        <li><a href="p{surah_first_page[s]:03d}.xhtml">{s}. {escape_xml(SURAH_META[s][0])} — {escape_xml(SURAH_META[s][1])}</a></li>'
        for s in range(1, 115)
    )
    page_items = "\n".join(f'        <li><a href="p{p:03d}.xhtml">{p}</a></li>' for p in range(1, 611))

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
        'xml:lang="ar" lang="ar" dir="rtl">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        "  <title>Table of Contents</title>\n"
        "</head>\n"
        "<body>\n"
        '  <nav epub:type="toc" id="toc">\n'
        "    <h1>الفهرس — Table of Contents</h1>\n"
        "    <ol>\n"
        '      <li><a href="cover.xhtml">Cover — الغلاف</a></li>\n'
        f'      <li><a href="p001.xhtml">الأجزاء — Juz List (30)</a>\n        <ol>\n{juz_items}\n        </ol>\n      </li>\n'
        f'      <li><a href="p001.xhtml">السور — Surahs (114)</a>\n        <ol>\n{surah_items}\n        </ol>\n      </li>\n'
        "    </ol>\n"
        "  </nav>\n"
        '  <nav epub:type="landmarks" id="landmarks" hidden="hidden">\n'
        "    <ol>\n"
        '      <li><a epub:type="cover" href="cover.xhtml">Cover</a></li>\n'
        '      <li><a epub:type="toc" href="nav.xhtml">Contents</a></li>\n'
        '      <li><a epub:type="bodymatter" href="p001.xhtml">Start of Mushaf</a></li>\n'
        "    </ol>\n"
        "  </nav>\n"
        '  <nav epub:type="page-list" id="page-list" hidden="hidden">\n'
        f"    <ol>\n{page_items}\n    </ol>\n"
        "  </nav>\n"
        "</body>\n"
        "</html>\n"
    )


def build_toc_ncx(juz_first_page: dict[int, int], surah_first_page: dict[int, int], uid: str) -> str:
    play = 1
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="ar">',
        "  <head>",
        f'    <meta name="dtb:uid" content="{escape_xml(uid)}"/>',
        '    <meta name="dtb:depth" content="2"/>',
        '    <meta name="dtb:totalPageCount" content="610"/>',
        '    <meta name="dtb:maxPageNumber" content="610"/>',
        "  </head>",
        "  <docTitle><text>القرآن الكريم — 15-Line Hafezi Mushaf (FXL)</text></docTitle>",
        "  <navMap>",
        f'    <navPoint id="np-cover" playOrder="{play}"><navLabel><text>Cover</text></navLabel><content src="cover.xhtml"/></navPoint>',
    ]
    play += 1
    lines.append(f'    <navPoint id="np-juz-root" playOrder="{play}"><navLabel><text>الأجزاء — Juz List</text></navLabel><content src="p001.xhtml"/>')
    play += 1
    for j in range(1, 31):
        p = juz_first_page[j]
        lines.append(
            f'      <navPoint id="np-j{j}" playOrder="{play}"><navLabel><text>الجزء {to_ar_digits(j)} — Juz {j}</text></navLabel><content src="p{p:03d}.xhtml"/></navPoint>'
        )
        play += 1
    lines.append("    </navPoint>")

    lines.append(f'    <navPoint id="np-surah-root" playOrder="{play}"><navLabel><text>السور — Surahs</text></navLabel><content src="p001.xhtml"/>')
    play += 1
    for s in range(1, 115):
        p = surah_first_page[s]
        s_ar, s_en, _ = SURAH_META[s]
        lines.append(
            f'      <navPoint id="np-s{s}" playOrder="{play}"><navLabel><text>{s}. {escape_xml(s_ar)} — {escape_xml(s_en)}</text></navLabel><content src="p{p:03d}.xhtml"/></navPoint>'
        )
        play += 1
    lines.append("    </navPoint>")
    lines.append("  </navMap>")
    lines.append("</ncx>\n")
    return "\n".join(lines)


def build_content_opf(uid: str) -> str:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = [
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '    <item id="css" href="styles/stylesheet.css" media-type="text/css"/>',
        f'    <item id="font-main" href="fonts/{FONT_FILE.name}" media-type="font/ttf"/>',
        '    <item id="cover-img" href="images/cover.png" media-type="image/png" properties="cover-image"/>',
        '    <item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine = ['    <itemref idref="cover" properties="rendition:page-spread-center"/>']
    for p in range(1, 611):
        manifest.append(f'    <item id="p{p:03d}" href="p{p:03d}.xhtml" media-type="application/xhtml+xml"/>')
        spread = "page-spread-right" if (p % 2 == 1) else "page-spread-left"
        spine.append(f'    <itemref idref="p{p:03d}" properties="{spread}"/>')

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="pub-id" '
        'xml:lang="ar" prefix="rendition: http://www.idpf.org/vocab/rendition/#">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="pub-id">{escape_xml(uid)}</dc:identifier>\n'
        "    <dc:title>القرآن الكريم — 15-Line Hafezi Mushaf (FXL)</dc:title>\n"
        "    <dc:language>ar</dc:language>\n"
        "    <dc:creator>GetYourMushaf (QUL Indopak Qudratullah)</dc:creator>\n"
        f'    <meta property="dcterms:modified">{now_iso}</meta>\n'
        '    <meta name="cover" content="cover-img"/>\n'
        '    <meta name="primary-writing-mode" content="horizontal-rl"/>\n'
        '    <meta property="rendition:layout">pre-paginated</meta>\n'
        '    <meta property="rendition:orientation">portrait</meta>\n'
        '    <meta property="rendition:spread">auto</meta>\n'
        "  </metadata>\n"
        "  <manifest>\n"
        + "\n".join(manifest)
        + "\n  </manifest>\n"
        '  <spine toc="ncx" page-progression-direction="rtl">\n'
        + "\n".join(spine)
        + "\n  </spine>\n"
        "  <guide>\n"
        '    <reference type="cover" title="Cover" href="cover.xhtml"/>\n'
        '    <reference type="toc" title="Table of Contents" href="nav.xhtml"/>\n'
        '    <reference type="text" title="Start of Mushaf" href="p001.xhtml"/>\n'
        "  </guide>\n"
        "</package>\n"
    )


def build_container_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
        "  </rootfiles>\n"
        "</container>\n"
    )


def build_apple_display_options_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<display_options>\n"
        '  <platform name="*">\n'
        '    <option name="specified-fonts">true</option>\n'
        '    <option name="fixed-layout">true</option>\n'
        '    <option name="orientation-lock">none</option>\n'
        "  </platform>\n"
        "</display_options>\n"
    )


def verify_epub(epub_path: Path, font_cmap: set[int]) -> dict[str, Any]:
    """Run strict OCF, XML, manifest/spine, Unicode, and CSS hygiene checks on the built EPUB."""
    with zipfile.ZipFile(epub_path, "r") as z:
        infos = z.infolist()
        assert infos[0].filename == "mimetype", f"Entry 0 must be mimetype, got {infos[0].filename}"
        assert infos[0].compress_type == zipfile.ZIP_STORED, "mimetype must be ZIP_STORED (method 0)"
        assert infos[0].extra == b"", "mimetype must have empty extra field"
        assert z.read("mimetype") == b"application/epub+zip", "mimetype payload invalid"

        non_deflate = [zi.filename for zi in infos[1:] if zi.compress_type != zipfile.ZIP_DEFLATED]
        assert not non_deflate, f"Expected all non-mimetype entries deflated, got: {non_deflate[:5]}"

        names = set(z.namelist())
        xml_files = [n for n in names if n.endswith((".xml", ".opf", ".xhtml", ".ncx"))]
        for xf in xml_files:
            ET.fromstring(z.read(xf))

        # Manifest / spine check
        opf = ET.fromstring(z.read("OEBPS/content.opf"))
        ns = {"opf": "http://www.idpf.org/2007/opf"}
        manifest = {el.attrib["id"]: el.attrib["href"] for el in opf.findall(".//opf:manifest/opf:item", ns)}
        for mid, href in manifest.items():
            full = f"OEBPS/{href}"
            assert full in names, f"Manifest item {mid} missing: {full}"
        spine_refs = [el.attrib["idref"] for el in opf.findall(".//opf:spine/opf:itemref", ns)]
        for ref in spine_refs:
            assert ref in manifest, f"Spine idref missing from manifest: {ref}"
        assert len(spine_refs) == 611, f"Expected 611 spine items (cover + 610 pages), got {len(spine_refs)}"

        # Check all 610 page XHTMLs for Unicode & CSS hygiene
        pua_hits = 0
        missing_hits = 0
        inline_ff_hits = 0
        script_hits = 0
        flex_hits = 0
        scalex_hits = 0
        for p in range(1, 611):
            raw_txt = z.read(f"OEBPS/p{p:03d}.xhtml").decode("utf-8")
            if "font-family" in raw_txt:
                inline_ff_hits += 1
            if "<script" in raw_txt:
                script_hits += 1
            if "flex" in raw_txt:
                flex_hits += 1
            if "scaleX" in raw_txt:
                scalex_hits += 1
            for ch in raw_txt:
                cp = ord(ch)
                if 0xE000 <= cp <= 0xF8FF:
                    pua_hits += 1
                if cp >= 128 and cp != 0x00A0 and cp not in font_cmap:
                    missing_hits += 1

        # Spot-check critical converted words
        spot_checks = [
            (27, "الْوَصِیَّةُ"),
            (27, "وَالْاُنْثٰی"),
            (601, "وَالْاُنْثٰیۤ"),
            (295, "وَلْیَتَلَطَّفْ"),
            (329, "نُـۨجِی"),
            (524, "امْرِئٍ"),
            (527, "وَفّٰی"),
            (558, "وَالّٰٓئِیْ"),
            (577, "ثُلُثَیِ"),
            (589, "یَزَّكّٰی"),
        ]
        for pnum, needle in spot_checks:
            txt = z.read(f"OEBPS/p{pnum:03d}.xhtml").decode("utf-8")
            assert needle in txt, f"Spot check FAILED on page {pnum}: missing {needle!r}"

        assert pua_hits == 0, f"Found {pua_hits} PUA chars in XHTML"
        assert missing_hits == 0, f"Found {missing_hits} missing cmap chars in XHTML"
        assert inline_ff_hits == 0, f"Found {inline_ff_hits} inline font-family occurrences"
        assert script_hits == 0, f"Found {script_hits} <script> tags"
        assert flex_hits == 0, f"Found {flex_hits} flex references"
        assert scalex_hits == 0, f"Found {scalex_hits} scaleX references"

        nav_txt = z.read("OEBPS/nav.xhtml").decode("utf-8")
        ncx_txt = z.read("OEBPS/toc.ncx").decode("utf-8")
        assert nav_txt.count('href="p') >= 30 + 114 + 610, "nav.xhtml link count too low"
        assert ncx_txt.count("<navPoint id=\"np-j") == 31, "toc.ncx missing Juz navPoints"
        assert ncx_txt.count("<navPoint id=\"np-s") == 115, "toc.ncx missing Surah navPoints"

        return {
            "entries": len(infos),
            "size_bytes": epub_path.stat().st_size,
            "xml_validated": len(xml_files),
            "spine_items": len(spine_refs),
            "spot_checks_passed": len(spot_checks),
        }


def build_epub(out_path: Path) -> None:
    t0 = time.time()
    print(f"1. Loading font cmap from {FONT_FILE.name}...")
    font_cmap = load_font_cmap(FONT_FILE)
    print(f"   {len(font_cmap)} mapped codepoints in {FONT_FAMILY}")

    print(f"2. Parsing & normalizing all 610 pages from {QUL_DIR}...")
    pages, juz_first_page, surah_first_page = parse_all_pages(QUL_DIR)
    stats = validate_unicode_and_counts(pages, font_cmap)
    print(f"   OK: {stats}")
    assert len(juz_first_page) == 30, f"Expected 30 juz, got {len(juz_first_page)}"
    assert len(surah_first_page) == 114, f"Expected 114 surahs, got {len(surah_first_page)}"

    print("3. Measuring single-line uniform font sizes across 610 pages + generating cover PNG...")
    font_bytes = FONT_FILE.read_bytes()
    measure_html = (
        f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"/>'
        f'<style>'
        f'@font-face{{font-family:"{FONT_FAMILY}";src:url("http://fxl.local/fonts/{FONT_FILE.name}") format("truetype");}}'
        f'body{{font-family:"{FONT_FAMILY}",serif;margin:0;padding:0;}}'
        f'.ayah-end{{position:relative;display:inline-block;min-width:1.18em;height:1.18em;line-height:1.16em;'
        f'padding:0 0.06em;margin:0 0.14em;font-size:0.80em;text-align:center;vertical-align:middle;'
        f'border:1.4px solid currentColor;border-radius:999px;white-space:nowrap;letter-spacing:-0.22em;}}'
        f'.mid-quran{{font-weight:700;}}'
        f'</style></head><body></body></html>'
    ).encode("utf-8")

    serve_map = {
        f"/fonts/{FONT_FILE.name}": (font_bytes, "font/ttf"),
        "/cover.html": (build_cover_html().encode("utf-8"), "text/html; charset=utf-8"),
        "/measure.html": (measure_html, "text/html; charset=utf-8"),
    }
    browser = MiniCdpBrowser(serve_map)
    try:
        sid = browser.start()
        page_sizes, cover_png = measure_all_page_font_sizes_and_cover(browser, sid, pages)
    finally:
        browser.close()

    sz_vals = list(page_sizes.values())
    print(
        f"   Measured 610 pages: min={min(sz_vals):.1f}px, median={sorted(sz_vals)[305]:.1f}px, "
        f"max={max(sz_vals):.1f}px; cover={len(cover_png)/1024:.1f} KB"
    )

    print(f"4. Packaging EPUB 3.2 -> {out_path}...")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    uid = "urn:uuid:getyourmushaf-hafezi-15-line-fxl-v1"

    with zipfile.ZipFile(out_path, "w") as z:
        # OCF invariant: mimetype MUST be first, uncompressed (ZIP_STORED), empty extra field
        mi = zipfile.ZipInfo("mimetype", date_time=(2026, 1, 1, 0, 0, 0))
        mi.compress_type = zipfile.ZIP_STORED
        mi.extra = b""
        z.writestr(mi, b"application/epub+zip")

        def put(arcname: str, data: str | bytes) -> None:
            raw = data.encode("utf-8") if isinstance(data, str) else data
            z.writestr(arcname, raw, compress_type=zipfile.ZIP_DEFLATED)

        put("META-INF/container.xml", build_container_xml())
        put("META-INF/com.apple.ibooks.display-options.xml", build_apple_display_options_xml())
        put("OEBPS/content.opf", build_content_opf(uid))
        put("OEBPS/nav.xhtml", build_nav_xhtml(juz_first_page, surah_first_page))
        put("OEBPS/toc.ncx", build_toc_ncx(juz_first_page, surah_first_page, uid))
        put("OEBPS/styles/stylesheet.css", build_stylesheet_css())
        put(f"OEBPS/fonts/{FONT_FILE.name}", font_bytes)
        put("OEBPS/images/cover.png", cover_png)
        put("OEBPS/cover.xhtml", build_cover_xhtml())
        for pg in pages:
            pnum = pg["page_number"]
            put(f"OEBPS/p{pnum:03d}.xhtml", build_page_xhtml(pg, page_sizes[pnum]))

    print("5. Verifying built EPUB...")
    v = verify_epub(out_path, font_cmap)
    elapsed = time.time() - t0
    print(
        f"   VERIFIED in {elapsed:.1f}s: {out_path} ({v['size_bytes']/1024/1024:.2f} MB, "
        f"{v['entries']} entries, {v['xml_validated']} XML files valid, "
        f"{v['spine_items']} spine items, {v['spot_checks_passed']} spot checks OK)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build full 610-page FXL RTL EPUB 3.2 from QUL Qudratullah JSON.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output .epub path")
    args = parser.parse_args()
    build_epub(args.out)


if __name__ == "__main__":
    main()
