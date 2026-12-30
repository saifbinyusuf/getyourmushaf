#!/usr/bin/env python3
"""Zero-dependency Headless Chromium PDF renderer over CDP pipes + pypdf post-processor.

Renders the exact same `prototype/preview/index.html` DOM/CSS/HarfBuzz layout as the live
browser preview via `Page.printToPDF` over anonymous OS pipes (`--remote-debugging-pipe`):
  - Zero TCP debugging ports
  - Zero external Python packages required (optional `pypdf` adds exact MediaBox/CropBox
    trimming, PDF outline bookmarks, and RTL `/ViewerPreferences << /Direction /R2L >>`)
  - Pure vector output with clean selectable Unicode Arabic
"""

from __future__ import annotations

import atexit
import base64
import io
import json
import mimetypes
import os
import select
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

MIME_OVERRIDES = {
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
}

MACOS_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)

PATH_CANDIDATES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "msedge",
)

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


def find_chromium_binary() -> Path | None:
    """Locate a usable Chrome, Chromium, Brave, Edge, or Playwright Chromium binary."""
    env_bin = os.environ.get("MUSHAF_CHROME_BIN")
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return p

    for candidate in MACOS_CANDIDATES:
        p = Path(candidate)
        if p.is_file() and os.access(p, os.X_OK):
            return p

    for cmd in PATH_CANDIDATES:
        found = shutil.which(cmd)
        if found:
            return Path(found)

    home = Path.home()
    for cache_dir in (home / "Library" / "Caches" / "ms-playwright", home / ".cache" / "ms-playwright"):
        if not cache_dir.is_dir():
            continue
        for pattern in (
            "**/Google Chrome for Testing",
            "**/chrome-headless-shell",
            "**/Chromium",
            "**/chrome",
        ):
            for match in sorted(cache_dir.glob(pattern), reverse=True):
                if match.is_file() and os.access(match, os.X_OK):
                    return match

    return None


DEFAULT_EDITION_ID = "indopak-15-hafezi-qudratullah"


def parse_pages_spec(raw_pages: Any, total_pages: int = 610) -> list[int]:
    """Parse None/'all'/'1-20'/'1,2,3,50,51'/list[int] into a sorted, deduplicated list of 1-based pages."""
    if raw_pages is None or raw_pages == "all":
        return list(range(1, total_pages + 1))

    nums: set[int] = set()
    if isinstance(raw_pages, (list, tuple)):
        for item in raw_pages:
            p = int(item)
            if not (1 <= p <= total_pages):
                raise ValueError(f"Page number {p} out of range 1..{total_pages}")
            nums.add(p)
    elif isinstance(raw_pages, str):
        s = raw_pages.strip()
        if not s or s.lower() == "all":
            return list(range(1, total_pages + 1))
        for part in s.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a_str, b_str = part.split("-", 1)
                a, b = int(a_str.strip()), int(b_str.strip())
                if not (1 <= a <= b <= total_pages):
                    raise ValueError(f"Invalid page range {part!r} for 1..{total_pages}")
                nums.update(range(a, b + 1))
            else:
                p = int(part)
                if not (1 <= p <= total_pages):
                    raise ValueError(f"Page number {p} out of range 1..{total_pages}")
                nums.add(p)
    else:
        raise ValueError(f"Unsupported pages spec: {raw_pages!r}")

    if not nums:
        raise ValueError("Empty page selection")
    return sorted(nums)


def _load_edition_manifest(proto_root: Path, edition_id: str) -> dict[str, Any] | None:
    mf_path = proto_root.resolve().parent / "data" / "editions" / edition_id / "manifest.json"
    if mf_path.is_file():
        return json.loads(mf_path.read_text(encoding="utf-8"))
    return None


