#!/usr/bin/env python3
"""Download vetted Indo-Pak Unicode fonts and verify they are valid font binaries."""

import hashlib
import urllib.request
from pathlib import Path

FONTS_DIR = Path(__file__).parent

FONT_SOURCES = [
    (
        "indopak-nastaleeq-waqf-lazim.ttf",
        [
            "https://verses.quran.foundation/fonts/quran/hafs/nastaleeq/indopak/indopak-nastaleeq-waqf-lazim-v4.2.1.ttf",
        ],
    ),
    (
        "indopak-nastaleeq-waqf-lazim.woff2",
        [
            "https://verses.quran.foundation/fonts/quran/hafs/nastaleeq/indopak/indopak-nastaleeq-waqf-lazim-v4.2.1.woff2",
        ],
    ),
    (
        "noorehuda.ttf",
        [
            "https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@1/fonts/noorehuda-org.ttf",
            "https://github.com/GlobalQuran/mushaf/raw/master/mushaf/noorehuda.ttf",
        ],
    ),
    (
        "pdms-saleem.ttf",
        [
            "https://raw.githubusercontent.com/fawazahmed0/quran-api/1/fonts/pdms-saleem-quran-org.ttf",
            "https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@1/fonts/pdms-saleem-quran-org.ttf",
        ],
    ),
    (
        "al-qalam-quran-majeed.ttf",
        [
            "https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@1/fonts/al-qalam-quran-majeed-org.ttf",
            "https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@1/fonts/al-qalam-quran-majeed-1-org.ttf",
        ],
    ),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 UnicodeMushafPrototype/0.1",
}


def is_valid_font(data: bytes, ext: str) -> tuple[bool, str]:
    if len(data) < 10_000:
        return False, f"too small ({len(data)} bytes)"
    magic = data[:4]
    if ext == ".woff2":
        if magic == b"wOF2":
            return True, "WOFF2"
        return False, f"bad magic {magic!r}"
    if magic in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
        return True, f"SFNT({magic!r})"
    return False, f"bad magic {magic!r}"


def main() -> None:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    for filename, urls in FONT_SOURCES:
        out = FONTS_DIR / filename
        ok = False
        for url in urls:
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                valid, info = is_valid_font(data, out.suffix.lower())
                if valid:
                    out.write_bytes(data)
                    sha = hashlib.sha256(data).hexdigest()[:12]
                    print(f"OK   {filename:38s} {len(data)/1024:7.1f} KB  {info:16s} sha={sha}  <- {url}")
                    ok = True
                    break
                else:
                    print(f"SKIP {filename:38s} invalid: {info} <- {url}")
            except Exception as e:
                print(f"ERR  {filename:38s} {e} <- {url}")
        if not ok:
            print(f"FAIL {filename}")


if __name__ == "__main__":
    main()
