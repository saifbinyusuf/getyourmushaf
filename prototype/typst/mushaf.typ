// Parametric 15-Line Hafezi Qur'an Vector Template (Pages 1-3 Prototype)
// Uses 9-slice SVG borders, native HarfBuzz Indo-Pak shaping, and per-line zero-wrap justification.

#let data = json("../data/pages_1_3.json")

#let cfg-raw = sys.inputs.at("config", default: "{}")
#let cfg = json(bytes(cfg-raw))

#let page-w = cfg.at("page_width_mm", default: 148) * 1mm
#let page-h = cfg.at("page_height_mm", default: 210) * 1mm
#let margin-top = cfg.at("margin_top_mm", default: 12) * 1mm
#let margin-bottom = cfg.at("margin_bottom_mm", default: 11) * 1mm
#let margin-inner = cfg.at("margin_inner_mm", default: 9) * 1mm
#let margin-outer = cfg.at("margin_outer_mm", default: 13) * 1mm
#let mirror-margins = cfg.at("mirror_margins", default: true)

#let frame-style = cfg.at("frame_style", default: "classic") // classic | modern | minimal | borderless
#let font-family = cfg.at("font_family", default: "AlQuran IndoPak by QuranWBW")
#let text-field = cfg.at("text_field", default: "text_raw") // text_raw | text_standard
#let theme-name = cfg.at("theme", default: "eink") // eink | sepia | dark

#let show-line-rules = cfg.at("show_line_rules", default: true)
#let show-headers = cfg.at("show_headers", default: true)
#let show-margins = cfg.at("show_margins", default: true)
#let diacritics-mode = cfg.at("diacritics_mode", default: "full") // full | no-waqf | hifz-blank
#let base-font-scale = cfg.at("font_scale", default: 1.0)

#let clamp-len(v, lo, hi) = calc.max(lo, calc.min(hi, v))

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

// Normalize Eastern Arabic-Indic digits (0660-0669) -> Extended Arabic-Indic / Indo-Pak (06F0-06F9)
// because AlQuran IndoPak, PDMS Saleem, and Al Qalam have EMPTY outlines for 0660-0669.
// Noorehuda uses plain digits at 0660-0669 (its 06F0-06F9 include built-in circles).
#let eastern-to-urdu(s) = {
  s.replace("٠", "۰").replace("١", "۱").replace("٢", "۲").replace("٣", "۳").replace("٤", "۴").replace("٥", "۵").replace("٦", "۶").replace("٧", "۷").replace("٨", "۸").replace("٩", "۹")
}
#let urdu-to-eastern(s) = {
  s.replace("۰", "٠").replace("۱", "١").replace("۲", "٢").replace("۳", "٣").replace("۴", "٤").replace("۵", "٥").replace("۶", "٦").replace("۷", "٧").replace("۸", "٨").replace("۹", "٩")
}
#let fmt-digits(s) = {
  if font-family == "noorehuda" {
    urdu-to-eastern(s)
  } else {
    eastern-to-urdu(s)
  }
}

#let svg-packs = (
  classic-opening: (
    corner: load-themed-svg("../svg/frames/classic-opening/corner.svg"),
    edge-h: load-themed-svg("../svg/frames/classic-opening/edge-h.svg"),
    edge-v: load-themed-svg("../svg/frames/classic-opening/edge-v.svg"),
    rule-inset-ratio: 0.97,
    text-inset-ratio: 1.07,
    tile-divisor: 7.4,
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

// Unicode diacritic/waqf stripping for study modes
#let waqf-re = regex("[\u{06D6}-\u{06DC}\u{06DF}-\u{06E4}\u{06E7}-\u{06E8}\u{06EA}-\u{06ED}\u{E000}-\u{F8FF}]")
#let harakat-re = regex("[\u{0610}-\u{061A}\u{064B}-\u{065F}\u{0670}\u{06D6}-\u{06DC}\u{06DF}-\u{06E4}\u{06E7}-\u{06E8}\u{06EA}-\u{06ED}\u{E000}-\u{F8FF}]")

#let filter-arabic(s) = {
  if diacritics-mode == "no-waqf" {
    s.replace(waqf-re, "").trim()
  } else if diacritics-mode == "hifz-blank" {
    s.replace(harakat-re, "").trim()
  } else {
    s
  }
}

