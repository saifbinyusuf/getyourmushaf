// Parametric 15-Line Hafezi Qur'an Vector Template (Pages 1-3 Prototype)
// Sources directly from QUL indopak-qudratullah-json/{1,2,3}.json.
// Centered pages by default; page_margin_mm zooms the Mushaf; font_scale & line_tightness tune density.
// Two-pass uniform page-fit typography ensures all lines on a page (and both opening pages)
// share one consistent font size and respond smoothly across the full font_scale range.

#let data = json("../data/pages_1_3.json")
#let basmalahs-meta = json("../svg/ornaments/basmalahs.json")

#let cfg-raw = sys.inputs.at("config", default: "{}")
#let cfg = json(bytes(cfg-raw))

#let page-w = cfg.at("page_width_mm", default: 148) * 1mm
#let page-h = cfg.at("page_height_mm", default: 210) * 1mm
#let page-margin = cfg.at("page_margin_mm", default: 7.5) * 1mm
#let mirror-binding = cfg.at("mirror_binding_mm", default: 0) * 1mm

#let frame-style = cfg.at("frame_style", default: "classic") // classic | modern | minimal | borderless
#let font-family = cfg.at("font_family", default: "AlQuran IndoPak by QuranWBW")
#let text-field = cfg.at("text_field", default: "text_qul") // text_qul | text_standard
#let use-native-qul = cfg.at("use_native_qul_glyphs", default: true)
#let theme-name = cfg.at("theme", default: "eink") // eink | sepia | dark

#let show-line-rules = cfg.at("show_line_rules", default: true)
#let show-headers = cfg.at("show_headers", default: true)
#let show-margins = cfg.at("show_margins", default: true)
#let basmalah-style = if "basmalah_style" in cfg {
  cfg.at("basmalah_style")
} else if cfg.at("calligraphic_basmalah", default: true) {
  basmalahs-meta.default
} else {
  "text"
}
#let diacritics-mode = cfg.at("diacritics_mode", default: "full") // full | no-waqf | hifz-blank
#let base-font-scale = cfg.at("font_scale", default: 1.0)
#let line-tightness = cfg.at("line_tightness", default: 1.0) // 0.80..1.15 (smaller = tighter lines)

#let clamp-len(v, lo, hi) = calc.max(lo, calc.min(hi, v))
#let scale-t = calc.max(0.0, calc.min(1.0, (base-font-scale - 1.0) / 0.30))

// Color theme palette
#let themes = (
  eink: (bg: "#FFFFFF", ink: "#111111", rule: "#222222", muted: "#333333"),
  sepia: (bg: "#F6EFE1", ink: "#241911", rule: "#6B5744", muted: "#5A4634"),
  dark: (bg: "#0B0D10", ink: "#EAE6DF", rule: "#4A4F57", muted: "#C4BEB3"),
)
#let palette = themes.at(theme-name, default: themes.eink)
#let col-bg = rgb(palette.bg)
#let col-ink = rgb(palette.ink)
#let col-rule = rgb(palette.rule)
#let col-muted = rgb(palette.muted)

// Load & dynamically theme SVG source text
#let load-themed-svg(path) = {
  let raw = read(path, encoding: "utf8")
  let themed = raw.replace("#111111", palette.ink).replace("#FFFFFF", palette.bg)
  bytes(themed)
}

// Build themed map of all normalized Basmalah SVGs from basmalahs.json
#let basmalah-assets = (:)
#for item in basmalahs-meta.items {
  basmalah-assets.insert(item.id, (
    svg: load-themed-svg("../svg/ornaments/" + item.file),
    ratio: item.aspect_ratio,
  ))
}

// Digit normalization for header/footer/surah metadata & vector medallions
#let eastern-to-urdu(s) = {
  s.replace("٠", "۰").replace("١", "۱").replace("٢", "۲").replace("٣", "۳").replace("٤", "۴").replace("٥", "۵").replace("٦", "۶").replace("٧", "۷").replace("٨", "۸").replace("٩", "۹")
}
#let fmt-digits(s) = eastern-to-urdu(s)

