"""Zero-dependency HTTP server & security tests using synthetic .img fixtures."""
from __future__ import annotations

import gzip
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import MapStore, make_handler
from tests.test_img_parser import (
    build_synthetic_img,
    build_synthetic_lbl,
    build_synthetic_tre_rgn,
    build_synthetic_typ,
)


def _make_sample_img_bytes() -> bytes:
    lbl_bytes, offs = build_synthetic_lbl(["田代池"], codepage=932)
    tre_bytes, rgn_bytes = build_synthetic_tre_rgn(draw_priority=28, transparent=True, lbl_offset=offs[0])
    typ_bytes = build_synthetic_typ()
    return build_synthetic_img(
        {
            "GSI_STD_.TYP": typ_bytes,
            "70000001.TRE": tre_bytes,
            "70000001.RGN": rgn_bytes,
            "70000001.LBL": lbl_bytes,
        }
    )


class TestViewerServer(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.img_dir = Path(self._td.name)
        (self.img_dir / "sample.img").write_bytes(_make_sample_img_bytes())
        self.store = MapStore([self.img_dir])
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store))
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        self._td.cleanup()

    def test_static_and_api_endpoints(self) -> None:
        html = urllib.request.urlopen(f"{self.base}/").read().decode("utf-8")
        self.assertIn("GSI Garmin Map Viewer", html)

        files = json.loads(urllib.request.urlopen(f"{self.base}/api/files").read())["files"]
        self.assertEqual(len(files), 1)
        fkey = files[0]["key"]

        # Meta + gzip check
        req = urllib.request.Request(
            f"{self.base}/api/map/meta?file={urllib.parse.quote(fkey)}",
            headers={"Accept-Encoding": "gzip"},
        )
        with urllib.request.urlopen(req) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            meta = json.loads(raw)
        self.assertEqual(meta["filename"], "sample.img")
        self.assertEqual(len(meta["layers"]), 1)

        # Features
        feat = json.loads(
            urllib.request.urlopen(f"{self.base}/api/map/features?file={urllib.parse.quote(fkey)}&bits=24").read()
        )
        self.assertEqual(feat["counts"]["polygons"], 1)
        self.assertEqual(feat["counts"]["points"], 1)

        # Label search
        q = urllib.parse.quote("田代")
        srch = json.loads(
            urllib.request.urlopen(f"{self.base}/api/map/search?file={urllib.parse.quote(fkey)}&q={q}").read()
        )
        self.assertEqual(srch["results"][0]["label"], "田代池")

    def test_upload_and_path_restrictions(self) -> None:
        # Upload via POST /api/upload
        req = urllib.request.Request(
            f"{self.base}/api/upload",
            data=_make_sample_img_bytes(),
            method="POST",
            headers={
                "Content-Type": "application/octet-stream",
                "X-Filename": urllib.parse.quote("uploaded_test.img"),
            },
        )
        up = json.loads(urllib.request.urlopen(req).read())
        self.assertEqual(up["file"]["name"], "uploaded_test.img")

        # Unregistered arbitrary path must be rejected (404)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base}/api/map/meta?file=/etc/passwd")
        self.assertEqual(ctx.exception.code, 404)

        # Static path traversal must be rejected (403 or 404)
        with self.assertRaises(urllib.error.HTTPError) as ctx2:
            urllib.request.urlopen(f"{self.base}/static/..%2Fserver.py")
        self.assertIn(ctx2.exception.code, (403, 404))


if __name__ == "__main__":
    unittest.main()
