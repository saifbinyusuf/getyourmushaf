#!/usr/bin/env python3
"""Local preview server for the Unicode Hafezi Mushaf prototype with live exact PDF export.

Serves `prototype/` on http://127.0.0.1:8765/ (open /preview/index.html) and exposes:
  - GET  /api/health      -> {"ok": true, "engine": "chromium"|"typst", "available_engines": [...]}
  - POST /api/export/pdf  -> renders exact-size vector PDF matching the HTML preview

Primary engine: Headless Chromium (`pdf_engine.py`, zero-dependency CDP pipe + optional `pypdf`
for exact W×H mm MediaBox/CropBox trimming, outline bookmarks, and RTL `/Direction /R2L`).
Fallback engine: Typst (`prototype/typst/mushaf.typ`) when no Chrome/Chromium binary is available
or when `"engine": "typst"` is explicitly requested.

Usage:
  uv run --with pypdf python3 prototype/serve.py
  python3 prototype/serve.py --port 8765
"""

from __future__ import annotations

import argparse
import functools
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

PROTO_ROOT = Path(__file__).resolve().parent
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from pdf_engine import ChromiumPdfRenderer, find_chromium_binary, parse_pages_spec, postprocess_pdf

try:
    import typst  # type: ignore[import-not-found]
except ImportError:
    typst = None

TYP_FILE = PROTO_ROOT / "typst" / "mushaf.typ"
FONTS_DIR = PROTO_ROOT / "fonts"

ALLOWED_FRAMES = {"classic", "modern", "minimal", "borderless"}
ALLOWED_THEMES = {"eink", "sepia", "dark"}
ALLOWED_DIACRITICS = {"full", "no-waqf", "hifz-blank"}
ALLOWED_BASMALAHS = {"basmalah-10", "basmalah-03", "basmalah-16", "basmalah-29", "text"}
ALLOWED_SURAH_BANNERS = {"banner-1414h", "banner-warsh", "banner-botanical", "minimal", "none"}
ALLOWED_TEXT_FIELDS = {"text_qul"}
ALLOWED_ENGINES = {"auto", "chromium", "typst"}
ALLOWED_EDITIONS = {"indopak-15-hafezi-qudratullah"}
EDITIONS_ROOT = (PROTO_ROOT.parent / "data" / "editions").resolve()
ALLOWED_FONTS = {
    "AlQuran IndoPak by QuranWBW",
}

MAX_BODY_BYTES = 64 * 1024


def validate_config(raw: dict[str, Any]) -> tuple[dict[str, Any], str]:
    def num(key: str, default: float, lo: float, hi: float) -> float:
        val = float(raw.get(key, default))
        if not (lo <= val <= hi):
            raise ValueError(f"{key} must be between {lo} and {hi} (got {val})")
        return val

    def choice(key: str, default: str, allowed: set[str]) -> str:
        val = str(raw.get(key, default))
        if val not in allowed:
            raise ValueError(f"{key} must be one of {sorted(allowed)} (got {val!r})")
        return val

    requested_engine = choice("engine", "auto", ALLOWED_ENGINES)
    edition_id = choice("edition_id", "indopak-15-hafezi-qudratullah", ALLOWED_EDITIONS)
    pages_spec = parse_pages_spec(raw.get("pages"), total_pages=610)
    cfg = {
        "edition_id": edition_id,
        "pages": pages_spec,
        "page_width_mm": num("page_width_mm", 148.0, 50.0, 300.0),
        "page_height_mm": num("page_height_mm", 210.0, 80.0, 400.0),
        "page_margin_mm": num("page_margin_mm", 7.0, 0.0, 35.0),
        "mirror_binding_mm": num("mirror_binding_mm", 0.0, 0.0, 20.0),
        "frame_style": choice("frame_style", "classic", ALLOWED_FRAMES),
        "font_family": choice("font_family", "AlQuran IndoPak by QuranWBW", ALLOWED_FONTS),
        "text_field": choice("text_field", "text_qul", ALLOWED_TEXT_FIELDS),
        "use_native_qul_glyphs": bool(raw.get("use_native_qul_glyphs", True)),
        "theme": choice("theme", "eink", ALLOWED_THEMES),
        "show_line_rules": bool(raw.get("show_line_rules", True)),
        "show_headers": bool(raw.get("show_headers", True)),
        "show_margins": bool(raw.get("show_margins", True)),
        "basmalah_style": choice("basmalah_style", "basmalah-10", ALLOWED_BASMALAHS),
        "surah_banner_style": choice("surah_banner_style", "banner-1414h", ALLOWED_SURAH_BANNERS),
        "diacritics_mode": choice("diacritics_mode", "full", ALLOWED_DIACRITICS),
        "font_scale": num("font_scale", 1.0, 0.5, 1.6),
        "line_tightness": num("line_tightness", 1.0, 0.7, 1.3),
    }
    return cfg, requested_engine