#let svg-packs = (
  classic-opening: (
    corner: load-themed-svg("../svg/frames/classic-opening/corner.svg"),
    edge-h: load-themed-svg("../svg/frames/classic-opening/edge-h.svg"),
    edge-v: load-themed-svg("../svg/frames/classic-opening/edge-v.svg"),
    rule-inset-ratio: 0.97,
    text-inset-ratio: 1.04,
    tile-divisor: 6.4,
  ),
  classic-body: (
    corner: load-themed-svg("../svg/frames/classic-body/corner.svg"),
    edge-h: load-themed-svg("../svg/frames/classic-body/edge-h.svg"),
    edge-v: load-themed-svg("../svg/frames/classic-body/edge-v.svg"),
    rule-inset-ratio: 0.72,
    text-inset-ratio: 0.94,
    tile-divisor: 14.2,
  ),
  modern-islamic: (
    corner: load-themed-svg("../svg/frames/modern-islamic/corner.svg"),
    edge-h: load-themed-svg("../svg/frames/modern-islamic/edge-h.svg"),
    edge-v: load-themed-svg("../svg/frames/modern-islamic/edge-v.svg"),
    rule-inset-ratio: 0.79,
    text-inset-ratio: 0.96,
    tile-divisor: 15.0,
  ),
)

// Unicode diacritic/waqf stripping for study modes (preserves QUL U+F500..U+F61E ayah medallions & U+06DF)
#let waqf-re = regex("[\u{0614}\u{0615}\u{0617}\u{06D6}-\u{06DC}\u{06E0}-\u{06E4}\u{06E7}-\u{06E8}\u{06EA}-\u{06ED}\u{F620}-\u{F8FF}]")
#let harakat-re = regex("[\u{0610}-\u{061A}\u{064B}-\u{065F}\u{0670}\u{06D6}-\u{06DC}\u{06E0}-\u{06E4}\u{06E7}-\u{06E8}\u{06EA}-\u{06ED}\u{F620}-\u{F8FF}]")

// Strip space immediately before the 19 GPOS-positioned waqf marks (patched font positions them directly)
#let waqf-pre-space-re = regex("\s+([\u{0610}\u{0614}\u{0615}\u{0617}\u{065A}\u{06D6}-\u{06DB}\u{06E0}\u{06E3}\u{06E5}\u{06E6}\u{06E9}-\u{06EC}])")

#let filter-arabic(s) = {
  if diacritics-mode == "no-waqf" {
    s.replace(waqf-re, "").replace(regex("\\s+"), " ").trim()
  } else if diacritics-mode == "hifz-blank" {
    s.replace(harakat-re, "").replace(regex("\\s+"), " ").trim()
  } else {
    s.replace(waqf-pre-space-re, m => m.captures.at(0))
  }
}

// Render 9-slice SVG border cleanly at exact frame dimensions (fw, fh)
#let draw-9slice(pack-key, fw, fh) = {
  let pack = svg-packs.at(pack-key)
  let approx-tile = calc.min(fw / pack.tile-divisor, fh / 3.5)
  let nx = calc.max(2, int(calc.round((fw - 2 * approx-tile) / approx-tile)))
  let tile-w = fw / (nx + 2)
  let inner-h = fh - 2 * tile-w
  let ny = calc.max(1, int(calc.round(inner-h / tile-w)))
  let tile-h = inner-h / ny

  box(width: fw, height: fh)[
    #place(top + left, dx: 0pt, dy: 0pt, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch"))
    #place(top + right, dx: 0pt, dy: 0pt, rotate(90deg, origin: center, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))
    #place(bottom + right, dx: 0pt, dy: 0pt, rotate(180deg, origin: center, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))
    #place(bottom + left, dx: 0pt, dy: 0pt, rotate(270deg, origin: center, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))

    #for i in range(nx) {
      let x = tile-w + i * tile-w
      place(top + left, dx: x, dy: 0pt, image(pack.edge-h, format: "svg", width: tile-w, height: tile-w, fit: "stretch"))
      place(bottom + left, dx: x, dy: 0pt, rotate(180deg, origin: center, image(pack.edge-h, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))
    }

    #for j in range(ny) {
      let y = tile-w + j * tile-h
      place(top + left, dx: 0pt, dy: y, image(pack.edge-v, format: "svg", width: tile-w, height: tile-h, fit: "stretch"))
      place(top + right, dx: 0pt, dy: y, rotate(180deg, origin: center, image(pack.edge-v, format: "svg", width: tile-w, height: tile-h, fit: "stretch")))
    }
  ]
}