def _add_nested_bookmarks(
    writer: Any,
    page_numbers: list[int],
    manifest: dict[str, Any] | None,
) -> None:
    """Attach nested Level-1 Juz -> Level-2 Surah PDF outline bookmarks."""
    if not manifest:
        return
    num_pages = len(writer.pages)
    page_num_to_idx = {int(pn): idx for idx, pn in enumerate(page_numbers)}
    juz_refs: dict[int, Any] = {}

    # Two-pass outline creation guarantees every Level-1 Juz parent exists before its Level-2 Surahs.
    bookmarks = manifest.get("bookmarks", [])
    for bm in bookmarks:
        if int(bm.get("level", 1)) != 1:
            continue
        page_idx = page_num_to_idx.get(int(bm["page"]))
        if page_idx is None or not (0 <= page_idx < num_pages):
            continue
        ref = writer.add_outline_item(title=str(bm["title"]), page_number=page_idx)
        jn = bm.get("juz_number")
        if jn is not None:
            juz_refs[int(jn)] = ref

    for bm in bookmarks:
        if int(bm.get("level", 1)) == 1:
            continue
        page_idx = page_num_to_idx.get(int(bm["page"]))
        if page_idx is None or not (0 <= page_idx < num_pages):
            continue
        parent_ref = juz_refs.get(int(bm["parent_juz"])) if bm.get("parent_juz") is not None else None
        writer.add_outline_item(title=str(bm["title"]), page_number=page_idx, parent=parent_ref)


def stitch_and_finalize_pdf(
    chunk_pdfs: list[bytes],
    cfg: dict[str, Any],
    page_numbers: list[int],
    manifest: dict[str, Any] | None,
    *,
    compress: bool = True,
) -> bytes:
    """Stitch rendered chunk PDFs, trim exact MediaBox/CropBox, set RTL spreads, add nested bookmarks,
    and deduplicate repeated vector/font objects.

    Falls back to returning the first chunk unchanged if `pypdf` is not installed.
    """
    try:
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, RectangleObject
    except ImportError:
        return chunk_pdfs[0]

    w_mm = float(cfg.get("page_width_mm", 148.0))
    h_mm = float(cfg.get("page_height_mm", 210.0))
    exact_w_pt = w_mm * 72.0 / 25.4
    exact_h_pt = h_mm * 72.0 / 25.4

    writer = PdfWriter()
    for raw in chunk_pdfs:
        writer.append(PdfReader(io.BytesIO(raw)))

    # Anchor trim to top-left origin `(0, top_y)` because PDF Y-axis points upward.
    for page in writer.pages:
        top_y = float(page.mediabox.top)
        rect = RectangleObject([0.0, top_y - exact_h_pt, exact_w_pt, top_y])
        page.mediabox = rect
        page.cropbox = rect
        if compress:
            try:
                page.compress_content_streams()
            except Exception:
                pass

    # Authentic Arabic RTL book spread direction in macOS Preview, Acrobat, etc.
    vp = DictionaryObject()
    vp[NameObject("/Direction")] = NameObject("/R2L")
    writer._root_object[NameObject("/ViewerPreferences")] = vp

    _add_nested_bookmarks(writer, page_numbers, manifest)

    frame = cfg.get("frame_style", "classic")
    theme = cfg.get("theme", "eink")
    total_str = f"{len(page_numbers)}p" if len(page_numbers) > 1 else f"p{page_numbers[0]}"
    writer.add_metadata(
        {
            "/Title": f"Unicode Hafezi Mushaf ({total_str} · {w_mm:g}×{h_mm:g} mm · {frame} · {theme})",
            "/Creator": "GetYourMushaf (indopak-15-hafezi-qudratullah)",
            "/Producer": "Headless Chromium + pypdf",
        }
    )

    if compress and len(chunk_pdfs) > 1:
        try:
            writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
        except Exception:
            pass

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def postprocess_pdf(raw_pdf: bytes, cfg: dict[str, Any], proto_root: Path) -> bytes:
    """Single-chunk compatibility wrapper around `stitch_and_finalize_pdf`."""
    edition_id = str(cfg.get("edition_id", DEFAULT_EDITION_ID))
    manifest = _load_edition_manifest(proto_root, edition_id)
    total = int(manifest["total_pages"]) if manifest else 610
    pages = parse_pages_spec(cfg.get("pages"), total_pages=total)
    return stitch_and_finalize_pdf([raw_pdf], cfg, pages, manifest, compress=True)


