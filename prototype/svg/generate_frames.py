#!/usr/bin/env python3
"""Generate modular 9-slice SVG border packs and ornaments for the Hafezi Mushaf prototype.

All SVGs use semantic color tokens:
  - Ink:        #111111  (replaceable at runtime/build for Sepia/Dark themes)
  - Paper/Cut:  #FFFFFF  (background cutouts inside dark arabesque bands)

Seam Contract (for exact zero-gap, zero-overlap 9-slice assembly):
  - corner.svg : Top-Left orientation (outer edges at x=0 and y=0; inner corner at x=S, y=S)
                 Strictly symmetric across diagonal x=y so a single file rotates 0/90/180/270 deg.
  - edge-h.svg : Top edge orientation (outer edge at y=0; inner edge at y=S).
                 Periodic left-to-right; x=0 joins x=S cleanly. Rotated 180 deg for bottom edge.
  - edge-v.svg : Left edge orientation (outer edge at x=0; inner edge at x=S).
                 Exact transpose/reflection of edge-h.svg (or matched seam profile). Rotated 180 deg for right edge.
"""

from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).parent
INK = "#111111"
PAPER = "#FFFFFF"


def svg_wrap(
    size: int,
    body: str,
    width: int | None = None,
    height: int | None = None,
    stretch: bool = False,
) -> str:
    w = width or size
    h = height or size
    par = ' preserveAspectRatio="none"' if stretch else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w}" height="{h}"{par} shape-rendering="geometricPrecision">\n'
        f"{body}\n"
        f"</svg>\n"
    )


def rosette_paths(cx: float, cy: float, r_outer: float, r_inner: float, petals: int = 8, fill: str = PAPER, center_fill: str = INK, center_r: float = 0.0) -> str:
    parts: list[str] = []
    # Scalloped multi-petal silhouette
    d_cmds: list[str] = []
    for i in range(petals):
        a0 = (2 * math.pi * i) / petals
        a_mid = a0 + math.pi / petals
        a1 = (2 * math.pi * (i + 1)) / petals
        x0 = cx + r_inner * math.cos(a0)
        y0 = cy + r_inner * math.sin(a0)
        # Control points pull outward into pointed floral petal
        cp1x = cx + r_outer * 1.16 * math.cos(a0 + (math.pi / petals) * 0.45)
        cp1y = cy + r_outer * 1.16 * math.sin(a0 + (math.pi / petals) * 0.45)
        xm = cx + r_outer * math.cos(a_mid)
        ym = cy + r_outer * math.sin(a_mid)
        cp2x = cx + r_outer * 1.16 * math.cos(a1 - (math.pi / petals) * 0.45)
        cp2y = cy + r_outer * 1.16 * math.sin(a1 - (math.pi / petals) * 0.45)
        x1 = cx + r_inner * math.cos(a1)
        y1 = cy + r_inner * math.sin(a1)
        if i == 0:
            d_cmds.append(f"M {x0:.2f} {y0:.2f}")
        d_cmds.append(
            f"Q {cp1x:.2f} {cp1y:.2f} {xm:.2f} {ym:.2f} "
            f"Q {cp2x:.2f} {cp2y:.2f} {x1:.2f} {y1:.2f}"
        )
    d_cmds.append("Z")
    parts.append(f'<path d="{" ".join(d_cmds)}" fill="{fill}"/>')
    if center_r > 0:
        parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{center_r:.2f}" fill="{center_fill}"/>')
        parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{center_r * 0.42:.2f}" fill="{fill}"/>')
    return "\n  ".join(parts)


def pointed_petal(cx: float, cy: float, length: float, width: float, angle_deg: float, fill: str = PAPER) -> str:
    # Local petal points toward -Y from base (0,0) to tip (0,-length)
    d = (
        f"M 0 0 "
        f"C {width:.2f} {-length * 0.30:.2f}, {width * 0.72:.2f} {-length * 0.78:.2f}, 0 {-length:.2f} "
        f"C {-width * 0.72:.2f} {-length * 0.78:.2f}, {-width:.2f} {-length * 0.30:.2f}, 0 0 Z"
    )
    return f'<path d="{d}" fill="{fill}" transform="translate({cx:.2f},{cy:.2f}) rotate({angle_deg:.2f})"/>'


def trefoil_finial(cx: float, cy: float, scale: float, angle_deg: float, fill: str = INK) -> str:
    # Symmetrical outer scalloped trefoil crest pointing toward -Y
    d = (
        f"M -8.2 0 "
        f"C -7.2 -3.2, -4.4 -3.8, -3.1 -2.2 "
        f"C -3.9 -5.5, -1.8 -8.2, 0 -9.4 "
        f"C 1.8 -8.2, 3.9 -5.5, 3.1 -2.2 "
        f"C 4.4 -3.8, 7.2 -3.2, 8.2 0 Z"
    )
    return (
        f'<path d="{d}" fill="{fill}" '
        f'transform="translate({cx:.2f},{cy:.2f}) rotate({angle_deg:.2f}) scale({scale:.3f})"/>'
    )


