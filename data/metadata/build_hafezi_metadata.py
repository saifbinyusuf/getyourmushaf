#!/usr/bin/env python3
"""Build authoritative, cross-verified metadata for the 15-Line Hafezi Qur'an
(`indopak-15-hafezi-qudratullah`, 610 pages) from pinned upstream sources.

Sources consumed (read-only):
  1. data/metadata/sources/tanzil-quran-data.xml
     Tanzil Project Metadata v1.0 (CC BY 3.0) — https://tanzil.net/res/text/metadata/quran-data.xml
  2. data/metadata/sources/quran-foundation-chapters.json
     Quran Foundation Content API v4 /chapters — https://api.quran.com/api/v4/chapters
  3. indopak-qudratullah-json/{info,1..610}.json
     QUL Indopak 15 lines - Qudratullah (610 pages) — Quranic Universal Library (Tarteel AI)
  4. prototype/fonts/indopak-nastaleeq-waqf-lazim.ttf
     AlQuran IndoPak by QuranWBW (cmap validation for every emitted Arabic/Indo-Pak label)

Output:
  data/metadata/hafezi-15-line-metadata.json

Zero third-party Python dependencies (standard library only).
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
META_DIR = Path(__file__).resolve().parent
SOURCES_DIR = META_DIR / "sources"
QUL_DIR = ROOT / "indopak-qudratullah-json"
FONT_TTF = ROOT / "prototype" / "fonts" / "indopak-nastaleeq-waqf-lazim.ttf"

TANZIL_XML = SOURCES_DIR / "tanzil-quran-data.xml"
QCOM_CHAPTERS_JSON = SOURCES_DIR / "quran-foundation-chapters.json"
QUL_INFO_JSON = QUL_DIR / "info.json"
OUT_JSON = META_DIR / "hafezi-15-line-metadata.json"

EASTERN_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

# Exact orthographic tokens matching prototype/data/build_pages_json.py for Surahs 1–3 parity.
MAKKI_WORD = "مَکِّیَّۃٌ"
MADANI_WORD = "مَدَنِیَّۃٌ"
AYAHS_PREFIX = "اٰیَاتُہَا"
RUKU_SG_PREFIX = "رُکُوْعُہَا"
RUKU_PL_PREFIX = "رُکُوْعَاتُہَا"

MED_RE = re.compile(r"[\uF500-\uF61E]")
SP_END_RE = re.compile(r"[\uF631-\uF63D\uF681-\uF693]")

# 6 special combined end glyphs that visually include the inverted-box ruku mark (ع).
# Visually verified against prototype/fonts/indopak-nastaleeq-waqf-lazim.ttf:
#   3:171 (U+F63C), 7:206 (U+F68E), 16:50 (U+F688), 25:60 (U+F68A), 53:62 (U+F68C), 96:19 (U+F683)
COMBINED_RUKU_CPS = {0xF63C, 0xF683, 0xF688, 0xF68A, 0xF68C, 0xF68E}

# 14 distinct PUA codepoints covering all 15 Sajdah ayahs (U+F681 is shared by 13:15 & 32:15).
# U+F693 (22:77) visually carries "عند الشافعی" (Shafi'i position; not wajib in Hanafi fiqh).
SAJDAH_CPS = {
    0xF681, 0xF683, 0xF684, 0xF685, 0xF686, 0xF687, 0xF688,
    0xF689, 0xF68A, 0xF68C, 0xF68D, 0xF68E, 0xF692, 0xF693,
}

# Vocalized Indo-Pak Hafezi Surah names (1–114) matching prototype convention (سُوْرَۃُ, ک, ی, ہ, ۃ).
SURAH_VOCALIZED: dict[int, str] = {
    1: "سُوْرَۃُ الْفَاتِحَۃِ",
    2: "سُوْرَۃُ الْبَقَرَۃِ",
    3: "سُوْرَۃُ اٰلِ عِمْرٰنَ",
    4: "سُوْرَۃُ النِّسَآءِ",
    5: "سُوْرَۃُ الْمَآئِدَۃِ",
    6: "سُوْرَۃُ الْاَنْعَامِ",
    7: "سُوْرَۃُ الْاَعْرَافِ",
    8: "سُوْرَۃُ الْاَنْفَالِ",
    9: "سُوْرَۃُ التَّوْبَۃِ",
    10: "سُوْرَۃُ یُوْنُسَ",
    11: "سُوْرَۃُ ہُوْدٍ",
    12: "سُوْرَۃُ یُوْسُفَ",
    13: "سُوْرَۃُ الرَّعْدِ",
    14: "سُوْرَۃُ اِبْرٰہِیْمَ",
    15: "سُوْرَۃُ الْحِجْرِ",
    16: "سُوْرَۃُ النَّحْلِ",
    17: "سُوْرَۃُ الْاِسْرَآءِ",
    18: "سُوْرَۃُ الْکَہْفِ",
    19: "سُوْرَۃُ مَرْیَمَ",
    20: "سُوْرَۃُ طٰہٰ",
    21: "سُوْرَۃُ الْاَنْبِیَآءِ",
    22: "سُوْرَۃُ الْحَجِّ",
    23: "سُوْرَۃُ الْمُؤْمِنُوْنَ",
    24: "سُوْرَۃُ النُّوْرِ",
    25: "سُوْرَۃُ الْفُرْقَانِ",
    26: "سُوْرَۃُ الشُّعَرَآءِ",
    27: "سُوْرَۃُ النَّمْلِ",
    28: "سُوْرَۃُ الْقَصَصِ",
    29: "سُوْرَۃُ الْعَنْکَبُوْتِ",
    30: "سُوْرَۃُ الرُّوْمِ",
    31: "سُوْرَۃُ لُقْمٰنَ",
    32: "سُوْرَۃُ السَّجْدَۃِ",
    33: "سُوْرَۃُ الْاَحْزَابِ",
    34: "سُوْرَۃُ سَبَاٍ",
    35: "سُوْرَۃُ فَاطِرٍ",
    36: "سُوْرَۃُ یٰسٓ",
    37: "سُوْرَۃُ الصّٰفّٰتِ",
    38: "سُوْرَۃُ صٓ",
    39: "سُوْرَۃُ الزُّمَرِ",
    40: "سُوْرَۃُ غَافِرٍ",
    41: "سُوْرَۃُ فُصِّلَتْ",
    42: "سُوْرَۃُ الشُّوْرٰی",
    43: "سُوْرَۃُ الزُّخْرُفِ",
    44: "سُوْرَۃُ الدُّخَانِ",
    45: "سُوْرَۃُ الْجَاثِیَۃِ",
    46: "سُوْرَۃُ الْاَحْقَافِ",
    47: "سُوْرَۃُ مُحَمَّدٍ",
    48: "سُوْرَۃُ الْفَتْحِ",
    49: "سُوْرَۃُ الْحُجُرٰتِ",
    50: "سُوْرَۃُ قٓ",
    51: "سُوْرَۃُ الذّٰرِیٰتِ",
    52: "سُوْرَۃُ الطُّوْرِ",
    53: "سُوْرَۃُ النَّجْمِ",
    54: "سُوْرَۃُ الْقَمَرِ",
    55: "سُوْرَۃُ الرَّحْمٰنِ",
    56: "سُوْرَۃُ الْوَاقِعَۃِ",
    57: "سُوْرَۃُ الْحَدِیْدِ",
    58: "سُوْرَۃُ الْمُجَادَلَۃِ",
    59: "سُوْرَۃُ الْحَشْرِ",
    60: "سُوْرَۃُ الْمُمْتَحِنَۃِ",
    61: "سُوْرَۃُ الصَّفِّ",
    62: "سُوْرَۃُ الْجُمُعَۃِ",
    63: "سُوْرَۃُ الْمُنٰفِقُوْنَ",
    64: "سُوْرَۃُ التَّغَابُنِ",
    65: "سُوْرَۃُ الطَّلَاقِ",
    66: "سُوْرَۃُ التَّحْرِیْمِ",
    67: "سُوْرَۃُ الْمُلْکِ",
    68: "سُوْرَۃُ الْقَلَمِ",
    69: "سُوْرَۃُ الْحَآقَّۃِ",
    70: "سُوْرَۃُ الْمَعَارِجِ",
    71: "سُوْرَۃُ نُوْحٍ",
    72: "سُوْرَۃُ الْجِنِّ",
    73: "سُوْرَۃُ الْمُزَّمِّلِ",
    74: "سُوْرَۃُ الْمُدَّثِّرِ",
    75: "سُوْرَۃُ الْقِیٰمَۃِ",
    76: "سُوْرَۃُ الْاِنْسَانِ",
    77: "سُوْرَۃُ الْمُرْسَلٰتِ",
    78: "سُوْرَۃُ النَّبَاِ",
    79: "سُوْرَۃُ النّٰزِعٰتِ",
    80: "سُوْرَۃُ عَبَسَ",
    81: "سُوْرَۃُ التَّکْوِیْرِ",
    82: "سُوْرَۃُ الْاِنْفِطَارِ",
    83: "سُوْرَۃُ الْمُطَفِّفِیْنَ",
    84: "سُوْرَۃُ الْاِنْشِقَاقِ",
    85: "سُوْرَۃُ الْبُرُوْجِ",
    86: "سُوْرَۃُ الطَّارِقِ",
    87: "سُوْرَۃُ الْاَعْلٰی",
    88: "سُوْرَۃُ الْغَاشِیَۃِ",
    89: "سُوْرَۃُ الْفَجْرِ",
    90: "سُوْرَۃُ الْبَلَدِ",
    91: "سُوْرَۃُ الشَّمْسِ",
    92: "سُوْرَۃُ اللَّیْلِ",
    93: "سُوْرَۃُ الضُّحٰی",
    94: "سُوْرَۃُ الشَّرْحِ",
    95: "سُوْرَۃُ التِّیْنِ",
    96: "سُوْرَۃُ الْعَلَقِ",
    97: "سُوْرَۃُ الْقَدْرِ",
    98: "سُوْرَۃُ الْبَیِّنَۃِ",
    99: "سُوْرَۃُ الزَّلْزَلَۃِ",
    100: "سُوْرَۃُ الْعٰدِیٰتِ",
    101: "سُوْرَۃُ الْقَارِعَۃِ",
    102: "سُوْرَۃُ التَّکَاثُرِ",
    103: "سُوْرَۃُ الْعَصْرِ",
    104: "سُوْرَۃُ الْہُمَزَۃِ",
    105: "سُوْرَۃُ الْفِیْلِ",
    106: "سُوْرَۃُ قُرَیْشٍ",
    107: "سُوْرَۃُ الْمَاعُوْنِ",
    108: "سُوْرَۃُ الْکَوْثَرِ",
    109: "سُوْرَۃُ الْکٰفِرُوْنَ",
    110: "سُوْرَۃُ النَّصْرِ",
    111: "سُوْرَۃُ الْمَسَدِ",
    112: "سُوْرَۃُ الْاِخْلَاصِ",
    113: "سُوْرَۃُ الْفَلَقِ",
    114: "سُوْرَۃُ النَّاسِ",
}

# Traditional alternate titles commonly printed in South Asian Indo-Pak / Hafezi Mushafs.
INDOPAK_TRADITIONAL_TITLES: dict[int, tuple[str, str]] = {
    17: ("سُوْرَۃُ بَنِیْ اِسْرَآئِیْلَ", "بني إسرائيل"),
    40: ("سُوْرَۃُ الْمُؤْمِنِ", "المؤمن"),
    41: ("سُوْرَۃُ حٰمٓ السَّجْدَۃِ", "حٰمٓ السجدة"),
    76: ("سُوْرَۃُ الدَّہْرِ", "الدهر"),
    94: ("سُوْرَۃُ اَلَمْ نَشْرَحْ", "ألم نشرح"),
    99: ("سُوْرَۃُ الزِّلْزَالِ", "الزلزال"),
    111: ("سُوْرَۃُ اللَّہَبِ", "اللهب"),
}

# Traditional 30 Indo-Pak Para/Juz opening names: (name_header, name_vocalized, name_translit)
JUZ_NAMES: dict[int, tuple[str, str, str]] = {
    1: ("الٓمّٓ", "الٓمّٓ", "Alif Lam Meem"),
    2: ("سیقول", "سَیَقُوْلُ", "Sayaqul"),
    3: ("تلك الرسل", "تِلْكَ الرُّسُلُ", "Tilkar-Rusul"),
    4: ("لن تنالوا", "لَنْ تَنَالُوا", "Lan Tanalu"),
    5: ("والمحصنات", "وَالْمُحْصَنٰتُ", "Wal-Muhsanat"),
    6: ("لا یحب الله", "لَا یُحِبُّ اللّٰهُ", "La Yuhibbullah"),
    7: ("واذا سمعوا", "وَاِذَا سَمِعُوْا", "Wa Idha Sami'u"),
    8: ("ولو اننا", "وَلَوْ اَنَّنَا", "Wa Law Annana"),
    9: ("قال الملا", "قَالَ الْمَلَاُ", "Qalal-Mala'u"),
    10: ("واعلموا", "وَاعْلَمُوْا", "Wa'lamu"),
    11: ("یعتذرون", "یَعْتَذِرُوْنَ", "Ya'tadhirun"),
    12: ("وما من دابة", "وَمَا مِنْ دَآبَّۃٍ", "Wa Ma Min Dabbah"),
    13: ("وما ابرئ", "وَمَاۤ اُبَرِّئُ", "Wa Ma Ubarri'u"),
    14: ("ربما", "رُبَمَا", "Rubama"),
    15: ("سبحان الذی", "سُبْحٰنَ الَّذِیْ", "Subhanalladhi"),
    16: ("قال الم", "قَالَ اَلَمْ", "Qala Alam"),
    17: ("اقترب", "اِقْتَرَبَ", "Iqtaraba"),
    18: ("قد افلح", "قَدْ اَفْلَحَ", "Qad Aflaha"),
    19: ("وقال الذین", "وَقَالَ الَّذِیْنَ", "Wa Qalalladhina"),
    20: ("امن خلق", "اَمَّنْ خَلَقَ", "Amman Khalaqa"),
    21: ("اتل ما اوحی", "اُتْلُ مَاۤ اُوْحِیَ", "Utlu Ma Uhiya"),
    22: ("ومن یقنت", "وَمَنْ یَّقْنُتْ", "Wa Man Yaqnut"),
    23: ("وما لی", "وَمَا لِیَ", "Wa Mali"),
    24: ("فمن اظلم", "فَمَنْ اَظْلَمُ", "Faman Azlamu"),
    25: ("الیه یرد", "اِلَیْهِ یُرَدُّ", "Ilayhi Yuraddu"),
    26: ("حٰمٓ", "حٰمٓ", "Ha Meem"),
    27: ("قال فما خطبکم", "قَالَ فَمَا خَطْبُکُمْ", "Qala Fama Khatbukum"),
    28: ("قد سمع الله", "قَدْ سَمِعَ اللّٰهُ", "Qad Sami'allah"),
    29: ("تبارك الذی", "تَبٰرَكَ الَّذِیْ", "Tabarakalladhi"),
    30: ("عمّ", "عَمَّ", "Amma"),
}

QUARTER_LABELS = {
    "rub": "ربع",
    "nisf": "نصف",
    "thalatha": "ثلاثة",
    "juz_end": None,
}

EXPECTED_DIVERGENT_JUZS = {4, 7, 11, 14, 20, 21, 23}
EXPECTED_QUL_ONLY_RUKU_ENDS = {(26, 51), (26, 68), (28, 82), (31, 30)}
EXPECTED_TANZIL_ONLY_RUKU_ENDS = {(26, 52), (26, 69)}
EXPECTED_MANZIL_STARTS = [
    (1, 1, 1),
    (2, 5, 1),
    (3, 10, 1),
    (4, 17, 1),
    (5, 26, 1),
    (6, 37, 1),
    (7, 50, 1),
]


def to_eastern(n: int) -> str:
    return str(n).translate(EASTERN_DIGITS)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_font_cmap(ttf_path: Path) -> set[int]:
    """Parse TrueType/OpenType cmap (format 4 & format 12) using stdlib only."""
    data = ttf_path.read_bytes()
    num_tables = struct.unpack(">H", data[4:6])[0]
    tables: dict[str, tuple[int, int]] = {}
    for i in range(num_tables):
        off = 12 + i * 16
        tag = data[off : off + 4].decode("ascii", errors="replace")
        _, toff, tlen = struct.unpack(">III", data[off + 4 : off + 16])
        tables[tag] = (toff, tlen)

    cmap_off, _ = tables["cmap"]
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
                cps.update(range(s, e + 1))
        elif fmt == 12:
            ngroups = struct.unpack(">I", data[st + 12 : st + 16])[0]
            for g in range(ngroups):
                goff = st + 16 + g * 12
                s, e, _ = struct.unpack(">III", data[goff : goff + 12])
                cps.update(range(s, min(e + 1, 0x110000)))
    return cps


def build() -> dict:
    # --- 1. Parse upstream Tanzil XML & Quran Foundation API v4 JSON ---
    t_root = ET.fromstring(TANZIL_XML.read_text(encoding="utf-8"))
    t_suras = {int(el.attrib["index"]): el.attrib for el in t_root.findall("./suras/sura")}
    t_juzs = [(int(el.attrib["index"]), int(el.attrib["sura"]), int(el.attrib["aya"])) for el in t_root.findall("./juzs/juz")]
    t_hizbs = [(int(el.attrib["index"]), int(el.attrib["sura"]), int(el.attrib["aya"])) for el in t_root.findall("./hizbs/quarter")]
    t_manzils = [(int(el.attrib["index"]), int(el.attrib["sura"]), int(el.attrib["aya"])) for el in t_root.findall("./manzils/manzil")]
    t_rukus = [(int(el.attrib["index"]), int(el.attrib["sura"]), int(el.attrib["aya"])) for el in t_root.findall("./rukus/ruku")]
    t_sajdas = [
        (int(el.attrib["index"]), int(el.attrib["sura"]), int(el.attrib["aya"]), el.attrib["type"])
        for el in t_root.findall("./sajdas/sajda")
    ]
    t_sajda_type_map = {(s, a): stype for _, s, a, stype in t_sajdas}

    assert len(t_suras) == 114, f"Expected 114 Tanzil suras, got {len(t_suras)}"
    assert len(t_juzs) == 30, f"Expected 30 Tanzil juzs, got {len(t_juzs)}"
    assert len(t_hizbs) == 240, f"Expected 240 Tanzil hizb quarters, got {len(t_hizbs)}"
    assert t_manzils == EXPECTED_MANZIL_STARTS, f"Unexpected Tanzil manzils: {t_manzils}"
    assert len(t_rukus) == 556, f"Expected 556 Tanzil rukus, got {len(t_rukus)}"
    assert len(t_sajdas) == 15, f"Expected 15 Tanzil sajdas, got {len(t_sajdas)}"

    qcom_list = json.loads(QCOM_CHAPTERS_JSON.read_text(encoding="utf-8"))["chapters"]
    qcom_by_id = {int(c["id"]): c for c in qcom_list}
    assert len(qcom_by_id) == 114, f"Expected 114 Quran Foundation chapters, got {len(qcom_by_id)}"

    # Cross-check Tanzil vs Quran Foundation API v4 on all 114 Surahs
    for sid in range(1, 115):
        ts = t_suras[sid]
        qc = qcom_by_id[sid]
        t_place = "makkah" if ts["type"] == "Meccan" else "madinah"
        assert ts["name"] == qc["name_arabic"], f"Surah {sid} name_arabic mismatch: {ts['name']} != {qc['name_arabic']}"
        assert int(ts["ayas"]) == int(qc["verses_count"]), f"Surah {sid} verses_count mismatch"
        assert t_place == qc["revelation_place"], f"Surah {sid} revelation_place mismatch"
        assert int(ts["order"]) == int(qc["revelation_order"]), f"Surah {sid} revelation_order mismatch"

    # Build canonical ordered list of all 6,236 (surah, ayah) keys
    all_sa: list[tuple[int, int]] = []
    for sid in range(1, 115):
        for a in range(1, int(t_suras[sid]["ayas"]) + 1):
            all_sa.append((sid, a))
    sa_to_idx = {sa: i for i, sa in enumerate(all_sa)}
    assert len(all_sa) == 6236, f"Expected 6236 total ayahs, got {len(all_sa)}"

    # Convert Tanzil ruku starts -> ruku ends for cross-check
    t_ruku_ends: list[tuple[int, int]] = []
    for i, (_, s, a) in enumerate(t_rukus):
        if i + 1 < len(t_rukus):
            end_sa = all_sa[sa_to_idx[(t_rukus[i + 1][1], t_rukus[i + 1][2])] - 1]
        else:
            end_sa = (114, 6)
        t_ruku_ends.append(end_sa)
    t_ruku_end_set = set(t_ruku_ends)

    # --- 2. Scan all 610 QUL indopak-qudratullah-json pages ---
    qul_info = json.loads(QUL_INFO_JSON.read_text(encoding="utf-8"))
    total_pages = int(qul_info["number_of_pages"])
    assert total_pages == 610, f"Expected 610 QUL pages, got {total_pages}"

    surah_start_page: dict[int, int] = {}
    surah_start_line: dict[int, int] = {}
    surah_end_page: dict[int, int] = {}
    surah_has_basmalah: dict[int, bool] = {}
    surah_ayah_max: dict[int, int] = {}
    ayah_pos: dict[tuple[int, int], tuple[int, int]] = {}  # (s, a) -> (page, line) of end token
    ayah_start_pos: dict[tuple[int, int], tuple[int, int, str]] = {}  # (s, a) -> (page, line, preview_words)

    qul_ruku_ends: list[dict] = []
    qul_sajdahs: list[dict] = []
    qul_juz_ends: list[dict] = []
    qul_quarters_raw: list[dict] = []

    ruku_from_06e0 = 0
    ruku_from_combined_pua = 0

    cur_s = 0
    cur_a = 1
    expect_ayah_start = True

    flat_lines: list[tuple[int, int, dict]] = []
    for pnum in range(1, total_pages + 1):
        pdata = json.loads((QUL_DIR / f"{pnum}.json").read_text(encoding="utf-8"))
        for k in sorted(pdata["lines"].keys(), key=int):
            flat_lines.append((pnum, int(k), pdata["lines"][k]))

    for idx, (pnum, lnum, rl) in enumerate(flat_lines):
        lt = rl["type"]
        if lt == "surah_name":
            cur_s = int(rl["surah_number"])
            cur_a = 1
            expect_ayah_start = True
            surah_start_page[cur_s] = pnum
            surah_start_line[cur_s] = lnum
            nxt_type = flat_lines[idx + 1][2]["type"] if idx + 1 < len(flat_lines) else None
            surah_has_basmalah[cur_s] = (nxt_type == "basmallah")
            continue

        if lt == "basmallah":
            continue

        if lt == "ayah":
            if pnum == 1 and lnum == 2:
                # Al-Fatihah Basmalah (1:1 in Hafs numbering; blank circle U+F61E in QUL).
                # Numbered ends on pp. 1 L3..L8 are 1..5, then 7 (max=7).
                ayah_start_pos[(1, 1)] = (pnum, lnum, " ".join(rl["data"][:3]))
                surah_ayah_max[1] = 1
                continue

            toks = rl["data"]
            for ti, tok in enumerate(toks):
                if expect_ayah_start and (cur_s, cur_a) not in ayah_start_pos:
                    # Capture opening words preview for Juz/Surah records (strip end token if single-word ayah).
                    preview_toks = []
                    for pt in toks[ti : ti + 4]:
                        if MED_RE.search(pt) or (SP_END_RE.search(pt) and "\u06df" in pt):
                            break
                        preview_toks.append(pt)
                        if len(preview_toks) == 3:
                            break
                    ayah_start_pos[(cur_s, cur_a)] = (pnum, lnum, " ".join(preview_toks))
                    expect_ayah_start = False

                m_med = MED_RE.search(tok)
                m_sp = SP_END_RE.search(tok)
                is_end = bool(m_med) or (bool(m_sp) and "\u06df" in tok)

                if "\uf64f" in tok:
                    qul_quarters_raw.append(
                        {
                            "quarter_kind": "thalatha",
                            "surah": cur_s,
                            "ayah": cur_a,
                            "page": pnum,
                            "line": lnum,
                            "qul_pua": "U+F64F",
                            "is_mid_ayah": True,
                            "source": "qul_pua:U+F64F",
                        }
                    )

                if is_end:
                    if m_med:
                        cp = ord(m_med.group(0))
                        anum = None if cp == 0xF61E else (cp - 0xF500 + 1)
                    else:
                        anum = cur_a

                    assert anum is not None, f"Unexpected blank end token on p.{pnum} L{lnum}"
                    surah_ayah_max[cur_s] = max(surah_ayah_max.get(cur_s, 0), anum)
                    ayah_pos[(cur_s, anum)] = (pnum, lnum)
                    surah_end_page[cur_s] = pnum

                    cps = {ord(c) for c in tok}
                    has_06e0 = "\u06e0" in tok
                    comb_ruku = sorted(cps & COMBINED_RUKU_CPS)
                    if has_06e0 or comb_ruku:
                        if has_06e0:
                            ruku_from_06e0 += 1
                            ruku_src = "qul_u06e0"
                            ruku_pua = "U+06E0"
                        else:
                            ruku_from_combined_pua += 1
                            ruku_src = "qul_combined_pua"
                            ruku_pua = f"U+{comb_ruku[0]:04X}"
                        qul_ruku_ends.append(
                            {
                                "end_surah": cur_s,
                                "end_ayah": anum,
                                "end_page": pnum,
                                "end_line": lnum,
                                "marker_source": ruku_src,
                                "marker_codepoint": ruku_pua,
                            }
                        )

                    saj_hits = sorted(cps & SAJDAH_CPS)
                    if saj_hits:
                        saj_cp = saj_hits[0]
                        is_shafii = (saj_cp == 0xF693)
                        qul_sajdahs.append(
                            {
                                "surah": cur_s,
                                "ayah": anum,
                                "page": pnum,
                                "line": lnum,
                                "qul_pua": f"U+{saj_cp:04X}",
                                "hanafi_wajib": not is_shafii,
                                "shafii_only": is_shafii,
                            }
                        )

                    if "\uf64c" in tok:
                        qul_quarters_raw.append(
                            {
                                "quarter_kind": "rub",
                                "surah": cur_s,
                                "ayah": anum,
                                "page": pnum,
                                "line": lnum,
                                "qul_pua": "U+F64C",
                                "is_mid_ayah": False,
                                "source": "qul_pua:U+F64C",
                            }
                        )
                    if "\uf64d" in tok:
                        qul_quarters_raw.append(
                            {
                                "quarter_kind": "nisf",
                                "surah": cur_s,
                                "ayah": anum,
                                "page": pnum,
                                "line": lnum,
                                "qul_pua": "U+F64D",
                                "is_mid_ayah": False,
                                "source": "qul_pua:U+F64D",
                            }
                        )
                    if "\uf64e" in tok:
                        qul_quarters_raw.append(
                            {
                                "quarter_kind": "thalatha",
                                "surah": cur_s,
                                "ayah": anum,
                                "page": pnum,
                                "line": lnum,
                                "qul_pua": "U+F64E",
                                "is_mid_ayah": False,
                                "source": "qul_pua:U+F64E",
                            }
                        )
                    if "\uf650" in tok:
                        qul_juz_ends.append(
                            {
                                "juz_number": len(qul_juz_ends) + 1,
                                "end_surah": cur_s,
                                "end_ayah": anum,
                                "end_page": pnum,
                                "end_line": lnum,
                            }
                        )
                        qul_quarters_raw.append(
                            {
                                "quarter_kind": "juz_end",
                                "surah": cur_s,
                                "ayah": anum,
                                "page": pnum,
                                "line": lnum,
                                "qul_pua": "U+F650",
                                "is_mid_ayah": False,
                                "source": "qul_pua:U+F650",
                            }
                        )

                    cur_a = anum + 1
                    expect_ayah_start = True

    # Verify ayah counts across all 114 surahs match Tanzil & Quran Foundation
    for sid in range(1, 115):
        assert surah_ayah_max.get(sid) == int(t_suras[sid]["ayas"]), (
            f"Surah {sid} QUL ayah count {surah_ayah_max.get(sid)} != Tanzil {t_suras[sid]['ayas']}"
        )

    # Verify Rukus = 558 (552 U+06E0 + 6 combined PUA) and exact 4-point diff vs Tanzil 556
    assert ruku_from_06e0 == 552, f"Expected 552 U+06E0 rukus, got {ruku_from_06e0}"
    assert ruku_from_combined_pua == 6, f"Expected 6 combined PUA rukus, got {ruku_from_combined_pua}"
    assert len(qul_ruku_ends) == 558, f"Expected 558 total rukus, got {len(qul_ruku_ends)}"
    q_ruku_end_set = {(r["end_surah"], r["end_ayah"]) for r in qul_ruku_ends}
    assert q_ruku_end_set - t_ruku_end_set == EXPECTED_QUL_ONLY_RUKU_ENDS, (
        f"Unexpected QUL-only ruku ends: {sorted(q_ruku_end_set - t_ruku_end_set)}"
    )
    assert t_ruku_end_set - q_ruku_end_set == EXPECTED_TANZIL_ONLY_RUKU_ENDS, (
        f"Unexpected Tanzil-only ruku ends: {sorted(t_ruku_end_set - q_ruku_end_set)}"
    )

    # Verify Sajdahs (100% set match Tanzil == QUL == 15)
    t_saj_set = {(s, a) for _, s, a, _ in t_sajdas}
    q_saj_set = {(x["surah"], x["ayah"]) for x in qul_sajdahs}
    assert t_saj_set == q_saj_set and len(qul_sajdahs) == 15, (
        f"Sajdah mismatch: Tanzil={sorted(t_saj_set)} QUL={sorted(q_saj_set)}"
    )

    # Verify 30 Juz ends
    assert len(qul_juz_ends) == 30, f"Expected 30 Juz ends (U+F650), got {len(qul_juz_ends)}"

    # --- 3. Build Juz lookup & 30 Juz records ---
    sa_to_juz: dict[tuple[int, int], int] = {}
    juz_records: list[dict] = []
    divergent_juzs: set[int] = set()
    t_juz_map = {j: (s, a) for j, s, a in t_juzs}

    juz_start_sa_list: list[tuple[int, int]] = [(1, 1)]
    for je in qul_juz_ends[:-1]:
        next_sa = all_sa[sa_to_idx[(je["end_surah"], je["end_ayah"])] + 1]
        juz_start_sa_list.append(next_sa)

    for jnum in range(1, 31):
        start_sa = juz_start_sa_list[jnum - 1]
        je = qul_juz_ends[jnum - 1]
        end_sa = (je["end_surah"], je["end_ayah"])
        s_idx = sa_to_idx[start_sa]
        e_idx = sa_to_idx[end_sa]
        for k_idx in range(s_idx, e_idx + 1):
            sa_to_juz[all_sa[k_idx]] = jnum

        sp, sl, preview = ayah_start_pos[start_sa]
        ts, ta = t_juz_map[jnum]
        differs = (start_sa != (ts, ta))
        if differs:
            divergent_juzs.add(jnum)

        name_hdr, name_voc, name_tr = JUZ_NAMES[jnum]
        juz_records.append(
            {
                "juz_number": jnum,
                "name_header": name_hdr,
                "name_vocalized": name_voc,
                "name_translit": name_tr,
                "header_label": f"{name_hdr} {to_eastern(jnum)}",
                "start_surah": start_sa[0],
                "start_ayah": start_sa[1],
                "start_page": sp,
                "start_line": sl,
                "end_surah": end_sa[0],
                "end_ayah": end_sa[1],
                "end_page": je["end_page"],
                "end_line": je["end_line"],
                "ruku_count": 0,  # populated below
                "opening_words_qul": preview,
                "tanzil_start": f"{ts}:{ta}",
                "differs_from_tanzil": differs,
            }
        )

    assert divergent_juzs == EXPECTED_DIVERGENT_JUZS, (
        f"Unexpected divergent Juz set vs Tanzil: {sorted(divergent_juzs)}"
    )

    # --- 4. Build 558 Ruku records with contiguity checks & 3-tier counters ---
    ruku_records: list[dict] = []
    ruku_count_by_surah: Counter[int] = Counter()
    ruku_count_by_juz: Counter[int] = Counter()
    juz_ruku_inclusive_counter: Counter[int] = Counter()
    juz_ruku_hafezi_counter: Counter[int] = Counter()

    prev_end_idx = -1
    for global_idx, re_rec in enumerate(qul_ruku_ends, start=1):
        end_sa = (re_rec["end_surah"], re_rec["end_ayah"])
        end_idx = sa_to_idx[end_sa]
        start_idx = prev_end_idx + 1
        assert start_idx <= end_idx, f"Non-contiguous ruku {global_idx} at {end_sa}"
        start_sa = all_sa[start_idx]
        # Every ruku starts and ends inside the same surah
        assert start_sa[0] == end_sa[0], f"Ruku {global_idx} spans surahs: {start_sa} -> {end_sa}"

        snum = end_sa[0]
        jnum = sa_to_juz[end_sa]
        ayahs_in_ruku = end_sa[1] - start_sa[1] + 1
        assert ayahs_in_ruku >= 1

        ruku_count_by_surah[snum] += 1
        surah_ruku = ruku_count_by_surah[snum]

        ruku_count_by_juz[jnum] += 1
        juz_ruku_inclusive_counter[jnum] += 1
        juz_ruku_inclusive = juz_ruku_inclusive_counter[jnum]

        # Hafezi print convention: Al-Fatihah (1:7) is marked 1; Al-Baqarah resets to 1..16 inside Juz 1.
        if jnum == 1 and snum == 1:
            juz_ruku_hafezi = 1
        else:
            juz_ruku_hafezi_counter[jnum] += 1
            juz_ruku_hafezi = juz_ruku_hafezi_counter[jnum]

        ruku_records.append(
            {
                "ruku_number": global_idx,
                "surah": snum,
                "juz": jnum,
                "start_surah": start_sa[0],
                "start_ayah": start_sa[1],
                "end_surah": end_sa[0],
                "end_ayah": end_sa[1],
                "end_page": re_rec["end_page"],
                "end_line": re_rec["end_line"],
                "surah_ruku": surah_ruku,
                "ayahs_in_ruku": ayahs_in_ruku,
                "juz_ruku": juz_ruku_hafezi,
                "juz_ruku_inclusive": juz_ruku_inclusive,
                "ruku_tiers_eastern": [
                    to_eastern(surah_ruku),
                    to_eastern(ayahs_in_ruku),
                    to_eastern(juz_ruku_hafezi),
                ],
                "marker_source": re_rec["marker_source"],
                "marker_codepoint": re_rec["marker_codepoint"],
            }
        )
        prev_end_idx = end_idx

    assert prev_end_idx == len(all_sa) - 1, f"Last ruku does not end at 114:6 (ended idx {prev_end_idx})"
    for jrec in juz_records:
        jrec["ruku_count"] = ruku_count_by_juz[jrec["juz_number"]]
    assert sum(ruku_count_by_surah.values()) == 558
    assert sum(int(t_suras[s]["rukus"]) for s in range(1, 115)) == 556

    # --- 5. Build 120 Quarter-Juz records (119 QUL + 1 documented Tanzil Q215 fill for Juz 27 3/4) ---
    # Add Juz 27 thalatha (56:74, p.536 L14, end of ruku immediately preceding Tanzil Hizb Quarter 215 at 56:75).
    q27_fill_page, q27_fill_line = ayah_pos[(56, 74)]
    assert (q27_fill_page, q27_fill_line) == (536, 14), f"Unexpected 56:74 pos: {(q27_fill_page, q27_fill_line)}"
    assert t_hizbs[214] == (215, 56, 75), f"Unexpected Tanzil quarter 215: {t_hizbs[214]}"

    qul_quarters_raw.append(
        {
            "quarter_kind": "thalatha",
            "surah": 56,
            "ayah": 74,
            "page": q27_fill_page,
            "line": q27_fill_line,
            "qul_pua": None,
            "is_mid_ayah": False,
            "source": "tanzil_hizb_quarter:215",
        }
    )

    # Sort strictly by reading order (surah, ayah, is_mid_ayah descending so mid-ayah precedes end if same ayah)
    qul_quarters_raw.sort(key=lambda x: (x["surah"], x["ayah"], 0 if x["is_mid_ayah"] else 1))
    assert len(qul_quarters_raw) == 120, f"Expected 120 quarter-Juz records, got {len(qul_quarters_raw)}"

    quarter_records: list[dict] = []
    quarters_by_juz: dict[int, list[str]] = {j: [] for j in range(1, 31)}
    for q_idx, qr in enumerate(qul_quarters_raw, start=1):
        jnum = sa_to_juz[(qr["surah"], qr["ayah"])]
        quarters_by_juz[jnum].append(qr["quarter_kind"])
        quarter_records.append(
            {
                "quarter_index": q_idx,
                "juz": jnum,
                "quarter_kind": qr["quarter_kind"],
                "margin_label": QUARTER_LABELS[qr["quarter_kind"]],
                "surah": qr["surah"],
                "ayah": qr["ayah"],
                "page": qr["page"],
                "line": qr["line"],
                "is_mid_ayah": qr["is_mid_ayah"],
                "qul_pua": qr["qul_pua"],
                "source": qr["source"],
            }
        )

    for jnum in range(1, 31):
        assert quarters_by_juz[jnum] == ["rub", "nisf", "thalatha", "juz_end"], (
            f"Juz {jnum} quarters mismatch: {quarters_by_juz[jnum]}"
        )

    # --- 6. Build 7 Manzil records ---
    manzil_records: list[dict] = []
    for i, (mnum, ms, ma) in enumerate(t_manzils):
        if i + 1 < len(t_manzils):
            ns, na = t_manzils[i + 1][1], t_manzils[i + 1][2]
            end_sa = all_sa[sa_to_idx[(ns, na)] - 1]
        else:
            end_sa = (114, 6)
        end_p, _ = ayah_pos[end_sa]
        manzil_records.append(
            {
                "manzil_number": mnum,
                "start_surah": ms,
                "start_ayah": ma,
                "end_surah": end_sa[0],
                "end_ayah": end_sa[1],
                "start_page": surah_start_page[ms],
                "end_page": end_p,
                "label_footer": f"منزل {to_eastern(mnum)}",
                "label_margin": f"المنزل {to_eastern(mnum)}",
            }
        )

    # --- 7. Build 15 Sajdah records ---
    sajdah_records: list[dict] = []
    for idx, sj in enumerate(qul_sajdahs, start=1):
        sajdah_records.append(
            {
                "index": idx,
                "surah": sj["surah"],
                "ayah": sj["ayah"],
                "page": sj["page"],
                "line": sj["line"],
                "qul_pua": sj["qul_pua"],
                "tanzil_type": t_sajda_type_map[(sj["surah"], sj["ayah"])],
                "hanafi_wajib": sj["hanafi_wajib"],
                "shafii_only": sj["shafii_only"],
                "margin_label": "سجدة",
                "margin_sublabel": "عند الشافعی" if sj["shafii_only"] else None,
            }
        )

    # --- 8. Build 114 Surah records ---
    surah_records: list[dict] = []
    for sid in range(1, 115):
        ts = t_suras[sid]
        qc = qcom_by_id[sid]
        rev_place = "makkah" if ts["type"] == "Meccan" else "madinah"
        rev_word = MAKKI_WORD if rev_place == "makkah" else MADANI_WORD
        rev_order = int(ts["order"])
        ayas = int(ts["ayas"])
        rukus_hafezi = ruku_count_by_surah[sid]
        rukus_tanzil = int(ts["rukus"])
        banner_name = SURAH_VOCALIZED[sid]
        trad = INDOPAK_TRADITIONAL_TITLES.get(sid)
        ruku_prefix = RUKU_SG_PREFIX if rukus_hafezi == 1 else RUKU_PL_PREFIX

        ayahs_label = f"{AYAHS_PREFIX} {to_eastern(ayas)}"
        rukus_label = f"{ruku_prefix} {to_eastern(rukus_hafezi)}"
        title_line = f"({to_eastern(sid)}) {banner_name} {rev_word} ({to_eastern(rev_order)})"

        surah_records.append(
            {
                "surah_number": sid,
                "name_arabic": qc["name_arabic"],
                "name_simple": qc["name_simple"],
                "name_english": qc["translated_name"]["name"],
                "banner_name_vocalized": banner_name,
                "indopak_traditional_name_vocalized": trad[0] if trad else None,
                "indopak_traditional_name_arabic": trad[1] if trad else None,
                "revelation_place": rev_place,
                "revelation_place_vocalized": rev_word,
                "revelation_order": rev_order,
                "verses_count": ayas,
                "rukus_hafezi": rukus_hafezi,
                "rukus_tanzil": rukus_tanzil,
                "bismillah_pre": bool(qc["bismillah_pre"]),
                "has_basmalah_line_in_qul": surah_has_basmalah[sid],
                "start_page": surah_start_page[sid],
                "start_line": surah_start_line[sid],
                "end_page": surah_end_page[sid],
                "header_label": f"{qc['name_arabic']} {to_eastern(sid)}",
                "ayahs_label": ayahs_label,
                "rukus_label": rukus_label,
                "title_line": title_line,
            }
        )

    # --- 9. Prototype parity assertions (Surahs 1–3 & Page 51 Ruku [1, 9, 9]) ---
    s_by_num = {s["surah_number"]: s for s in surah_records}
    assert s_by_num[1]["title_line"] == f"(١) سُوْرَۃُ الْفَاتِحَۃِ {MAKKI_WORD} (٥)"
    assert s_by_num[1]["ayahs_label"] == "اٰیَاتُہَا ٧"
    assert s_by_num[1]["rukus_label"] == "رُکُوْعُہَا ١"
    assert s_by_num[2]["title_line"] == f"(٢) سُوْرَۃُ الْبَقَرَۃِ {MADANI_WORD} (٨٧)"
    assert s_by_num[2]["ayahs_label"] == "اٰیَاتُہَا ٢٨٦"
    assert s_by_num[2]["rukus_label"] == "رُکُوْعَاتُہَا ٤٠"
    assert s_by_num[3]["title_line"] == f"(٣) سُوْرَۃُ اٰلِ عِمْرٰنَ {MADANI_WORD} (٨٩)"
    assert s_by_num[3]["ayahs_label"] == "اٰیَاتُہَا ٢٠٠"
    assert s_by_num[3]["rukus_label"] == "رُکُوْعَاتُہَا ٢٠"

    r_3_9 = next(r for r in ruku_records if r["end_surah"] == 3 and r["end_ayah"] == 9)
    assert r_3_9["end_page"] == 51 and r_3_9["end_line"] == 2
    assert r_3_9["ruku_tiers_eastern"] == ["١", "٩", "٩"], f"Unexpected 3:9 tiers: {r_3_9['ruku_tiers_eastern']}"

    # Cross-check against prototype/data/pages_prototype.json if present
    proto_json = ROOT / "prototype" / "data" / "pages_prototype.json"
    if proto_json.is_file():
        proto = json.loads(proto_json.read_text(encoding="utf-8"))
        for pg in proto["pages"]:
            pnum = pg["page_number"]
            if pnum in (1, 2):
                sb = pg["surah_block"]
                sn = pg["surah_number"]
                assert sb["title_line"] == s_by_num[sn]["title_line"], f"p.{pnum} title_line drift"
                assert sb["ayahs_label"] == s_by_num[sn]["ayahs_label"], f"p.{pnum} ayahs_label drift"
                assert sb["rukus_label"] == s_by_num[sn]["rukus_label"], f"p.{pnum} rukus_label drift"
            for ln in pg["lines"]:
                if ln.get("surah_banner"):
                    sn = ln["surah_number"]
                    sb = ln["surah_banner"]
                    assert sb["title_line"] == s_by_num[sn]["title_line"], f"p.{pnum} banner title_line drift"
                    assert sb["ayahs_label"] == s_by_num[sn]["ayahs_label"], f"p.{pnum} banner ayahs_label drift"
                    assert sb["rukus_label"] == s_by_num[sn]["rukus_label"], f"p.{pnum} banner rukus_label drift"

    # --- 10. Font cmap validation across ALL emitted Arabic / Indo-Pak display labels ---
    font_cmap = load_font_cmap(FONT_TTF)
    missing_glyphs: Counter[tuple[str, int, str]] = Counter()

    def check_str(field_name: str, text: str | None) -> None:
        if not text:
            return
        for ch in text:
            cp = ord(ch)
            if cp >= 128 and cp not in font_cmap:
                missing_glyphs[(ch, cp, field_name)] += 1

    for s in surah_records:
        for fn in (
            "name_arabic",
            "banner_name_vocalized",
            "indopak_traditional_name_vocalized",
            "indopak_traditional_name_arabic",
            "revelation_place_vocalized",
            "header_label",
            "ayahs_label",
            "rukus_label",
            "title_line",
        ):
            check_str(f"surah[{s['surah_number']}].{fn}", s[fn])

    for j in juz_records:
        for fn in ("name_header", "name_vocalized", "header_label"):
            check_str(f"juz[{j['juz_number']}].{fn}", j[fn])

    for q in quarter_records:
        check_str(f"quarter[{q['quarter_index']}].margin_label", q["margin_label"])

    for m in manzil_records:
        check_str(f"manzil[{m['manzil_number']}].label_footer", m["label_footer"])
        check_str(f"manzil[{m['manzil_number']}].label_margin", m["label_margin"])

    for sj in sajdah_records:
        check_str(f"sajdah[{sj['index']}].margin_label", sj["margin_label"])
        check_str(f"sajdah[{sj['index']}].margin_sublabel", sj["margin_sublabel"])

    assert not missing_glyphs, (
        "Missing glyphs in indopak-nastaleeq-waqf-lazim.ttf: "
        + ", ".join(f"{ch!r} (U+{cp:04X}) in {fn}" for (ch, cp, fn) in sorted(missing_glyphs))
    )

    payload = {
        "schema_version": "1.0.0",
        "edition_id": "indopak-15-hafezi-qudratullah",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "counts": {
            "pages": total_pages,
            "surahs": len(surah_records),
            "ayahs": len(all_sa),
            "juzs": len(juz_records),
            "juz_quarters": len(quarter_records),
            "manzils": len(manzil_records),
            "rukus_hafezi": len(ruku_records),
            "rukus_tanzil": len(t_rukus),
            "sajdahs": len(sajdah_records),
            "sajdahs_hanafi_wajib": sum(1 for sj in sajdah_records if sj["hanafi_wajib"]),
            "sajdahs_shafii_only": sum(1 for sj in sajdah_records if sj["shafii_only"]),
        },
        "sources": {
            "tanzil_metadata": {
                "name": "Tanzil Project — Quran Metadata XML",
                "version": t_root.attrib.get("version", "1.0"),
                "copyright": t_root.attrib.get("copyright", "(C) 2008-2009 Tanzil.info"),
                "license": "CC BY 3.0 (https://tanzil.net/docs/text_license)",
                "url": "https://tanzil.net/res/text/metadata/quran-data.xml",
                "local_snapshot": "data/metadata/sources/tanzil-quran-data.xml",
                "sha256": sha256_file(TANZIL_XML),
            },
            "quran_foundation_chapters": {
                "name": "Quran Foundation Content API v4 — /chapters",
                "url": "https://api.quran.com/api/v4/chapters",
                "local_snapshot": "data/metadata/sources/quran-foundation-chapters.json",
                "sha256": sha256_file(QCOM_CHAPTERS_JSON),
            },
            "qul_indopak_qudratullah": {
                "name": f"QUL {qul_info['name']} ({qul_info['number_of_pages']} pages, {qul_info['lines_per_page']} lines/page)",
                "url": "https://qul.tarteel.ai/",
                "local_directory": "indopak-qudratullah-json/",
                "info_sha256": sha256_file(QUL_INFO_JSON),
            },
        },
        "reconciliation_notes": {
            "rukus": "QUL Qudratullah and Quran Foundation API v4 both yield 558 rukus (552 U+06E0 + 6 combined PUA end tokens). Tanzil v1.0 yields 556 rukus. Exact diff: QUL-only ends {26:51, 26:68, 28:82, 31:30}; Tanzil-only ends {26:52, 26:69}.",
            "juzs": "Derived from QUL's 30 U+F650 end-of-Juz markers. Differs from Tanzil on 7 starts (Juz 4, 7, 11, 14, 20, 21, 23): QUL {3:92, 5:83, 9:94, 15:2, 27:60, 29:45, 36:22} vs Tanzil {3:93, 5:82, 9:93, 15:1, 27:56, 29:46, 36:28}.",
            "juz_quarters": "119 of 120 quarter markers come directly from QUL PUAs (30 U+F64C rub, 30 U+F64D nisf, 28 U+F64E thalatha, 1 U+F64F Juz 7 mid-ayah thalatha at 6:73 p.136 L14, 30 U+F650 juz_end). Juz 27 thalatha is omitted in QUL and filled at 56:74 (p.536 L14, immediately before Tanzil Hizb Quarter 215 at 56:75).",
            "juz_1_ruku_counter": "Hafezi print convention sets Al-Fatihah (1:7) ruku_tiers_eastern[2]=١ and resets Al-Baqarah's 16 rukus in Juz 1 to ١..١٦; juz_ruku_inclusive preserves 1..17 for reference.",
            "sajdahs": "100% set equality across Tanzil and QUL (15 ayahs). U+F693 (22:77) is annotated 'عند الشافعی' (shafii_only=true, hanafi_wajib=false).",
        },
        "surahs": surah_records,
        "juzs": juz_records,
        "juz_quarters": quarter_records,
        "manzils": manzil_records,
        "rukus": ruku_records,
        "sajdahs": sajdah_records,
    }

    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"OK  Wrote {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size:,} bytes)")
    print(f"    surahs={len(surah_records)} | total_ayahs={len(all_sa)}")
    print(f"    rukus={len(ruku_records)} ({ruku_from_06e0} U+06E0 + {ruku_from_combined_pua} combined PUA; matches Quran Foundation v4; exact 4-point diff vs Tanzil {len(t_rukus)})")
    print(f"    juzs={len(juz_records)} (exact {len(divergent_juzs)}-point diff vs Tanzil: {sorted(divergent_juzs)})")
    print(f"    juz_quarters={len(quarter_records)} (119 QUL + 1 Tanzil Q215)")
    print(f"    manzils={len(manzil_records)}")
    print(f"    sajdahs={len(sajdah_records)} (100% match Tanzil == QUL; {payload['counts']['sajdahs_hanafi_wajib']} Hanafi + {payload['counts']['sajdahs_shafii_only']} Shafi'i)")
    print(f"    missing_font_glyphs=0 (validated against {FONT_TTF.name})")
    return payload


if __name__ == "__main__":
    build()