class ChromiumPdfRenderer:
    """Persistent warm Headless Chromium instance communicating strictly via anonymous pipes."""

    def __init__(self, proto_root: Path, chrome_path: Path | None = None) -> None:
        self.proto_root = Path(proto_root).resolve()
        self.repo_root = self.proto_root.parent
        self.editions_root = (self.repo_root / "data" / "editions").resolve()
        self.chrome_path = Path(chrome_path) if chrome_path else find_chromium_binary()
        if not self.chrome_path:
            raise FileNotFoundError(
                "No Chrome/Chromium binary found. Install Google Chrome or set MUSHAF_CHROME_BIN."
            )

        self._lock = threading.Lock()
        self._proc: subprocess.Popen[bytes] | None = None
        self._p_write: int | None = None
        self._p_read: int | None = None
        self._user_dir: str | None = None
        self._session_id: str | None = None
        self._buf = bytearray()
        self._next_id = 0
        self._closed = False
        atexit.register(self.close)

    def _spawn(self, use_no_sandbox: bool) -> None:
        c_read, p_write = os.pipe()
        p_read, c_write = os.pipe()
        user_dir = tempfile.mkdtemp(prefix="mushaf_chrome_")

        def _setup_fds() -> None:
            # Safely duplicate pipe ends away from 3/4 before mapping onto 3 and 4.
            # Never call os.closerange(5, ...) because that breaks Python's errpipe_write!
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
        self._session_id = None

    def _teardown_unlocked(self) -> None:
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
                    try:
                        self._proc.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        self._proc.kill()
                        self._proc.wait(timeout=2.0)
            except Exception:
                pass
            if self._proc.stderr is not None:
                try:
                    self._proc.stderr.close()
                except OSError:
                    pass
            self._proc = None
        if self._user_dir is not None:
            shutil.rmtree(self._user_dir, ignore_errors=True)
            self._user_dir = None
        self._session_id = None
        self._buf = bytearray()

    def _send_cdp(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        session_id: str | None = None,
    ) -> int:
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
            written = os.write(self._p_write, view[sent:])
            if written <= 0:
                raise BrokenPipeError("CDP pipe write returned 0 bytes")
            sent += written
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
                raise TimeoutError("Timed out waiting for Chromium CDP response")
            ready, _, _ = select.select([self._p_read], [], [], rem)
            if not ready:
                raise TimeoutError("Timed out waiting for Chromium CDP pipe readability")
            chunk = os.read(self._p_read, 65536)
            if not chunk:
                rc = self._proc.poll() if self._proc else None
                err_tail = ""
                if self._proc and self._proc.stderr:
                    try:
                        err_tail = self._proc.stderr.read().decode("utf-8", errors="ignore")[-600:]
                    except Exception:
                        pass
                raise EOFError(f"Chromium CDP pipe closed (rc={rc}). {err_tail}".strip())
            self._buf.extend(chunk)

    def _handle_fetch_paused(self, evt: dict[str, Any], sid: str | None) -> None:
        params = evt.get("params", {})
        req_id = params["requestId"]
        url = params["request"]["url"]
        parsed = urlparse(url)

        if parsed.path == "/api/health":
            body = b'{"ok":true,"engine":"chromium"}'
            ctype = "application/json; charset=utf-8"
            status = 200
        elif parsed.path.startswith("/data/editions/"):
            rel_ed = parsed.path[len("/data/editions/"):]
            fpath = (self.editions_root / rel_ed).resolve()
            try:
                is_inside = fpath.is_relative_to(self.editions_root)
            except AttributeError:
                is_inside = str(fpath).startswith(str(self.editions_root))

            if is_inside and fpath.is_file():
                body = fpath.read_bytes()
                ctype = MIME_OVERRIDES.get(fpath.suffix.lower())
                if not ctype:
                    guessed, _ = mimetypes.guess_type(str(fpath))
                    ctype = guessed or "application/octet-stream"
                status = 200
            else:
                body = b"Not found"
                ctype = "text/plain; charset=utf-8"
                status = 404
        else:
            rel = parsed.path.lstrip("/")
            fpath = (self.proto_root / rel).resolve()
            try:
                is_inside = fpath.is_relative_to(self.proto_root)
            except AttributeError:
                is_inside = str(fpath).startswith(str(self.proto_root))

            if is_inside and fpath.is_file():
                body = fpath.read_bytes()
                ctype = MIME_OVERRIDES.get(fpath.suffix.lower())
                if not ctype:
                    guessed, _ = mimetypes.guess_type(str(fpath))
                    ctype = guessed or "application/octet-stream"
                status = 200
            else:
                body = b"Not found"
                ctype = "text/plain; charset=utf-8"
                status = 404

        self._send_cdp(
            "Fetch.fulfillRequest",
            {
                "requestId": req_id,
                "responseCode": status,
                "responseHeaders": [{"name": "Content-Type", "value": ctype}],
                "body": base64.b64encode(body).decode("ascii"),
            },
            session_id=sid,
        )

    def _call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        session_id: str | None = None,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        cid = self._send_cdp(method, params, session_id=session_id)
        deadline = time.time() + timeout
        while True:
            rem = max(0.5, deadline - time.time())
            msg = self._read_msg(timeout=rem)
            if msg.get("method") == "Fetch.requestPaused":
                self._handle_fetch_paused(msg, msg.get("sessionId"))
                continue
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})

    def _start_and_load_unlocked(self, use_no_sandbox: bool) -> None:
        self._spawn(use_no_sandbox=use_no_sandbox)
        tid = self._call("Target.createTarget", {"url": "about:blank"})["targetId"]
        sid = self._call("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
        self._session_id = sid

        self._call("Page.enable", session_id=sid)
        self._call("Runtime.enable", session_id=sid)
        self._call(
            "Fetch.enable",
            {"patterns": [{"urlPattern": "http://mushaf.local/*"}]},
            session_id=sid,
        )
        self._call("Page.navigate", {"url": "http://mushaf.local/preview/index.html"}, session_id=sid)

        ready_res = self._call(
            "Runtime.evaluate",
            {
                "expression": """new Promise((resolve, reject) => {
                    const deadline = Date.now() + 20000;
                    const check = () => {
                        if (
                            window.__mushafExportHelpers &&
                            typeof window.__mushafExportHelpers.applyConfigAndPreparePrint === "function" &&
                            document.querySelectorAll("#spread-host .mushaf-sheet").length > 0
                        ) {
                            resolve(true);
                        } else if (Date.now() > deadline) {
                            reject(new Error("Timed out waiting for Mushaf preview initialization"));
                        } else {
                            setTimeout(check, 25);
                        }
                    };
                    check();
                })""",
                "awaitPromise": True,
                "returnByValue": True,
            },
            session_id=sid,
        )
        if "exceptionDetails" in ready_res:
            raise RuntimeError(f"Preview init failed: {ready_res['exceptionDetails']}")

    def _ensure_session_unlocked(self) -> str:
        if self._proc is not None and self._proc.poll() is None and self._session_id:
            return self._session_id

        self._teardown_unlocked()
        try:
            self._start_and_load_unlocked(use_no_sandbox=False)
        except (EOFError, BrokenPipeError, OSError, RuntimeError, TimeoutError):
            # Inside nested sandboxes/containers Chrome's own Seatbelt sandbox cannot initialize.
            # Fetch interception only serves local files under proto_root, so retry once with --no-sandbox.
            self._teardown_unlocked()
            self._start_and_load_unlocked(use_no_sandbox=True)

        assert self._session_id is not None
        return self._session_id

    def _render_chunk_unlocked(self, sid: str, cfg: dict[str, Any], chunk_pages: list[int]) -> bytes:
        cfg_json = json.dumps(cfg, ensure_ascii=False)
        pages_json = json.dumps(chunk_pages)
        eval_res = self._call(
            "Runtime.evaluate",
            {
                "expression": f"window.__mushafExportHelpers.applyConfigAndPreparePrint({cfg_json}, {pages_json})",
                "awaitPromise": True,
                "returnByValue": True,
            },
            session_id=sid,
            timeout=120.0,
        )
        if "exceptionDetails" in eval_res:
            details = eval_res["exceptionDetails"]
            desc = details.get("exception", {}).get("description") or details.get("text") or str(details)
            raise RuntimeError(f"Failed to prepare Mushaf pages {chunk_pages[0]}..{chunk_pages[-1]} for PDF: {desc}")

        w_mm = float(cfg.get("page_width_mm", 148.0))
        h_mm = float(cfg.get("page_height_mm", 210.0))
        # Add +0.002 in (~0.05 mm) slack so exact W×H mm wrappers never spill a blank extra page.
        # `stitch_and_finalize_pdf` trims MediaBox/CropBox back to exact W.00×H.00 mm anchored to top-left.
        pdf_res = self._call(
            "Page.printToPDF",
            {
                "paperWidth": (w_mm / 25.4) + 0.002,
                "paperHeight": (h_mm / 25.4) + 0.002,
                "marginTop": 0.0,
                "marginBottom": 0.0,
                "marginLeft": 0.0,
                "marginRight": 0.0,
                "printBackground": True,
                "preferCSSPageSize": False,
                "displayHeaderFooter": False,
                "scale": 1.0,
            },
            session_id=sid,
            timeout=180.0,
        )
        # Release DOM nodes immediately before loading the next chunk.
        try:
            self._call(
                "Runtime.evaluate",
                {"expression": "window.__mushafExportHelpers.clearPrintPages()", "returnByValue": True},
                session_id=sid,
                timeout=30.0,
            )
        except Exception:
            pass
        return base64.b64decode(pdf_res["data"])

    def _render_once_unlocked(
        self,
        cfg: dict[str, Any],
        page_numbers: list[int],
        chunk_size: int = 32,
        manifest: dict[str, Any] | None = None,
        progress_cb: Any = None,
    ) -> bytes:
        sid = self._ensure_session_unlocked()
        chunks: list[bytes] = []
        total_chunks = (len(page_numbers) + chunk_size - 1) // chunk_size
        for ci, start in enumerate(range(0, len(page_numbers), chunk_size), start=1):
            batch = page_numbers[start : start + chunk_size]
            if progress_cb:
                progress_cb(ci, total_chunks, batch)
            chunks.append(self._render_chunk_unlocked(sid, cfg, batch))
        return stitch_and_finalize_pdf(chunks, cfg, page_numbers, manifest, compress=True)

    def eval_js(self, expression: str, await_promise: bool = True, timeout: float = 60.0) -> Any:
        """Evaluate JS inside the loaded preview page (useful for verification scripts)."""
        with self._lock:
            if self._closed:
                raise RuntimeError("ChromiumPdfRenderer has been closed")
            sid = self._ensure_session_unlocked()
            res = self._call(
                "Runtime.evaluate",
                {"expression": expression, "awaitPromise": await_promise, "returnByValue": True},
                session_id=sid,
                timeout=timeout,
            )
            if "exceptionDetails" in res:
                raise RuntimeError(f"JS error: {res['exceptionDetails']}")
            return res.get("result", {}).get("value")

    def render_pdf(
        self,
        cfg: dict[str, Any],
        page_numbers: list[int] | None = None,
        chunk_size: int = 32,
        progress_cb: Any = None,
    ) -> bytes:
        """Render the specified Mushaf pages (default: all 610) into an exact-size vector PDF."""
        edition_id = str(cfg.get("edition_id", DEFAULT_EDITION_ID))
        manifest = _load_edition_manifest(self.proto_root, edition_id)
        total = int(manifest["total_pages"]) if manifest else 610
        if page_numbers is None:
            resolved_pages = parse_pages_spec(cfg.get("pages"), total_pages=total)
        else:
            resolved_pages = parse_pages_spec(page_numbers, total_pages=total)

        with self._lock:
            if self._closed:
                raise RuntimeError("ChromiumPdfRenderer has been closed")
            try:
                return self._render_once_unlocked(cfg, resolved_pages, chunk_size, manifest, progress_cb)
            except (EOFError, BrokenPipeError, OSError):
                # Session crashed or was closed externally — restart once and retry.
                self._teardown_unlocked()
                return self._render_once_unlocked(cfg, resolved_pages, chunk_size, manifest, progress_cb)

    def close(self) -> None:
        """Terminate the background Chromium process and remove its temporary profile."""
        with self._lock:
            self._closed = True
            self._teardown_unlocked()