def arabesque_tile_content() -> str:
    """One 80x80 horizontal top-edge arabesque band tile (outer edge at y=0, inner at y=80)."""
    # Exact band Y geometry (shared with corner.svg):
    #   Outer trefoil fringe:   y = 1.5 .. 11.5
    #   Outer rail 1:           y = 11.5 .. 13.8 (h=2.3)
    #   Gap:                    y = 13.8 .. 15.6
    #   Main dark arabesque:    y = 15.6 .. 64.4 (h=48.8, center y=40.0)
    #   Gap:                    y = 64.4 .. 66.2
    #   Inner rail 1:           y = 66.2 .. 68.4 (h=2.2)
    #   Gap:                    y = 68.4 .. 70.6
    #   Inner bead/scallop:     y = 70.6 .. 74.6
    #   Inner hairline:         y = 76.6 .. 77.6 (h=1.0)
    parts: list[str] = []

    # Outer scalloped trefoil fringe (4 crests per 80u tile, centered at x=10,30,50,70)
    for tx in (10, 30, 50, 70):
        parts.append(trefoil_finial(tx, 11.8, 1.08, 0, INK))
        parts.append(f'<circle cx="{tx:.2f}" cy="9.0" r="1.35" fill="{PAPER}"/>')
    # Tiny interstitial pearls at x=0,20,40,60,80 for seamless join
    for px in (0, 20, 40, 60, 80):
        parts.append(f'<circle cx="{px:.2f}" cy="9.6" r="1.5" fill="{INK}"/>')

    # Outer framing rail
    parts.append(f'<rect x="0" y="11.5" width="80" height="2.3" fill="{INK}"/>')

    # Main bold dark arabesque ground
    parts.append(f'<rect x="0" y="15.6" width="80" height="48.8" fill="{INK}"/>')

    # Delicate undulating white border ribbon top & bottom of main band (meets y=19.8 / 60.2 at x=0,80)
    parts.append(
        f'<path d="M 0 20.0 C 10 16.4, 15 23.0, 20 20.0 C 25 17.0, 30 23.6, 40 20.0 '
        f'C 50 16.4, 55 23.0, 60 20.0 C 65 17.0, 70 23.6, 80 20.0" '
        f'fill="none" stroke="{PAPER}" stroke-width="1.35" stroke-linecap="round"/>'
    )
    parts.append(
        f'<path d="M 0 60.0 C 10 63.6, 15 57.0, 20 60.0 C 25 63.0, 30 56.4, 40 60.0 '
        f'C 50 63.6, 55 57.0, 60 60.0 C 65 63.0, 70 56.4, 80 60.0" '
        f'fill="none" stroke="{PAPER}" stroke-width="1.35" stroke-linecap="round"/>'
    )

    # Interlaced double arabesque S-scroll vine (strictly periodic at x=0, 40, 80 with cy=40)
    parts.append(
        f'<path d="M 0 40.0 C 10 21.0, 30 21.0, 40 40.0 C 50 59.0, 70 59.0, 80 40.0" '
        f'fill="none" stroke="{PAPER}" stroke-width="2.1"/>'
    )
    parts.append(
        f'<path d="M 0 40.0 C 10 59.0, 30 59.0, 40 40.0 C 50 21.0, 70 21.0, 80 40.0" '
        f'fill="none" stroke="{PAPER}" stroke-width="2.1"/>'
    )

    # Secondary inner dark counter-vine to create authentic carved depth
    parts.append(
        f'<path d="M 0 40.0 C 10 25.5, 30 25.5, 40 40.0 C 50 54.5, 70 54.5, 80 40.0" '
        f'fill="none" stroke="{INK}" stroke-width="1.05"/>'
    )
    parts.append(
        f'<path d="M 0 40.0 C 10 54.5, 30 54.5, 40 40.0 C 50 25.5, 70 25.5, 80 40.0" '
        f'fill="none" stroke="{INK}" stroke-width="1.05"/>'
    )

    # Central diamond-cartouche floral rosette at (20, 40) and (60, 40)
    for cx in (20, 60):
        # Outer white scalloped halo
        parts.append(rosette_paths(cx, 40.0, 12.6, 8.2, petals=8, fill=PAPER, center_fill=INK, center_r=5.2))
        # Dark ring detail
        parts.append(f'<circle cx="{cx}" cy="40" r="8.0" fill="none" stroke="{INK}" stroke-width="0.9"/>')
        parts.append(rosette_paths(cx, 40.0, 7.2, 4.0, petals=8, fill=PAPER, center_fill=INK, center_r=2.5))
        # Top and bottom lotus buds nestled in vine arches
        parts.append(pointed_petal(cx, 25.4, 6.2, 3.0, 0, PAPER))
        parts.append(pointed_petal(cx, 54.6, 6.2, 3.0, 180, PAPER))
        parts.append(pointed_petal(cx - 10.6, 26.2, 5.4, 2.2, -48, PAPER))
        parts.append(pointed_petal(cx + 10.6, 26.2, 5.4, 2.2, 48, PAPER))
        parts.append(pointed_petal(cx - 10.6, 53.8, 5.4, 2.2, -132, PAPER))
        parts.append(pointed_petal(cx + 10.6, 53.8, 5.4, 2.2, 132, PAPER))

    # Seam-straddling quatrefoil rosettes centered at x=0, x=40, x=80 (clipped cleanly at viewBox!)
    for cx in (0, 40, 80):
        parts.append(rosette_paths(cx, 40.0, 9.8, 5.8, petals=8, fill=PAPER, center_fill=INK, center_r=3.6))
        parts.append(pointed_petal(cx, 29.0, 8.6, 3.4, 0, PAPER))
        parts.append(pointed_petal(cx, 51.0, 8.6, 3.4, 180, PAPER))
        parts.append(f'<circle cx="{cx}" cy="24.2" r="1.4" fill="{INK}"/>')
        parts.append(f'<circle cx="{cx}" cy="55.8" r="1.4" fill="{INK}"/>')

    # Delicate spandrel accent dots
    for dx in (10, 30, 50, 70):
        parts.append(f'<circle cx="{dx}" cy="20.4" r="1.1" fill="{PAPER}"/>')
        parts.append(f'<circle cx="{dx}" cy="59.6" r="1.1" fill="{PAPER}"/>')

    # Inner solid rail + subtle dashed diamond/bead trim + inner hairline
    parts.append(f'<rect x="0" y="66.2" width="80" height="2.2" fill="{INK}"/>')
    for bx in range(4, 80, 8):
        parts.append(
            f'<path d="M {bx - 2.2} 72.4 L {bx} 70.6 L {bx + 2.2} 72.4 L {bx} 74.2 Z" fill="{INK}"/>'
        )
    parts.append(f'<rect x="0" y="76.6" width="80" height="1.0" fill="{INK}"/>')

    return "\n  ".join(parts)