// Compute frame geometry metrics for any preset
#let frame-metrics(layout-kind, fw, fh) = {
  if frame-style == "borderless" {
    (pack: none, rule-inset: 0pt, text-inset-x: 0.5mm, text-inset-y: 0.5mm)
  } else if frame-style == "minimal" {
    (pack: none, rule-inset: 0.6mm, text-inset-x: 2.2mm, text-inset-y: 1.8mm)
  } else {
    let pack-key = if frame-style == "modern" {
      "modern-islamic"
    } else if layout-kind == "opening" {
      "classic-opening"
    } else {
      "classic-body"
    }
    let pack = svg-packs.at(pack-key)
    let approx-tile = calc.min(fw / pack.tile-divisor, fh / 3.5)
    let nx = calc.max(2, int(calc.round((fw - 2 * approx-tile) / approx-tile)))
    let tile-w = fw / (nx + 2)
    (
      pack: pack-key,
      tile-w: tile-w,
      rule-inset: tile-w * pack.rule-inset-ratio,
      text-inset-x: tile-w * pack.text-inset-ratio,
      text-inset-y: tile-w * pack.text-inset-ratio,
    )
  }
}

// Plain-ink waqf/ruku cap (ع or م) positioned neatly above ayah medallions — NO white-in-black box!
#let plain-waqf-cap(label-str, sz, dy-offset) = {
  place(top + center, dy: dy-offset, text(
    font: font-family,
    size: sz * 0.44,
    fill: col-ink,
    top-edge: "bounds",
    bottom-edge: "bounds",
    dir: rtl,
    lang: "ar",
    label-str,
  ))
}

// Crisp vector ayah medallion (kept only as a fallback when native QUL glyphs are disabled)
#let ayah-medallion(num-str, sz, ends-ruku: false, waqf-lazim: false, is-blank: false) = {
  let clean-num = if is-blank { "" } else { fmt-digits(num-str) }
  let d = sz * 0.90
  let stroke-w = calc.max(0.45pt, sz * 0.050)
  let inner-w = calc.max(0.28pt, sz * 0.024)
  let is-multi = clean-num.clusters().len() >= 2
  let digit-factor = if is-multi { 0.60 } else { 0.74 }
  let digit-sz = sz * digit-factor
  let show-cap = diacritics-mode == "full"
  box(width: d, height: d, baseline: 18%)[
    #place(center + horizon, circle(radius: d / 2, fill: col-bg, stroke: stroke-w + col-ink))
    #place(center + horizon, circle(radius: d / 2 - stroke-w * 1.45, fill: none, stroke: inner-w + col-ink))
    #place(top + center, dy: -stroke-w * 0.85, circle(radius: stroke-w * 0.60, fill: col-ink))
    #place(bottom + center, dy: stroke-w * 0.85, circle(radius: stroke-w * 0.60, fill: col-ink))
    #if not is-blank {
      place(center + horizon, text(
        font: font-family,
        size: digit-sz,
        fill: col-ink,
        weight: "regular",
        top-edge: "bounds",
        bottom-edge: "bounds",
        dir: rtl,
        lang: "ar",
        clean-num,
      ))
    }
    #if show-cap and ends-ruku {
      plain-waqf-cap("ع", sz, -sz * 0.40)
    } else if show-cap and waqf-lazim {
      plain-waqf-cap("م", sz, -sz * 0.36)
    }
  ]
}

// Build tight visual word-clusters: [word + trailing ayah medallion] stay glued together
#let build-clusters(words) = {
  let clusters = ()
  let i = 0
  while i < words.len() {
    let w = words.at(i)
    if w.char_type == "end" {
      clusters.push((
        kind: "end",
        end-qul: filter-arabic(w.text_qul),
        num: w.at("display_number", default: ""),
        is-blank: w.at("is_blank_end", default: false),
        ruku: w.at("ends_ruku", default: false),
        waqf-lazim: w.at("has_waqf_lazim", default: false),
      ))
      i += 1
    } else {
      let raw-t = w.at(text-field, default: w.text_standard)
      let t = filter-arabic(raw-t)
      if i + 1 < words.len() and words.at(i + 1).char_type == "end" {
        let ew = words.at(i + 1)
        clusters.push((
          kind: "word-end",
          text: t,
          end-qul: filter-arabic(ew.text_qul),
          num: ew.at("display_number", default: ""),
          is-blank: ew.at("is_blank_end", default: false),
          ruku: ew.at("ends_ruku", default: false),
          waqf-lazim: ew.at("has_waqf_lazim", default: false),
        ))
        i += 2
      } else {
        clusters.push((kind: "word", text: t))
        i += 1
      }
    }
  }
  clusters
}

