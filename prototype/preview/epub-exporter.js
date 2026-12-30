/* Authentic 15-Line Hafezi Qur'an EPUB 3.2 Fixed-Layout RTL Exporter.
 *
 * Key reader-safe architectural guarantees (for Apple Books, Moon+ Reader, Thorium, Kindle):
 *   - High-resolution canonical viewport (long edge 1260px) matching physical W:H aspect ratio
 *   - One composed vector SVG border per page kind (zero 74-tile rotated <img> grids)
 *   - Single `font-family` declaration on `body` (zero inline `font-family` attributes)
 *   - Contiguous Arabic text runs with `dir="rtl"` (no per-word Flexbox/hover-UI wrappers)
 *   - Pure CSS justification (`text-align: justify; text-align-last: justify;`), zero `scaleX()`,
 *     zero `fit-guard.js`, zero `<script>` tags
 *   - Preview-parity uniform page font sizing synced to the HTML configurator (with 0.40em/2.5em
 *     inter-word space scaling and 3% cross-engine wrap headroom so CoreText/WebKit/Kindle never
 *     wrap or clip lines)
 *   - Cover image + cover.xhtml, dual TOC (`nav.xhtml` + EPUB 2 `toc.ncx`), OCF-valid ZIP with
 *     uncompressed Store `mimetype` entry 0 and Deflate-raw compression for all other entries
 */