def generate_classic_opening() -> None:
    out = ROOT / "frames" / "classic-opening"
    out.mkdir(parents=True, exist_ok=True)

    edge_h_body = (
        f'<defs><clipPath id="clip80"><rect x="0" y="0" width="80" height="80"/></clipPath></defs>\n'
        f'<g clip-path="url(#clip80)">\n  {arabesque_tile_content()}\n</g>'
    )
    (out / "edge-h.svg").write_text(svg_wrap(80, edge_h_body, stretch=True), encoding="utf-8")

    # Left vertical edge: exact diagonal transpose (x,y)->(y,x) so corner x=y meets identically
    edge_v_body = (
        f'<defs><clipPath id="clip80v"><rect x="0" y="0" width="80" height="80"/></clipPath></defs>\n'
        f'<g clip-path="url(#clip80v)" transform="matrix(0 1 1 0 0 0)">\n  {arabesque_tile_content()}\n</g>'
    )
    (out / "edge-v.svg").write_text(svg_wrap(80, edge_v_body, stretch=True), encoding="utf-8")

    # Corner (Top-Left, strictly symmetric across diagonal x=y):
    # First lay down the exact top horizontal arm and exact left vertical arm so rails/bands join seamlessly,
    # then overlay the grand corner floral cartouche inside [15.6..64.4]^2 and diagonal corner finial.
    corner_parts: list[str] = []

    # Outer corner trefoil ornament at diagonal (11.5, 11.5) pointing NW (-45 deg)
    corner_parts.append(trefoil_finial(11.6, 11.6, 1.38, -45, INK))
    corner_parts.append(f'<circle cx="9.6" cy="9.6" r="1.5" fill="{PAPER}"/>')
    # Side outer finials matching x=0 / y=0 interstitial pearls at edge-h/edge-v seam
    for pos in (30, 50, 70):
        corner_parts.append(trefoil_finial(pos, 11.8, 1.08, 0, INK))
        corner_parts.append(f'<circle cx="{pos}" cy="9.0" r="1.35" fill="{PAPER}"/>')
        corner_parts.append(trefoil_finial(11.8, pos, 1.08, -90, INK))
        corner_parts.append(f'<circle cx="9.0" cy="{pos}" r="1.35" fill="{PAPER}"/>')
    for pos in (20, 40, 60, 80):
        corner_parts.append(f'<circle cx="{pos}" cy="9.6" r="1.5" fill="{INK}"/>')
        corner_parts.append(f'<circle cx="9.6" cy="{pos}" r="1.5" fill="{INK}"/>')

    # Outer solid rails meeting seamlessly at (11.5, 11.5)
    corner_parts.append(f'<rect x="11.5" y="11.5" width="68.5" height="2.3" fill="{INK}"/>')
    corner_parts.append(f'<rect x="11.5" y="11.5" width="2.3" height="68.5" fill="{INK}"/>')

    # Main L-shaped dark arabesque ground
    corner_parts.append(f'<rect x="15.6" y="15.6" width="64.4" height="48.8" fill="{INK}"/>')
    corner_parts.append(f'<rect x="15.6" y="15.6" width="48.8" height="64.4" fill="{INK}"/>')

    # Inner framing rails meeting neatly at (66.2, 66.2)
    corner_parts.append(f'<rect x="66.2" y="66.2" width="13.8" height="2.2" fill="{INK}"/>')
    corner_parts.append(f'<rect x="66.2" y="66.2" width="2.2" height="13.8" fill="{INK}"/>')

    # Subtle inner diagonal flower nestled at inner corner (72.5, 72.5)
    corner_parts.append(f'<path d="M 70.6 72.4 L 72.8 70.2 L 75.0 72.4 L 72.8 74.6 Z" fill="{INK}"/>')
    corner_parts.append(f'<rect x="76.6" y="76.6" width="3.4" height="1.0" fill="{INK}"/>')
    corner_parts.append(f'<rect x="76.6" y="76.6" width="1.0" height="3.4" fill="{INK}"/>')

    # Seam-continuation strokes matching edge-h at x=80 and edge-v at y=80
    corner_parts.append(
        f'<path d="M 60 20.0 C 65 17.0, 70 23.6, 80 20.0" fill="none" stroke="{PAPER}" stroke-width="1.35"/>'
    )
    corner_parts.append(
        f'<path d="M 60 60.0 C 65 63.0, 70 56.4, 80 60.0" fill="none" stroke="{PAPER}" stroke-width="1.35"/>'
    )
    corner_parts.append(
        f'<path d="M 20.0 60 C 17.0 65, 23.6 70, 20.0 80" fill="none" stroke="{PAPER}" stroke-width="1.35"/>'
    )
    corner_parts.append(
        f'<path d="M 60.0 60 C 63.0 65, 56.4 70, 60.0 80" fill="none" stroke="{PAPER}" stroke-width="1.35"/>'
    )

    # Half-rosettes right at the seams (x=80, y=40) and (x=40, y=80) to mirror edge-h/edge-v x=0 rosettes
    corner_parts.append(rosette_paths(80.0, 40.0, 9.8, 5.8, petals=8, fill=PAPER, center_fill=INK, center_r=3.6))
    corner_parts.append(pointed_petal(80.0, 29.0, 8.6, 3.4, 0, PAPER))
    corner_parts.append(pointed_petal(80.0, 51.0, 8.6, 3.4, 180, PAPER))
    corner_parts.append(rosette_paths(40.0, 80.0, 9.8, 5.8, petals=8, fill=PAPER, center_fill=INK, center_r=3.6))
    corner_parts.append(pointed_petal(29.0, 80.0, 8.6, 3.4, -90, PAPER))
    corner_parts.append(pointed_petal(51.0, 80.0, 8.6, 3.4, 90, PAPER))

    # Sweeping connecting vine arcs from grand corner medallion to seam rosettes
    corner_parts.append(
        f'<path d="M 55 30 C 62 24, 72 28, 80 40" fill="none" stroke="{PAPER}" stroke-width="2.0"/>'
    )
    corner_parts.append(
        f'<path d="M 55 50 C 62 56, 72 52, 80 40" fill="none" stroke="{PAPER}" stroke-width="2.0"/>'
    )
    corner_parts.append(
        f'<path d="M 30 55 C 24 62, 28 72, 40 80" fill="none" stroke="{PAPER}" stroke-width="2.0"/>'
    )
    corner_parts.append(
        f'<path d="M 50 55 C 56 62, 52 72, 40 80" fill="none" stroke="{PAPER}" stroke-width="2.0"/>'
    )

    # Grand ornate corner arabesque medallion centered at (40, 40)
    corner_parts.append(f'<circle cx="40" cy="40" r="20.6" fill="{INK}" stroke="{PAPER}" stroke-width="1.35"/>')
    corner_parts.append(rosette_paths(40.0, 40.0, 18.6, 12.0, petals=12, fill=PAPER, center_fill=INK, center_r=9.6))
    corner_parts.append(rosette_paths(40.0, 40.0, 8.8, 5.2, petals=8, fill=PAPER, center_fill=INK, center_r=3.4))

    # 4 corner accent buds inside the dark L-corner
    corner_parts.append(pointed_petal(24.0, 24.0, 8.5, 3.3, -45, PAPER))
    corner_parts.append(pointed_petal(56.0, 24.0, 8.5, 3.3, 45, PAPER))
    corner_parts.append(pointed_petal(24.0, 56.0, 8.5, 3.3, -135, PAPER))
    corner_parts.append(pointed_petal(56.0, 56.0, 8.5, 3.3, 135, PAPER))

    corner_body = (
        f'<defs><clipPath id="clip80c"><rect x="0" y="0" width="80" height="80"/></clipPath></defs>\n'
        f'<g clip-path="url(#clip80c)">\n  ' + "\n  ".join(corner_parts) + "\n</g>"
    )
    (out / "corner.svg").write_text(svg_wrap(80, corner_body, stretch=True), encoding="utf-8")