#let render-end-token(c, sz) = {
  let show-cap = diacritics-mode == "full"
  if use-native-qul {
    box(baseline: 0pt)[
      #text(font: font-family, size: sz, fill: col-ink, dir: rtl, lang: "ar", c.end-qul)
      #if show-cap and c.ruku {
        plain-waqf-cap("ع", sz * (0.36 / 0.44), sz * 0.14)
      } else if show-cap and c.waqf-lazim {
        plain-waqf-cap("م", sz, sz * 0.22)
      }
    ]
  } else {
    ayah-medallion(c.num, sz, ends-ruku: c.ruku, waqf-lazim: c.waqf-lazim, is-blank: c.is-blank)
  }
}

#let overhanging-waqf-re = regex("[\u{0610}\u{0614}\u{0615}\u{0617}\u{065A}\u{06D6}-\u{06DB}\u{06E0}\u{06E3}\u{06E5}\u{06E6}\u{06E9}-\u{06EC}]")
#let wide-overhanging-waqf-re = regex("[\u{06D6}\u{06E0}\u{06E5}\u{06E9}\u{06EA}\u{06EB}]")

#let render-word-text(t, sz) = {
  let t-style = (
    font: font-family,
    size: sz,
    fill: col-ink,
    dir: rtl,
    lang: "ar",
    top-edge: "ascender",
    bottom-edge: "descender",
  )
  if t.contains(wide-overhanging-waqf-re) {
    box(inset: (left: sz * 0.36), text(..t-style, t))
  } else if t.contains(overhanging-waqf-re) {
    box(inset: (left: sz * 0.27), text(..t-style, t))
  } else {
    box(text(..t-style, t))
  }
}

#let render-cluster(c, sz) = {
  if c.kind == "word" {
    render-word-text(c.text, sz)
  } else if c.kind == "end" {
    render-end-token(c, sz)
  } else {
    let gap = if use-native-qul { sz * 0.08 } else { sz * 0.13 }
    box(stack(dir: rtl, spacing: gap,
      render-word-text(c.text, sz),
      render-end-token(c, sz),
    ))
  }
}

// Pass 1: compute a single uniform page font size across the provided lines (call inside `context`).
#let compute-uniform-page-sz(
  all-lines,
  base-w,
  active-w,
  slot-h-ref,
  actual-slot-h,
  base-gap-ratio,
  active-gap-ratio,
  min-scale-x,
  is-opening,
) = {
  let ref-sz = 20pt
  let min-base-fit = 9999pt
  let min-active-fit = 9999pt

  for ln in all-lines {
    let clusters = build-clusters(ln.words)
    let n = clusters.len()
    let raw-w = 0pt
    for c in clusters {
      raw-w += measure(render-cluster(c, ref-sz)).width
    }
    let base-needed = raw-w + (if n > 1 { (n - 1) * ref-sz * base-gap-ratio } else { 0pt })
    let active-needed = raw-w + (if n > 1 { (n - 1) * ref-sz * active-gap-ratio } else { 0pt })
    if base-needed > 0pt {
      let bf = ref-sz * (base-w / base-needed) * 0.99
      if bf < min-base-fit { min-base-fit = bf }
    }
    if active-needed > 0pt {
      let af = ref-sz * (active-w / active-needed) * 0.97
      if af < min-active-fit { min-active-fit = af }
    }
  }

  let slot-cap-factor = if is-opening { 0.72 } else { 0.74 }
  let base-sz = calc.min(min-base-fit * 1.02, slot-h-ref * slot-cap-factor)
  let max-uniform-sz = calc.min(min-active-fit / min-scale-x, actual-slot-h * 0.78)
  calc.min(base-sz * base-font-scale, max-uniform-sz)
}

