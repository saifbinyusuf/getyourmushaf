#!/usr/bin/env python3
"""Patch AlQuran IndoPak by QuranWBW so word-end waqf marks position identically
without requiring a preceding U+0020 space (fixes WebKit/Safari/Apple Books space splitting).

Patches applied (idempotently):
  A. Remove uni0614 from GPOS MarkBase/MarkLig/MarkMark lookups (20, 21, 22, 24).
  B. Narrow GPOS Lookups 7 & 8 (+600/+1200 upward stacking) to backtrack uni06DF only.
  C. Append 4 ChainContextPos (LookupType=8, LookupFlag=1, Format=3) lookups that apply
     Lookups 37-40 (+350 X & downward stacking) directly after any non-uni06DF word glyph.
  D. Zero hmtx['glyph767'] advance width (keeps legacy GSUB ccmp Lookup 8 compatible).
  E. Populate empty parenleft (U+0028) & parenright (U+0029) with crisp calligraphic
     crescent parentheses (adv=510, y=[-70, 1030]) optically matched to U+06F0-06F9.
"""

from __future__ import annotations

from pathlib import Path

from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables

FONTS_DIR = Path(__file__).parent
DEFAULT_TTF = FONTS_DIR / "indopak-nastaleeq-waqf-lazim.ttf"
DEFAULT_WOFF2 = FONTS_DIR / "indopak-nastaleeq-waqf-lazim.woff2"

WAQF_GLYPHS = sorted([
    "uni0610", "uni0614", "uni0615", "uni0617", "uni065A",
    "uni06D6", "uni06D7", "uni06D8", "uni06D9", "uni06DA",
    "uni06DB", "uni06E0", "uni06E3", "uni06E5", "uni06E6",
    "uni06E9", "uni06EA", "uni06EB", "uni06EC",
])

EXCLUDE = set(WAQF_GLYPHS) | {
    "space", "uni06DF",
    "glyph767", "glyph768", "glyph571", "glyph769", "glyph770", "glyph772",
    ".notdef",
}


def _make_cov(glyphs: list[str]) -> otTables.Coverage:
    cov = otTables.Coverage()
    cov.glyphs = list(glyphs)
    return cov


def _make_chain_lookup(
    backtrack_lists: list[list[str]],
    input_lists: list[list[str]],
    pos_records: list[tuple[int, int]],
    flag: int = 1,
) -> otTables.Lookup:
    st = otTables.ChainContextPos()
    st.Format = 3
    st.BacktrackCoverage = [_make_cov(gl) for gl in backtrack_lists]
    st.BacktrackGlyphCount = len(st.BacktrackCoverage)
    st.InputCoverage = [_make_cov(gl) for gl in input_lists]
    st.InputGlyphCount = len(st.InputCoverage)
    st.LookAheadCoverage = []
    st.LookAheadGlyphCount = 0

    recs = []
    for seq_idx, lk_idx in pos_records:
        r = otTables.PosLookupRecord()
        r.SequenceIndex = seq_idx
        r.LookupListIndex = lk_idx
        recs.append(r)
    st.PosLookupRecord = recs
    st.PosCount = len(recs)

    lk = otTables.Lookup()
    lk.LookupType = 8
    lk.LookupFlag = flag
    lk.SubTable = [st]
    lk.SubTableCount = 1
    return lk


def _is_already_patched(gpos) -> bool:
    for lk in gpos.LookupList.Lookup:
        if lk.LookupType != 8 or lk.LookupFlag != 1:
            continue
        for st in lk.SubTable:
            if getattr(st, "Format", None) != 3:
                continue
            if not getattr(st, "InputCoverage", None):
                continue
            recs = getattr(st, "PosLookupRecord", None) or []
            if any(r.LookupListIndex == 37 for r in recs):
                if sorted(st.InputCoverage[0].glyphs) == WAQF_GLYPHS:
                    return True
    return False


def _has_paren_glyphs(tt: TTFont) -> bool:
    glyf = tt["glyf"]
    return (
        "parenleft" in glyf
        and "parenright" in glyf
        and glyf["parenleft"].numberOfContours > 0
        and glyf["parenright"].numberOfContours > 0
    )