def generate_classic_body() -> None:
    """Faithful modular 9-slice emulation of Page 3's crisp double-ruled scrolled border (40x40)."""
    out = ROOT / "frames" / "classic-body"
    out.mkdir(parents=True, exist_ok=True)

    # Exact seam coordinates from outer edge (0) to inner edge (40):
    #   Outer decorative wave/scroll band:  4.0 .. 18.5
    #   Outer solid hairline rail:          19.5 .. 21.0 (h=1.5)
    #   White channel:                      21.0 .. 24.2
    #   Main bold solid inner border:       24.2 .. 28.4 (h=4.2)  [wait — thinner & crisper looks like print!]
    # Let's refine to match Page 3's elegant weight:
    #   Outer scrolled vine:    5.0 .. 20.5
    #   Outer hairline frame:   21.6 .. 22.9 (1.3u)
    #   Inner bold frame:       26.6 .. 29.8 (3.2u)  <-- bold crisp line hugging text rules!
    #   White margin inside:    29.8 .. 40.0 (horizontal verse rules meet x=29.8 on left/right!)

    def body_scroll_edge_h() -> str:
        # Seamless 40u horizontal scalloped vine (matches Page 3 top/bottom repeating petal-crests)
        p: list[str] = []
        # Two delicate wave-arches per 40u tile (peak at x=10,30; valley/scroll meets x=0,20,40 at y=19.8)
        p.append(
            f'<path d="M 0 18.2 C 3.5 10.5, 6.5 7.5, 10 7.5 C 13.5 7.5, 16.5 10.5, 20 18.2 '
            f'C 23.5 10.5, 26.5 7.5, 30 7.5 C 33.5 7.5, 36.5 10.5, 40 18.2" '
            f'fill="none" stroke="{INK}" stroke-width="1.65" stroke-linecap="round"/>'
        )
        # Curled leaf buds inside each arch (mirroring Page 3's ink-dipped floral scallop)
        for cx in (10, 30):
            p.append(
                f'<path d="M {cx} 7.6 C {cx - 2.6} 11.5, {cx - 2.0} 16.5, {cx} 19.6 '
                f'C {cx + 2.0} 16.5, {cx + 2.6} 11.5, {cx} 7.6 Z" fill="{INK}"/>'
            )
            p.append(f'<circle cx="{cx}" cy="13.8" r="1.45" fill="{PAPER}"/>')
            # Tiny outer tip dot
            p.append(f'<circle cx="{cx}" cy="4.4" r="1.3" fill="{INK}"/>')
            # Flanking curled tendrils
            p.append(
                f'<path d="M {cx - 5.2} 17.6 C {cx - 5.6} 14.0, {cx - 3.6} 13.0, {cx - 3.2} 15.0" '
                f'fill="none" stroke="{INK}" stroke-width="1.15" stroke-linecap="round"/>'
            )
            p.append(
                f'<path d="M {cx + 5.2} 17.6 C {cx + 5.6} 14.0, {cx + 3.6} 13.0, {cx + 3.2} 15.0" '
                f'fill="none" stroke="{INK}" stroke-width="1.15" stroke-linecap="round"/>'
            )
        # Seam bridge trefoil dot at x=0, 20, 40
        for sx in (0, 20, 40):
            p.append(f'<circle cx="{sx}" cy="17.2" r="2.2" fill="{INK}"/>')
            p.append(f'<circle cx="{sx}" cy="17.2" r="0.85" fill="{PAPER}"/>')

        # Crisp double solid frame lines (outer thin + inner bold)
        p.append(f'<rect x="0" y="21.6" width="40" height="1.3" fill="{INK}"/>')
        p.append(f'<rect x="0" y="26.4" width="40" height="3.0" fill="{INK}"/>')
        # Subtle delicate hairline right on inside edge like classic lithography
        p.append(f'<rect x="0" y="31.2" width="40" height="0.7" fill="{INK}"/>')
        return "\n  ".join(p)

    edge_h_body = (
        f'<defs><clipPath id="bh"><rect x="0" y="0" width="40" height="40"/></clipPath></defs>\n'
        f'<g clip-path="url(#bh)">\n  {body_scroll_edge_h()}\n</g>'
    )
    (out / "edge-h.svg").write_text(svg_wrap(40, edge_h_body, stretch=True), encoding="utf-8")

    # Left vertical rail: exact transpose of horizontal rail for seamless corner joining
    edge_v_body = (
        f'<defs><clipPath id="bv"><rect x="0" y="0" width="40" height="40"/></clipPath></defs>\n'
        f'<g clip-path="url(#bv)" transform="matrix(0 1 1 0 0 0)">\n  {body_scroll_edge_h()}\n</g>'
    )
    (out / "edge-v.svg").write_text(svg_wrap(40, edge_v_body, stretch=True), encoding="utf-8")

    # Top-left corner cartouche (strictly diagonal symmetric, matching Page 3's graceful scroll bracket)
    c: list[str] = []
    # Diagonal outer ornate corner crest fanning outward toward NW
    c.append(
        f'<path d="M 18.2 40 C 10.5 34, 8 28, 12.2 21.5 '
        f'C 6.5 18.5, 4.5 11.5, 6.2 6.2 '
        f'C 11.5 4.5, 18.5 6.5, 21.5 12.2 '
        f'C 28 8, 34 10.5, 40 18.2" '
        f'fill="none" stroke="{INK}" stroke-width="1.65" stroke-linecap="round"/>'
    )
    # Bold lotus corner medallion tucked in NW corner
    c.append(
        f'<path d="M 7.2 7.2 C 14.0 8.2, 18.8 12.2, 19.6 19.6 '
        f'C 12.2 18.8, 8.2 14.0, 7.2 7.2 Z" fill="{INK}"/>'
    )
    c.append(f'<circle cx="13.8" cy="13.8" r="2.2" fill="{PAPER}"/>')
    c.append(f'<circle cx="13.8" cy="13.8" r="0.95" fill="{INK}"/>')
    # Corner tip pearl
    c.append(f'<circle cx="4.2" cy="4.2" r="1.45" fill="{INK}"/>')

    # Side seam-bridge dots matching edge-h at x=40 and edge-v at y=40
    c.append(f'<circle cx="40" cy="17.2" r="2.2" fill="{INK}"/>')
    c.append(f'<circle cx="40" cy="17.2" r="0.85" fill="{PAPER}"/>')
    c.append(f'<circle cx="17.2" cy="40" r="2.2" fill="{INK}"/>')
    c.append(f'<circle cx="17.2" cy="40" r="0.85" fill="{PAPER}"/>')

    # Side leaf buds near corner
    c.append(pointed_petal(28.5, 18.4, 9.6, 3.0, 12, INK))
    c.append(f'<circle cx="29.4" cy="14.2" r="1.1" fill="{PAPER}"/>')
    c.append(pointed_petal(18.4, 28.5, 9.6, 3.0, -102, INK))
    c.append(f'<circle cx="14.2" cy="29.4" r="1.1" fill="{PAPER}"/>')

    # Outer hairline frame corner (strictly rounded sweep joining (21.6,40) and (40,21.6))
    c.append(
        f'<path d="M 22.25 40 L 22.25 26.8 Q 22.25 22.25 26.8 22.25 L 40 22.25" '
        f'fill="none" stroke="{INK}" stroke-width="1.3"/>'
    )
    # Main bold inner border corner (joining y=26.4..29.4 -> center 27.9)
    c.append(
        f'<path d="M 27.9 40 L 27.9 30.8 Q 27.9 27.9 30.8 27.9 L 40 27.9" '
        f'fill="none" stroke="{INK}" stroke-width="3.0"/>'
    )
    # Inner fine hairline corner (center 31.55)
    c.append(
        f'<path d="M 31.55 40 L 31.55 32.8 Q 31.55 31.55 32.8 31.55 L 40 31.55" '
        f'fill="none" stroke="{INK}" stroke-width="0.7"/>'
    )

    corner_body = (
        f'<defs><clipPath id="bc"><rect x="0" y="0" width="40" height="40"/></clipPath></defs>\n'
        f'<g clip-path="url(#bc)">\n  ' + "\n  ".join(c) + "\n</g>"
    )
    (out / "corner.svg").write_text(svg_wrap(40, corner_body, stretch=True), encoding="utf-8")