(() => {
  const TEXT_ENC = new TextEncoder();

  const PACK_META = {
    "classic-opening": { ruleInset: 0.97, textInset: 1.04, tileDivisor: 6.4 },
    "classic-body":    { ruleInset: 0.72, textInset: 0.94, tileDivisor: 14.2 },
    "modern-islamic":  { ruleInset: 0.79, textInset: 0.96, tileDivisor: 15.0 },
  };

  // All 19 waqf marks that overhang left in AlQuran IndoPak by QuranWBW (negative xMin even after +350 GPOS shift)
  const OVERHANG_WAQF_RE = /[\u0610\u0614\u0615\u0617\u065A\u06D6-\u06DB\u06E0\u06E3\u06E5\u06E6\u06E9-\u06EC]/;
  // Extra-wide marks (e.g., صلے U+06D6, ۥ U+06E5, ۩ U+06E9, ۪ U+06EA, ۫ U+06EB) overhanging -0.35em..-0.41em
  const WIDE_OVERHANG_WAQF_RE = /[\u06D6\u06E0\u06E5\u06E9\u06EA\u06EB]/;
  // Strip space immediately before the 19 GPOS-positioned waqf marks so WebKit (Safari / Apple Books)
  // never splits runs at U+0020; patched GPOS lookups apply identical +350 X & downward stacking.
  const WAQF_PRE_SPACE_RE = /\s+([\u0610\u0614\u0615\u0617\u065A\u06D6-\u06DB\u06E0\u06E3\u06E5\u06E6\u06E9-\u06EC])/g;
  // Preserve QUL ayah medallions (U+F500..U+F61E, U+F631..U+F63D, U+F681..U+F693), U+06DF, and
  // letter/word PUAs (U+F61F, U+F64B, U+F653, U+F657, U+F658, U+F65E, U+F664..U+F669) when stripping!
  const ANNO_PUA_STR = "\\uF63E\\uF64A\\uF64C-\\uF652\\uF654\\uF65B\\uF65D\\uF662\\uF663\\uF66A\\uF66B\\uF66D\\uF68F\\uF697\\uF699";
  const WAQF_RE = new RegExp(`[\\u0614\\u0615\\u0617\\u06D6-\\u06DC\\u06E0-\\u06E4\\u06E7-\\u06E8\\u06EA-\\u06ED${ANNO_PUA_STR}]`, "g");
  const HARAKAT_RE = new RegExp(`[\\u0610-\\u061A\\u064B-\\u065F\\u0670\\u06D6-\\u06DC\\u06E0-\\u06E4\\u06E7-\\u06E8\\u06EA-\\u06ED${ANNO_PUA_STR}]`, "g");

  function resolveMarginYPositions(annotations, linesY0, actualSlotH, minY, maxY, annSz) {
    const items = annotations.map((ann, idx) => {
      const desiredY = linesY0 + (ann.line_anchor - 1) * actualSlotH;
      let estH;
      if (ann.type === "ruku") {
        estH = annSz * 4.8;
      } else {
        const lbl = ann.type === "sajdah"
          ? (ann.subtext ? `${ann.text} (${ann.subtext})` : ann.text)
          : (ann.type === "ruku_waqf" ? `— ${ann.note} ع` : (ann.note || ann.text || ""));
        estH = Math.max(annSz * 2.4, lbl.length * annSz * 0.56);
      }
      return { ann, idx, y: desiredY, estH };
    });
    items.sort((a, b) => a.y - b.y || a.idx - b.idx);
    const gap = annSz * 0.45;
    for (let i = 1; i < items.length; i++) {
      const prev = items[i - 1];
      const cur = items[i];
      const minCur = prev.y + prev.estH / 2 + gap + cur.estH / 2;
      if (cur.y < minCur) cur.y = minCur;
    }
    if (items.length > 0) {
      const last = items[items.length - 1];
      const maxCenter = maxY - last.estH / 2;
      if (last.y > maxCenter) last.y = maxCenter;
      for (let i = items.length - 2; i >= 0; i--) {
        const next = items[i + 1];
        const cur = items[i];
        const maxCur = next.y - next.estH / 2 - gap - cur.estH / 2;
        if (cur.y > maxCur) cur.y = maxCur;
      }
      if (items[0].y < minY + items[0].estH / 2) {
        items[0].y = minY + items[0].estH / 2;
        for (let i = 1; i < items.length; i++) {
          const prev = items[i - 1];
          const cur = items[i];
          const minCur = prev.y + prev.estH / 2 + gap + cur.estH / 2;
          if (cur.y < minCur) cur.y = minCur;
        }
      }
    }
    return items;
  }

  const easternToUrdu = (s) => s.replace(/[\u0660-\u0669]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) + 0x90));
  const clampNum = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  // IEEE 802.3 CRC-32 lookup table
  const CRC_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) {
        c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      }
      t[i] = c >>> 0;
    }
    return t;
  })();

  function crc32(bytes) {
    let c = 0xFFFFFFFF;
    for (let i = 0; i < bytes.length; i++) {
      c = CRC_TABLE[(c ^ bytes[i]) & 0xFF] ^ (c >>> 8);
    }
    return (c ^ 0xFFFFFFFF) >>> 0;
  }

  function toUint8(data) {
    if (data instanceof Uint8Array) return data;
    if (data instanceof ArrayBuffer) return new Uint8Array(data);
    return TEXT_ENC.encode(String(data));
  }

  async function deflateRaw(bytes) {
    if (typeof CompressionStream === "undefined") {
      return null;
    }
    const cs = new CompressionStream("deflate-raw");
    const writer = cs.writable.getWriter();
    writer.write(bytes);
    writer.close();
    const reader = cs.readable.getReader();
    const chunks = [];
    let total = 0;
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      chunks.push(value);
      total += value.byteLength;
    }
    const out = new Uint8Array(total);
    let off = 0;
    for (const c of chunks) {
      out.set(c, off);
      off += c.byteLength;
    }
    return out;
  }

  // OCF-compliant ZIP writer: entry 0 (`mimetype`) strictly Store (method 0), all others Deflate (method 8)
  async function buildZipAsync(entries) {
    const localParts = [];
    const centralParts = [];
    let offset = 0;

    for (const entry of entries) {
      const nameBytes = TEXT_ENC.encode(entry.path);
      const raw = toUint8(entry.data);
      const crc = crc32(raw);
      const isMime = entry.path === "mimetype";

      let payload = raw;
      let method = 0;
      if (!isMime) {
        try {
          const compressed = await deflateRaw(raw);
          if (compressed && compressed.length < raw.length) {
            payload = compressed;
            method = 8;
          }
        } catch {
          // Fallback cleanly to Store (method 0) if CompressionStream fails
          payload = raw;
          method = 0;
        }
      }

      const compLen = payload.length;
      const uncompLen = raw.length;
      const flags = isMime ? 0 : 0x0800;

      // Local File Header (30 bytes + filename)
      const lfh = new Uint8Array(30 + nameBytes.length);
      const lv = new DataView(lfh.buffer);
      lv.setUint32(0, 0x04034b50, true);
      lv.setUint16(4, 20, true);
      lv.setUint16(6, flags, true);
      lv.setUint16(8, method, true);
      lv.setUint16(10, 0, true);
      lv.setUint16(12, 0x5421, true);
      lv.setUint32(14, crc, true);
      lv.setUint32(18, compLen, true);
      lv.setUint32(22, uncompLen, true);
      lv.setUint16(26, nameBytes.length, true);
      lv.setUint16(28, 0, true);
      lfh.set(nameBytes, 30);

      localParts.push(lfh, payload);

      // Central Directory Header (46 bytes + filename)
      const cdh = new Uint8Array(46 + nameBytes.length);
      const cv = new DataView(cdh.buffer);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);
      cv.setUint16(6, 20, true);
      cv.setUint16(8, flags, true);
      cv.setUint16(10, method, true);
      cv.setUint16(12, 0, true);
      cv.setUint16(14, 0x5421, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, compLen, true);
      cv.setUint32(24, uncompLen, true);
      cv.setUint16(28, nameBytes.length, true);
      cv.setUint16(30, 0, true);
      cv.setUint16(32, 0, true);
      cv.setUint16(34, 0, true);
      cv.setUint16(36, 0, true);
      cv.setUint32(38, 0, true);
      cv.setUint32(42, offset, true);
      cdh.set(nameBytes, 46);

      centralParts.push(cdh);
      offset += lfh.length + compLen;
    }

    const cdSize = centralParts.reduce((s, p) => s + p.length, 0);
    const eocd = new Uint8Array(22);
    const ev = new DataView(eocd.buffer);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(4, 0, true);
    ev.setUint16(6, 0, true);
    ev.setUint16(8, entries.length, true);
    ev.setUint16(10, entries.length, true);
    ev.setUint32(12, cdSize, true);
    ev.setUint32(16, offset, true);
    ev.setUint16(20, 0, true);

    const out = new Uint8Array(offset + cdSize + eocd.length);
    let pos = 0;
    for (const part of localParts) { out.set(part, pos); pos += part.length; }
    for (const part of centralParts) { out.set(part, pos); pos += part.length; }
    out.set(eocd, pos);
    return out;
  }

  function escapeXml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&apos;");
  }

  function themeSvg(rawSvg, pal) {
    return rawSvg.replaceAll("#111111", pal.ink).replaceAll("#FFFFFF", pal.bg);
  }

  function filterArabic(str, diacritics) {
    if (diacritics === "no-waqf") return str.replace(WAQF_RE, "").replace(/\s+/g, " ").trim();
    if (diacritics === "hifz-blank") return str.replace(HARAKAT_RE, "").replace(/\s+/g, " ").trim();
    return str.replace(WAQF_PRE_SPACE_RE, "$1");
  }

  // Parse a tile SVG into { vbW, vbH, defsInner, bodyInner }
  function extractSvgTileParts(rawSvg) {
    const vbMatch = rawSvg.match(/viewBox="\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)\s*"/i);
    const vbW = vbMatch ? parseFloat(vbMatch[1]) : 40;
    const vbH = vbMatch ? parseFloat(vbMatch[2]) : 40;

    // Strip outer <svg ...>...</svg>
    let inner = rawSvg
      .replace(/^[\s\S]*?<svg[^>]*>/i, "")
      .replace(/<\/svg>\s*$/i, "");

    const defsChunks = [];
    inner = inner.replace(/<defs\b[^>]*>([\s\S]*?)<\/defs>/gi, (_, d) => {
      defsChunks.push(d.trim());
      return "";
    });

    return {
      vbW,
      vbH,
      defsInner: defsChunks.join("\n"),
      bodyInner: inner.trim(),
    };
  }

  // Compose an entire 9-slice Hafezi border frame into ONE crisp standalone vector SVG
  function composeFrameSvg(pack, packKey, fw, fh, pal) {
    const meta = PACK_META[packKey];
    const approxTile = Math.min(fw / meta.tileDivisor, fh / 3.5);
    const nx = Math.max(2, Math.round((fw - 2 * approxTile) / approxTile));
    const tileW = fw / (nx + 2);
    const innerH = fh - 2 * tileW;
    const ny = Math.max(1, Math.round(innerH / tileW));
    const tileH = innerH / ny;

    const cParts = extractSvgTileParts(themeSvg(pack.corner, pal));
    const hParts = extractSvgTileParts(themeSvg(pack.edgeH, pal));
    const vParts = extractSvgTileParts(themeSvg(pack.edgeV, pal));

    const defsBody = [
      cParts.defsInner,
      hParts.defsInner,
      vParts.defsInner,
      `<g id="tile-c">${cParts.bodyInner}</g>`,
      `<g id="tile-h">${hParts.bodyInner}</g>`,
      `<g id="tile-v">${vParts.bodyInner}</g>`,
    ].filter(Boolean).join("\n");

    const f2 = (n) => Number(n.toFixed(2));
    const f4 = (n) => Number(n.toFixed(4));

    const useTile = (id, vbW, vbH, x, y, w, h, rotDeg) => {
      const cx = x + w / 2;
      const cy = y + h / 2;
      const sx = w / vbW;
      const sy = h / vbH;
      const tf = rotDeg
        ? `translate(${f2(cx)},${f2(cy)}) rotate(${rotDeg}) translate(${f2(-w / 2)},${f2(-h / 2)}) scale(${f4(sx)},${f4(sy)})`
        : `translate(${f2(x)},${f2(y)}) scale(${f4(sx)},${f4(sy)})`;
      return `  <g transform="${tf}"><use xlink:href="#${id}" href="#${id}"/></g>`;
    };

    const uses = [];
    // Edge tiles first with 0.8px overlap along tile axis for zero seams
    const ov = 0.8;
    for (let i = 0; i < nx; i++) {
      const x = tileW + i * tileW;
      uses.push(useTile("tile-h", hParts.vbW, hParts.vbH, x - ov / 2, 0, tileW + ov, tileW, 0));
      uses.push(useTile("tile-h", hParts.vbW, hParts.vbH, x - ov / 2, fh - tileW, tileW + ov, tileW, 180));
    }
    for (let j = 0; j < ny; j++) {
      const y = tileW + j * tileH;
      uses.push(useTile("tile-v", vParts.vbW, vParts.vbH, 0, y - ov / 2, tileW, tileH + ov, 0));
      uses.push(useTile("tile-v", vParts.vbW, vParts.vbH, fw - tileW, y - ov / 2, tileW, tileH + ov, 180));
    }
    // Corner tiles last on top
    uses.push(useTile("tile-c", cParts.vbW, cParts.vbH, 0, 0, tileW, tileW, 0));
    uses.push(useTile("tile-c", cParts.vbW, cParts.vbH, fw - tileW, 0, tileW, tileW, 90));
    uses.push(useTile("tile-c", cParts.vbW, cParts.vbH, fw - tileW, fh - tileW, tileW, tileW, 180));
    uses.push(useTile("tile-c", cParts.vbW, cParts.vbH, 0, fh - tileW, tileW, tileW, 270));

    const svg = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 ${f2(fw)} ${f2(fh)}" width="${Math.round(fw)}" height="${Math.round(fh)}" shape-rendering="geometricPrecision">
<defs>
${defsBody}
</defs>
${uses.join("\n")}
</svg>
`;
    return { svg, tileW, ruleInset: tileW * meta.ruleInset, textInsetX: tileW * meta.textInset, textInsetY: tileW * meta.textInset };
  }

  // Build reader-safe contiguous Arabic line HTML (zero per-word Flexbox wrappers!)
  function buildLineInnerHtml(words, { textField, diacritics }) {
    const out = [];
    let i = 0;
    while (i < words.length) {
      const w = words[i];
      if (w.char_type === "end") {
        out.push(buildEndTokenHtml(w, diacritics, " cl"));
        i++;
        continue;
      }

      const rawTxt = w[textField] || w.text_qul;
      const filtered = filterArabic(rawTxt, diacritics);
      const esc = escapeXml(filtered);
      const isPaired = i + 1 < words.length && words[i + 1].char_type === "end";
      const topCls = isPaired ? "" : " cl";

      let wordHtml = esc;
      if (WIDE_OVERHANG_WAQF_RE.test(filtered)) {
        wordHtml = `<span class="overhang-waqf-wide${topCls}">${esc}</span>`;
      } else if (OVERHANG_WAQF_RE.test(filtered)) {
        wordHtml = `<span class="overhang-waqf${topCls}">${esc}</span>`;
      } else if (filtered.includes(" ")) {
        // Prevent text-align: justify from stretching any internal space inside a word
        wordHtml = `<span class="word-nb${topCls}">${esc}</span>`;
      } else if (!isPaired) {
        wordHtml = `<span class="w cl">${esc}</span>`;
      }

      if (diacritics === "full" && w.inline_waqf_plain) {
        const capCls = w.inline_waqf_plain === "ع" ? "is-ruku" : "is-waqf-lazim";
        const padCls = WIDE_OVERHANG_WAQF_RE.test(filtered) ? "overhang-waqf-wide" : "overhang-waqf";
        wordHtml = `<span class="${padCls} inline-waqf-wrap${topCls}">${esc}<span class="inline-waqf-cap ${capCls}" aria-hidden="true">${escapeXml(w.inline_waqf_plain)}</span></span>`;
      }

      if (isPaired) {
        const endHtml = buildEndTokenHtml(words[i + 1], diacritics);
        out.push(`<span class="end-pair cl">${wordHtml}&#x200A;${endHtml}</span>`);
        i += 2;
      } else {
        out.push(wordHtml);
        i++;
      }
    }
    return out.join(" ");
  }

  function buildEndTokenHtml(endWord, diacritics, extraClass = "") {
    const hasCap = diacritics === "full" && !endWord.has_embedded_cap && (endWord.ends_ruku || endWord.has_waqf_lazim);
    const capTxt = endWord.ends_ruku ? "ع" : "م";
    const capCls = endWord.ends_ruku ? "is-ruku" : "is-waqf-lazim";
    const capHtml = hasCap ? `<span class="waqf-cap ${capCls}" aria-hidden="true">${capTxt}</span>` : "";

    const glyph = escapeXml(filterArabic(endWord.text_qul || "", diacritics));
    return `<span class="native-end${extraClass}">${glyph}${capHtml}</span>`;
  }

  // Compute exact Hafezi geometry for a page at canonical EPUB pixel resolution
  function computePageGeometry(pg, state, pxPerMm, frameSvgCache, svgCache, pal) {
    const isOdd = pg.page_number % 2 === 1;
    const isOpening = pg.layout_kind === "opening";
    const sidePadMm = state.showMargins ? clampNum(state.w * 0.036, 3.6, 5.2) : 0;
    const bindMm = state.mirrorBinding ? 4.0 : 0;
    const mLeftMm = state.marginMm + sidePadMm + (isOdd ? bindMm : 0);
    const mRightMm = state.marginMm + sidePadMm + (!isOdd ? bindMm : 0);

    const vw = Math.round(state.w * pxPerMm);
    const vh = Math.round(state.h * pxPerMm);
    const hdrReserve = state.showHeaders && !isOpening ? clampNum(vh * 0.034, 4.6 * pxPerMm, 6.4 * pxPerMm) : 0;
    const ftrReserve = state.showHeaders && !isOpening ? clampNum(vh * 0.028, 4.0 * pxPerMm, 5.6 * pxPerMm) : 0;

    const frameX = mLeftMm * pxPerMm;
    const frameY = state.marginMm * pxPerMm + hdrReserve;
    const fw = vw - (mLeftMm + mRightMm) * pxPerMm;
    const fh = vh - 2 * state.marginMm * pxPerMm - hdrReserve - ftrReserve;

    let ruleInset = 0;
    let textInsetX = 1.5 * pxPerMm;
    let textInsetY = 1.2 * pxPerMm;
    let tileW = 0;
    let packKey = null;
    let frameHref = null;

    if (state.frame === "minimal") {
      ruleInset = 0.6 * pxPerMm;
      textInsetX = 2.2 * pxPerMm;
      textInsetY = 1.8 * pxPerMm;
    } else if (state.frame === "borderless") {
      ruleInset = 0;
      textInsetX = 0.5 * pxPerMm;
      textInsetY = 0.5 * pxPerMm;
    } else if (state.frame === "classic" || state.frame === "modern") {
      packKey = state.frame === "modern" ? "modern-islamic" : (isOpening ? "classic-opening" : "classic-body");
      const cacheKey = `${packKey}:${Math.round(fw)}x${Math.round(fh)}`;
      let composed = frameSvgCache.get(cacheKey);
      if (!composed) {
        const pack = svgCache.get(packKey);
        const built = composeFrameSvg(pack, packKey, fw, fh, pal);
        const href = `images/frame-${packKey}-${Math.round(fw)}x${Math.round(fh)}.svg`;
        composed = { ...built, href };
        frameSvgCache.set(cacheKey, composed);
      }
      frameHref = composed.href;
      tileW = composed.tileW;
      ruleInset = composed.ruleInset;
      textInsetX = composed.textInsetX;
      textInsetY = composed.textInsetY;
    }

    const ruleX = frameX + ruleInset;
    const ruleW = fw - 2 * ruleInset;
    const textY = frameY + textInsetY;
    const textH = fh - 2 * textInsetY;
    const scaleT = clampNum((state.fontScale - 1.0) / 0.30, 0.0, 1.0);

    let activeX, activeW, ruleBoxX, ruleBoxW, slotHRef, actualSlotH, linesY0;
    let basmalahH = 0;
    let surahH = 0;

    if (isOpening) {
      const innerX = ruleX;
      const innerW = ruleW;
      const activeGutter = innerW * (0.055 - 0.033 * scaleT);
      activeW = innerW - 2 * activeGutter;
      activeX = innerX + activeGutter;
      ruleBoxX = activeX;
      ruleBoxW = activeW;
      slotHRef = (textH * 0.45) / pg.total_lines;
      const linesAreaH = textH * 0.45 * state.lineTightness;
      actualSlotH = linesAreaH / pg.total_lines;
      basmalahH = textH * 0.145;
      surahH = (textH - linesAreaH - basmalahH) * 0.78;
      linesY0 = textY + surahH + basmalahH;
    } else {
      let activeInsetX = textInsetX;
      if (packKey !== null) {
        const meta = PACK_META[packKey];
        const relaxedInsetX = tileW * (meta.ruleInset + 0.12);
        activeInsetX = textInsetX - (textInsetX - relaxedInsetX) * scaleT;
      }
      activeX = frameX + activeInsetX;
      activeW = fw - 2 * activeInsetX;
      ruleBoxX = ruleX;
      ruleBoxW = ruleW;
      const gridLines = pg.grid_lines || 15;
      slotHRef = textH / gridLines;
      const bodyLinesH = Math.min(textH, textH * state.lineTightness);
      linesY0 = textY + (textH - bodyLinesH) / 2;
      actualSlotH = bodyLinesH / gridLines;
    }

    return {
      vw,
      vh,
      isOpening,
      sidePadMm,
      hdrReserve,
      ftrReserve,
      frameX,
      frameY,
      fw,
      fh,
      frameHref,
      ruleX,
      ruleW,
      ruleBoxX,
      ruleBoxW,
      textY,
      textH,
      activeX,
      activeW,
      slotHRef,
      actualSlotH,
      linesY0,
      basmalahH,
      surahH,
      packKey,
    };
  }

  function buildStylesCss(vw, vh, pal, fontDeclarations, primaryFamily) {
    return `/* Authentic 15-Line Hafezi Qur'an — Fixed-Layout RTL EPUB 3.2 */
${fontDeclarations.join("\n")}

*, *::before, *::after {
  box-sizing: border-box;
}

html, body {
  margin: 0;
  padding: 0;
  width: ${vw}px;
  height: ${vh}px;
  overflow: hidden;
  background-color: ${pal.bg};
  color: ${pal.ink};
  font-family: "${primaryFamily}", serif;
  direction: rtl;
  -webkit-text-size-adjust: none;
  text-size-adjust: none;
}

.mushaf-sheet {
  position: relative;
  width: ${vw}px;
  height: ${vh}px;
  overflow: hidden;
  background-color: ${pal.bg};
  color: ${pal.ink};
}

.frame-svg {
  position: absolute;
  display: block;
  max-width: none;
  max-height: none;
  border: 0;
}

.frame-minimal {
  position: absolute;
  border: 2px solid ${pal.ink};
}
.frame-minimal-inner {
  position: absolute;
  top: 4px;
  right: 4px;
  bottom: 4px;
  left: 4px;
  border: 1px solid ${pal.ink};
}

.running-header {
  position: absolute;
  direction: rtl;
  text-align: center;
  color: ${pal.ink};
  white-space: nowrap;
}
.hdr-right {
  float: right;
  text-align: right;
}
.hdr-left {
  float: left;
  text-align: left;
}
.hdr-center {
  display: inline-block;
  font-size: 1.1em;
}

.running-footer {
  position: absolute;
  text-align: center;
  direction: rtl;
  color: ${pal.ink};
  white-space: nowrap;
}

.surah-meta-block {
  position: absolute;
  text-align: center;
  direction: rtl;
  color: ${pal.ink};
}
.sm-row {
  white-space: nowrap;
  line-height: 1.38;
}

.basmalah-block {
  position: absolute;
  text-align: center;
  direction: rtl;
  color: ${pal.ink};
  white-space: nowrap;
}
.basmalah-svg {
  display: inline-block;
  vertical-align: top;
  border: 0;
  max-width: none;
  max-height: none;
}

.surah-banner-block {
  position: absolute;
  overflow: visible;
}
.surah-banner-band {
  position: absolute;
  left: 0;
  width: 100%;
}
.surah-banner-svg {
  position: absolute;
  top: 0;
  left: 0;
  display: block;
  border: 0;
  max-width: none;
  max-height: none;
}
.surah-banner-minimal {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  border: 2px solid ${pal.ink};
}
.surah-banner-minimal-inner {
  position: absolute;
  top: 4px;
  right: 4px;
  bottom: 4px;
  left: 4px;
  border: 1px solid ${pal.ink};
}
.surah-banner-plain {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  border-top: 1px solid ${pal.rule};
  border-bottom: 1px solid ${pal.rule};
}
.surah-banner-cell {
  position: absolute;
  text-align: center;
  direction: rtl;
  white-space: nowrap;
  color: ${pal.ink};
}
.surah-banner-side {
  position: absolute;
  text-align: center;
  direction: rtl;
  white-space: nowrap;
  color: ${pal.ink};
}
.surah-banner-basmalah {
  position: absolute;
  text-align: center;
  direction: rtl;
  white-space: nowrap;
  color: ${pal.ink};
}

.h-rule {
  position: absolute;
  height: 0;
  border-top: 1px solid ${pal.rule};
}

.lines-layer {
  position: absolute;
  top: 0;
  left: 0;
  width: ${vw}px;
  height: ${vh}px;
}

.mushaf-line {
  position: absolute;
  direction: rtl;
  text-align: justify;
  text-align-last: justify;
  -webkit-text-align-last: justify;
  overflow: visible;
  color: ${pal.ink};
  font-size: 0.40em;
}
.mushaf-line.centered {
  text-align: center;
  text-align-last: center;
  -webkit-text-align-last: center;
  font-size: 1em;
}
.mushaf-line .cl {
  font-size: 2.5em;
}
.mushaf-line.centered .cl {
  font-size: 1em;
}
.w {
  white-space: nowrap;
}

.word-nb,
.overhang-waqf,
.overhang-waqf-wide {
  display: inline-block;
  white-space: nowrap;
  text-align: right;
  text-align-last: auto;
}
.overhang-waqf {
  padding-left: 0.27em;
}
.overhang-waqf-wide {
  padding-left: 0.36em;
}
.inline-waqf-wrap {
  position: relative;
}
.inline-waqf-cap {
  position: absolute;
  left: 0.14em;
  bottom: 80%;
  font-size: 0.42em;
  line-height: 1;
  color: ${pal.ink};
}

.end-pair {
  display: inline-block;
  white-space: nowrap;
  text-align: right;
  text-align-last: auto;
}

.native-end {
  position: relative;
  display: inline-block;
  line-height: 1;
  white-space: nowrap;
  text-align: right;
  text-align-last: auto;
}

.native-end .waqf-cap {
  position: absolute;
  left: 50%;
  margin-left: -0.5em;
  width: 1em;
  text-align: center;
  line-height: 1;
  color: ${pal.ink};
}
.native-end .waqf-cap.is-ruku {
  top: auto;
  bottom: 78%;
  font-size: 0.34em;
}
.native-end .waqf-cap.is-waqf-lazim {
  top: auto;
  bottom: 70%;
  font-size: 0.48em;
}

.margin-rot {
  position: absolute;
  text-align: center;
  direction: rtl;
  color: ${pal.muted};
  white-space: nowrap;
  -webkit-transform: rotate(-90deg);
  transform: rotate(-90deg);
  -webkit-transform-origin: center center;
  transform-origin: center center;
}
.margin-ruku {
  position: absolute;
  text-align: center;
  direction: rtl;
  color: ${pal.muted};
  line-height: 1.15;
}
.ruku-tier {
  font-size: 0.78em;
  line-height: 1.15;
}
.ruku-ain {
  font-size: 1.15em;
  line-height: 1.1;
  color: ${pal.ink};
}
.ruku-bar {
  width: 0.9em;
  height: 0;
  border-top: 1px solid ${pal.ink};
  margin: 0.12em auto;
}

body.cover-body {
  margin: 0;
  padding: 0;
  width: ${vw}px;
  height: ${vh}px;
  overflow: hidden;
  text-align: center;
}
.cover-img {
  display: block;
  width: ${vw}px;
  height: ${vh}px;
  max-width: none;
  max-height: none;
}
`;
  }

  // Generate crisp theme-matched Hafezi cover PNG via offscreen <canvas>
  async function generateCoverPng(vw, vh, state, primaryFamily, subtitleLabel = "FULL 610-PAGE MUSHAF") {
    const canvas = document.createElement("canvas");
    canvas.width = vw;
    canvas.height = vh;
    const ctx = canvas.getContext("2d");

    const palettes = {
      eink:  { c0: "#1a4a33", c1: "#0c271a", c2: "#06160e", gold: "#d9b769", ink: "#f7e8c1", sub: "#e2c47b", card: "rgba(7,26,17,0.58)" },
      sepia: { c0: "#4c3522", c1: "#2d1d11", c2: "#1a1009", gold: "#dfb874", ink: "#f9ecd2", sub: "#e6c98a", card: "rgba(32,20,11,0.56)" },
      dark:  { c0: "#1c222b", c1: "#10141b", c2: "#080a0e", gold: "#c9b382", ink: "#f0e8d5", sub: "#d4c39b", card: "rgba(10,13,18,0.62)" },
    };
    const cp = palettes[state.theme] || palettes.eink;

    const grad = ctx.createRadialGradient(vw * 0.5, vh * 0.42, vw * 0.08, vw * 0.5, vh * 0.5, Math.max(vw, vh) * 0.72);
    grad.addColorStop(0, cp.c0);
    grad.addColorStop(0.65, cp.c1);
    grad.addColorStop(1, cp.c2);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, vw, vh);

    const pad = Math.round(vw * 0.048);
    ctx.strokeStyle = cp.gold;
    ctx.lineWidth = Math.max(2, vw * 0.0045);
    ctx.strokeRect(pad, pad, vw - pad * 2, vh - pad * 2);
    ctx.lineWidth = Math.max(1.2, vw * 0.002);
    ctx.strokeRect(pad + vw * 0.014, pad + vw * 0.014, vw - (pad + vw * 0.014) * 2, vh - (pad + vw * 0.014) * 2);

    // Center medallion card
    const cardW = vw * 0.78;
    const cardH = vh * 0.42;
    const cardX = (vw - cardW) / 2;
    const cardY = vh * 0.23;
    ctx.fillStyle = cp.card;
    ctx.strokeStyle = cp.gold;
    ctx.lineWidth = Math.max(2, vw * 0.0032);
    ctx.beginPath();
    const r = Math.min(28, vw * 0.032);
    ctx.roundRect(cardX, cardY, cardW, cardH, r);
    ctx.fill();
    ctx.stroke();

    ctx.lineWidth = Math.max(1, vw * 0.0014);
    ctx.beginPath();
    ctx.roundRect(cardX + 9, cardY + 9, cardW - 18, cardH - 18, Math.max(12, r - 6));
    ctx.stroke();

    ctx.direction = "rtl";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    // Basmalah
    const bmSz = Math.round(Math.min(cardW * 0.072, cardH * 0.095));
    ctx.fillStyle = cp.sub;
    ctx.font = `${bmSz}px "${primaryFamily}", serif`;
    ctx.fillText("بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِیْمِ", vw / 2, cardY + cardH * 0.22);

    // Title
    const titleSz = Math.round(Math.min(cardW * 0.16, cardH * 0.22));
    ctx.fillStyle = cp.ink;
    ctx.font = `${titleSz}px "${primaryFamily}", serif`;
    ctx.fillText("الْقُرْآنُ الْكَرِیْمُ", vw / 2, cardY + cardH * 0.52);

    // Hairline divider
    ctx.strokeStyle = cp.gold;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(vw / 2 - cardW * 0.26, cardY + cardH * 0.72);
    ctx.lineTo(vw / 2 + cardW * 0.26, cardY + cardH * 0.72);
    ctx.stroke();

    // Subtitle
    const subArSz = Math.round(Math.min(cardW * 0.06, cardH * 0.078));
    ctx.fillStyle = cp.sub;
    ctx.font = `${subArSz}px "${primaryFamily}", serif`;
    ctx.fillText("مُصْحَفُ الْحِفْظِ (۱۵ سَطْراً)", vw / 2, cardY + cardH * 0.84);

    // Footer metadata (LTR)
    ctx.direction = "ltr";
    const metaSz = Math.max(12, Math.round(vw * 0.022));
    ctx.fillStyle = cp.ink;
    ctx.globalAlpha = 0.82;
    ctx.font = `600 ${metaSz}px ui-sans-serif, system-ui, -apple-system, sans-serif`;
    ctx.fillText("15-LINE HAFEZI QUR'AN  ·  FIXED-LAYOUT RTL", vw / 2, vh * 0.80);
    ctx.font = `400 ${Math.round(metaSz * 0.88)}px ui-sans-serif, system-ui, -apple-system, sans-serif`;
    ctx.fillText(`${state.preset.toUpperCase()}  ·  ${subtitleLabel}`, vw / 2, vh * 0.80 + metaSz * 1.9);
    ctx.globalAlpha = 1;

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    if (!blob) throw new Error("Failed to encode EPUB cover JPEG");
    return new Uint8Array(await blob.arrayBuffer());
  }

  function buildContainerXml() {
    return `<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
`;
  }

  function buildAppleDisplayOptionsXml() {
    return `<?xml version="1.0" encoding="UTF-8"?>
<display_options>
  <platform name="*">
    <option name="specified-fonts">true</option>
    <option name="fixed-layout">true</option>
    <option name="orientation-lock">none</option>
    <option name="open-to-spread">true</option>
  </platform>
</display_options>
`;
  }

  function buildCoverXhtml(vw, vh) {
    return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="ar" lang="ar" dir="rtl">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=${vw}, height=${vh}"/>
  <title>Cover</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body class="cover-body">
  <img class="cover-img" src="images/cover.jpeg" width="${vw}" height="${vh}" alt="15-Line Hafezi Qur'an Cover"/>
</body>
</html>
`;
  }

  function buildNavXhtml(bookmarks, pageNums) {
    const tocItems = [
      '        <li><a href="cover.xhtml">Cover — الغلاف</a></li>',
      ...(bookmarks || []).map((bm) =>
        `        <li><a href="page-${bm.page}.xhtml">${escapeXml(bm.title)}</a></li>`
      ),
    ].join("\n");
    const pageItems = pageNums.map((p) =>
      `        <li><a href="page-${p}.xhtml">${p}</a></li>`
    ).join("\n");

    return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="ar" lang="ar" dir="rtl">
<head>
  <meta charset="utf-8"/>
  <title>Contents</title>
</head>
<body>
  <nav epub:type="toc" id="toc">
    <h1>Contents</h1>
    <ol>
${tocItems}
    </ol>
  </nav>
  <nav epub:type="landmarks" id="landmarks" hidden="hidden">
    <ol>
      <li><a epub:type="cover" href="cover.xhtml">Cover</a></li>
      <li><a epub:type="toc" href="nav.xhtml">Contents</a></li>
      <li><a epub:type="bodymatter" href="page-${pageNums[0]}.xhtml">Start of Mushaf</a></li>
    </ol>
  </nav>
  <nav epub:type="page-list" id="page-list" hidden="hidden">
    <ol>
${pageItems}
    </ol>
  </nav>
</body>
</html>
`;
  }

  function buildTocNcx(bookmarks, pageCount, uid, title) {
    let play = 1;
    const points = [
      `    <navPoint id="np-cover" playOrder="${play++}"><navLabel><text>Cover</text></navLabel><content src="cover.xhtml"/></navPoint>`,
      ...(bookmarks || []).map((bm, idx) =>
        `    <navPoint id="np-bm-${idx + 1}" playOrder="${play++}"><navLabel><text>${escapeXml(bm.title)}</text></navLabel><content src="page-${bm.page}.xhtml"/></navPoint>`
      ),
    ].join("\n");

    return `<?xml version="1.0" encoding="UTF-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="ar">
  <head>
    <meta name="dtb:uid" content="${escapeXml(uid)}"/>
    <meta name="dtb:depth" content="1"/>
    <meta name="dtb:totalPageCount" content="${pageCount}"/>
    <meta name="dtb:maxPageNumber" content="${pageCount}"/>
  </head>
  <docTitle><text>${escapeXml(title)}</text></docTitle>
  <navMap>
${points}
  </navMap>
</ncx>
`;
  }

  function buildContentOpf({ uid, title, orientation, manifestItems, spineItems, firstPageHref = "page-1.xhtml" }) {
    const nowIso = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
    const manifestXml = manifestItems.map((it) => {
      const props = it.properties ? ` properties="${it.properties}"` : "";
      return `    <item id="${escapeXml(it.id)}" href="${escapeXml(it.href)}" media-type="${escapeXml(it.mediaType)}"${props}/>`;
    }).join("\n");
    const spineXml = spineItems.map((sp) => {
      const props = sp.properties ? ` properties="${sp.properties}"` : "";
      return `    <itemref idref="${escapeXml(sp.idref)}"${props}/>`;
    }).join("\n");

    return `<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="pub-id" xml:lang="ar" prefix="rendition: http://www.idpf.org/vocab/rendition/#">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="pub-id">${escapeXml(uid)}</dc:identifier>
    <dc:title>${escapeXml(title)}</dc:title>
    <dc:language>ar</dc:language>
    <dc:creator>GetYourMushaf (QUL Indopak Qudratullah)</dc:creator>
    <meta property="dcterms:modified">${nowIso}</meta>
    <meta name="cover" content="cover-img"/>
    <meta name="primary-writing-mode" content="horizontal-rl"/>
    <meta property="rendition:layout">pre-paginated</meta>
    <meta property="rendition:orientation">${orientation}</meta>
    <meta property="rendition:spread">auto</meta>
  </metadata>
  <manifest>
${manifestXml}
  </manifest>
  <spine toc="ncx" page-progression-direction="rtl">
${spineXml}
  </spine>
  <guide>
    <reference type="cover" title="Cover" href="cover.xhtml"/>
    <reference type="toc" title="Table of Contents" href="nav.xhtml"/>
    <reference type="text" title="Start of Mushaf" href="${escapeXml(firstPageHref)}"/>
  </guide>
</package>
`;
  }

  async function exportFixedLayoutEpub(options) {
    const {
      sheets,
      pxPerMm,
      state,
      fontMeta,
      dataset,
      manifest,
      pages: explicitPages,
      themes,
      svgCache,
      basmalahCache,
      surahBannerCache,
    } = options;

    const pal = themes[state.theme] || themes.eink;
    const primaryFamily = fontMeta.family;
    const textField = fontMeta.text_field || "text_qul";
    const metaRoot = manifest || (dataset && dataset.meta) || { bookmarks: [], total_pages: 610 };
    const pages = explicitPages || (dataset && dataset.pages) || [];

    // High-res canonical viewport: long edge fixed at 1260px preserving exact physical W:H ratio
    const epubPxPerMm = 1260 / Math.max(state.w, state.h);
    const vw = Math.round(state.w * epubPxPerMm);
    const vh = Math.round(state.h * epubPxPerMm);
    const orientation = state.w > state.h ? "landscape" : "portrait";

    // Lookup map of HTML preview's fitted font size (mm) per page
    const previewPageSzMm = new Map();
    if (Array.isArray(sheets) && pxPerMm > 0) {
      for (const sh of sheets) {
        const pnum = Number(sh?.dataset?.page);
        const psz = sh?._fit?.pageSz || parseFloat(sh?.dataset?.pageFontSize || "0");
        if (pnum > 0 && psz > 0) {
          previewPageSzMm.set(pnum, psz / pxPerMm);
        }
      }
    }

    // Bundle active IndoPak Nastaleeq font
    const fontEntries = [];
    const fontDeclarations = [];
    if (fontMeta.file) {
      const buf = await fetch(`../fonts/${fontMeta.file}`).then((r) => {
        if (!r.ok) throw new Error(`Failed to load font ${fontMeta.file} (HTTP ${r.status})`);
        return r.arrayBuffer();
      });
      const href = `fonts/${fontMeta.file}`;
      fontEntries.push({
        id: `font-${fontMeta.id}`,
        href,
        mediaType: "font/ttf",
        data: new Uint8Array(buf),
      });
      fontDeclarations.push(
        `@font-face { font-family: "${fontMeta.family}"; src: url("${href}") format("truetype"); font-weight: normal; font-style: normal; }`
      );
    }

    // Ensure font is loaded before measuring natural widths
    if (document.fonts && document.fonts.load) {
      await document.fonts.load(`36px "${primaryFamily}"`);
      await document.fonts.ready;
    }

    // Compose deduplicated vector frame SVGs and compute per-page geometry
    const frameSvgCache = new Map();
    const bannerSvgCache = new Map();
    const pageInfos = pages.map((pg) => {
      const geom = computePageGeometry(pg, state, epubPxPerMm, frameSvgCache, svgCache, pal);
      const linesHtml = pg.lines.map((ln) => {
        const ltype = ln.line_type || "ayah";
        if (ltype !== "ayah") {
          return {
            lineNumber: ln.line_number,
            lineType: ltype,
            isCentered: true,
            rawLine: ln,
            html: "",
          };
        }
        return {
          lineNumber: ln.line_number,
          lineType: "ayah",
          isCentered: Boolean(ln.is_centered),
          rawLine: ln,
          html: buildLineInnerHtml(ln.words, {
            textField,
            diacritics: state.diacritics,
          }),
        };
      });
      return { pg, geom, linesHtml };
    });

    // Measure natural single-line width at refSz = 36px with exact EPUB inline CSS rules
    const refSz = 36;
    const probeHost = document.createElement("div");
    probeHost.style.cssText =
      `position:fixed;left:-99999px;top:0;visibility:hidden;pointer-events:none;` +
      `font-family:"${primaryFamily}",serif;font-size:${refSz}px;direction:rtl;line-height:1;`;
    probeHost.innerHTML =
      `<style>` +
      `.ep-probe{display:inline-block;white-space:nowrap;direction:rtl;font-size:0.40em;}` +
      `.ep-probe.ep-plain{font-size:1em;}` +
      `.ep-probe .cl{font-size:2.5em;}` +
      `.ep-probe.ep-plain .cl{font-size:1em;}` +
      `.ep-probe .w{white-space:nowrap;}` +
      `.ep-probe .word-nb,.ep-probe .overhang-waqf,.ep-probe .overhang-waqf-wide{display:inline-block;white-space:nowrap;}` +
      `.ep-probe .overhang-waqf{padding-left:0.27em;}` +
      `.ep-probe .overhang-waqf-wide{padding-left:0.36em;}` +
      `.ep-probe .end-pair{display:inline-block;white-space:nowrap;}` +
      `.ep-probe .native-end{position:relative;display:inline-block;line-height:1;white-space:nowrap;}` +
      `</style>` +
      `<span class="ep-probe"></span>`;
    document.body.appendChild(probeHost);
    const probe = probeHost.querySelector(".ep-probe");

    const f1 = (n) => Number(n.toFixed(1));
    const pageSizes = new Map();
    const openingMetaWidths = new Map();
    const bodyBannerPlans = new Map();

    try {
      for (const info of pageInfos) {
        const { pg, geom, linesHtml } = info;
        let maxSafeFit = 9999;
        for (const lh of linesHtml) {
          if (lh.lineType !== "ayah") continue;
          probe.className = lh.isCentered ? "ep-probe ep-plain" : "ep-probe";
          probe.innerHTML = lh.html;
          const w = probe.getBoundingClientRect().width;
          if (w > 0) {
            // 3% wrap-safety cushion (OT and CoreText advances are 0.00% delta on Pages 1-3)
            const fit = refSz * ((geom.activeW * 0.97) / w);
            if (fit < maxSafeFit) maxSafeFit = fit;
          }
        }
        const slotCapFactor = geom.isOpening ? 0.72 : 0.74;
        const verticalCap = geom.actualSlotH * 0.88;
        const previewMm = previewPageSzMm.get(pg.page_number) || 0;
        const previewTargetSz = previewMm > 0 ? previewMm * epubPxPerMm : 0;
        let pageSz;
        if (previewTargetSz > 0) {
          pageSz = Math.min(previewTargetSz, maxSafeFit, verticalCap);
        } else {
          const baseSz = Math.min(maxSafeFit * 0.94, geom.slotHRef * slotCapFactor);
          pageSz = Math.min(baseSz * state.fontScale, maxSafeFit, verticalCap);
        }
        pageSizes.set(pg.page_number, pageSz);
      }

      // Opening spread lock: Pages 1 & 2 share exact uniform font size
      const openNums = pageInfos.filter((x) => x.geom.isOpening).map((x) => x.pg.page_number);
      if (openNums.length > 1) {
        const sharedOpen = Math.min(...openNums.map((n) => pageSizes.get(n)));
        for (const n of openNums) pageSizes.set(n, sharedOpen);
      }

      // Pre-measure Opening Surah metadata & plain-text Basmalah widths for exact fitting
      for (const info of pageInfos) {
        const { pg, geom } = info;
        if (!geom.isOpening) continue;
        const pageSz = pageSizes.get(pg.page_number);
        const metaSz = pageSz * 0.72;
        const innerW = geom.ruleW;
        const titleClean = easternToUrdu(pg.surah_block.title_line);
        const metaRows = [
          { txt: easternToUrdu(pg.surah_block.ayahs_label), factor: 0.92 },
          { txt: titleClean, factor: 1.14 },
          { txt: easternToUrdu(pg.surah_block.rukus_label), factor: 0.92 },
        ];
        probeHost.style.fontFamily = `"${primaryFamily}", serif`;
        probe.className = "ep-probe ep-plain";
        const fittedRows = metaRows.map((mr) => {
          let sz = metaSz * mr.factor;
          probeHost.style.fontSize = `${refSz}px`;
          probe.textContent = mr.txt;
          const wAtRef = probe.getBoundingClientRect().width;
          const estW = wAtRef * (sz / refSz);
          if (estW > innerW * 0.92 && estW > 0) {
            sz = sz * ((innerW * 0.92) / estW) * 0.97;
          }
          return { txt: mr.txt, sz };
        });

        let plainBmSz = pageSz;
        if (state.basmalahStyle === "text" && pg.basmalah) {
          probeHost.style.fontFamily = `"${primaryFamily}", serif`;
          probeHost.style.fontSize = `${refSz}px`;
          const bmTxt = filterArabic(pg.basmalah[textField] || pg.basmalah.text_standard, state.diacritics);
          probe.textContent = bmTxt;
          const wAtRef = probe.getBoundingClientRect().width;
          const estW = wAtRef * (plainBmSz / refSz);
          const maxBmW = geom.activeW * 0.92;
          if (estW > maxBmW && estW > 0) {
            plainBmSz = plainBmSz * (maxBmW / estW) * 0.97;
          }
        }
        openingMetaWidths.set(pg.page_number, { fittedRows, plainBmSz });
      }

      // Pre-measure mid-Mushaf Surah banner text overlays & plain-text Basmalahs
      const measureTextWidth = (txt, sz) => {
        probeHost.style.fontFamily = `"${primaryFamily}", serif`;
        probeHost.style.fontSize = `${refSz}px`;
        probe.className = "ep-probe ep-plain";
        probe.textContent = txt;
        return probe.getBoundingClientRect().width * (sz / refSz);
      };

      const bnAsset = surahBannerCache && surahBannerCache.get ? surahBannerCache.get(state.surahBannerStyle) : null;
      const bnHref = bnAsset ? `images/${bnAsset.id}.svg` : null;

      for (const info of pageInfos) {
        const { pg, geom, linesHtml } = info;
        if (geom.isOpening) continue;
        const pageSz = pageSizes.get(pg.page_number);
        const plans = [];

        for (let li = 0; li < linesHtml.length; ) {
          const lh = linesHtml[li];
          if (lh.lineType === "surah_name") {
            const nextLh = linesHtml[li + 1];
            const hasBasmalah = Boolean(nextLh && nextLh.lineType === "basmallah");
            const span = hasBasmalah ? 2 : 1;

            const padX = Math.max(4.0, geom.ruleBoxW * 0.012);
            const padTop = li === 0 ? Math.max(2.0, geom.actualSlotH * 0.04) : Math.max(2.6, geom.actualSlotH * 0.07);
            const padBot = Math.max(1.4, geom.actualSlotH * 0.03);
            const blockX = geom.ruleBoxX + padX;
            const blockW = geom.ruleBoxW - 2 * padX;
            const blockY = geom.linesY0 + li * geom.actualSlotH + padTop;
            const blockH = span * geom.actualSlotH - padTop - padBot;

            const bnW = blockW;
            let bnH, bnY, slots, activeHref = null;
            if (hasBasmalah) {
              const targetRatio = bnAsset ? bnAsset.aspect_ratio : 4.934;
              bnH = Math.min(blockH, bnW / (targetRatio * 0.82));
              bnY = (blockH - bnH) / 2;
              if (bnAsset) {
                slots = bnAsset.slots;
                activeHref = bnHref;
                if (!bannerSvgCache.has(bnAsset.id)) {
                  bannerSvgCache.set(bnAsset.id, { href: activeHref, svg: themeSvg(bnAsset.raw, pal) });
                }
              } else if (state.surahBannerStyle === "minimal") {
                slots = {
                  center:   { x: 0.19, y: 0.06, w: 0.62, h: 0.44 },
                  right:    { x: 0.81, y: 0.06, w: 0.18, h: 0.44 },
                  left:     { x: 0.01, y: 0.06, w: 0.18, h: 0.44 },
                  basmalah: { x: 0.04, y: 0.54, w: 0.92, h: 0.42 },
                };
              } else {
                slots = {
                  center:   { x: 0.19, y: 0.04, w: 0.62, h: 0.48 },
                  right:    { x: 0.81, y: 0.04, w: 0.19, h: 0.48 },
                  left:     { x: 0.00, y: 0.04, w: 0.19, h: 0.48 },
                  basmalah: { x: 0.02, y: 0.55, w: 0.96, h: 0.43 },
                };
              }
            } else {
              const targetRatio = bnAsset ? bnAsset.aspect_ratio_1row : 8.634;
              bnH = Math.min(blockH * 0.92, bnW / (targetRatio * 0.88));
              bnY = (blockH - bnH) / 2;
              if (bnAsset) {
                slots = bnAsset.slots_1row;
                activeHref = `images/${bnAsset.id}-1row.svg`;
                const cacheKey = `${bnAsset.id}-1row`;
                if (!bannerSvgCache.has(cacheKey)) {
                  bannerSvgCache.set(cacheKey, { href: activeHref, svg: themeSvg(bnAsset.raw1Row, pal) });
                }
              } else if (state.surahBannerStyle === "minimal") {
                slots = {
                  center: { x: 0.19, y: 0.10, w: 0.62, h: 0.80 },
                  right:  { x: 0.81, y: 0.10, w: 0.18, h: 0.80 },
                  left:   { x: 0.01, y: 0.10, w: 0.18, h: 0.80 },
                };
              } else {
                slots = {
                  center: { x: 0.19, y: 0.08, w: 0.62, h: 0.84 },
                  right:  { x: 0.81, y: 0.08, w: 0.19, h: 0.84 },
                  left:   { x: 0.00, y: 0.08, w: 0.19, h: 0.84 },
                };
              }
            }

            const sb = lh.rawLine.surah_banner || {};
            const rTxt = easternToUrdu(sb.ayahs_label || "");
            const cTxt = easternToUrdu(sb.title_line || "");
            const lTxt = easternToUrdu(sb.rukus_label || "");

            const cW = bnW * slots.center.w;
            const cH = bnH * slots.center.h;
            let cSz = Math.min(pageSz * 0.94, cH * 0.76);
            const cNatW = measureTextWidth(cTxt, cSz);
            if (cNatW > cW * 0.94 && cNatW > 0) {
              cSz = cSz * ((cW * 0.94) / cNatW) * 0.97;
            }

            const sideW = bnW * Math.min(slots.right.w, slots.left.w);
            const sideH = bnH * Math.min(slots.right.h, slots.left.h);
            let sideSz = Math.min(pageSz * 0.58, sideH * 0.62);
            const rNatW = measureTextWidth(rTxt, sideSz);
            const lNatW = measureTextWidth(lTxt, sideSz);
            const maxSideW = sideW * 0.88;
            if (rNatW > maxSideW && rNatW > 0) sideSz = Math.min(sideSz, sideSz * (maxSideW / rNatW) * 0.97);
            if (lNatW > maxSideW && lNatW > 0) sideSz = Math.min(sideSz, sideSz * (maxSideW / lNatW) * 0.97);

            let plainBmSz = pageSz * 0.96;
            const bmBox = hasBasmalah && slots.basmalah ? slots.basmalah : null;
            const bmW = bmBox ? bnW * bmBox.w : 0;
            const bmH = bmBox ? bnH * bmBox.h : 0;
            const bmTxt = hasBasmalah ? filterArabic(nextLh.rawLine[textField] || nextLh.rawLine.text_standard, state.diacritics) : "";
            const bmAlt = hasBasmalah ? nextLh.rawLine.text_standard : "";
            if (bmBox && state.basmalahStyle === "text") {
              const bMaxW = bmW * 0.94;
              const bMaxH = bmH * 0.62;
              plainBmSz = Math.min(plainBmSz, bMaxH);
              const bNatW = measureTextWidth(bmTxt, plainBmSz);
              if (bNatW > bMaxW && bNatW > 0) plainBmSz = plainBmSz * (bMaxW / bNatW) * 0.97;
            }

            plans.push({
              li,
              span,
              kind: "banner",
              blockX, blockY, blockW, blockH,
              bnW, bnH, bnY,
              bnHref: activeHref,
              bannerStyle: state.surahBannerStyle,
              slots,
              rTxt, cTxt, lTxt,
              cSz, sideSz,
              hasBasmalah, bmBox, bmW, bmH, bmTxt, bmAlt, plainBmSz,
            });
            li += span;
            continue;
          }

          if (lh.lineType === "basmallah") {
            const bmTxt = filterArabic(lh.rawLine[textField] || lh.rawLine.text_standard, state.diacritics);
            let plainBmSz = Math.min(pageSz * 0.96, geom.actualSlotH * 0.60);
            const bNatW = measureTextWidth(bmTxt, plainBmSz);
            if (bNatW > geom.activeW * 0.94 && bNatW > 0) plainBmSz = plainBmSz * ((geom.activeW * 0.94) / bNatW) * 0.97;
            plans.push({
              li,
              span: 1,
              kind: "basmallah",
              bmTxt,
              bmAlt: lh.rawLine.text_standard,
              plainBmSz,
            });
            li += 1;
            continue;
          }

          li += 1;
        }
        bodyBannerPlans.set(pg.page_number, plans);
      }
    } finally {
      probeHost.remove();
    }

    // Collect image assets (deduplicated composed frame SVGs, Surah banners, and active calligraphic Basmalah SVG)
    const imageEntries = [];
    for (const composed of frameSvgCache.values()) {
      imageEntries.push({ href: composed.href, mediaType: "image/svg+xml", data: composed.svg });
    }
    for (const bn of bannerSvgCache.values()) {
      imageEntries.push({ href: bn.href, mediaType: "image/svg+xml", data: bn.svg });
    }
    const needsBasmalah = pageInfos.some(
      (x) => x.geom.isOpening || x.linesHtml.some((lh) => lh.lineType === "basmallah")
    );
    const bmAsset = state.basmalahStyle !== "text" ? basmalahCache.get(state.basmalahStyle) : null;
    const bmHref = bmAsset ? `images/${state.basmalahStyle}.svg` : null;
    if (bmAsset && needsBasmalah) {
      imageEntries.push({ href: bmHref, mediaType: "image/svg+xml", data: themeSvg(bmAsset.raw, pal) });
    }

    // Render cover PNG
    const totalInEdition = metaRoot.total_pages || 610;
    const coverSubtitle = pages.length === totalInEdition
      ? `FULL ${totalInEdition}-PAGE MUSHAF`
      : (pages.length === 1 ? `PAGE ${pages[0].page_number}` : `PAGES ${pages[0].page_number}–${pages[pages.length - 1].page_number}`);
    const coverPng = await generateCoverPng(vw, vh, state, primaryFamily, coverSubtitle);

    // Serialize all XHTML pages
    const pageEntries = [];
    const manifestItems = [
      { id: "nav", href: "nav.xhtml", mediaType: "application/xhtml+xml", properties: "nav" },
      { id: "ncx", href: "toc.ncx", mediaType: "application/x-dtbncx+xml" },
      { id: "css", href: "styles.css", mediaType: "text/css" },
      ...fontEntries.map(({ id, href, mediaType }) => ({ id, href, mediaType })),
      { id: "cover-img", href: "images/cover.jpeg", mediaType: "image/jpeg", properties: "cover-image" },
      { id: "cover", href: "cover.xhtml", mediaType: "application/xhtml+xml" },
    ];
    const spineItems = [
      { idref: "cover", properties: "rendition:page-spread-center" },
    ];

    const pageNums = [];
    for (const info of pageInfos) {
      const { pg, geom, linesHtml } = info;
      const pnum = pg.page_number;
      pageNums.push(pnum);
      const pageSz = pageSizes.get(pnum);
      const parts = [];

      // 1. Border frame (single composed SVG or clean CSS minimal border)
      if (state.frame === "minimal") {
        parts.push(
          `  <div class="frame-minimal" style="left:${f1(geom.frameX)}px;top:${f1(geom.frameY)}px;width:${f1(geom.fw)}px;height:${f1(geom.fh)}px;"><div class="frame-minimal-inner"></div></div>`
        );
      } else if (geom.frameHref) {
        parts.push(
          `  <img class="frame-svg" src="${geom.frameHref}" width="${Math.round(geom.fw)}" height="${Math.round(geom.fh)}" alt="" style="left:${f1(geom.frameX)}px;top:${f1(geom.frameY)}px;width:${f1(geom.fw)}px;height:${f1(geom.fh)}px;"/>`
        );
      }

      // 2. Running header & footer (pure floats, zero Flexbox)
      if (state.showHeaders && !geom.isOpening && pg.header) {
        const hdrSz = Math.min(Math.max(12, Math.min(28, geom.fw * 0.056)), geom.hdrReserve * 0.56);
        const hdrH = geom.hdrReserve - 0.5 * epubPxPerMm;
        const hdrTop = state.marginMm * epubPxPerMm;
        const hdrPadTop = Math.max(0, hdrH - hdrSz * 1.45);
        parts.push(
          `  <div class="running-header" style="left:${f1(geom.frameX + 1.5 * epubPxPerMm)}px;top:${f1(hdrTop)}px;width:${f1(geom.fw - 3 * epubPxPerMm)}px;height:${f1(hdrH)}px;padding-top:${f1(hdrPadTop)}px;line-height:${f1(hdrSz * 1.25)}px;font-size:${f1(hdrSz)}px;">` +
          `<span class="hdr-right">${escapeXml(easternToUrdu(pg.header.right))}</span>` +
          `<span class="hdr-left">${escapeXml(easternToUrdu(pg.header.left))}</span>` +
          `<span class="hdr-center">${escapeXml(easternToUrdu(pg.header.center))}</span>` +
          `</div>`
        );
      }
      if (state.showHeaders && !geom.isOpening && pg.footer) {
        const ftrSz = Math.min(Math.max(11.5, Math.min(26, geom.fw * 0.052)), geom.ftrReserve * 0.58);
        const ftrH = geom.ftrReserve - 0.5 * epubPxPerMm;
        const ftrTop = geom.frameY + geom.fh + 0.5 * epubPxPerMm;
        parts.push(
          `  <div class="running-footer" style="left:${f1(geom.frameX)}px;top:${f1(ftrTop)}px;width:${f1(geom.fw)}px;height:${f1(ftrH)}px;line-height:${f1(Math.max(ftrSz * 1.2, ftrH * 0.72))}px;font-size:${f1(ftrSz)}px;">${escapeXml(easternToUrdu(pg.footer))}</div>`
        );
      }

      // 3. Opening Surah metadata block, calligraphic Basmalah, and top horizontal rule
      if (geom.isOpening) {
        const om = openingMetaWidths.get(pnum);
        const sbTop = geom.textY + geom.surahH * 0.26;
        const sbH = geom.surahH * 0.64;
        const totalMetaH = om.fittedRows.reduce((s, r) => s + r.sz * 1.38, 0);
        const sbPadTop = Math.max(0, (sbH - totalMetaH) / 2);
        const rowsHtml = om.fittedRows.map((r) =>
          `<div class="sm-row" style="font-size:${f1(r.sz)}px;">${escapeXml(r.txt)}</div>`
        ).join("");
        parts.push(
          `  <div class="surah-meta-block" style="left:${f1(geom.ruleX)}px;top:${f1(sbTop)}px;width:${f1(geom.ruleW)}px;height:${f1(sbH)}px;padding-top:${f1(sbPadTop)}px;">${rowsHtml}</div>`
        );

        const bmTop = geom.textY + geom.surahH;
        if (bmAsset) {
          const ratio = bmAsset.aspect_ratio;
          const maxBmW = geom.activeW * 0.94;
          const baseH = Math.min(geom.basmalahH * 0.68, maxBmW / ratio);
          const bmH = Math.min(baseH * state.fontScale, geom.basmalahH * 0.92, maxBmW / ratio);
          const bmW = bmH * ratio;
          const bmPadTop = Math.max(0, (geom.basmalahH - bmH) / 2);
          parts.push(
            `  <div class="basmalah-block" style="left:${f1(geom.activeX)}px;top:${f1(bmTop)}px;width:${f1(geom.activeW)}px;height:${f1(geom.basmalahH)}px;padding-top:${f1(bmPadTop)}px;">` +
            `<img class="basmalah-svg" src="${bmHref}" width="${Math.round(bmW)}" height="${Math.round(bmH)}" alt="${escapeXml(pg.basmalah.text_standard)}" style="width:${f1(bmW)}px;height:${f1(bmH)}px;"/>` +
            `</div>`
          );
        } else {
          const bmTxt = escapeXml(filterArabic(pg.basmalah[textField] || pg.basmalah.text_standard, state.diacritics));
          parts.push(
            `  <div class="basmalah-block" style="left:${f1(geom.activeX)}px;top:${f1(bmTop)}px;width:${f1(geom.activeW)}px;height:${f1(geom.basmalahH)}px;line-height:${f1(geom.basmalahH)}px;font-size:${f1(om.plainBmSz)}px;">${bmTxt}</div>`
          );
        }

        if (state.showRules) {
          parts.push(
            `  <div class="h-rule" style="left:${f1(geom.ruleBoxX)}px;top:${f1(geom.linesY0)}px;width:${f1(geom.ruleBoxW)}px;"></div>`
          );
        }
      }

      // 4. Mid-Mushaf Surah banners + Lines layer (single uniform font-size once per page, never inline font-family!)
      const plansByLine = new Map();
      for (const pl of bodyBannerPlans.get(pnum) || []) {
        plansByLine.set(pl.li, pl);
      }

      const renderEpubBasmalahInner = (maxW, maxH, bmTxt, bmAlt, plainBmSz) => {
        if (bmAsset) {
          const ratio = bmAsset.aspect_ratio;
          const availW = maxW * 0.94;
          const baseH = Math.min(maxH * 0.94, availW / ratio);
          const bmH = Math.min(baseH * state.fontScale, maxH * 0.94, availW / ratio);
          const bmW = bmH * ratio;
          const padTop = Math.max(0, (maxH - bmH) / 2);
          return `<div style="padding-top:${f1(padTop)}px;"><img class="basmalah-svg" src="${bmHref}" width="${Math.round(bmW)}" height="${Math.round(bmH)}" alt="${escapeXml(bmAlt)}" style="width:${f1(bmW)}px;height:${f1(bmH)}px;"/></div>`;
        }
        return `<div style="line-height:${f1(maxH)}px;font-size:${f1(plainBmSz)}px;">${escapeXml(bmTxt)}</div>`;
      };

      parts.push(`  <div class="lines-layer" style="font-size:${f1(pageSz)}px;">`);
      for (let li = 0; li < linesHtml.length; ) {
        const lh = linesHtml[li];
        const plan = plansByLine.get(li);

        if (plan && plan.kind === "banner") {
          const sl = plan.slots;
          const placeBox = (b, cls, txt, sz) =>
            `<div class="${cls}" style="left:${f1(plan.bnW * b.x)}px;top:${f1(plan.bnH * b.y)}px;width:${f1(plan.bnW * b.w)}px;height:${f1(plan.bnH * b.h)}px;line-height:${f1(plan.bnH * b.h)}px;font-size:${f1(sz)}px;">${escapeXml(txt)}</div>`;

          let bgMarkup = "";
          if (plan.bnHref) {
            bgMarkup = `<img class="surah-banner-svg" src="${plan.bnHref}" width="${Math.round(plan.bnW)}" height="${Math.round(plan.bnH)}" alt="" style="width:${f1(plan.bnW)}px;height:${f1(plan.bnH)}px;"/>`;
          } else if (plan.bannerStyle === "minimal") {
            const divs = plan.hasBasmalah
              ? `<div style="position:absolute;left:4px;right:4px;top:52%;border-top:1px solid ${pal.ink};"></div>` +
                `<div style="position:absolute;left:19%;top:4px;bottom:48%;border-left:1px solid ${pal.ink};"></div>` +
                `<div style="position:absolute;right:19%;top:4px;bottom:48%;border-right:1px solid ${pal.ink};"></div>`
              : `<div style="position:absolute;left:19%;top:4px;bottom:4px;border-left:1px solid ${pal.ink};"></div>` +
                `<div style="position:absolute;right:19%;top:4px;bottom:4px;border-right:1px solid ${pal.ink};"></div>`;
            bgMarkup = `<div class="surah-banner-minimal"><div class="surah-banner-minimal-inner"></div>${divs}</div>`;
          } else {
            const hDiv = plan.hasBasmalah ? `<div style="position:absolute;left:0;right:0;top:53%;border-top:1px solid ${pal.rule};"></div>` : "";
            bgMarkup = `<div class="surah-banner-plain">${hDiv}</div>`;
          }

          let bmHtml = "";
          if (plan.bmBox) {
            const bb = plan.bmBox;
            bmHtml = `<div class="surah-banner-basmalah" style="left:${f1(plan.bnW * bb.x)}px;top:${f1(plan.bnH * bb.y)}px;width:${f1(plan.bnW * bb.w)}px;height:${f1(plan.bnH * bb.h)}px;">${renderEpubBasmalahInner(plan.bmW, plan.bmH, plan.bmTxt, plan.bmAlt, plan.plainBmSz)}</div>`;
          }

          const bandHtml =
            `<div class="surah-banner-band" style="top:${f1(plan.bnY)}px;height:${f1(plan.bnH)}px;">` +
            bgMarkup +
            placeBox(sl.center, "surah-banner-cell", plan.cTxt, plan.cSz) +
            placeBox(sl.right, "surah-banner-side", plan.rTxt, plan.sideSz) +
            placeBox(sl.left, "surah-banner-side", plan.lTxt, plan.sideSz) +
            bmHtml +
            `</div>`;

          parts.push(
            `    <div class="surah-banner-block" style="left:${f1(plan.blockX)}px;top:${f1(plan.blockY)}px;width:${f1(plan.blockW)}px;height:${f1(plan.blockH)}px;">` +
            bandHtml +
            `</div>`
          );
          if (state.showRules && (li + plan.span) < pg.total_lines) {
            parts.push(
              `    <div class="h-rule" style="left:${f1(geom.ruleBoxX)}px;top:${f1(geom.linesY0 + (li + plan.span) * geom.actualSlotH)}px;width:${f1(geom.ruleBoxW)}px;"></div>`
            );
          }
          li += plan.span;
          continue;
        }

        if (plan && plan.kind === "basmallah") {
          const ly = geom.linesY0 + li * geom.actualSlotH;
          parts.push(
            `    <div class="surah-banner-basmalah" style="left:${f1(geom.activeX)}px;top:${f1(ly)}px;width:${f1(geom.activeW)}px;height:${f1(geom.actualSlotH)}px;">${renderEpubBasmalahInner(geom.activeW, geom.actualSlotH, plan.bmTxt, plan.bmAlt, plan.plainBmSz)}</div>`
          );
          if (state.showRules && (pg.layout_kind === "final" || li < pg.total_lines - 1)) {
            parts.push(
              `    <div class="h-rule" style="left:${f1(geom.ruleBoxX)}px;top:${f1(ly + geom.actualSlotH)}px;width:${f1(geom.ruleBoxW)}px;"></div>`
            );
          }
          li += 1;
          continue;
        }

        const ly = geom.linesY0 + li * geom.actualSlotH;
        const cls = lh.isCentered ? "mushaf-line centered" : "mushaf-line";
        parts.push(
          `    <div class="${cls}" style="left:${f1(geom.activeX)}px;top:${f1(ly)}px;width:${f1(geom.activeW)}px;height:${f1(geom.actualSlotH)}px;line-height:${f1(geom.actualSlotH)}px;">${lh.html}</div>`
        );
        if (state.showRules && (geom.isOpening || pg.layout_kind === "final" || li < pg.total_lines - 1)) {
          parts.push(
            `    <div class="h-rule" style="left:${f1(geom.ruleBoxX)}px;top:${f1(ly + geom.actualSlotH)}px;width:${f1(geom.ruleBoxW)}px;"></div>`
          );
        }
        li += 1;
      }
      parts.push("  </div>");

      // 5. Outer side-margin annotations (no translate(-50%,-50%), zero Flexbox)
      if (state.showMargins) {
        const annSz = Math.max(11, Math.min(22, geom.fw * 0.050));
        const sidePadPx = geom.sidePadMm * epubPxPerMm;
        const outerCenterX = pg.side === "right"
          ? geom.frameX + geom.fw + sidePadPx / 2 + 0.3 * epubPxPerMm
          : geom.frameX - sidePadPx / 2 - 0.3 * epubPxPerMm;

        const placed = resolveMarginYPositions(
          pg.margin_annotations || [],
          geom.linesY0,
          geom.actualSlotH,
          geom.frameY + annSz * 0.5,
          geom.frameY + geom.fh - annSz * 0.5,
          annSz
        );

        for (const item of placed) {
          const ann = item.ann;
          const ay = item.y;
          if (ann.type === "manzil" || ann.type === "juz" || ann.type === "hizb_quarter") {
            const boxW = annSz * 6.0;
            const boxH = annSz * 1.8;
            parts.push(
              `  <div class="margin-rot" style="left:${f1(outerCenterX - boxW / 2)}px;top:${f1(ay - boxH / 2)}px;width:${f1(boxW)}px;height:${f1(boxH)}px;line-height:${f1(boxH)}px;font-size:${f1(annSz)}px;">${escapeXml(easternToUrdu(ann.text))}</div>`
            );
          } else if (ann.type === "sajdah") {
            const sSz = annSz * 0.88;
            const lbl = ann.subtext ? `${ann.text} (${ann.subtext})` : ann.text;
            const boxW = sSz * Math.max(5.5, lbl.length * 0.85);
            const boxH = sSz * 1.8;
            parts.push(
              `  <div class="margin-rot" style="left:${f1(outerCenterX - boxW / 2)}px;top:${f1(ay - boxH / 2)}px;width:${f1(boxW)}px;height:${f1(boxH)}px;line-height:${f1(boxH)}px;font-size:${f1(sSz)}px;font-weight:bold;color:${pal.ink};">${escapeXml(lbl)}</div>`
            );
          } else if (ann.type === "ruku") {
            const rSz = annSz * 0.92;
            const boxW = rSz * 2.2;
            const boxH = rSz * 5.2;
            parts.push(
              `  <div class="margin-ruku" style="left:${f1(outerCenterX - boxW / 2)}px;top:${f1(ay - boxH / 2)}px;width:${f1(boxW)}px;height:${f1(boxH)}px;font-size:${f1(rSz)}px;">` +
              `<div class="ruku-tier">${escapeXml(easternToUrdu(ann.ruku_tiers[0]))}</div>` +
              `<div class="ruku-ain">ع</div>` +
              `<div class="ruku-tier">${escapeXml(easternToUrdu(ann.ruku_tiers[1]))}</div>` +
              `<div class="ruku-bar"></div>` +
              `<div class="ruku-tier">${escapeXml(easternToUrdu(ann.ruku_tiers[2]))}</div>` +
              `</div>`
            );
          } else if (ann.type === "ruku_waqf") {
            const wSz = annSz * 0.88;
            const boxW = wSz * 8.5;
            const boxH = wSz * 2.0;
            parts.push(
              `  <div class="margin-rot" style="left:${f1(outerCenterX - boxW / 2)}px;top:${f1(ay - boxH / 2)}px;width:${f1(boxW)}px;height:${f1(boxH)}px;line-height:${f1(boxH)}px;font-size:${f1(wSz)}px;">— ${escapeXml(ann.note)}&#160;&#160;<span style="font-size:1.25em;color:${pal.ink};">ع</span></div>`
            );
          } else if (ann.type === "waqf_note") {
            const wSz = annSz * 0.86;
            const boxW = wSz * 7.0;
            const boxH = wSz * 2.0;
            parts.push(
              `  <div class="margin-rot" style="left:${f1(outerCenterX - boxW / 2)}px;top:${f1(ay - boxH / 2)}px;width:${f1(boxW)}px;height:${f1(boxH)}px;line-height:${f1(boxH)}px;font-size:${f1(wSz)}px;">${escapeXml(ann.note)}</div>`
            );
          }
        }
      }

      const xhtml = `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="ar" lang="ar" dir="rtl">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=${vw}, height=${vh}"/>
  <title>Page ${pnum}</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body>
<div class="mushaf-sheet">
${parts.join("\n")}
</div>
</body>
</html>
`;
      const href = `page-${pnum}.xhtml`;
      const id = `p${pnum}`;
      pageEntries.push({ path: `OEBPS/${href}`, data: xhtml });
      manifestItems.push({ id, href, mediaType: "application/xhtml+xml" });
      spineItems.push({
        idref: id,
        properties: pnum % 2 === 1 ? "page-spread-right" : "page-spread-left",
      });
    }

    let imgIdx = 1;
    const imgZipEntries = [];
    for (const img of imageEntries) {
      manifestItems.push({ id: `img-${imgIdx++}`, href: img.href, mediaType: img.mediaType });
      imgZipEntries.push({ path: `OEBPS/${img.href}`, data: img.data });
    }

    const pageSet = new Set(pageNums);
    const filteredBookmarks = (metaRoot.bookmarks || []).filter((bm) => pageSet.has(Number(bm.page)));
    const pageRangeLabel = pageNums.length === totalInEdition
      ? `Full ${totalInEdition} Pages`
      : (pageNums.length === 1 ? `Page ${pageNums[0]}` : `Pages ${pageNums[0]}–${pageNums[pageNums.length - 1]}`);
    const uid = `urn:uuid:getyourmushaf-hafezi-${state.preset}-${state.frame}-${state.theme}-${pageNums[0]}-${pageNums[pageNums.length - 1]}`;
    const title = `Hafezi Qur'an (${state.preset.toUpperCase()} · ${state.frame} · ${pageRangeLabel})`;
    const stylesCss = buildStylesCss(vw, vh, pal, fontDeclarations, primaryFamily);
    const navXhtml = buildNavXhtml(filteredBookmarks, pageNums);
    const tocNcx = buildTocNcx(filteredBookmarks, pageNums.length, uid, title);
    const contentOpf = buildContentOpf({
      uid,
      title,
      orientation,
      manifestItems,
      spineItems,
      firstPageHref: `page-${pageNums[0]}.xhtml`,
    });

    const zipEntries = [
      // OCF invariant: `mimetype` MUST be entry 0, uncompressed (method 0), empty extra field
      { path: "mimetype", data: "application/epub+zip" },
      { path: "META-INF/container.xml", data: buildContainerXml() },
      { path: "META-INF/com.apple.ibooks.display-options.xml", data: buildAppleDisplayOptionsXml() },
      { path: "OEBPS/content.opf", data: contentOpf },
      { path: "OEBPS/nav.xhtml", data: navXhtml },
      { path: "OEBPS/toc.ncx", data: tocNcx },
      { path: "OEBPS/styles.css", data: stylesCss },
      ...fontEntries.map((fe) => ({ path: `OEBPS/${fe.href}`, data: fe.data })),
      { path: "OEBPS/images/cover.jpeg", data: coverPng },
      ...imgZipEntries,
      { path: "OEBPS/cover.xhtml", data: buildCoverXhtml(vw, vh) },
      ...pageEntries,
    ];

    const bytes = await buildZipAsync(zipEntries);
    const blob = new Blob([bytes], { type: "application/epub+zip" });
    const filename = `hafezi-mushaf-${state.preset}-${state.frame}-${state.theme}.epub`;
    return { blob, bytes, filename, vw, vh };
  }

  window.exportFixedLayoutEpub = exportFixedLayoutEpub;
})();
