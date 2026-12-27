"""Zero-dependency unit tests for img_parser (synthetic binary fixtures)."""
from __future__ import annotations

import base64
import struct
import tempfile
import unittest
from pathlib import Path

from img_parser import GarminImgMap
from img_parser.container import read_img_container
from img_parser.lbl import LblParser
from img_parser.tre_rgn import _decode_bitstream_deltas, parse_tre_rgn
from img_parser.typ import parse_typ


class BitWriter:
    """Minimal LSB-first Garmin bitstream writer for constructing test fixtures."""

    def __init__(self) -> None:
        self.bits: list[int] = []

    def put1(self, v: int) -> None:
        self.bits.append(1 if v else 0)

    def putn(self, val: int, n: int) -> None:
        for i in range(n):
            self.bits.append((val >> i) & 1)

    def sputn(self, val: int, n: int) -> None:
        sign_bit = 1 << (n - 1)
        max_val = sign_bit - 1
        abs_v = abs(val)
        while abs_v > max_val:
            self.putn(sign_bit, n)
            abs_v -= max_val
        if val < 0:
            self.putn((sign_bit - abs_v) | sign_bit, n)
        else:
            self.putn(abs_v, n)

    def to_bytes(self) -> bytes:
        out = bytearray((len(self.bits) + 7) // 8)
        for i, b in enumerate(self.bits):
            if b:
                out[i >> 3] |= 1 << (i & 7)
        return bytes(out)


def _encode_varint(val: int) -> bytes:
    if val <= 0x7F:
        return bytes([(val << 1) | 1])
    if val <= 0x3FFF:
        return bytes([((val & 0x3F) << 2) | 2, (val >> 6) & 0xFF])
    raise ValueError("Test helper supports up to 14-bit varint")


def _pack_s24(val: int) -> bytes:
    if val < 0:
        val += 0x1000000
    return bytes([val & 0xFF, (val >> 8) & 0xFF, (val >> 16) & 0xFF])


def build_synthetic_img(subfiles: dict[str, bytes], xor_byte: int = 0) -> bytes:
    """Build a valid minimal 512-byte-block Garmin IMG container."""
    block_size = 512
    # Header: 2 blocks (0x000..0x3FF), FAT starts at 0x400
    # 1 root FAT block + 1 block per subfile
    n_fat_blocks = 1 + len(subfiles)
    fat_start = 0x400
    fat_end = fat_start + n_fat_blocks * 512
    first_data_block = fat_end // block_size

    header = bytearray(fat_start)
    header[0x10:0x17] = b"DSKIMG\x00"
    header[0x49:0x5D] = b"SYNTHETIC TEST MAP  "
    header[0x61] = 9  # 2^(9+0) = 512
    header[0x62] = 0

    fat = bytearray(n_fat_blocks * 512)
    # Root FAT entry at index 0
    fat[0] = 0x01
    struct.pack_into("<I", fat, 0x0C, fat_end)
    for i in range(0x20, 0x200, 2):
        struct.pack_into("<H", fat, i, 0xFFFF)

    data_area = bytearray()
    cur_block = first_data_block

    for idx, (full_name, blob) in enumerate(subfiles.items(), start=1):
        stem, ext = full_name.rsplit(".", 1)
        blk = bytearray(512)
        blk[0] = 0x01
        blk[1:9] = stem.upper().ljust(8)[:8].encode("ascii")
        blk[9:12] = ext.upper().ljust(3)[:3].encode("ascii")
        struct.pack_into("<I", blk, 0x0C, len(blob))
        struct.pack_into("<H", blk, 0x10, 0)  # part 0
        n_blks = max(1, (len(blob) + block_size - 1) // block_size)
        for bi in range(n_blks):
            struct.pack_into("<H", blk, 0x20 + bi * 2, cur_block + bi)
        for bi in range(n_blks, (0x200 - 0x20) // 2):
            struct.pack_into("<H", blk, 0x20 + bi * 2, 0xFFFF)
        fat[idx * 512 : (idx + 1) * 512] = blk

        padded = blob + b"\x00" * (n_blks * block_size - len(blob))
        data_area.extend(padded)
        cur_block += n_blks

    raw = bytes(header + fat + data_area)
    if xor_byte:
        raw = bytes(b ^ xor_byte for b in raw)
    return raw


def build_synthetic_lbl(strings: list[str], codepage: int = 932, mult_shift: int = 1) -> tuple[bytes, list[int]]:
    """Build a valid 196-byte-header LBL subfile and return (bytes, raw_offsets)."""
    enc = "utf-8" if codepage == 65001 else "cp932"
    coding = 9 if codepage == 65001 else 10
    mult = 1 << mult_shift
    s1 = bytearray(b"\x00" * mult)  # offset 0 = empty
    offsets: list[int] = []
    for s in strings:
        while len(s1) % mult != 0:
            s1.append(0)
        offsets.append(len(s1) // mult)
        s1.extend(s.encode(enc) + b"\x00")

    hdr = bytearray(196)
    struct.pack_into("<H", hdr, 0x00, 196)
    hdr[0x02:0x0C] = b"GARMIN LBL"
    struct.pack_into("<II", hdr, 0x15, 196, len(s1))
    hdr[0x1D] = mult_shift
    hdr[0x1E] = coding
    struct.pack_into("<H", hdr, 0xAA, codepage)
    return bytes(hdr + s1), offsets


def build_synthetic_typ() -> bytes:
    """Build a valid minimal TYP with 1 polygon, 2 lines (solid+stripes), 1 alpha4 point, and drawOrder."""
    # Section 1: 1 Point (2x2, 2 colors, color_mode=32: transparent + opaque red)
    s1 = bytearray()
    s1.extend([0x01, 2, 2])  # flags=0x01 (day only), w=2, h=2
    s1.extend([2, 32])  # nc=2, cm=32 (7 nibbles per color -> 14 nibbles = 7 bytes)
    # Color 0: B=0, G=0, R=0, alpha4=15 (transparent) -> nibbles: 0,0,0,0,0,0,F
    # Color 1: B=0x10, G=0x20, R=0xFF, alpha4=0 (opaque) -> nibbles: 0,1, 0,2, F,F, 0
    nibbles = [0, 0, 0, 0, 0, 0, 0xF, 0x0, 0x1, 0x0, 0x2, 0xF, 0xF, 0x0]
    for i in range(0, len(nibbles), 2):
        s1.append(nibbles[i] | (nibbles[i + 1] << 4))
    # 2 colors -> 2bpp (since n=2, 2 >= 2 and < 4 -> 2bpp), 2px per row -> 1 byte/row
    # Row 0: [0, 1] -> 0b0100 = 0x04; Row 1: [1, 0] -> 0b0001 = 0x01
    s1.extend([0x04, 0x01])

    # Section 2: 2 Lines
    # Line 0: solid vector road (0x10609) dayFg=#FFFF00 dayBg=#606060 nightFg=#CCAA00 nightBg=#202020 lw=5 tw=7
    off_l0 = 0
    s2 = bytearray(struct.pack("<H", 0x0001))  # bit0=1 (day+night), bit1=0 (night bg), bit2=0 (day bg), arr=0
    s2.extend(bytes([0x00, 0xFF, 0xFF]))  # dayFg BGR = #FFFF00
    s2.extend(bytes([0x60, 0x60, 0x60]))  # dayBg BGR = #606060
    s2.extend(bytes([0x00, 0xAA, 0xCC]))  # nightFg BGR = #CCAA00
    s2.extend(bytes([0x20, 0x20, 0x20]))  # nightBg BGR = #202020
    s2.extend(bytes([5, 7]))  # lineWidth=5, totalWidth=7

    # Line 1: stripes bridge (0x1050a), arr=4, rows=[0, 1, 1, 0], dayFg=#FFFF00, dayBg=#404040, UseOrientation=Y (bit9=0)
    off_l1 = len(s2)
    s2.extend(struct.pack("<H", (4 << 3)))  # bit0=0 (shared day/night), bit1=0 (bg present), arr=4
    s2.extend(bytes([0x00, 0xFF, 0xFF]))  # fg BGR = #FFFF00
    s2.extend(bytes([0x40, 0x40, 0x40]))  # bg BGR = #404040
    s2.extend(struct.pack("<IIII", 0x00000000, 0xFFFFFFFF, 0xFFFFFFFF, 0x00000000))

    # Line 2: bitmap line (0x1061d) with UseOrientation=N (bit 9 / 0x200 set)
    off_l2 = len(s2)
    s2.extend(struct.pack("<H", (2 << 3) | 0x0200 | 0x0002))  # arr=2, no bg, UseOrientation=N
    s2.extend(bytes([0x30, 0x30, 0x30]))  # fg BGR = #303030
    s2.extend(struct.pack("<II", 0x0F0F0F0F, 0xFFFFFFFF))

    # Section 3: 1 Polygon (0x10101 water: dayFg=#BED2FF, nightFg=#183254)
    s3 = bytearray()
    s3.append(0x07)  # bit0=1 (day+night), bit1=1 (no night bg), bit2=1 (no day bg)
    s3.extend(bytes([0xFF, 0xD2, 0xBE]))  # dayFg BGR = #BED2FF
    s3.extend(bytes([0x54, 0x32, 0x18]))  # nightFg BGR = #183254

    # Tables (1-byte offsets since each section < 0xFF)
    # Point 0x11001 -> raw_t = (0x110 << 5) | 1 = 0x2201
    s4 = struct.pack("<HB", (0x110 << 5) | 1, 0)
    # Lines 0x10609 -> (0x106<<5)|9, 0x1050a -> (0x105<<5)|10, 0x1061d -> (0x106<<5)|29
    s5 = (
        struct.pack("<HB", (0x106 << 5) | 9, off_l0)
        + struct.pack("<HB", (0x105 << 5) | 10, off_l1)
        + struct.pack("<HB", (0x106 << 5) | 29, off_l2)
    )
    # Polygon 0x10101 -> (0x101<<5)|1
    s6 = struct.pack("<HB", (0x101 << 5) | 1, 0)
    # Draw order: level 1 = 0x4b, level 2 = 0x10101
    s7 = (
        struct.pack("<BI", 0x4B, 0)
        + struct.pack("<BI", 0, 0)
        + struct.pack("<BI", 0x01, 1 << 1)
    )

    hdr = bytearray(91)
    struct.pack_into("<H", hdr, 0x00, 91)
    hdr[0x02:0x0C] = b"GARMIN TYP"
    struct.pack_into("<H", hdr, 0x15, 932)
    struct.pack_into("<HH", hdr, 0x2F, 7781, 1)

    pos = 91
    body = bytearray()
    for off_field, rec_field, len_field, rec_sz, sec in [
        (0x17, None, 0x1B, 0, s1),
        (0x1F, None, 0x23, 0, s2),
        (0x27, None, 0x2B, 0, s3),
        (0x33, 0x37, 0x39, 3, s4),
        (0x3D, 0x41, 0x43, 3, s5),
        (0x47, 0x4B, 0x4D, 3, s6),
        (0x51, 0x55, 0x57, 5, s7),
    ]:
        struct.pack_into("<I", hdr, off_field, pos)
        if rec_field is not None:
            struct.pack_into("<H", hdr, rec_field, rec_sz)
        struct.pack_into("<I", hdr, len_field, len(sec))
        body.extend(sec)
        pos += len(sec)

    return bytes(hdr + body)


def build_synthetic_tre_rgn(
    draw_priority: int = 28,
    transparent: bool = False,
    locked: bool = False,
    lbl_offset: int = 1,
) -> tuple[bytes, bytes]:
    """Build a minimal valid 1-level, 1-subdiv TRE + RGN pair with extended polygon & point."""
    # Center near Kamikochi: (137.65, 36.25)
    lon_u = round(137.65 * (1 << 24) / 360.0)
    lat_u = round(36.25 * (1 << 24) / 360.0)

    # Extended polygon (0x10101) in RGN Section 2: square with deltas (+31,0), (0,+10), (-31,0), (0,-10)
    # Uses var_sign for lon and lat so we also test extended 1-bit header + zero deltas
    bw = BitWriter()
    bw.put1(0)  # lon_same = 0 (var_sign, base=5 -> 6 bits, sign_bit=32, var_max=31)
    bw.put1(0)  # lat_same = 0 (var_sign, base=4 -> 5 bits, sign_bit=16, var_max=15)
    bw.put1(0)  # extTypeLine 1-bit header!
    # Include a (0, 0) zero-delta vertex to ensure decoder never breaks early on zero deltas
    for dx, dy in [(31, 0), (0, 0), (0, 10), (-31, 0), (0, -10)]:
        bw.sputn(dx, 6)
        bw.sputn(dy, 5)
    bs_payload = bytes([0x23]) + bw.to_bytes()  # lon_n=3 (base 5), lat_n=2 (base 4)
    rgn_s2 = bytes([0x01, 0x01]) + struct.pack("<hh", 0, 0) + _encode_varint(len(bs_payload)) + bs_payload

    # Extended point (0x11001) in RGN Section 4 with label
    rgn_s4 = bytes([0x10, 0x21]) + struct.pack("<hh", 5, 5) + bytes([lbl_offset & 0xFF, (lbl_offset >> 8) & 0xFF, 0])

    # RGN header (125 bytes)
    rgn_hdr = bytearray(125)
    struct.pack_into("<H", rgn_hdr, 0x00, 125)
    rgn_hdr[0x02:0x0C] = b"GARMIN RGN"
    pos = 125
    struct.pack_into("<II", rgn_hdr, 0x15, pos, 0)  # s1 empty
    struct.pack_into("<II", rgn_hdr, 0x1D, pos, len(rgn_s2))  # s2
    pos += len(rgn_s2)
    struct.pack_into("<II", rgn_hdr, 0x39, pos, 0)  # s3 empty
    struct.pack_into("<II", rgn_hdr, 0x55, pos, len(rgn_s4))  # s4
    rgn_bytes = bytes(rgn_hdr) + rgn_s2 + rgn_s4

    # TRE (154-byte header + s1 + s2 + s7)
    tre_s1 = struct.pack("<BBH", 0, 24, 1)  # zoom=0, bits=24, 1 subdiv
    # Last level subdivision is 14 bytes
    tre_s2 = (
        struct.pack("<I", 0)  # no s1 flags
        + _pack_s24(lon_u)
        + _pack_s24(lat_u)
        + struct.pack("<HH", 500, 500)
    )
    # TRE Section 7: 2 records (subdiv 0 + sentinel), record size = 13
    tre_s7 = struct.pack("<IIIB", 0, 0, 0, 0) + struct.pack("<IIIB", len(rgn_s2), 0, len(rgn_s4), 0)

    tre_hdr = bytearray(154)
    struct.pack_into("<H", tre_hdr, 0x00, 154)
    tre_hdr[0x02:0x0C] = b"GARMIN TRE"
    tre_hdr[0x0D] = 0x80 if locked else 0x00
    tre_hdr[0x15:0x18] = _pack_s24(lat_u + 500)
    tre_hdr[0x18:0x1B] = _pack_s24(lon_u + 500)
    tre_hdr[0x1B:0x1E] = _pack_s24(lat_u - 500)
    tre_hdr[0x1E:0x21] = _pack_s24(lon_u - 500)
    tre_hdr[0x3F] = 0x03 if transparent else 0x01
    tre_hdr[0x40:0x43] = _pack_s24(draw_priority)
    struct.pack_into("<I", tre_hdr, 0x74, 70000001)

    tpos = 154
    struct.pack_into("<II", tre_hdr, 0x21, tpos, len(tre_s1))
    tpos += len(tre_s1)
    struct.pack_into("<II", tre_hdr, 0x29, tpos, len(tre_s2))
    tpos += len(tre_s2)
    struct.pack_into("<IIH", tre_hdr, 0x7C, tpos, len(tre_s7), 13)
    tre_bytes = bytes(tre_hdr) + tre_s1 + tre_s2 + tre_s7

    return tre_bytes, rgn_bytes


class TestImgParser(unittest.TestCase):
    def test_lbl_cp932_and_utf8(self) -> None:
        raw_cp932, offs = build_synthetic_lbl(["上高地", "霞沢岳\x1f2646m"], codepage=932)
        lbl = LblParser(raw_cp932)
        self.assertEqual(lbl.get_label(offs[0]), "上高地")
        self.assertEqual(lbl.get_label(offs[1]), "霞沢岳 2646m")

        raw_utf8, offs_u = build_synthetic_lbl(["鎌倉駅"], codepage=65001)
        lbl_u = LblParser(raw_utf8)
        self.assertEqual(lbl_u.get_label(offs_u[0]), "鎌倉駅")

    def test_typ_bgr_alpha4_totalwidth_and_draworder(self) -> None:
        typ = parse_typ(build_synthetic_typ())
        # Polygon draw order & BGR -> RGB conversion
        self.assertEqual(typ.draw_order[0x4B], 1)
        self.assertEqual(typ.draw_order[0x10101], 2)
        self.assertEqual(typ.polygons[0x10101]["dayFg"], "#BED2FF")
        self.assertEqual(typ.polygons[0x10101]["nightFg"], "#183254")

        # Vector line totalWidth & borderWidth
        road = typ.lines[0x10609]
        self.assertEqual(road["lineWidth"], 5)
        self.assertEqual(road["totalWidth"], 7)
        self.assertEqual(road["borderWidth"], 1.0)
        self.assertEqual(road["dayFg"], "#FFFF00")
        self.assertEqual(road["dayBg"], "#606060")

        # Stripes bridge line (UseOrientation=Y -> bit9=0 -> useOrientation=True)
        bridge = typ.lines[0x1050A]
        self.assertEqual(bridge["patternInfo"]["kind"], "stripes")
        self.assertEqual(bridge["patternInfo"]["rows"], [0, 1, 1, 0])
        self.assertTrue(bridge["useOrientation"])

        # Bitmap line with UseOrientation=N (bit9=1 -> useOrientation=False)
        no_rot = typ.lines[0x1061D]
        self.assertEqual(no_rot["patternInfo"]["kind"], "bitmap")
        self.assertFalse(no_rot["useOrientation"])

        # Alpha4 point icon PNG output
        pt = typ.points[0x11001]
        self.assertTrue(pt["dayIcon"].startswith("data:image/png;base64,"))
        png_bytes = base64.b64decode(pt["dayIcon"].split(",", 1)[1])
        self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_bitstream_same_sign_max_no_continuation(self) -> None:
        """same_sign delta == (1 << bits) - 1 must be read as literal max, NOT continuation."""
        bw = BitWriter()
        bw.put1(1)  # lon_same=1
        bw.put1(0)  # lon_neg=0 (+positive)
        bw.put1(1)  # lat_same=1
        bw.put1(1)  # lat_neg=1 (-negative)
        bw.put1(0)  # extended 1-bit header
        # lon_n=2 -> 4 bits (max=15), lat_n=2 -> 4 bits (max=15): 5 + 16 = 21 bits -> 3 bytes (3 pad bits < 8)
        bw.putn(15, 4)
        bw.putn(3, 4)
        bw.putn(2, 4)
        bw.putn(15, 4)
        payload = bw.to_bytes()
        coords = _decode_bitstream_deltas(
            payload, 0, len(payload), 0x22, 1000, 2000, shift=0, is_extended=True
        )
        # 3 vertices: (1000,2000), (1015,1997), (1017,1982)
        self.assertEqual(len(coords), 6)
        unit = 360.0 / (1 << 24)
        self.assertAlmostEqual(coords[2], round(1015 * unit, 6), places=6)
        self.assertAlmostEqual(coords[3], round(1997 * unit, 6), places=6)
        self.assertAlmostEqual(coords[4], round(1017 * unit, 6), places=6)
        self.assertAlmostEqual(coords[5], round(1982 * unit, 6), places=6)

    def test_bitstream_var_sign_continuation(self) -> None:
        """Variable-sign continuation via BitWriter.sputn decodes values > var_max accurately."""
        bw = BitWriter()
        bw.put1(0)  # lon_same=0 (base=3 -> 4 bits, sign_bit=8, var_max=7)
        bw.put1(0)  # lat_same=0 (base=3 -> 4 bits)
        bw.sputn(20, 4)
        bw.sputn(-16, 4)
        payload = bw.to_bytes()
        coords = _decode_bitstream_deltas(
            payload, 0, len(payload), 0x11, 1000, 2000, shift=0, is_extended=False
        )
        unit = 360.0 / (1 << 24)
        self.assertAlmostEqual(coords[2], round(1020 * unit, 6), places=6)
        self.assertAlmostEqual(coords[3], round(1984 * unit, 6), places=6)

    def test_locked_tile_rejected(self) -> None:
        tre, rgn = build_synthetic_tre_rgn(locked=True)
        with self.assertRaises(ValueError):
            parse_tre_rgn("70000001", tre, rgn, None)

    def test_end_to_end_img_container_and_query(self) -> None:
        lbl_bytes, offs = build_synthetic_lbl(["明神池"], codepage=932)
        tre_bytes, rgn_bytes = build_synthetic_tre_rgn(draw_priority=27, transparent=False, lbl_offset=offs[0])
        typ_bytes = build_synthetic_typ()

        img_bytes = build_synthetic_img(
            {
                "GSI_STD_.TYP": typ_bytes,
                "70000001.TRE": tre_bytes,
                "70000001.RGN": rgn_bytes,
                "70000001.LBL": lbl_bytes,
            },
            xor_byte=0x5A,  # also verify XOR container un-obfuscation
        )

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "synthetic.img"
            p.write_bytes(img_bytes)

            c = read_img_container(p)
            self.assertEqual(c.xor_byte, 0x5A)
            self.assertIn("70000001.TRE", c.subfiles)

            m = GarminImgMap(p)
            meta = m.get_meta()
            self.assertEqual(len(meta["layers"]), 1)
            self.assertEqual(meta["layers"][0]["priority"], 27)

            feat = m.query_features(24)
            self.assertEqual(feat["counts"]["polygons"], 1)
            self.assertEqual(feat["counts"]["points"], 1)
            # Zero-delta vertex kept -> 1 initial + 5 deltas = 6 vertices (12 floats)
            self.assertEqual(len(feat["layers"][0]["polygons"][0]["c"]), 12)
            self.assertEqual(feat["layers"][0]["points"][0]["l"], "明神池")

            hits = m.search_labels("明神")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["label"], "明神池")


if __name__ == "__main__":
    unittest.main()