// Pass 2: render one strictly single-line RTL Mushaf line at uniform `page-sz`.
// Uses full justification when it fits naturally, and gentle optical horizontal condensation
// (clamped to `min-scale-x`) only when needed — never shrinks font size inconsistently per line.
#let render-mushaf-line-uniform(words, max-w, slot-h, page-sz, is-centered: false, active-gap-ratio: 0.12, min-scale-x: 0.82) = {
  let clusters = build-clusters(words)
  let n = clusters.len()
  let natural-w = 0pt
  for c in clusters {
    natural-w += measure(render-cluster(c, page-sz)).width
  }
  let min-gap = page-sz * active-gap-ratio
  let min-needed = natural-w + (if n > 1 { (n - 1) * min-gap } else { 0pt })

  let inner = if is-centered or n <= 1 {
    let center-gap = page-sz * 0.22
    let c-needed = natural-w + (if n > 1 { (n - 1) * center-gap } else { 0pt })
    let line-stack = stack(dir: rtl, spacing: center-gap, ..clusters.map(c => render-cluster(c, page-sz)))
    if c-needed > max-w and c-needed > 0pt {
      let sx = calc.max(min-scale-x, (max-w / c-needed) * 0.995)
      scale(x: sx * 100%, y: 100%, reflow: true, line-stack)
    } else {
      line-stack
    }
  } else if min-needed <= max-w {
    let gap = (max-w - natural-w) / (n - 1)
    stack(dir: rtl, spacing: gap, ..clusters.map(c => render-cluster(c, page-sz)))
  } else {
    let sx = calc.max(min-scale-x, (max-w / min-needed) * 0.995)
    let line-stack = stack(dir: rtl, spacing: min-gap, ..clusters.map(c => render-cluster(c, page-sz)))
    scale(x: sx * 100%, y: 100%, reflow: true, line-stack)
  }

  box(width: max-w, height: slot-h, align(center + horizon, move(dy: -slot-h * 0.04, inner)))
}

// Fit a single-line content block strictly inside max-w (scales like a zoom, NEVER wraps!)
#let fit-single-line-text(content-str, font-val, max-w, target-sz) = {
  let sz = target-sz
  let w = measure(text(font: font-val, size: sz, dir: rtl, lang: "ar", content-str)).width
  if w > max-w and w > 0pt {
    sz = sz * (max-w / w) * 0.97
  }
  text(font: font-val, size: sz, fill: col-ink, dir: rtl, lang: "ar", content-str)
}

// 3-tier vertical Ruku 'ع' annotation used in traditional Hafezi prints
#let ruku-stamp(tiers, sz) = {
  let num-sz = sz * 0.72
  box[
    #stack(dir: ttb, spacing: sz * 0.08,
      align(center, text(font: font-family, size: num-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(tiers.at(0)))),
      align(center, text(font: font-family, size: sz * 1.15, fill: col-ink, dir: rtl, lang: "ar", "ع")),
      align(center, text(font: font-family, size: num-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(tiers.at(1)))),
      align(center, line(length: sz * 0.90, stroke: 0.45pt + col-ink)),
      align(center, text(font: font-family, size: num-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(tiers.at(2)))),
    )
  ]
}

// Collect all opening-page lines once so Page 1 & Page 2 always share identical uniform sizing.
#let all-opening-lines = ()
#for p in data.pages {
  if p.layout_kind == "opening" {
    for ln in p.lines {
      all-opening-lines.push(ln)
    }
  }
}

// Global document setup
#set page(
  width: page-w,
  height: page-h,
  margin: 0pt,
  fill: col-bg,
)
#set text(font: font-family, fill: col-ink, dir: rtl, lang: "ar")

