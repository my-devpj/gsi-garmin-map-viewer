#!/usr/bin/env python3
"""Zero-dependency local HTTP server for GSI Garmin Map Viewer.

Usage:
    python server.py
    python server.py --port 8765 --dir /path/to/imgs
    python server.py /path/to/gmapsupp.img
    GARMIN_IMG_DIR=/path/to/imgs python server.py
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import mimetypes
import os
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from img_parser import GarminImgMap

ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"


class MapStore:
    """Manages discovered/uploaded .img files and mtime-aware parsed map cache."""

    def __init__(self, initial_paths: List[Path]):
        self.search_dirs: List[Path] = []
        self.explicit_files: List[Path] = []
        self.upload_dir = Path(tempfile.mkdtemp(prefix="garmin_img_viewer_"))
        self._lock = threading.RLock()
        # key -> (mtime_ns, size, GarminImgMap)
        self._cache: Dict[str, Tuple[int, int, GarminImgMap]] = {}
        self._key_to_path: Dict[str, Path] = {}

        for p in initial_paths:
            if p.is_dir():
                self.search_dirs.append(p)
            elif p.is_file() and p.suffix.lower() == ".img":
                self.explicit_files.append(p)

        if not self.search_dirs and not self.explicit_files:
            env_dirs = os.environ.get("GARMIN_IMG_DIR", "").strip()
            if env_dirs:
                for raw_d in env_dirs.split(os.pathsep):
                    dp = Path(raw_d.strip())
                    if dp.is_dir():
                        self.search_dirs.append(dp)
                    elif dp.is_file() and dp.suffix.lower() == ".img":
                        self.explicit_files.append(dp)

        if not self.search_dirs and not self.explicit_files:
            cwd = Path.cwd()
            self.search_dirs.append(cwd)
            for rel in ("output/img", "../gsi-garmin-map/output/img"):
                cand = (cwd / rel).resolve()
                if cand.is_dir() and cand not in self.search_dirs:
                    self.search_dirs.append(cand)

    @staticmethod
    def _make_key(p: Path) -> str:
        norm = str(p.resolve())
        h = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:10]
        return f"{p.name}__{h}"

    def list_files(self) -> List[dict]:
        with self._lock:
            seen: Dict[Path, Path] = {}
            ordered: List[Path] = []

            def add_file(fp: Path) -> None:
                try:
                    rp = fp.resolve()
                except Exception:
                    return
                if rp not in seen and rp.is_file():
                    seen[rp] = rp
                    ordered.append(rp)

            for fp in self.explicit_files:
                add_file(fp)
            for fp in sorted(self.upload_dir.glob("*.img"), key=lambda x: x.stat().st_mtime, reverse=True):
                add_file(fp)
            for d in self.search_dirs:
                if d.is_dir():
                    for fp in sorted(d.glob("*.img")):
                        add_file(fp)

            items = []
            for rp in ordered:
                st = rp.stat()
                key = self._make_key(rp)
                self._key_to_path[key] = rp
                items.append({
                    "key": key,
                    "name": rp.name,
                    "path": str(rp),
                    "size": st.st_size,
                    "mtime": int(st.st_mtime),
                    "uploaded": rp.parent == self.upload_dir,
                })
            return items

    def register_upload(self, filename: str, raw_bytes: bytes) -> dict:
        safe_name = Path(filename or "uploaded.img").name
        if not safe_name.lower().endswith(".img"):
            safe_name += ".img"
        dest = self.upload_dir / safe_name
        dest.write_bytes(raw_bytes)
        with self._lock:
            key = self._make_key(dest)
            self._key_to_path[key] = dest.resolve()
            self._cache.pop(key, None)
            st = dest.stat()
            return {
                "key": key,
                "name": dest.name,
                "path": str(dest),
                "size": st.st_size,
                "mtime": int(st.st_mtime),
                "uploaded": True,
            }

    def resolve_path(self, file_key: str) -> Path:
        """Resolve only registered files (from search_dirs, CLI args, or uploads)."""
        with self._lock:
            if file_key in self._key_to_path:
                return self._key_to_path[file_key]
        # Refresh list once in case a new .img was created in a watched directory
        self.list_files()
        with self._lock:
            if file_key in self._key_to_path:
                return self._key_to_path[file_key]
            for _, p in self._key_to_path.items():
                if p.name == file_key:
                    return p
        raise FileNotFoundError(f"IMG file not registered: {file_key}")

    def get_map(self, file_key: str, force_reload: bool = False) -> GarminImgMap:
        path = self.resolve_path(file_key)
        st = path.stat()
        mtime_ns = st.st_mtime_ns
        size = st.st_size
        cache_key = self._make_key(path)
        with self._lock:
            cached = self._cache.get(cache_key)
            if not force_reload and cached and cached[0] == mtime_ns and cached[1] == size:
                return cached[2]
        # Parse outside lock so other files remain responsive
        img_map = GarminImgMap(path)
        with self._lock:
            old = self._cache.get(cache_key)
            self._cache[cache_key] = (mtime_ns, size, img_map)
        if old is not None and old[2] is not img_map:
            old[2].close()
        return img_map


def make_handler(store: MapStore):
    class ViewerHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:
            # Concise request logging
            ts = time.strftime("%H:%M:%S")
            print(f"[{ts}] {self.address_string()} {fmt % args}")

        def _send_bytes(
            self,
            payload: bytes,
            content_type: str,
            status: int = HTTPStatus.OK,
            allow_gzip: bool = True,
        ) -> None:
            use_gzip = (
                allow_gzip
                and len(payload) > 1024
                and "gzip" in self.headers.get("Accept-Encoding", "")
            )
            body = gzip.compress(payload, compresslevel=5) if use_gzip else payload
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if use_gzip:
                self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, obj: object, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send_bytes(raw, "application/json; charset=utf-8", status=status)

        def _send_error_json(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
            self._send_json({"error": message}, status=status)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            try:
                if path == "/api/files":
                    files = store.list_files()
                    self._send_json({"files": files})
                    return

                if path == "/api/map/meta":
                    file_key = (qs.get("file") or [""])[0]
                    reload_flag = (qs.get("reload") or ["0"])[0] in ("1", "true", "yes")
                    if not file_key:
                        self._send_error_json("Missing 'file' parameter")
                        return
                    t0 = time.perf_counter()
                    img_map = store.get_map(file_key, force_reload=reload_flag)
                    meta = img_map.get_meta()
                    meta["loadMs"] = round((time.perf_counter() - t0) * 1000, 1)
                    self._send_json(meta)
                    return

                if path == "/api/map/features":
                    file_key = (qs.get("file") or [""])[0]
                    if not file_key:
                        self._send_error_json("Missing 'file' parameter")
                        return
                    bits = int((qs.get("bits") or ["24"])[0])
                    w = float(qs["w"][0]) if "w" in qs else None
                    s = float(qs["s"][0]) if "s" in qs else None
                    e = float(qs["e"][0]) if "e" in qs else None
                    n = float(qs["n"][0]) if "n" in qs else None
                    subdivs = (qs.get("subdivs") or ["0"])[0] in ("1", "true")
                    t0 = time.perf_counter()
                    img_map = store.get_map(file_key)
                    data = img_map.query_features(
                        bits=bits,
                        west=w,
                        south=s,
                        east=e,
                        north=n,
                        include_subdivs=subdivs,
                    )
                    data["queryMs"] = round((time.perf_counter() - t0) * 1000, 1)
                    self._send_json(data)
                    return

                if path == "/api/map/search":
                    file_key = (qs.get("file") or [""])[0]
                    q = (qs.get("q") or [""])[0]
                    if not file_key:
                        self._send_error_json("Missing 'file' parameter")
                        return
                    near_lon = float(qs["lon"][0]) if "lon" in qs else None
                    near_lat = float(qs["lat"][0]) if "lat" in qs else None
                    img_map = store.get_map(file_key)
                    hits = img_map.search_labels(q, near_lon=near_lon, near_lat=near_lat)
                    self._send_json({"results": hits})
                    return

                # Static file serving
                if path == "/" or path == "/index.html":
                    target = STATIC_DIR / "index.html"
                elif path.startswith("/static/"):
                    rel = path[len("/static/"):]
                    target = (STATIC_DIR / rel).resolve()
                    if not str(target).startswith(str(STATIC_DIR.resolve())):
                        self._send_error_json("Forbidden", status=HTTPStatus.FORBIDDEN)
                        return
                else:
                    self._send_error_json("Not found", status=HTTPStatus.NOT_FOUND)
                    return

                if not target.is_file():
                    self._send_error_json("Static file not found", status=HTTPStatus.NOT_FOUND)
                    return
                ctype, _ = mimetypes.guess_type(str(target))
                if not ctype:
                    ctype = "application/octet-stream"
                if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                    ctype += "; charset=utf-8"
                self._send_bytes(target.read_bytes(), ctype)

            except FileNotFoundError as exc:
                self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_error_json(f"{type(exc).__name__}: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/api/upload":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length <= 0 or length > 200 * 1024 * 1024:
                        self._send_error_json("Invalid upload size (must be 1B - 200MB)")
                        return
                    raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "uploaded.img"))
                    body = self.rfile.read(length)
                    info = store.register_upload(raw_name, body)
                    # Validate immediately by parsing
                    store.get_map(info["key"], force_reload=True)
                    self._send_json({"file": info})
                except Exception as exc:
                    self._send_error_json(f"Upload failed: {exc}", status=HTTPStatus.BAD_REQUEST)
                return
            self._send_error_json("Not found", status=HTTPStatus.NOT_FOUND)

    return ViewerHandler


def main() -> None:
    parser = argparse.ArgumentParser(
        description="GSI Garmin Map Viewer — Zero-dependency Web Map & Fenix 8 .img Preview"
    )
    parser.add_argument("paths", nargs="*", help="Optional .img file(s) or directories to scan")
    parser.add_argument("--dir", dest="dirs", action="append", default=[], help="Directory containing .img files")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open browser")
    args = parser.parse_args()

    init_paths: List[Path] = [Path(p) for p in args.paths] + [Path(d) for d in args.dirs]
    store = MapStore(init_paths)
    files = store.list_files()

    server = ThreadingHTTPServer((args.host, args.port), make_handler(store))
    url = f"http://{args.host}:{args.port}/"
    print(f"GSI Garmin Map Viewer running at {url}")
    print(f"Discovered {len(files)} .img file(s).")
    if files:
        print(f"  First file: {files[0]['name']}")
    else:
        print("  Tip: Pass --dir <folder> or drag & drop a .img file onto the browser window.")

    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    main()