// Render 9-slice SVG border cleanly at exact frame dimensions (fw, fh)
#let draw-9slice(pack-key, fw, fh) = {
  let pack = svg-packs.at(pack-key)
  let approx-tile = fw / pack.tile-divisor
  let nx = calc.max(2, int(calc.round((fw - 2 * approx-tile) / approx-tile)))
  let tile-w = fw / (nx + 2)
  let inner-h = fh - 2 * tile-w
  let ny = calc.max(2, int(calc.round(inner-h / tile-w)))
  let tile-h = inner-h / ny

  box(width: fw, height: fh)[
    // 4 Corners (strictly square tile-w x tile-w)
    #place(top + left, dx: 0pt, dy: 0pt, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch"))
    #place(top + right, dx: 0pt, dy: 0pt, rotate(90deg, origin: center, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))
    #place(bottom + right, dx: 0pt, dy: 0pt, rotate(180deg, origin: center, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))
    #place(bottom + left, dx: 0pt, dy: 0pt, rotate(270deg, origin: center, image(pack.corner, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))

    // Top & bottom repeating horizontal tiles
    #for i in range(nx) {
      let x = tile-w + i * tile-w
      place(top + left, dx: x, dy: 0pt, image(pack.edge-h, format: "svg", width: tile-w, height: tile-w, fit: "stretch"))
      place(bottom + left, dx: x, dy: 0pt, rotate(180deg, origin: center, image(pack.edge-h, format: "svg", width: tile-w, height: tile-w, fit: "stretch")))
    }

    // Left & right repeating vertical tiles
    #for j in range(ny) {
      let y = tile-w + j * tile-h
      place(top + left, dx: 0pt, dy: y, image(pack.edge-v, format: "svg", width: tile-w, height: tile-h, fit: "stretch"))
      place(top + right, dx: 0pt, dy: y, rotate(180deg, origin: center, image(pack.edge-v, format: "svg", width: tile-w, height: tile-h, fit: "stretch")))
    }
  ]
}

// Compute frame geometry metrics for any preset
#let frame-metrics(layout-kind, fw) = {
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
    let approx-tile = fw / pack.tile-divisor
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