def generate_modern_islamic() -> None:
    """Clean contemporary geometric Islamic ribbon 9-slice frame (40x40)."""
    out = ROOT / "frames" / "modern-islamic"
    out.mkdir(parents=True, exist_ok=True)

    # Seam coordinates (outer edge at y=0, inner at y=40):
    #   Outer hairline:   y = 9.0 (1.0u)
    #   Geometric band:   y = 12.0 .. 25.0 (center y=18.5, height=13.0)
    #   Inner double:     y = 28.0 (1.4u) and y = 31.4 (0.75u)
    def geo_edge_h() -> str:
        p: list[str] = []
        p.append(f'<rect x="0" y="8.8" width="40" height="1.1" fill="{INK}"/>')
        p.append(f'<rect x="0" y="12.2" width="40" height="12.6" fill="none" stroke="{INK}" stroke-width="1.0"/>')
        # Repeating interlocking geometric diamond-and-octagram strapwork (periodic every 20u)
        for ox in (0, 20):
            # Intersecting diagonal chevron band
            p.append(
                f'<path d="M {ox} 18.5 L {ox + 5} 13.5 L {ox + 15} 13.5 L {ox + 20} 18.5 '
                f'L {ox + 15} 23.5 L {ox + 5} 23.5 Z" '
                f'fill="none" stroke="{INK}" stroke-width="1.15" stroke-linejoin="miter"/>'
            )
            # Inner crisp diamond accent
            p.append(
                f'<path d="M {ox + 6.5} 18.5 L {ox + 10} 15.0 L {ox + 13.5} 18.5 L {ox + 10} 22.0 Z" '
                f'fill="{INK}"/>'
            )
            p.append(f'<circle cx="{ox + 10}" cy="18.5" r="1.35" fill="{PAPER}"/>')
            # Bridge dot at x=ox
            p.append(f'<circle cx="{ox}" cy="18.5" r="1.4" fill="{INK}"/>')
        p.append(f'<rect x="0" y="27.6" width="40" height="1.4" fill="{INK}"/>')
        p.append(f'<rect x="0" y="31.2" width="40" height="0.75" fill="{INK}"/>')
        return "\n  ".join(p)

    edge_h_body = (
        f'<defs><clipPath id="mh"><rect x="0" y="0" width="40" height="40"/></clipPath></defs>\n'
        f'<g clip-path="url(#mh)">\n  {geo_edge_h()}\n</g>'
    )
    (out / "edge-h.svg").write_text(svg_wrap(40, edge_h_body, stretch=True), encoding="utf-8")

    edge_v_body = (
        f'<defs><clipPath id="mv"><rect x="0" y="0" width="40" height="40"/></clipPath></defs>\n'
        f'<g clip-path="url(#mv)" transform="matrix(0 1 1 0 0 0)">\n  {geo_edge_h()}\n</g>'
    )
    (out / "edge-v.svg").write_text(svg_wrap(40, edge_v_body, stretch=True), encoding="utf-8")

    # Corner with crisp Rub el Hizb (8-point Islamic star) medallion centered at (18.5, 18.5)
    c: list[str] = []
    # L-shaped outer hairline
    c.append(f'<path d="M 9.35 40 L 9.35 9.35 L 40 9.35" fill="none" stroke="{INK}" stroke-width="1.1"/>')
    # L-shaped geometric channel
    c.append(f'<rect x="12.2" y="12.2" width="27.8" height="12.6" fill="none" stroke="{INK}" stroke-width="1.0"/>')
    c.append(f'<rect x="12.2" y="12.2" width="12.6" height="27.8" fill="none" stroke="{INK}" stroke-width="1.0"/>')
    # Clear center tile behind star
    c.append(f'<rect x="12.7" y="12.7" width="11.6" height="11.6" fill="{PAPER}"/>')
    # Rub el Hizb 8-point star (two overlapping rotated squares)
    c.append(
        f'<rect x="13.5" y="13.5" width="10" height="10" fill="{INK}" '
        f'transform="rotate(0 18.5 18.5)"/>'
    )
    c.append(
        f'<rect x="13.5" y="13.5" width="10" height="10" fill="{INK}" '
        f'transform="rotate(45 18.5 18.5)"/>'
    )
    c.append(f'<circle cx="18.5" cy="18.5" r="3.4" fill="{PAPER}"/>')
    c.append(f'<circle cx="18.5" cy="18.5" r="1.5" fill="{INK}"/>')

    # Seam connectors from corner (24.8..40) on top and left arms
    c.append(
        f'<path d="M 24.8 18.5 L 25 13.5 L 35 13.5 L 40 18.5 L 35 23.5 L 25 23.5 Z" '
        f'fill="none" stroke="{INK}" stroke-width="1.15"/>'
    )
    c.append(f'<path d="M 26.5 18.5 L 30 15.0 L 33.5 18.5 L 30 22.0 Z" fill="{INK}"/>')
    c.append(f'<circle cx="30" cy="18.5" r="1.35" fill="{PAPER}"/>')
    c.append(f'<circle cx="40" cy="18.5" r="1.4" fill="{INK}"/>')

    c.append(
        f'<path d="M 18.5 24.8 L 13.5 25 L 13.5 35 L 18.5 40 L 23.5 35 L 23.5 25 Z" '
        f'fill="none" stroke="{INK}" stroke-width="1.15"/>'
    )
    c.append(f'<path d="M 18.5 26.5 L 15.0 30 L 18.5 33.5 L 22.0 30 Z" fill="{INK}"/>')
    c.append(f'<circle cx="18.5" cy="30" r="1.35" fill="{PAPER}"/>')
    c.append(f'<circle cx="18.5" cy="40" r="1.4" fill="{INK}"/>')

    # Inner double lines
    c.append(f'<path d="M 28.3 40 L 28.3 28.3 L 40 28.3" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    c.append(f'<path d="M 31.575 40 L 31.575 31.575 L 40 31.575" fill="none" stroke="{INK}" stroke-width="0.75"/>')

    corner_body = (
        f'<defs><clipPath id="mc"><rect x="0" y="0" width="40" height="40"/></clipPath></defs>\n'
        f'<g clip-path="url(#mc)">\n  ' + "\n  ".join(c) + "\n</g>"
    )
    (out / "corner.svg").write_text(svg_wrap(40, corner_body, stretch=True), encoding="utf-8")


def generate_ornaments() -> None:
    out = ROOT / "ornaments"
    out.mkdir(parents=True, exist_ok=True)

    # Classic Hafezi circular ayah medallion (48x48)
    med = (
        f'<circle cx="24" cy="24" r="18.2" fill="{PAPER}" stroke="{INK}" stroke-width="2.1"/>\n'
        f'<circle cx="24" cy="24" r="14.6" fill="none" stroke="{INK}" stroke-width="0.9"/>\n'
        f'<path d="M 24 2.2 L 26.6 6.2 L 21.4 6.2 Z" fill="{INK}"/>\n'
        f'<path d="M 24 45.8 L 26.6 41.8 L 21.4 41.8 Z" fill="{INK}"/>\n'
        f'<path d="M 2.2 24 L 6.2 21.4 L 6.2 26.6 Z" fill="{INK}"/>\n'
        f'<path d="M 45.8 24 L 41.8 21.4 L 41.8 26.6 Z" fill="{INK}"/>'
    )
    (out / "ayah-medallion.svg").write_text(svg_wrap(48, med), encoding="utf-8")


def generate_seam_test() -> None:
    """Emit a visual 9-slice assembly check SVG for each frame pack."""
    out = ROOT / "tests"
    out.mkdir(parents=True, exist_ok=True)

    for name, tile, nx, ny in (
        ("classic-opening", 80, 4, 5),
        ("classic-body", 40, 6, 8),
        ("modern-islamic", 40, 6, 8),
    ):
        base = ROOT / "frames" / name
        w = (nx + 2) * tile
        h = (ny + 2) * tile
        def inner(fname: str) -> str:
            txt = (base / fname).read_text(encoding="utf-8")
            start = txt.index(">") + 1
            end = txt.rindex("</svg>")
            return txt[start:end].strip()

        corner = inner("corner.svg")
        edge_h = inner("edge-h.svg")
        edge_v = inner("edge-v.svg")

        g: list[str] = [f'<rect width="{w}" height="{h}" fill="{PAPER}"/>']
        # Corners
        g.append(f'<g transform="translate(0,0)">{corner}</g>')
        g.append(f'<g transform="translate({w},0) rotate(90)">{corner}</g>')
        g.append(f'<g transform="translate({w},{h}) rotate(180)">{corner}</g>')
        g.append(f'<g transform="translate(0,{h}) rotate(270)">{corner}</g>')
        # Horizontal edges
        for i in range(nx):
            x = (i + 1) * tile
            g.append(f'<g transform="translate({x},0)">{edge_h}</g>')
            g.append(f'<g transform="translate({x + tile},{h}) rotate(180)">{edge_h}</g>')
        # Vertical edges
        for j in range(ny):
            y = (j + 1) * tile
            g.append(f'<g transform="translate(0,{y})">{edge_v}</g>')
            g.append(f'<g transform="translate({w},{y + tile}) rotate(180)">{edge_v}</g>')
        # Subtle label inside
        g.append(
            f'<text x="{w / 2}" y="{h / 2}" text-anchor="middle" font-family="sans-serif" '
            f'font-size="{tile * 0.25}" fill="#777">{name} ({nx}x{ny} tiles)</text>'
        )
        (out / f"seam-{name}.svg").write_text(svg_wrap(w, "\n".join(g), w, h), encoding="utf-8")


def main() -> None:
    generate_classic_opening()
    generate_classic_body()
    generate_modern_islamic()
    generate_ornaments()
    generate_seam_test()
    print("Generated all 9-slice SVG border packs, ornaments, and seam test SVGs.")


if __name__ == "__main__":
    main()