class MushafRequestHandler(SimpleHTTPRequestHandler):
    pdf_renderer: ChromiumPdfRenderer | None = None
    available_engines: list[str] = []
    primary_engine: str | None = None

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/data/editions/"):
            rel = clean[len("/data/editions/"):]
            candidate = (EDITIONS_ROOT / rel).resolve()
            try:
                is_inside = candidate.is_relative_to(EDITIONS_ROOT)
            except AttributeError:
                is_inside = str(candidate).startswith(str(EDITIONS_ROOT))
            if is_inside:
                return str(candidate)
            return str(EDITIONS_ROOT / "__forbidden__")
        return super().translate_path(path)

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/api/health":
            self._send_json(
                200,
                {
                    "ok": self.primary_engine is not None,
                    "engine": self.primary_engine,
                    "available_engines": self.available_engines,
                },
            )
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path.split("?", 1)[0] != "/api/export/pdf":
            self._send_json(404, {"error": "Not found"})
            return

        length_hdr = self.headers.get("Content-Length", "0")
        try:
            length = int(length_hdr)
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length"})
            return

        if length <= 0 or length > MAX_BODY_BYTES:
            self._send_json(400, {"error": f"Request body must be 1..{MAX_BODY_BYTES} bytes"})
            return

        try:
            raw_body = self.rfile.read(length)
            raw_cfg = json.loads(raw_body.decode("utf-8"))
            if not isinstance(raw_cfg, dict):
                raise ValueError("JSON body must be an object")
            cfg, requested_engine = validate_config(raw_cfg)
        except Exception as exc:
            self._send_json(400, {"error": f"Invalid config: {exc}"})
            return

        use_engine = self.primary_engine if requested_engine == "auto" else requested_engine
        if use_engine is None:
            self._send_json(503, {"error": "No PDF rendering engine is available on this host"})
            return

        try:
            if use_engine == "chromium":
                if self.pdf_renderer is None:
                    raise RuntimeError("Chromium PDF engine is not available")
                pdf_bytes = self.pdf_renderer.render_pdf(cfg)
            elif use_engine == "typst":
                if typst is None:
                    raise RuntimeError("Typst Python package is not installed")
                raw_pdf = typst.compile(
                    str(TYP_FILE),
                    root=str(PROTO_ROOT),
                    font_paths=[str(FONTS_DIR)],
                    sys_inputs={"config": json.dumps(cfg, ensure_ascii=False)},
                )
                pdf_bytes = postprocess_pdf(raw_pdf, cfg, PROTO_ROOT)
            else:
                raise RuntimeError(f"Unsupported PDF engine: {use_engine!r}")
        except Exception as exc:
            self._send_json(500, {"error": f"{use_engine} PDF export failed: {exc}"})
            return

        pages_list = cfg["pages"]
        tag = "610p" if len(pages_list) == 610 else f"p{pages_list[0]}-{pages_list[-1]}"
        fname = f"hafezi-mushaf-{tag}-{cfg['frame_style']}-{cfg['theme']}.pdf"
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(pdf_bytes)))
        self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
        self.send_header("X-PDF-Engine", use_engine)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(pdf_bytes)

    def log_message(self, format: str, *args: Any) -> None:
        super().log_message(format, *args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Unicode Hafezi Mushaf preview + live vector PDF export")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port number (default: 8765)")
    args = parser.parse_args()

    chrome_bin = find_chromium_binary()
    renderer: ChromiumPdfRenderer | None = None
    available: list[str] = []
    if chrome_bin is not None:
        renderer = ChromiumPdfRenderer(PROTO_ROOT, chrome_path=chrome_bin)
        available.append("chromium")
    if typst is not None:
        available.append("typst")

    primary = "chromium" if renderer is not None else ("typst" if typst is not None else None)

    handler_cls = type(
        "BoundMushafHandler",
        (MushafRequestHandler,),
        {
            "pdf_renderer": renderer,
            "available_engines": available,
            "primary_engine": primary,
        },
    )
    handler = functools.partial(handler_cls, directory=str(PROTO_ROOT))
    server = ThreadingHTTPServer((args.host, args.port), handler)

    print(f"Serving {PROTO_ROOT} on http://{args.host}:{args.port}/preview/index.html")
    if primary == "chromium":
        print(f"Live PDF export ready via chromium ({chrome_bin})")
    elif primary == "typst":
        print("Live PDF export ready via typst fallback (install Chrome/Chromium for exact preview parity)")
    else:
        print("WARNING: No PDF engine found (install Chrome/Chromium or run with --with typst).")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()
        if renderer is not None:
            renderer.close()


if __name__ == "__main__":
    main()
