"""Garmin TRE + RGN subfile parser (PDF pages 29-30, 34-48).

Decodes:
- TRE map boundaries, draw priority (0x40), transparent flag (0x3F bit 1)
- TRE Section 1 (Map levels) & Section 2 (Subdivisions)
- TRE Section 7 (Extended type offsets into RGN Sections 2, 3, 4)
- RGN Section 1 (Standard Points, Indexed Points, Polylines, Polygons)
- RGN Section 2 (Extended Polygons), Section 3 (Extended Polylines), Section 4 (Extended Points)
- Garmin LSB-first variable-width delta bitstream decoding
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .lbl import LblParser

_UNIT_TO_DEG = 360.0 / (1 << 24)


def _s24(data: bytes, off: int) -> int:
    v = data[off] | (data[off + 1] << 8) | (data[off + 2] << 16)
    return v - 0x1000000 if v >= 0x800000 else v


def _u24(data: bytes, off: int) -> int:
    return data[off] | (data[off + 1] << 8) | (data[off + 2] << 16)


def _read_varint(buf: bytes, pos: int) -> Tuple[int, int]:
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


def _base_bits(nibble: int) -> int:
    return nibble + 2 if nibble <= 9 else 2 * nibble - 7


def _decode_bitstream_deltas(
    buf: bytes,
    start: int,
    length: int,
    bs_info: int,
    lon0: int,
    lat0: int,
    shift: int,
    is_extended: bool = False,
    extra_bit: bool = False,
) -> List[float]:
    """Decode Garmin RGN bitstream into flat [lon, lat, lon, lat, ...] degrees.

    Matches mkgmap LinePreparer.makeBitStream + BitWriter.putn/sputn exactly:
    - Extended polygons/polylines (RGN Section 2 & 3) have a 1-bit header (0)
      immediately after the sign header bits and before the first delta pair.
    - same_sign uses fixed-width unsigned BitWriter.putn (NO continuation on max).
    - variable-sign uses BitWriter.sputn (continuation on sign_bit = 1 << (bits - 1)).
    - Zero deltas (dlon == 0 and dlat == 0) are valid vertices and do NOT terminate.
    """
    coords: List[float] = [
        round(lon0 * _UNIT_TO_DEG, 6),
        round(lat0 * _UNIT_TO_DEG, 6),
    ]
    if length <= 0:
        return coords

    total_bits = length * 8
    bit_pos = 0

    def read_bits(n: int) -> int:
        nonlocal bit_pos
        if bit_pos + n > total_bits:
            bit_pos = total_bits + 1
            return 0
        val = 0
        got = 0
        while got < n:
            byte_idx = start + (bit_pos >> 3)
            bit_in_byte = bit_pos & 7
            take = min(n - got, 8 - bit_in_byte)
            chunk = (buf[byte_idx] >> bit_in_byte) & ((1 << take) - 1)
            val |= chunk << got
            bit_pos += take
            got += take
        return val

    lon_bits = _base_bits(bs_info & 0x0F)
    lat_bits = _base_bits((bs_info >> 4) & 0x0F)

    lon_same = read_bits(1)
    lon_neg = read_bits(1) if lon_same else 0
    lat_same = read_bits(1)
    lat_neg = read_bits(1) if lat_same else 0

    if not lon_same:
        lon_bits += 1
    if not lat_same:
        lat_bits += 1

    if is_extended:
        # mkgmap LinePreparer writes 1 header bit (0) for extended types (RGN Sec 2 & 3)
        read_bits(1)

    if extra_bit:
        # Extra bit for the initial point
        read_bits(1)

    lon_sign_bit = 1 << (lon_bits - 1)
    lat_sign_bit = 1 << (lat_bits - 1)
    lon_var_max = lon_sign_bit - 1
    lat_var_max = lat_sign_bit - 1

    def read_delta(bits: int, same_sign: int, neg: int, sign_bit: int, var_max: int) -> Optional[int]:
        if bit_pos + bits > total_bits:
            return None
        if same_sign:
            v = read_bits(bits)
            if bit_pos > total_bits:
                return None
            return -v if neg else v
        else:
            # Variable-sign (BitWriter.sputn: sign_bit marks continuation of ±var_max)
            v = read_bits(bits)
            if bit_pos > total_bits:
                return None
            if v == sign_bit:
                steps = 1
                while True:
                    if bit_pos + bits > total_bits:
                        return None
                    v = read_bits(bits)
                    if bit_pos > total_bits:
                        return None
                    if v == sign_bit:
                        steps += 1
                    else:
                        break
                if v & sign_bit:
                    signed = v - (sign_bit << 1)
                    return signed - steps * var_max
                else:
                    return v + steps * var_max
            else:
                if v & sign_bit:
                    return v - (sign_bit << 1)
                return v

    cur_lon = lon0
    cur_lat = lat0
    min_pair_bits = lon_bits + lat_bits + (1 if extra_bit else 0)

    while bit_pos + min_pair_bits <= total_bits:
        dlon = read_delta(lon_bits, lon_same, lon_neg, lon_sign_bit, lon_var_max)
        if dlon is None:
            break
        dlat = read_delta(lat_bits, lat_same, lat_neg, lat_sign_bit, lat_var_max)
        if dlat is None:
            break
        if extra_bit:
            if bit_pos + 1 > total_bits:
                break
            read_bits(1)
        cur_lon += dlon << shift
        cur_lat += dlat << shift
        coords.append(round(cur_lon * _UNIT_TO_DEG, 6))
        coords.append(round(cur_lat * _UNIT_TO_DEG, 6))

    return coords


@dataclass
class MapLevel:
    zoom: int
    inherited: bool
    bits: int
    n_subdivs: int


@dataclass
class Subdivision:
    index: int  # 0-based global index in TRE section 2
    level_idx: int
    zoom: int
    bits: int
    rgn_flags: int  # bits 28..31 shifted right 28 (0x1=pt, 0x2=idxpt, 0x4=line, 0x8=poly)
    rgn_off: int
    rgn_end: int
    lon: int
    lat: int
    width: int
    height: int
    west: float
    south: float
    east: float
    north: float
    s2_slice: Tuple[int, int] = (0, 0)
    s3_slice: Tuple[int, int] = (0, 0)
    s4_slice: Tuple[int, int] = (0, 0)


@dataclass
class TileHeaderSummary:
    """Lightweight TRE header summary (parsed from first ~154 bytes without loading RGN/LBL)."""
    name: str
    map_id: int
    draw_priority: int
    transparent: bool
    bbox: Tuple[float, float, float, float]  # (west, south, east, north)
    mps_name: str = ""
    is_gmp: bool = False


def parse_tre_header_summary(
    name: str,
    tre_head: bytes,
    tre_base: int = 0,
    mps_name: str = "",
    is_gmp: bool = False,
) -> TileHeaderSummary:
    """Parse only the fixed TRE header fields (bbox, priority, flags) for fast indexing."""
    if len(tre_head) < tre_base + 0x45:
        raise ValueError(f"TRE header too short in tile {name}")
    tre_hlen = struct.unpack_from("<H", tre_head, tre_base)[0]
    locked = tre_head[tre_base + 0x0D]
    if locked:
        raise ValueError(
            f"Tile {name} is locked/encrypted (0x{locked:02x}); only unencrypted IMG is supported."
        )
    north = _s24(tre_head, tre_base + 0x15) * _UNIT_TO_DEG
    east = _s24(tre_head, tre_base + 0x18) * _UNIT_TO_DEG
    south = _s24(tre_head, tre_base + 0x1B) * _UNIT_TO_DEG
    west = _s24(tre_head, tre_base + 0x1E) * _UNIT_TO_DEG
    poi_flags = tre_head[tre_base + 0x3F]
    transparent = bool(poi_flags & 0x02)
    draw_priority = _u24(tre_head, tre_base + 0x40)
    map_id = (
        struct.unpack_from("<I", tre_head, tre_base + 0x74)[0]
        if tre_hlen >= 120 and len(tre_head) >= tre_base + 0x78
        else 0
    )
    return TileHeaderSummary(
        name=name,
        map_id=map_id,
        draw_priority=draw_priority,
        transparent=transparent,
        bbox=(west, south, east, north),
        mps_name=mps_name,
        is_gmp=is_gmp,
    )


@dataclass
class TileData:
    name: str
    map_id: int
    draw_priority: int
    transparent: bool
    bbox: Tuple[float, float, float, float]  # (west, south, east, north)
    levels: List[MapLevel]
    subdivs_by_bits: Dict[int, List[Subdivision]]
    rgn_data: bytes
    rgn_s1_off: int
    rgn_s2_off: int
    rgn_s3_off: int
    rgn_s4_off: int
    lbl: Optional[LblParser]
    net_data: Optional[bytes] = None
    net_s1_off: int = 0
    net_s1_len: int = 0
    net_mult: int = 1
    mps_name: str = ""
    _decoded_cache: Dict[int, Dict[str, list]] = field(default_factory=dict)

    def _resolve_road_label(self, raw_off: int, is_net: bool) -> str:
        if not self.lbl or not raw_off:
            return ""
        if not is_net:
            return self.lbl.get_label(raw_off, is_poi_prop=False)
        # Resolve road name via NET Section 1 -> first 3 bytes = LBL Section 1 offset
        if self.net_data and self.net_s1_len > 0:
            off = self.net_s1_off + raw_off * self.net_mult
            if off + 3 <= self.net_s1_off + self.net_s1_len and off + 3 <= len(self.net_data):
                lbl_ptr = _u24(self.net_data, off) & 0x3FFFFF
                if lbl_ptr:
                    return self.lbl.get_label(lbl_ptr, is_poi_prop=False)
        return ""

    def decode_subdiv(self, subdiv: Subdivision) -> Dict[str, list]:
        """Decode all standard & extended primitives in one subdivision (cached)."""
        if subdiv.index in self._decoded_cache:
            return self._decoded_cache[subdiv.index]

        polygons: List[dict] = []
        polylines: List[dict] = []
        points: List[dict] = []

        shift = 24 - subdiv.bits
        rgn = self.rgn_data
        lbl = self.lbl

        # --- 1. RGN Section 1 (Standard Primitives) ---
        if subdiv.rgn_flags and subdiv.rgn_end > subdiv.rgn_off:
            base = self.rgn_s1_off + subdiv.rgn_off
            end = self.rgn_s1_off + subdiv.rgn_end
            present = []
            if subdiv.rgn_flags & 0x1:
                present.append("pt")
            if subdiv.rgn_flags & 0x2:
                present.append("idxpt")
            if subdiv.rgn_flags & 0x4:
                present.append("line")
            if subdiv.rgn_flags & 0x8:
                present.append("poly")

            offsets: List[int] = []
            if len(present) == 1:
                offsets = [base, end]
            else:
                n_extra = len(present) - 1
                first_start = base + n_extra * 2
                offsets = [first_start]
                for k in range(n_extra):
                    rel = struct.unpack_from("<H", rgn, base + k * 2)[0]
                    offsets.append(base + rel)
                offsets.append(end)

            for idx_kind, kind in enumerate(present):
                sec_a = offsets[idx_kind]
                sec_b = offsets[idx_kind + 1]
                if sec_a >= sec_b or sec_b > len(rgn):
                    continue
                if kind in ("pt", "idxpt"):
                    p = sec_a
                    while p + 8 <= sec_b:
                        t_byte = rgn[p]
                        lbl_info = _u24(rgn, p + 1)
                        dlon, dlat = struct.unpack_from("<hh", rgn, p + 4)
                        p += 8
                        has_sub = bool(lbl_info & 0x800000)
                        is_poi = bool(lbl_info & 0x400000)
                        lbl_off = lbl_info & 0x3FFFFF
                        sub_byte = 0
                        if has_sub and p < sec_b:
                            sub_byte = rgn[p]
                            p += 1
                        full_t = (t_byte << 8) | sub_byte
                        lon = round((subdiv.lon + (dlon << shift)) * _UNIT_TO_DEG, 6)
                        lat = round((subdiv.lat + (dlat << shift)) * _UNIT_TO_DEG, 6)
                        text = lbl.get_label(lbl_off, is_poi_prop=is_poi) if (lbl and lbl_off) else ""
                        points.append({
                            "t": f"0x{full_t:x}",
                            "lon": lon,
                            "lat": lat,
                            "l": text,
                        })
                elif kind in ("line", "poly"):
                    is_poly = kind == "poly"
                    p = sec_a
                    while p + 9 <= sec_b:
                        t_byte = rgn[p]
                        two_byte_len = bool(t_byte & 0x80)
                        prim_type = (t_byte & 0x7F) if is_poly else (t_byte & 0x3F)
                        lbl_info = _u24(rgn, p + 1)
                        extra_bit = bool(lbl_info & 0x400000)
                        net_flag = bool(lbl_info & 0x800000)
                        lbl_off = lbl_info & 0x3FFFFF
                        dlon, dlat = struct.unpack_from("<hh", rgn, p + 4)
                        p += 8
                        if two_byte_len:
                            if p + 2 > sec_b:
                                break
                            bs_len = struct.unpack_from("<H", rgn, p)[0]
                            p += 2
                        else:
                            bs_len = rgn[p]
                            p += 1
                        if p + 1 + bs_len > sec_b:
                            break
                        bs_info = rgn[p]
                        p += 1
                        lon0 = subdiv.lon + (dlon << shift)
                        lat0 = subdiv.lat + (dlat << shift)
                        coords = _decode_bitstream_deltas(
                            rgn, p, bs_len, bs_info, lon0, lat0, shift, extra_bit=extra_bit
                        )
                        p += bs_len
                        text = self._resolve_road_label(lbl_off, net_flag) if lbl_off else ""
                        item = {"t": f"0x{prim_type:x}", "c": coords}
                        if text:
                            item["l"] = text
                        if is_poly:
                            polygons.append(item)
                        else:
                            polylines.append(item)

        # --- 2. RGN Section 2 (Extended Polygons) & Section 3 (Extended Polylines) ---
        for is_poly, sec_off, sl in (
            (True, self.rgn_s2_off, subdiv.s2_slice),
            (False, self.rgn_s3_off, subdiv.s3_slice),
        ):
            a, b = sl
            if b <= a or sec_off == 0:
                continue
            p = sec_off + a
            end = min(len(rgn), sec_off + b)
            while p + 7 <= end:
                b0 = rgn[p]
                b1 = rgn[p + 1]
                subtype = b1 & 0x1F
                has_label = bool(b1 & 0x20)
                has_extra = bool(b1 & 0x80)
                full_t = ((0x100 + b0) << 8) | subtype
                dlon, dlat = struct.unpack_from("<hh", rgn, p + 2)
                p += 6
                bs_total, p = _read_varint(rgn, p)
                if bs_total <= 0 or p + bs_total > end:
                    break
                bs_info = rgn[p]
                lon0 = subdiv.lon + (dlon << shift)
                lat0 = subdiv.lat + (dlat << shift)
                coords = _decode_bitstream_deltas(
                    rgn,
                    p + 1,
                    bs_total - 1,
                    bs_info,
                    lon0,
                    lat0,
                    shift,
                    is_extended=True,
                    extra_bit=False,
                )
                p += bs_total
                text = ""
                if has_label and p + 3 <= end:
                    lbl_info = _u24(rgn, p)
                    p += 3
                    lbl_off = lbl_info & 0x3FFFFF
                    if lbl and lbl_off:
                        text = lbl.get_label(lbl_off, is_poi_prop=False)
                if has_extra and p < end:
                    # Skip extra bytes (bit-coded length in mkgmap extended format)
                    ext_b = rgn[p]
                    p += 1
                    if ext_b & 0xE0:
                        # Rarely used extra payload
                        ext_len = ext_b & 0x1F
                        p += ext_len
                item = {"t": f"0x{full_t:x}", "c": coords}
                if text:
                    item["l"] = text
                if is_poly:
                    polygons.append(item)
                else:
                    polylines.append(item)

        # --- 3. RGN Section 4 (Extended Points) ---
        a, b = subdiv.s4_slice
        if b > a and self.rgn_s4_off > 0:
            p = self.rgn_s4_off + a
            end = min(len(rgn), self.rgn_s4_off + b)
            while p + 6 <= end:
                b0 = rgn[p]
                b1 = rgn[p + 1]
                subtype = b1 & 0x1F
                has_label = bool(b1 & 0x20)
                has_extra = bool(b1 & 0x80)
                full_t = ((0x100 + b0) << 8) | subtype
                dlon, dlat = struct.unpack_from("<hh", rgn, p + 2)
                p += 6
                text = ""
                if has_label and p + 3 <= end:
                    lbl_info = _u24(rgn, p)
                    p += 3
                    is_poi = bool(lbl_info & 0x400000)
                    lbl_off = lbl_info & 0x3FFFFF
                    if lbl and lbl_off:
                        text = lbl.get_label(lbl_off, is_poi_prop=is_poi)
                if has_extra and p < end:
                    ext_b = rgn[p]
                    p += 1
                    # Marine / extra POI properties (if any)
                    if ext_b & 0x80:
                        p += 1
                lon = round((subdiv.lon + (dlon << shift)) * _UNIT_TO_DEG, 6)
                lat = round((subdiv.lat + (dlat << shift)) * _UNIT_TO_DEG, 6)
                points.append({
                    "t": f"0x{full_t:x}",
                    "lon": lon,
                    "lat": lat,
                    "l": text,
                })

        result = {"polygons": polygons, "polylines": polylines, "points": points}
        self._decoded_cache[subdiv.index] = result
        return result


def parse_tre_rgn(
    name: str,
    tre_data: bytes,
    rgn_data: bytes,
    lbl_parser: Optional[LblParser],
    tre_base: int = 0,
    rgn_base: int = 0,
    mps_name: str = "",
    net_data: Optional[bytes] = None,
    net_base: int = 0,
) -> TileData:
    """Parse TRE + RGN subfiles for one map tile (PDF pages 29-30, 34-48)."""
    tre_hlen = struct.unpack_from("<H", tre_data, tre_base)[0]
    locked = tre_data[tre_base + 0x0D]
    if locked:
        raise ValueError(f"Tile {name} is locked/encrypted (0x{locked:02x}); only unencrypted IMG is supported.")

    north = _s24(tre_data, tre_base + 0x15) * _UNIT_TO_DEG
    east = _s24(tre_data, tre_base + 0x18) * _UNIT_TO_DEG
    south = _s24(tre_data, tre_base + 0x1B) * _UNIT_TO_DEG
    west = _s24(tre_data, tre_base + 0x1E) * _UNIT_TO_DEG

    s1_off, s1_len = struct.unpack_from("<II", tre_data, tre_base + 0x21)
    s2_off, s2_len = struct.unpack_from("<II", tre_data, tre_base + 0x29)
    poi_flags = tre_data[tre_base + 0x3F]
    transparent = bool(poi_flags & 0x02)
    draw_priority = _u24(tre_data, tre_base + 0x40)
    map_id = struct.unpack_from("<I", tre_data, tre_base + 0x74)[0] if tre_hlen >= 120 else 0

    # TRE Section 7 (Extended type offsets)
    s7_off = s7_len = s7_rec = 0
    if tre_hlen >= 154:
        s7_off, s7_len, s7_rec = struct.unpack_from("<IIH", tre_data, tre_base + 0x7C)

    # RGN header sections
    rgn_hlen = struct.unpack_from("<H", rgn_data, rgn_base)[0]
    rs1_off, rs1_len = struct.unpack_from("<II", rgn_data, rgn_base + 0x15)
    rs2_off = rs2_len = rs3_off = rs3_len = rs4_off = rs4_len = 0
    if rgn_hlen >= 125:
        rs2_off, rs2_len = struct.unpack_from("<II", rgn_data, rgn_base + 0x1D)
        rs3_off, rs3_len = struct.unpack_from("<II", rgn_data, rgn_base + 0x39)
        rs4_off, rs4_len = struct.unpack_from("<II", rgn_data, rgn_base + 0x55)

    # Parse TRE Section 1: Map levels (PDF page 37)
    levels: List[MapLevel] = []
    for i in range(0, s1_len, 4):
        z_byte, bits, nsub = struct.unpack_from("<BBH", tre_data, s1_off + i)
        levels.append(
            MapLevel(
                zoom=z_byte & 0x0F,
                inherited=bool(z_byte & 0x80),
                bits=bits,
                n_subdivs=nsub,
            )
        )

    # Parse TRE Section 2: Subdivisions (PDF page 38)
    all_subdivs: List[Subdivision] = []
    pos = s2_off
    g_idx = 0
    for lvl_idx, lvl in enumerate(levels):
        is_last = lvl_idx == len(levels) - 1
        rec_size = 14 if is_last else 16
        shift = 24 - lvl.bits
        for _ in range(lvl.n_subdivs):
            if pos + rec_size > s2_off + s2_len:
                break
            flags_off = struct.unpack_from("<I", tre_data, pos)[0]
            lon = _s24(tre_data, pos + 4)
            lat = _s24(tre_data, pos + 7)
            w_raw, h_raw = struct.unpack_from("<HH", tre_data, pos + 10)
            pos += rec_size
            rgn_flags = (flags_off >> 28) & 0x0F
            rgn_off = flags_off & 0x0FFFFFFF
            w = w_raw & 0x7FFF
            h = h_raw & 0x7FFF
            half_w = (w + 1) << shift
            half_h = (h + 1) << shift
            all_subdivs.append(
                Subdivision(
                    index=g_idx,
                    level_idx=lvl_idx,
                    zoom=lvl.zoom,
                    bits=lvl.bits,
                    rgn_flags=rgn_flags,
                    rgn_off=rgn_off,
                    rgn_end=rgn_off,
                    lon=lon,
                    lat=lat,
                    width=w,
                    height=h,
                    west=(lon - half_w) * _UNIT_TO_DEG,
                    east=(lon + half_w) * _UNIT_TO_DEG,
                    south=(lat - half_h) * _UNIT_TO_DEG,
                    north=(lat + half_h) * _UNIT_TO_DEG,
                )
            )
            g_idx += 1

    # Compute RGN Section 1 end offsets for each subdivision
    for i, sd in enumerate(all_subdivs):
        if not sd.rgn_flags:
            sd.rgn_end = sd.rgn_off
            continue
        # Next subdivision's rgn_off (or rs1_len)
        next_off = rs1_len
        for j in range(i + 1, len(all_subdivs)):
            if all_subdivs[j].rgn_off >= sd.rgn_off:
                next_off = all_subdivs[j].rgn_off
                break
        sd.rgn_end = next_off

    # Attach TRE Section 7 extended type offsets (PDF page 47)
    if s7_len > 0 and s7_rec >= 12:
        n_s7 = s7_len // s7_rec
        s7_recs: List[Tuple[int, int, int]] = []
        for i in range(n_s7):
            p = s7_off + i * s7_rec
            o2, o3, o4 = struct.unpack_from("<III", tre_data, p)
            s7_recs.append((o2, o3, o4))
        for i, sd in enumerate(all_subdivs):
            if i < len(s7_recs):
                a2, a3, a4 = s7_recs[i]
                if i + 1 < len(s7_recs):
                    b2, b3, b4 = s7_recs[i + 1]
                else:
                    b2, b3, b4 = rs2_len, rs3_len, rs4_len
                sd.s2_slice = (a2, min(b2, rs2_len))
                sd.s3_slice = (a3, min(b3, rs3_len))
                sd.s4_slice = (a4, min(b4, rs4_len))

    subdivs_by_bits: Dict[int, List[Subdivision]] = {}
    for sd in all_subdivs:
        subdivs_by_bits.setdefault(sd.bits, []).append(sd)

    net_s1_off = net_s1_len = 0
    net_mult = 1
    if net_data and len(net_data) >= net_base + 0x1E:
        net_s1_off, net_s1_len = struct.unpack_from("<II", net_data, net_base + 0x15)
        net_mult = 1 << net_data[net_base + 0x1D]

    return TileData(
        name=name,
        map_id=map_id,
        draw_priority=draw_priority,
        transparent=transparent,
        bbox=(west, south, east, north),
        levels=levels,
        subdivs_by_bits=subdivs_by_bits,
        rgn_data=rgn_data,
        rgn_s1_off=rs1_off,
        rgn_s2_off=rs2_off,
        rgn_s3_off=rs3_off,
        rgn_s4_off=rs4_off,
        lbl=lbl_parser,
        net_data=net_data,
        net_s1_off=net_s1_off,
        net_s1_len=net_s1_len,
        net_mult=net_mult,
        mps_name=mps_name,
    )
