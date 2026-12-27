"""Garmin TYP subfile parser (PDF pages 51-61) with pure-Python PNG encoding.

Verified against real mkgmap-generated GSI_STD_.TYP files:
- Colors in binary TYP are stored as 3-byte BGR (B, G, R).
- Color mode 32 uses 7-nibble (28-bit) packed BGR + 4-bit alpha (0=opaque, 15=transparent).
- Bitmap pixels are packed LSB-first within each byte.
"""
from __future__ import annotations

import base64
import struct
import zlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


def _read_varint(buf: bytes, pos: int) -> Tuple[int, int]:
    """Decode Garmin VarInt (PDF page 6)."""
    b0 = buf[pos]
    if b0 & 1:
        return b0 >> 1, pos + 1
    b1 = buf[pos + 1]
    if b0 & 2:
        return (b0 >> 2) | (b1 << 6), pos + 2
    b2 = buf[pos + 2]
    if b0 & 4:
        return (b0 >> 3) | (b1 << 5) | (b2 << 13), pos + 3
    b3 = buf[pos + 3]
    return (b0 >> 4) | (b1 << 4) | (b2 << 12) | (b3 << 20), pos + 4


def _bgr_hex(buf: bytes, pos: int) -> Tuple[str, Tuple[int, int, int]]:
    b, g, r = buf[pos], buf[pos + 1], buf[pos + 2]
    return f"#{r:02X}{g:02X}{b:02X}", (r, g, b)