def _signed_area(coords) -> float:
    n = len(coords)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x1, y1 = coords[i]
        x2, y2 = coords[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def _build_paren_glyph(mirror: bool = False, advance: int = 510):
    """Build a crisp calligraphic crescent parenthesis in TrueType Y-up coordinates (CW winding)."""
    # Base points for parenleft '(' (belly on the left, tips curving right, y in [-70, 1030], centered at y=480)
    def px(x: float) -> float:
        return (advance - x) if mirror else x

    def draw(pen) -> None:
        pen.moveTo((px(375), 1030))
        pen.curveTo((px(398), 1036), (px(428), 1018), (px(425), 995))
        pen.curveTo((px(265), 865), (px(185), 675), (px(185), 480))
        pen.curveTo((px(185), 285), (px(265), 95), (px(425), -35))
        pen.curveTo((px(428), -58), (px(398), -76), (px(375), -70))
        pen.curveTo((px(185), 75), (px(70), 275), (px(70), 480))
        pen.curveTo((px(70), 685), (px(185), 885), (px(375), 1030))
        pen.closePath()

    tt_pen = TTGlyphPen(None)
    # Mirroring flips winding order; ReverseContourPen keeps parenright strictly CW in TrueType!
    target_pen = ReverseContourPen(tt_pen) if mirror else tt_pen
    c2q = Cu2QuPen(target_pen, max_err=1.0, reverse_direction=False)
    draw(c2q)
    glyph = tt_pen.glyph()
    glyph.recalcBounds(None)
    area = _signed_area(list(glyph.coordinates))
    assert area < 0, f"Expected CW winding (area < 0) for mirror={mirror}, got {area:.1f}"
    return glyph


def _write_woff2(ttf_path: Path, woff2_path: Path) -> None:
    tt_w = TTFont(ttf_path)
    tt_w.flavor = "woff2"
    tt_w.save(woff2_path)


def patch_font_file(ttf_path: Path = DEFAULT_TTF, woff2_path: Path | None = DEFAULT_WOFF2) -> bool:
    """Apply GPOS waqf patch & calligraphic parenthesis patch to ttf_path and regenerate woff2_path.

    Returns True if any patch was applied, False if the font was already fully patched.
    """
    tt = TTFont(ttf_path)
    gpos = tt["GPOS"].table
    need_gpos = not _is_already_patched(gpos)
    need_parens = not _has_paren_glyphs(tt)

    if not need_gpos and not need_parens:
        if woff2_path is not None and (
            not woff2_path.exists()
            or woff2_path.stat().st_mtime < ttf_path.stat().st_mtime
        ):
            _write_woff2(ttf_path, woff2_path)
            print(f"OK   {ttf_path.name}: already patched; regenerated {woff2_path.name}")
        else:
            print(f"SKIP {ttf_path.name}: already patched")
        return False

    summary_parts: list[str] = []

    if need_gpos:
        # Patch A: Remove uni0614 from MarkBase/MarkLig/MarkMark lookups (20, 21, 22, 24)
        removed_0614 = 0
        for idx in (20, 21, 22, 24):
            lk = gpos.LookupList.Lookup[idx]
            for st in lk.SubTable:
                cov_attr = "MarkCoverage" if hasattr(st, "MarkCoverage") else "Mark1Coverage"
                arr_attr = "MarkArray" if hasattr(st, "MarkArray") else "Mark1Array"
                cov = getattr(st, cov_attr)
                arr = getattr(st, arr_attr)
                if "uni0614" in cov.glyphs:
                    pos = cov.glyphs.index("uni0614")
                    cov.glyphs.pop(pos)
                    arr.MarkRecord.pop(pos)
                    arr.MarkCount = len(arr.MarkRecord)
                    removed_0614 += 1

        # Patch B: Narrow Lookups 7 & 8 (+600/+1200 upward stacking) to backtrack uni06DF only
        for lk_idx in (7, 8):
            for st in gpos.LookupList.Lookup[lk_idx].SubTable:
                st.BacktrackCoverage[1].glyphs = ["uni06DF"]

        # Patch C: Append 4 ChainContextPos lookups (flag=1) for space-free word-end waqfs
        word_prev = [g for g in tt.getGlyphOrder() if g not in EXCLUDE]
        new_lks = [
            _make_chain_lookup([word_prev], [WAQF_GLYPHS], [(0, 37)], flag=1),
            _make_chain_lookup([word_prev], [WAQF_GLYPHS, WAQF_GLYPHS], [(0, 38)], flag=1),
            _make_chain_lookup([WAQF_GLYPHS, word_prev], [WAQF_GLYPHS, WAQF_GLYPHS], [(0, 39)], flag=1),
            _make_chain_lookup(
                [WAQF_GLYPHS, WAQF_GLYPHS, WAQF_GLYPHS, word_prev],
                [WAQF_GLYPHS],
                [(0, 40)],
                flag=1,
            ),
        ]
        base_idx = len(gpos.LookupList.Lookup)
        gpos.LookupList.Lookup.extend(new_lks)
        gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
        new_indices = list(range(base_idx, base_idx + len(new_lks)))

        kern_updated = 0
        for fr in gpos.FeatureList.FeatureRecord:
            if fr.FeatureTag == "kern":
                lst = fr.Feature.LookupListIndex
                pos = lst.index(6) + 1 if 6 in lst else len(lst)
                lst[pos:pos] = new_indices
                fr.Feature.LookupCount = len(lst)
                kern_updated += 1

        # Patch D: Zero hmtx['glyph767'] advance width for clean legacy compatibility
        if "glyph767" in tt["hmtx"].metrics:
            tt["hmtx"]["glyph767"] = (0, 0)

        summary_parts.append(
            f"removed uni0614 from {removed_0614} subtables, "
            f"added GPOS lookups {new_indices} across {kern_updated} kern features, "
            f"word_prev={len(word_prev)}"
        )

    if need_parens:
        # Patch E: Populate empty parenleft (U+0028) and parenright (U+0029)
        adv = 510
        gl = _build_paren_glyph(mirror=False, advance=adv)
        gr = _build_paren_glyph(mirror=True, advance=adv)
        tt["glyf"]["parenleft"] = gl
        tt["glyf"]["parenright"] = gr
        tt["hmtx"]["parenleft"] = (adv, int(gl.xMin))
        tt["hmtx"]["parenright"] = (adv, int(gr.xMin))
        summary_parts.append(
            f"patched parenleft/parenright (adv={adv}, lsb={gl.xMin}/{gr.xMin}, y=[{gl.yMin},{gl.yMax}])"
        )

    tt.save(ttf_path)

    if woff2_path is not None:
        _write_woff2(ttf_path, woff2_path)

    print(
        f"OK   Patched {ttf_path.name}"
        + (f" + {woff2_path.name}" if woff2_path is not None else "")
        + " (" + "; ".join(summary_parts) + ")"
    )
    return True


def main() -> None:
    patch_font_file(DEFAULT_TTF, DEFAULT_WOFF2)


if __name__ == "__main__":
    main()