// Render each page in pages_1_3.json
#for (idx, pg) in data.pages.enumerate() {
  if idx > 0 {
    pagebreak()
  }

  let is-odd = calc.rem(pg.page_number, 2) == 1
  // Dead-centered by default! Symmetric slim side-pad holds margin markers snugly right beside the frame.
  let side-pad = if show-margins { clamp-len(page-w * 0.036, 3.6mm, 5.2mm) } else { 0pt }
  let bind-left = if mirror-binding > 0pt and is-odd { mirror-binding } else { 0pt }
  let bind-right = if mirror-binding > 0pt and not is-odd { mirror-binding } else { 0pt }
  let m-left = page-margin + side-pad + bind-left
  let m-right = page-margin + side-pad + bind-right

  let is-opening = pg.layout_kind == "opening"
  // Safe header & footer bands hugging tightly beside frame edges with room for IndoPak ascent
  let header-reserve = if show-headers and not is-opening { clamp-len(page-h * 0.034, 4.6mm, 6.4mm) } else { 0pt }
  let footer-reserve = if show-headers and not is-opening { clamp-len(page-h * 0.028, 4.0mm, 5.6mm) } else { 0pt }

  let fw = page-w - m-left - m-right
  let fh = page-h - 2 * page-margin - header-reserve - footer-reserve
  let frame-x = m-left
  let frame-y = page-margin + header-reserve

  let fm = frame-metrics(pg.layout_kind, fw, fh)
  let rule-x = frame-x + fm.rule-inset
  let rule-w = fw - 2 * fm.rule-inset
  let text-y = frame-y + fm.text-inset-y
  let text-h = fh - 2 * fm.text-inset-y

  // Invisible PDF outline bookmarks (Arabic + English)
  for bm in data.meta.bookmarks {
    if bm.page == pg.page_number {
      place(top + left, dx: 0pt, dy: 0pt, box(width: 0pt, height: 0pt, clip: true)[
        #heading(level: bm.level, outlined: true, bookmarked: true)[#bm.title]
      ])
    }
  }

  // 1. Decorative frame layer
  if fm.pack != none {
    place(top + left, dx: frame-x, dy: frame-y, draw-9slice(fm.pack, fw, fh))
  } else if frame-style == "minimal" {
    place(top + left, dx: frame-x, dy: frame-y,
      rect(width: fw, height: fh, stroke: 0.9pt + col-ink, fill: none)
    )
    place(top + left, dx: frame-x + 0.8mm, dy: frame-y + 0.8mm,
      rect(width: fw - 1.6mm, height: fh - 1.6mm, stroke: 0.35pt + col-ink, fill: none)
    )
  }

  // 2. Top running header & bottom footer (body pages, hugging tightly right against border)
  let hdr-digit-font = font-family
  if show-headers and not is-opening and pg.header != none {
    let hdr-sz = calc.min(clamp-len(fw * 0.058, 6.4pt, 12.0pt), header-reserve * 0.58)
    place(top + left, dx: frame-x + 1.5mm, dy: page-margin,
      box(width: fw - 3.0mm, height: header-reserve - 0.5mm, [
        #place(left + bottom, text(font: hdr-digit-font, size: hdr-sz, fill: col-ink, top-edge: "bounds", bottom-edge: "bounds", dir: rtl, lang: "ar", eastern-to-urdu(pg.header.left)))
        #place(center + bottom, text(font: hdr-digit-font, size: hdr-sz * 1.10, fill: col-ink, top-edge: "bounds", bottom-edge: "bounds", dir: rtl, lang: "ar", eastern-to-urdu(pg.header.center)))
        #place(right + bottom, text(font: hdr-digit-font, size: hdr-sz, fill: col-ink, top-edge: "bounds", bottom-edge: "bounds", dir: rtl, lang: "ar", eastern-to-urdu(pg.header.right)))
      ])
    )
  }
  if show-headers and not is-opening and pg.footer != none {
    let ftr-sz = calc.min(clamp-len(fw * 0.054, 6.2pt, 11.2pt), footer-reserve * 0.60)
    place(top + left, dx: frame-x, dy: frame-y + fh + 0.5mm,
      box(width: fw, height: footer-reserve - 0.5mm,
        align(center + top, text(font: hdr-digit-font, size: ftr-sz, fill: col-ink, top-edge: "bounds", bottom-edge: "bounds", dir: rtl, lang: "ar", eastern-to-urdu(pg.footer)))
      )
    )
  }

  // 3. Page body: opening (Pages 1 & 2) vs standard 15-line body (Page 3)
  if is-opening {
    let inner-x = frame-x + fm.rule-inset
    let inner-w = fw - 2 * fm.rule-inset
    // Dynamic horizontal breathing room: relaxes smoothly from 5.5% down to 2.2% as font_scale grows 100% -> 130%
    let base-gutter = inner-w * 0.055
    let active-gutter = inner-w * (0.055 - 0.033 * scale-t)
    let base-col-w = inner-w - 2 * base-gutter
    let active-col-w = inner-w - 2 * active-gutter
    let col-x = inner-x + active-gutter

    let base-gap-ratio = 0.20
    let active-gap-ratio = 0.20 - 0.09 * scale-t
    let min-scale-x = 0.84

    // Decouple slot-h-ref from line-tightness so tightening spacing doesn't shrink font size unnecessarily
    let slot-h-ref = (text-h * 0.45) / pg.total_lines
    let lines-area-h = text-h * 0.45 * line-tightness
    let actual-slot-h = lines-area-h / pg.total_lines
    let basmalah-h = text-h * 0.145
    let remaining-h = text-h - lines-area-h - basmalah-h
    let surah-h = remaining-h * 0.78
    let lines-y0 = text-y + surah-h + basmalah-h

    // Top rule above Line 1 (inset cleanly inside white side gutters!)
    if show-line-rules {
      place(top + left, dx: col-x, dy: lines-y0,
        line(length: active-col-w, stroke: 0.48pt + col-rule)
      )
    }

    // Two-pass uniform page-fit typography shared across Pages 1 & 2
    context {
      let page-sz = compute-uniform-page-sz(
        all-opening-lines,
        base-col-w,
        active-col-w,
        slot-h-ref,
        actual-slot-h,
        base-gap-ratio,
        active-gap-ratio,
        min-scale-x,
        true,
      )

      // Upper centered 3-line Surah metadata block (zoom-clamped to inner-w * 0.94)
      let meta-sz = page-sz * 0.72
      let title-clean = eastern-to-urdu(pg.surah_block.title_line).replace("(", "﴾").replace(")", "﴿")
      place(top + left, dx: inner-x, dy: text-y + surah-h * 0.28,
        box(width: inner-w, height: surah-h * 0.62,
          align(center + horizon, stack(dir: ttb, spacing: meta-sz * 0.42,
            fit-single-line-text(eastern-to-urdu(pg.surah_block.ayahs_label), hdr-digit-font, inner-w * 0.94, meta-sz * 0.92),
            fit-single-line-text(title-clean, hdr-digit-font, inner-w * 0.94, meta-sz * 1.15),
            fit-single-line-text(eastern-to-urdu(pg.surah_block.rukus_label), hdr-digit-font, inner-w * 0.94, meta-sz * 0.92),
          ))
        )
      )

      // Centered Basmalah above Line 1 — selectable calligraphic style or plain font text, NEVER wraps!
      let bm-asset = if basmalah-style != "text" {
        basmalah-assets.at(basmalah-style, default: basmalah-assets.at(basmalahs-meta.default))
      } else {
        none
      }
      let basmalah-content = if bm-asset != none {
        let max-bw = active-col-w * 0.94
        let base-bh = calc.min(basmalah-h * 0.68, max-bw / bm-asset.ratio)
        let clamped-bh = calc.min(base-bh * base-font-scale, calc.min(basmalah-h * 0.92, max-bw / bm-asset.ratio))
        image(bm-asset.svg, format: "svg", height: clamped-bh, fit: "contain")
      } else {
        let basmalah-txt = filter-arabic(pg.basmalah.at(text-field, default: pg.basmalah.text_standard))
        let max-bw = active-col-w * 0.94
        let nat-w = measure(text(font: font-family, size: page-sz, dir: rtl, lang: "ar", basmalah-txt)).width
        let shrink-r = if nat-w > max-bw and nat-w > 0pt { (max-bw / nat-w) * 0.97 } else { 1.0 }
        let bm-sz = page-sz * shrink-r
        text(font: font-family, size: bm-sz, fill: col-ink, dir: rtl, lang: "ar", basmalah-txt)
      }
      place(top + left, dx: col-x, dy: text-y + surah-h,
        box(width: active-col-w, height: basmalah-h,
          align(center + horizon, basmalah-content)
        )
      )

      for (li, ln) in pg.lines.enumerate() {
        let ly = lines-y0 + li * actual-slot-h
        place(top + left, dx: col-x, dy: ly,
          render-mushaf-line-uniform(
            ln.words,
            active-col-w,
            actual-slot-h,
            page-sz,
            is-centered: ln.is_centered,
            active-gap-ratio: active-gap-ratio,
            min-scale-x: min-scale-x,
          )
        )
        if show-line-rules {
          place(top + left, dx: col-x, dy: ly + actual-slot-h,
            line(length: active-col-w, stroke: 0.48pt + col-rule)
          )
        }
      }
    }

    // Side-margin annotations hugging snugly right outside the frame
    if show-margins {
      let ann-sz = clamp-len(fw * 0.052, 5.2pt, 9.2pt)
      let outer-strip-x = if pg.side == "right" { frame-x + fw + 0.5mm } else { frame-x - side-pad }
      let outer-strip-w = calc.max(3.2mm, side-pad - 0.5mm)
      for ann in pg.margin_annotations {
        let ay = lines-y0 + (ann.line_anchor - 1.0) * actual-slot-h
        if ann.type == "manzil" or ann.type == "juz" {
          place(top + left, dx: outer-strip-x, dy: ay - 14mm,
            box(width: outer-strip-w, height: 28mm,
              align(center + horizon, rotate(-90deg, reflow: true,
                text(font: hdr-digit-font, size: ann-sz, fill: col-muted, dir: rtl, lang: "ar", eastern-to-urdu(ann.text))
              ))
            )
          )
        } else if ann.type == "ruku" {
          place(top + left, dx: outer-strip-x, dy: ay - 10mm,
            box(width: outer-strip-w, height: 20mm,
              align(center + horizon, ruku-stamp(ann.ruku_tiers, ann-sz * 0.85))
            )
          )
        }
      }
    }
  } else {
    // Standard 15-line body page (Page 3..610) — dynamic horizontal inset + uniform two-pass page-fit!
    let base-text-w = fw - 2 * fm.text-inset-x
    let active-inset-x = if fm.pack != none {
      let pack = svg-packs.at(fm.pack)
      let relaxed-inset-x = fm.tile-w * (pack.rule-inset-ratio + 0.12)
      fm.text-inset-x - (fm.text-inset-x - relaxed-inset-x) * scale-t
    } else {
      fm.text-inset-x
    }
    let active-text-x = frame-x + active-inset-x
    let active-text-w = fw - 2 * active-inset-x

    let base-gap-ratio = 0.12
    let active-gap-ratio = 0.12 - 0.05 * scale-t
    let min-scale-x = 0.82

    let slot-h-ref = text-h / pg.total_lines
    let body-lines-h = calc.min(text-h, text-h * line-tightness)
    let body-y0 = text-y + (text-h - body-lines-h) / 2
    let actual-slot-h = body-lines-h / pg.total_lines

    context {
      let page-sz = compute-uniform-page-sz(
        pg.lines,
        base-text-w,
        active-text-w,
        slot-h-ref,
        actual-slot-h,
        base-gap-ratio,
        active-gap-ratio,
        min-scale-x,
        false,
      )

      for (li, ln) in pg.lines.enumerate() {
        let ly = body-y0 + li * actual-slot-h
        place(top + left, dx: active-text-x, dy: ly,
          render-mushaf-line-uniform(
            ln.words,
            active-text-w,
            actual-slot-h,
            page-sz,
            is-centered: ln.is_centered,
            active-gap-ratio: active-gap-ratio,
            min-scale-x: min-scale-x,
          )
        )
        if show-line-rules and li < pg.total_lines - 1 {
          place(top + left, dx: rule-x, dy: ly + actual-slot-h,
            line(length: rule-w, stroke: 0.45pt + col-rule)
          )
        }
      }
    }

    // Side-margin annotations hugging snugly right outside the frame
    if show-margins {
      let ann-sz = clamp-len(fw * 0.052, 5.0pt, 8.8pt)
      let outer-strip-x = if pg.side == "right" { frame-x + fw + 0.5mm } else { frame-x - side-pad }
      let outer-strip-w = calc.max(3.2mm, side-pad - 0.5mm)
      for ann in pg.margin_annotations {
        let ay = body-y0 + (ann.line_anchor - 1.0) * actual-slot-h
        if ann.type == "ruku_waqf" {
          place(top + left, dx: outer-strip-x, dy: ay - 18mm,
            box(width: outer-strip-w, height: 36mm,
              align(center + horizon, rotate(-90deg, reflow: true,
                stack(dir: rtl, spacing: 1.6mm,
                  text(font: hdr-digit-font, size: ann-sz * 0.85, fill: col-muted, dir: rtl, lang: "ar", "— " + ann.note),
                  text(font: hdr-digit-font, size: ann-sz * 1.15, fill: col-ink, dir: rtl, lang: "ar", "ع"),
                )
              ))
            )
          )
        }
      }
    }
  }
}