def _encode_png_rgba(width: int, height: int, rgba: bytes) -> str:
    """Encode raw RGBA bytes into a PNG data URL using only stdlib zlib/struct."""
    def chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    stride = width * 4
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # Filter type 0 (None)
        rows.extend(rgba[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=6)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _decode_typ_label(buf: bytes, pos: int, codepage: int) -> Tuple[str, Dict[int, str], int]:
    """Decode TYP multi-language label block (PDF page 55)."""
    llen, pos = _read_varint(buf, pos)
    end = pos + llen
    enc = {65001: "utf-8", 932: "cp932", 1252: "cp1252"}.get(codepage, f"cp{codepage}")
    langs: Dict[int, str] = {}
    p = pos
    while p < end:
        lang = buf[p]
        p += 1
        nul = buf.find(b"\x00", p, end)
        if nul == -1:
            nul = end
        try:
            txt = buf[p:nul].decode(enc, errors="replace")
        except Exception:
            txt = buf[p:nul].decode("utf-8", errors="replace")
        langs[lang] = txt
        p = nul + 1
    # Prefer Japanese (37), then Unspecified (0), then English (4), then first
    best = langs.get(37) or langs.get(0) or langs.get(4) or (next(iter(langs.values())) if langs else "")
    return best, langs, end


def _decode_typ_font(buf: bytes, pos: int) -> Tuple[Dict[str, Any], int]:
    """Decode TYP font block (PDF page 56)."""
    ff = buf[pos]
    pos += 1
    style_code = ff & 0x07
    style_map = {
        0: "Default",
        1: "NoLabel",
        2: "Small",
        3: "Normal",
        4: "Large",
    }
    day_color = None
    night_color = None
    if ff & 0x08:
        day_color, _ = _bgr_hex(buf, pos)
        pos += 3
    if ff & 0x10:
        night_color, _ = _bgr_hex(buf, pos)
        pos += 3
    return {
        "style": style_map.get(style_code, "Default"),
        "styleCode": style_code,
        "dayColor": day_color,
        "nightColor": night_color,
    }, pos


def _decode_point_bitmap(buf: bytes, pos: int, width: int, height: int) -> Tuple[str, int]:
    """Decode a TYP point bitmap (PDF page 54) and return (png_data_url, next_pos)."""
    nc = buf[pos]
    cm = buf[pos + 1]
    pos += 2

    palette: List[Tuple[int, int, int, int]] = []
    trans_rgb: Optional[Tuple[int, int, int]] = None

    if nc > 0:
        if cm == 32:
            # 7 nibbles per color: B(2) G(2) R(2) alpha4(1), LSB nibble first
            total_nibbles = nc * 7
            total_bytes = (total_nibbles + 1) // 2
            raw_pal = buf[pos : pos + total_bytes]
            pos += total_bytes

            def get_nibble(ni: int) -> int:
                b = raw_pal[ni >> 1]
                return (b >> 4) if (ni & 1) else (b & 0x0F)

            for ci in range(nc):
                base = ci * 7
                b_val = get_nibble(base) | (get_nibble(base + 1) << 4)
                g_val = get_nibble(base + 2) | (get_nibble(base + 3) << 4)
                r_val = get_nibble(base + 4) | (get_nibble(base + 5) << 4)
                a4 = get_nibble(base + 6)
                # PDF p.54: 0 = completely opaque, 15 = completely transparent
                a_val = round((15 - a4) * 255 / 15)
                palette.append((r_val, g_val, b_val, a_val))
        else:
            for _ in range(nc):
                b_val, g_val, r_val = buf[pos], buf[pos + 1], buf[pos + 2]
                pos += 3
                palette.append((r_val, g_val, b_val, 255))
            if cm == 16:
                # Highest index is transparent
                palette.append((0, 0, 0, 0))
    elif cm == 16:
        b_val, g_val, r_val = buf[pos], buf[pos + 1], buf[pos + 2]
        pos += 3
        trans_rgb = (r_val, g_val, b_val)

    rgba = bytearray(width * height * 4)

    if nc > 0:
        n_total = nc + (1 if cm == 16 else 0)
        if n_total < 2:
            bpp = 1
        elif n_total < 4:
            bpp = 2
        elif n_total < 16:
            bpp = 4
        else:
            bpp = 8
        mask = (1 << bpp) - 1
        row_bytes = (width * bpp + 7) // 8
        pal_len = len(palette)

        for y in range(height):
            row = buf[pos : pos + row_bytes]
            pos += row_bytes
            row_off = y * width * 4
            for x in range(width):
                bit_pos = x * bpp
                idx = (row[bit_pos >> 3] >> (bit_pos & 7)) & mask
                if idx < pal_len:
                    r_val, g_val, b_val, a_val = palette[idx]
                else:
                    r_val, g_val, b_val, a_val = (0, 0, 0, 0)
                o = row_off + x * 4
                rgba[o] = r_val
                rgba[o + 1] = g_val
                rgba[o + 2] = b_val
                rgba[o + 3] = a_val
    else:
        # Direct color mode (no palette)
        if cm == 32:
            row_bytes = (width * 7 + 1) // 2
            for y in range(height):
                row = buf[pos : pos + row_bytes]
                pos += row_bytes
                row_off = y * width * 4
                for x in range(width):
                    base = x * 7
                    def gn(ni: int) -> int:
                        b = row[ni >> 1]
                        return (b >> 4) if (ni & 1) else (b & 0x0F)
                    b_val = gn(base) | (gn(base + 1) << 4)
                    g_val = gn(base + 2) | (gn(base + 3) << 4)
                    r_val = gn(base + 4) | (gn(base + 5) << 4)
                    a_val = round((15 - gn(base + 6)) * 255 / 15)
                    o = row_off + x * 4
                    rgba[o : o + 4] = bytes((r_val, g_val, b_val, a_val))
        else:
            for y in range(height):
                row_off = y * width * 4
                for x in range(width):
                    b_val, g_val, r_val = buf[pos], buf[pos + 1], buf[pos + 2]
                    pos += 3
                    a_val = 0 if (trans_rgb and (r_val, g_val, b_val) == trans_rgb) else 255
                    o = row_off + x * 4
                    rgba[o : o + 4] = bytes((r_val, g_val, b_val, a_val))

    return _encode_png_rgba(width, height, bytes(rgba)), pos


def _encode_1bit_pattern_png(
    raw_bits: bytes,
    width: int,
    height: int,
    fg_rgb: Tuple[int, int, int],
    bg_rgb: Optional[Tuple[int, int, int]],
) -> str:
    """Encode 1-bit LSB-first bitmap (polygon 32x32 or line 32xH) into PNG data URL."""
    row_bytes = width // 8
    rgba = bytearray(width * height * 4)
    fr, fg, fb = fg_rgb
    br, bg, bb, ba = (*bg_rgb, 255) if bg_rgb is not None else (0, 0, 0, 0)
    for y in range(height):
        row = raw_bits[y * row_bytes : (y + 1) * row_bytes]
        row_off = y * width * 4
        for x in range(width):
            bit = (row[x >> 3] >> (x & 7)) & 1
            o = row_off + x * 4
            if bit:
                rgba[o] = fr
                rgba[o + 1] = fg
                rgba[o + 2] = fb
                rgba[o + 3] = 255
            else:
                rgba[o] = br
                rgba[o + 1] = bg
                rgba[o + 2] = bb
                rgba[o + 3] = ba
    return _encode_png_rgba(width, height, bytes(rgba))


def _analyze_line_bitmap(raw_bits: bytes, height: int) -> Dict[str, Any]:
    """Analyze a 32xH line bitmap to detect fast-path dashes or solid/cased patterns."""
    rows: List[int] = []
    for y in range(height):
        val = struct.unpack_from("<I", raw_bits, y * 4)[0]
        rows.append(val)

    all_same = all(r == rows[0] for r in rows)
    if all_same:
        # Check if solid or dashed
        v = rows[0]
        if v == 0xFFFFFFFF:
            return {"kind": "solid"}
        if v == 0:
            return {"kind": "empty"}
        # Extract 1/0 runs along the 32px repeat cycle
        runs: List[int] = []
        cur = v & 1
        cnt = 0
        for x in range(32):
            b = (v >> x) & 1
            if b == cur:
                cnt += 1
            else:
                runs.append(cnt)
                cur = b
                cnt = 1
        runs.append(cnt)
        # If starting with 0 (gap), compute dashOffset
        dash_offset = 0
        if (v & 1) == 0:
            dash_offset = runs[0]
            runs = runs[1:] + [runs[0]]
        # Merge wrap-around if odd count
        if len(runs) % 2 == 1 and len(runs) > 1:
            runs[0] += runs.pop()
        return {"kind": "dash", "dash": runs, "dashOffset": dash_offset}

    # Check if uniform horizontally (every row is either all-1 or all-0 -> cased/double line!)
    if all(r in (0, 0xFFFFFFFF) for r in rows):
        return {"kind": "stripes", "rows": [1 if r else 0 for r in rows]}

    return {"kind": "bitmap"}


def _decode_table_type(raw_t: int, is_point: bool) -> int:
    """Decode Section 4/5/6 16-bit type field (PDF page 58: Type << 5 | Subtype)."""
    th = raw_t >> 5
    ts = raw_t & 0x1F
    if th >= 0x100:
        # Extended type: 0x10000 | ((th - 0x100) << 8) | ts == (th << 8) | ts
        return (th << 8) | ts
    if is_point:
        return (th << 8) | ts
    return th


@dataclass
class TypStyles:
    codepage: int = 932
    fid: int = 0
    pid: int = 0
    polygons: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    lines: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    points: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    draw_order: Dict[int, int] = field(default_factory=dict)

    def to_json_dict(self) -> Dict[str, Any]:
        return {
            "codepage": self.codepage,
            "fid": self.fid,
            "pid": self.pid,
            "drawOrder": {f"0x{k:x}": v for k, v in self.draw_order.items()},
            "polygons": {f"0x{k:x}": v for k, v in self.polygons.items()},
            "lines": {f"0x{k:x}": v for k, v in self.lines.items()},
            "points": {f"0x{k:x}": v for k, v in self.points.items()},
        }


def parse_typ(data: bytes) -> TypStyles:
    """Parse a Garmin TYP subfile into rendering styles + PNG patterns/icons."""
    if len(data) < 0x5B:
        return TypStyles()

    cp = struct.unpack_from("<H", data, 0x15)[0] or 932
    s1_o, s1_l = struct.unpack_from("<II", data, 0x17)
    s2_o, s2_l = struct.unpack_from("<II", data, 0x1F)
    s3_o, s3_l = struct.unpack_from("<II", data, 0x27)
    fid, pid = struct.unpack_from("<HH", data, 0x2F)
    s4_o, s4_r, s4_l = struct.unpack_from("<IHI", data, 0x33)
    s5_o, s5_r, s5_l = struct.unpack_from("<IHI", data, 0x3D)
    s6_o, s6_r, s6_l = struct.unpack_from("<IHI", data, 0x47)
    s7_o, s7_r, s7_l = struct.unpack_from("<IHI", data, 0x51)

    styles = TypStyles(codepage=cp, fid=fid, pid=pid)

    # Section 7: Polygon Draw Order Table (PDF page 59)
    if s7_l > 0 and s7_r >= 5:
        order = 1
        for i in range(0, s7_l, s7_r):
            t, subs = struct.unpack_from("<BI", data, s7_o + i)
            if t == 0 and subs == 0:
                order += 1
            elif subs == 0:
                styles.draw_order[t] = order
            else:
                base_type = (0x100 + t) << 8
                for bit in range(32):
                    if subs & (1 << bit):
                        styles.draw_order[base_type | bit] = order

    # Section 6 + Section 3: Polygons (PDF pages 57-58)
    if s6_l > 0 and s6_r >= 3:
        for i in range(0, s6_l, s6_r):
            raw_t = struct.unpack_from("<H", data, s6_o + i)[0]
            off = int.from_bytes(data[s6_o + i + 2 : s6_o + i + s6_r], "little")
            full_t = _decode_table_type(raw_t, is_point=False)
            p = s3_o + off
            fl = data[p]
            p += 1
            dn = bool(fl & 1)
            day_fg_hex, day_fg_rgb = _bgr_hex(data, p)
            p += 3
            day_bg_hex: Optional[str] = None
            day_bg_rgb: Optional[Tuple[int, int, int]] = None
            night_fg_hex, night_fg_rgb = day_fg_hex, day_fg_rgb
            night_bg_hex: Optional[str] = None
            night_bg_rgb: Optional[Tuple[int, int, int]] = None

            if not dn:
                if not (fl & 2):
                    day_bg_hex, day_bg_rgb = _bgr_hex(data, p)
                    night_bg_hex, night_bg_rgb = day_bg_hex, day_bg_rgb
                    p += 3
            else:
                if not (fl & 4):
                    day_bg_hex, day_bg_rgb = _bgr_hex(data, p)
                    p += 3
                night_fg_hex, night_fg_rgb = _bgr_hex(data, p)
                p += 3
                if not (fl & 2):
                    night_bg_hex, night_bg_rgb = _bgr_hex(data, p)
                    p += 3

            day_pat = None
            night_pat = None
            has_bitmap = bool(fl & 8)
            if has_bitmap:
                bm = data[p : p + 128]
                p += 128
                day_pat = _encode_1bit_pattern_png(bm, 32, 32, day_fg_rgb, day_bg_rgb)
                night_pat = _encode_1bit_pattern_png(bm, 32, 32, night_fg_rgb, night_bg_rgb)

            label = ""
            if fl & 16:
                label, _, p = _decode_typ_label(data, p, cp)

            font = None
            if fl & 32:
                font, p = _decode_typ_font(data, p)

            styles.polygons[full_t] = {
                "type": f"0x{full_t:x}",
                "label": label,
                "drawOrder": styles.draw_order.get(full_t, 50),
                "dayFg": day_fg_hex,
                "dayBg": day_bg_hex,
                "nightFg": night_fg_hex,
                "nightBg": night_bg_hex,
                "hasBitmap": has_bitmap,
                "dayPattern": day_pat,
                "nightPattern": night_pat,
                "font": font,
            }

    # Section 5 + Section 2: Lines (PDF pages 56-57)
    if s5_l > 0 and s5_r >= 3:
        for i in range(0, s5_l, s5_r):
            raw_t = struct.unpack_from("<H", data, s5_o + i)[0]
            off = int.from_bytes(data[s5_o + i + 2 : s5_o + i + s5_r], "little")
            full_t = _decode_table_type(raw_t, is_point=False)
            p = s2_o + off
            fl = struct.unpack_from("<H", data, p)[0]
            p += 2
            dn = bool(fl & 1)
            arr_lines = (fl >> 3) & 0x1F
            # In Garmin TYP binary (verified against mkgmap TypLine.write),
            # bit 9 (0x200) is set when UseOrientation=N (no rotation).
            use_orientation = not bool(fl & 0x200)

            day_fg_hex, day_fg_rgb = _bgr_hex(data, p)
            p += 3
            day_bg_hex: Optional[str] = None
            day_bg_rgb: Optional[Tuple[int, int, int]] = None
            night_fg_hex, night_fg_rgb = day_fg_hex, day_fg_rgb
            night_bg_hex: Optional[str] = None
            night_bg_rgb: Optional[Tuple[int, int, int]] = None

            if not dn:
                if not (fl & 2):
                    day_bg_hex, day_bg_rgb = _bgr_hex(data, p)
                    night_bg_hex, night_bg_rgb = day_bg_hex, day_bg_rgb
                    p += 3
            else:
                if not (fl & 4):
                    day_bg_hex, day_bg_rgb = _bgr_hex(data, p)
                    p += 3
                night_fg_hex, night_fg_rgb = _bgr_hex(data, p)
                p += 3
                if not (fl & 2):
                    night_bg_hex, night_bg_rgb = _bgr_hex(data, p)
                    p += 3

            line_width = arr_lines if arr_lines > 0 else 1
            total_width = line_width
            border_width = 0
            day_pat = None
            night_pat = None
            pattern_info: Dict[str, Any] = {"kind": "solid"}

            if arr_lines == 0:
                line_width = max(1, data[p])
                total_width = line_width
                p += 1
                has_border = (not (fl & 4)) if not dn else ((not (fl & 4)) or (not (fl & 2)))
                if has_border:
                    # In Garmin TYP binary format, the 2nd byte is total width (line + 2 * border)
                    total_width = max(line_width, data[p])
                    border_width = max(0, (total_width - line_width) / 2)
                    p += 1
            else:
                bm = data[p : p + arr_lines * 4]
                p += arr_lines * 4
                pattern_info = _analyze_line_bitmap(bm, arr_lines)
                day_pat = _encode_1bit_pattern_png(bm, 32, arr_lines, day_fg_rgb, day_bg_rgb)
                night_pat = _encode_1bit_pattern_png(bm, 32, arr_lines, night_fg_rgb, night_bg_rgb)

            label = ""
            if fl & 0x100:
                label, _, p = _decode_typ_label(data, p, cp)

            font = None
            if fl & 0x400:
                font, p = _decode_typ_font(data, p)

            styles.lines[full_t] = {
                "type": f"0x{full_t:x}",
                "label": label,
                "dayFg": day_fg_hex,
                "dayBg": day_bg_hex,
                "nightFg": night_fg_hex,
                "nightBg": night_bg_hex,
                "lineWidth": line_width,
                "totalWidth": total_width,
                "borderWidth": border_width,
                "arrayLines": arr_lines,
                "useOrientation": use_orientation,
                "patternInfo": pattern_info,
                "dayPattern": day_pat,
                "nightPattern": night_pat,
                "font": font,
            }

    # Section 4 + Section 1: Points (PDF pages 53-56)
    if s4_l > 0 and s4_r >= 3:
        for i in range(0, s4_l, s4_r):
            raw_t = struct.unpack_from("<H", data, s4_o + i)[0]
            off = int.from_bytes(data[s4_o + i + 2 : s4_o + i + s4_r], "little")
            full_t = _decode_table_type(raw_t, is_point=True)
            p = s1_o + off
            fl = data[p]
            w = data[p + 1]
            h = data[p + 2]
            p += 3
            day_png, p = _decode_point_bitmap(data, p, w, h)
            night_png = day_png
            if fl & 2:
                night_png, p = _decode_point_bitmap(data, p, w, h)
            label = ""
            if fl & 4:
                label, _, p = _decode_typ_label(data, p, cp)
            font = None
            if fl & 8:
                font, p = _decode_typ_font(data, p)

            styles.points[full_t] = {
                "type": f"0x{full_t:x}",
                "label": label,
                "width": w,
                "height": h,
                "dayIcon": day_png,
                "nightIcon": night_png,
                "font": font,
            }

    return styles