// Crisp vector ayah medallion (looks authentic and uniform across all fonts)
// Uses top-edge/bottom-edge: "bounds" so digits sit mathematically dead-center regardless of font metrics!
#let ayah-medallion(num-str, sz, ends-ruku: false) = {
  let clean-num = fmt-digits(num-str)
  let d = sz * 0.94
  let stroke-w = calc.max(0.45pt, sz * 0.052)
  let inner-w = calc.max(0.28pt, sz * 0.024)
  let is-multi = clean-num.clusters().len() >= 2
  // Font-aware digit sizing (PDMS Saleem's 06F* digits are authored at ~0.35x scale for small inline ayah signs)
  let digit-factor = if font-family == "_PDMS_Saleem_QuranFont" {
    if is-multi { 1.15 } else { 1.45 }
  } else if font-family == "noorehuda" {
    if is-multi { 0.42 } else { 0.52 }
  } else {
    if is-multi { 0.62 } else { 0.78 }
  }
  let digit-sz = sz * digit-factor
  box(width: d, height: d, baseline: 18%)[
    #place(center + horizon, circle(radius: d / 2, fill: col-bg, stroke: stroke-w + col-ink))
    #place(center + horizon, circle(radius: d / 2 - stroke-w * 1.45, fill: none, stroke: inner-w + col-ink))
    // Tiny cardinal finials matching Hafezi print medallion
    #place(top + center, dy: -stroke-w * 0.85, circle(radius: stroke-w * 0.62, fill: col-ink))
    #place(bottom + center, dy: stroke-w * 0.85, circle(radius: stroke-w * 0.62, fill: col-ink))
    #place(center + horizon, text(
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
    #if ends-ruku {
      place(top + center, dy: -sz * 0.50, text(
        font: font-family,
        size: sz * 0.46,
        fill: col-ink,
        top-edge: "bounds",
        bottom-edge: "bounds",
        dir: rtl,
        lang: "ar",
        "ع",
      ))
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
      clusters.push((kind: "end", num: w.at("display_number", default: w.text_raw), ruku: w.at("ends_ruku", default: false)))
      i += 1
    } else {
      let raw-t = w.at(text-field, default: w.text_raw)
      let t = filter-arabic(raw-t)
      if i + 1 < words.len() and words.at(i + 1).char_type == "end" {
        let ew = words.at(i + 1)
        clusters.push((
          kind: "word-end",
          text: t,
          num: ew.at("display_number", default: ew.text_raw),
          ruku: ew.at("ends_ruku", default: false),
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

#let render-cluster(c, sz) = {
  let t-style = (font: font-family, size: sz, fill: col-ink, dir: rtl, lang: "ar")
  if c.kind == "word" {
    box(text(..t-style, c.text))
  } else if c.kind == "end" {
    ayah-medallion(c.num, sz, ends-ruku: c.ruku)
  } else {
    // Keep ayah circle nestled close to the final word of the verse
    box(stack(dir: rtl, spacing: sz * 0.14,
      text(..t-style, c.text),
      ayah-medallion(c.num, sz, ends-ruku: c.ruku),
    ))
  }
}

// Measure & render one strictly single-line justified RTL line (NEVER wraps!)
#let render-mushaf-line(words, max-w, slot-h, target-sz, is-centered: false) = context {
  let clusters = build-clusters(words)
  let n = clusters.len()
  let sz = target-sz
  let min-gap = sz * 0.16

  let measure-total(s) = {
    let total = 0pt
    for c in clusters {
      total += measure(render-cluster(c, s)).width
    }
    total
  }

  let natural-w = measure-total(sz)
  let min-needed = natural-w + (if n > 1 { (n - 1) * min-gap } else { 0pt })

  // Shrink ONLY this line if denser than frame width so it NEVER wraps
  if min-needed > max-w {
    let ratio = max-w / min-needed
    sz = sz * ratio * 0.985
    min-gap = sz * 0.13
    natural-w = measure-total(sz)
    // One safety refinement pass for non-linear font hinting
    let needed2 = natural-w + (if n > 1 { (n - 1) * min-gap } else { 0pt })
    if needed2 > max-w {
      sz = sz * (max-w / needed2) * 0.985
      natural-w = measure-total(sz)
    }
  }

  let box-content = if is-centered or n <= 1 {
    align(center + horizon, stack(dir: rtl, spacing: sz * 0.25, ..clusters.map(c => render-cluster(c, sz))))
  } else {
    let gap = calc.max(0.4pt, (max-w - natural-w) / (n - 1))
    align(center + horizon, stack(dir: rtl, spacing: gap, ..clusters.map(c => render-cluster(c, sz))))
  }

  box(width: max-w, height: slot-h, box-content)
}

// 3-tier vertical Ruku 'ع' annotation used in traditional Hafezi prints
#let ruku-stamp(tiers, sz) = {
  let num-sz = sz * 0.72
  box[
    #stack(dir: ttb, spacing: sz * 0.10,
      align(center, text(font: font-family, size: num-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(tiers.at(0)))),
      align(center, text(font: font-family, size: sz * 1.18, fill: col-ink, dir: rtl, lang: "ar", "ع")),
      align(center, text(font: font-family, size: num-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(tiers.at(1)))),
      align(center, line(length: sz * 0.95, stroke: 0.45pt + col-ink)),
      align(center, text(font: font-family, size: num-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(tiers.at(2)))),
    )
  ]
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
  // Mirrored margins: odd (right-hand) page puts wider margin on outer RIGHT; even (left-hand) on outer LEFT
  let m-left = if mirror-margins and not is-odd { margin-outer } else if not mirror-margins { margin-outer } else { margin-inner }
  let m-right = if mirror-margins and is-odd { margin-outer } else if not mirror-margins { margin-inner } else { margin-inner }

  let is-opening = pg.layout_kind == "opening"
  let header-reserve = if show-headers and not is-opening { calc.max(5.5mm, page-h * 0.036) } else { 0pt }
  let footer-reserve = if show-headers and not is-opening { calc.max(5.0mm, page-h * 0.032) } else { 0pt }

  let fw = page-w - m-left - m-right
  let fh = page-h - margin-top - margin-bottom - header-reserve - footer-reserve
  let frame-x = m-left
  let frame-y = margin-top + header-reserve

  let fm = frame-metrics(pg.layout_kind, fw)
  let rule-x = frame-x + fm.rule-inset
  let rule-w = fw - 2 * fm.rule-inset
  let text-x = frame-x + fm.text-inset-x
  let text-w = fw - 2 * fm.text-inset-x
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

  // 2. Top running header & bottom footer (body pages)
  let meta-font = (font-family, "_PDMS_Saleem_QuranFont")
  let hdr-digit-font = if font-family == "_PDMS_Saleem_QuranFont" { ("AlQuran IndoPak by QuranWBW", font-family) } else { meta-font }
  if show-headers and not is-opening and pg.header != none {
    let hdr-sz = clamp-len(fw * 0.068, 7.2pt, 13.5pt)
    place(top + left, dx: frame-x + 2.0mm, dy: margin-top - 0.6mm,
      box(width: fw - 4.0mm, height: header-reserve, [
        #place(left + horizon, text(font: hdr-digit-font, size: hdr-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(pg.header.left)))
        #place(center + horizon, text(font: hdr-digit-font, size: hdr-sz * 1.12, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(pg.header.center)))
        #place(right + horizon, text(font: hdr-digit-font, size: hdr-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(pg.header.right)))
      ])
    )
  }
  if show-headers and not is-opening and pg.footer != none {
    let ftr-sz = clamp-len(fw * 0.064, 6.8pt, 12.5pt)
    place(top + left, dx: frame-x, dy: frame-y + fh + 0.5mm,
      box(width: fw, height: footer-reserve,
        align(center + horizon, text(font: hdr-digit-font, size: ftr-sz, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(pg.footer)))
      )
    )
  }

  // 3. Page body: opening (Pages 1 & 2) vs standard 15-line body (Page 3)
  if is-opening {
    let surah-h = text-h * 0.28
    let basmalah-h = text-h * 0.145
    let lines-area-h = text-h - surah-h - basmalah-h
    let slot-h = lines-area-h / pg.total_lines

    // Estimate base font size from line height & frame width
    let target-sz = calc.min(slot-h * 0.58, text-w / 8.8) * base-font-scale

    // Upper centered 3-line Surah metadata block (swap ASCII parens to ornate-safe glyphs via fallback)
    let meta-sz = target-sz * 0.78
    let title-clean = fmt-digits(pg.surah_block.title_line).replace("(", "﴾").replace(")", "﴿")
    place(top + left, dx: text-x, dy: text-y + surah-h * 0.22,
      box(width: text-w, height: surah-h * 0.68,
        align(center + horizon, stack(dir: ttb, spacing: meta-sz * 0.45,
          text(font: hdr-digit-font, size: meta-sz * 0.92, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(pg.surah_block.ayahs_label)),
          text(font: hdr-digit-font, size: meta-sz * 1.15, fill: col-ink, dir: rtl, lang: "ar", title-clean),
          text(font: hdr-digit-font, size: meta-sz * 0.92, fill: col-ink, dir: rtl, lang: "ar", fmt-digits(pg.surah_block.rukus_label)),
        ))
      )
    )

    // Centered Basmalah above Line 1
    let basmalah-txt = filter-arabic(pg.basmalah.at(text-field, default: pg.basmalah.text_raw))
    place(top + left, dx: text-x, dy: text-y + surah-h,
      box(width: text-w, height: basmalah-h,
        align(center + horizon, text(font: font-family, size: target-sz * 1.10, fill: col-ink, dir: rtl, lang: "ar", basmalah-txt))
      )
    )

    // Top rule above Line 1 (just like the scan!)
    let lines-y0 = text-y + surah-h + basmalah-h
    if show-line-rules {
      place(top + left, dx: rule-x, dy: lines-y0,
        line(length: rule-w, stroke: 0.48pt + col-rule)
      )
    }

    // 7 ruled verse lines
    for (li, ln) in pg.lines.enumerate() {
      let ly = lines-y0 + li * slot-h
      place(top + left, dx: text-x, dy: ly,
        render-mushaf-line(ln.words, text-w, slot-h, target-sz, is-centered: ln.is_centered)
      )
      if show-line-rules {
        place(top + left, dx: rule-x, dy: ly + slot-h,
          line(length: rule-w, stroke: 0.48pt + col-rule)
        )
      }
    }

    // Side-margin annotations (outside frame on outer side, reflow: true avoids clipping!)
    if show-margins {
      let ann-sz = clamp-len(fw * 0.056, 5.5pt, 10pt)
      let outer-strip-x = if pg.side == "right" { frame-x + fw + 0.8mm } else { 0.8mm }
      let outer-strip-w = if pg.side == "right" { calc.max(4mm, page-w - frame-x - fw - 1.4mm) } else { calc.max(4mm, frame-x - 1.4mm) }
      for ann in pg.margin_annotations {
        let ay = lines-y0 + (ann.line_anchor - 1.0) * slot-h
        if ann.type == "manzil" or ann.type == "juz" {
          place(top + left, dx: outer-strip-x, dy: ay - 14mm,
            box(width: outer-strip-w, height: 28mm,
              align(center + horizon, rotate(-90deg, reflow: true,
                text(font: font-family, size: ann-sz, fill: col-muted, dir: rtl, lang: "ar", fmt-digits(ann.text))
              ))
            )
          )
        } else if ann.type == "ruku" {
          place(top + left, dx: outer-strip-x, dy: ay - 10mm,
            box(width: outer-strip-w, height: 20mm,
              align(center + horizon, ruku-stamp(ann.ruku_tiers, ann-sz * 0.88))
            )
          )
        }
      }
    }
  } else {
    // Standard 15-line body page (Page 3..610)
    let slot-h = text-h / pg.total_lines
    let target-sz = calc.min(slot-h * 0.62, text-w / 13.6) * base-font-scale

    for (li, ln) in pg.lines.enumerate() {
      let ly = text-y + li * slot-h
      place(top + left, dx: text-x, dy: ly,
        render-mushaf-line(ln.words, text-w, slot-h, target-sz, is-centered: ln.is_centered)
      )
      if show-line-rules and li < pg.total_lines - 1 {
        place(top + left, dx: rule-x, dy: ly + slot-h,
          line(length: rule-w, stroke: 0.45pt + col-rule)
        )
      }
    }

    // Outer side-margin annotations (3-tier Ruku ع + وقف لازم)
    if show-margins {
      let ann-sz = clamp-len(fw * 0.056, 5.2pt, 9.5pt)
      let outer-strip-x = if pg.side == "right" { frame-x + fw + 0.6mm } else { 0.6mm }
      let outer-strip-w = if pg.side == "right" { calc.max(4mm, page-w - frame-x - fw - 1.2mm) } else { calc.max(4mm, frame-x - 1.2mm) }
      for ann in pg.margin_annotations {
        let ay = text-y + (ann.line_anchor - 1.0) * slot-h
        if ann.type == "ruku_waqf" {
          place(top + left, dx: outer-strip-x, dy: ay - 18mm,
            box(width: outer-strip-w, height: 36mm,
              align(center + horizon, rotate(-90deg, reflow: true,
                stack(dir: rtl, spacing: 1.8mm,
                  text(font: font-family, size: ann-sz * 0.85, fill: col-muted, dir: rtl, lang: "ar", "— " + ann.note),
                  text(font: font-family, size: ann-sz * 1.15, fill: col-ink, dir: rtl, lang: "ar", "ع"),
                )
              ))
            )
          )
        }
      }
    }
  }
}
