#!/usr/bin/env python3
"""Fetch verbatim Indo-Pak 15-line (mushaf=6) data for pages 1-3 from Quran.com API v4."""

import json
import sys
import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).parent / "raw"
OUT_PATH = Path(__file__).parent / "pages_1_3.json"

API_TEMPLATE = (
    "https://api.quran.com/api/v4/verses/by_page/{page}"
    "?words=true&mushaf=6"
    "&word_fields=text_indopak_nastaleeq,text_indopak,line_number,page_number,location,char_type_name"
)

HEADERS = {
    "User-Agent": "UnicodeMushafPrototype/0.1 (+https://github.com/local)",
    "Accept": "application/json",
}


def fetch_page(page_num: int) -> dict:
    url = API_TEMPLATE.format(page=page_num)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"page_{page_num}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return data


def summarize_page(page_num: int, data: dict) -> None:
    verses = data.get("verses", [])
    print(f"\n=== PAGE {page_num} ({len(verses)} verses) ===")
    lines: dict[int, list[dict]] = {}
    for v in verses:
        for w in v.get("words", []):
            ln = w.get("line_number")
            lines.setdefault(ln, []).append(w)
    for ln in sorted(lines.keys(), key=lambda x: (x is None, x or 0)):
        ws = lines[ln]
        txt = " ".join(
            (w.get("text_indopak_nastaleeq") or w.get("text_indopak") or w.get("text") or "")
            for w in ws
        )
        locs = [w.get("location", "?") for w in ws]
        types = sorted(set(w.get("char_type_name", "?") for w in ws))
        print(f"  L{ln:02d} ({len(ws)} tok, {locs[0]}..{locs[-1]}, types={types}): {txt}")


def main() -> int:
    for p in (1, 2, 3):
        data = fetch_page(p)
        summarize_page(p, data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
