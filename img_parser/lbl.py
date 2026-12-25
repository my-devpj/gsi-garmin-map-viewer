"""Garmin LBL subfile parser (PDF pages 12-15).

Supports:
- Coding 6 (6-bit packed ASCII)
- Coding 9 (8-bit / UTF-8 / single-byte codepage)
- Coding 10 (multi-byte CP932 Shift-JIS, etc.)
- Section 1 (Data labels with offset multiplier)
- Section 6 (POI properties indirection when bit 22 is set)
"""
from __future__ import annotations

import struct
from typing import Dict


_SIXBIT_NORMAL = (
    " ABCDEFGHIJKLMNO"
    "PQRSTUVWXYZ     "
    "0123456789      "
)
_SIXBIT_SYMBOL = (
    "@!\"#$%&'()*+,-./"
    "          :;<=>?"
    "           [\\]^_"
)
_SIXBIT_LOWER = (
    " abcdefghijklmno"
    "pqrstuvwxyz     "
    "0123456789      "
)


def _codepage_to_encoding(cp: int) -> str:
    if cp == 65001:
        return "utf-8"
    if cp == 932:
        return "cp932"
    if cp == 0 or cp == 1252:
        return "cp1252"
    return f"cp{cp}"


def _clean_garmin_label(text: str) -> str:
    """Clean Garmin shield/separator control bytes from decoded label strings."""
    if not text:
        return ""
    out = []
    skip_next = False
    for ch in text:
        code = ord(ch)
        if skip_next:
            skip_next = False
            continue
        if code in (0x1B, 0x1C):
            # Prefix / special escape
            continue
        if code in (0x1D, 0x1E, 0x1F):
            # Garmin display separator (0x1E = separator / suppress prefix, 0x1F = space/split)
            out.append(" ")
            continue
        if code < 0x20:
            # Highway shield codes (0x01..0x06) or formatting markers
            continue
        out.append(ch)
    return " ".join("".join(out).split())


class LblParser:
    def __init__(self, data: bytes, base_offset: int = 0):
        self.data = data
        self.base = base_offset
        self.header_len = struct.unpack_from("<H", data, base_offset)[0]
        self.s1_off, self.s1_len = struct.unpack_from("<II", data, base_offset + 0x15)
        self.mult_shift = data[base_offset + 0x1D]
        self.mult = 1 << self.mult_shift
        self.coding = data[base_offset + 0x1E]

        # Section 6: POI properties
        self.s6_off, self.s6_len = struct.unpack_from("<II", data, base_offset + 0x57)
        self.s6_mult_shift = data[base_offset + 0x5F]
        self.s6_mult = 1 << self.s6_mult_shift
        self.s6_global_mask = data[base_offset + 0x60]

        # Codepage (header length >= 196)
        self.codepage = 1252
        if self.header_len >= 196 and base_offset + 0xAE <= len(data):
            cp = struct.unpack_from("<H", data, base_offset + 0xAA)[0]
            if cp == 0:
                # PDF page 13 note: sometimes codepage is at 0xAC
                cp2 = struct.unpack_from("<H", data, base_offset + 0xAC)[0]
                if cp2 in (932, 1252, 65001, 936, 949, 950):
                    cp = cp2
            if cp:
                self.codepage = cp
        elif self.coding == 10:
            self.codepage = 932

        self.encoding = _codepage_to_encoding(self.codepage)
        self._cache: Dict[int, str] = {}

    def _decode_6bit(self, start: int) -> str:
        end = min(len(self.data), self.s1_off + self.s1_len)
        buf = self.data
        pos = start
        bit_buf = 0
        bits_avail = 0
        mode = 0  # 0=normal, 1=symbol, 2=lower
        chars = []

        while pos < end or bits_avail >= 6:
            while bits_avail < 6 and pos < end:
                bit_buf = (bit_buf << 8) | buf[pos]
                pos += 1
                bits_avail += 8
            if bits_avail < 6:
                break
            bits_avail -= 6
            val = (bit_buf >> bits_avail) & 0x3F
            if val > 0x2F:
                break
            if mode == 0:
                if val == 0x1C:
                    mode = 1
                elif val == 0x1B:
                    mode = 2
                elif val in (0x1D, 0x1E, 0x1F):
                    chars.append(" ")
                else:
                    chars.append(_SIXBIT_NORMAL[val])
            elif mode == 1:
                chars.append(_SIXBIT_SYMBOL[val])
                mode = 0
            else:
                chars.append(_SIXBIT_LOWER[val])
                mode = 0
        return " ".join("".join(chars).split())

    def get_label(self, raw_offset: int, is_poi_prop: bool = False) -> str:
        """Resolve a label from Section 1 (or via Section 6 POI properties)."""
        if raw_offset == 0:
            return ""

        if is_poi_prop and self.s6_len > 0:
            # Dereference Section 6 POI property record to get Section 1 label offset
            p_off = self.s6_off + raw_offset * self.s6_mult
            if p_off + 3 <= len(self.data):
                val = (
                    self.data[p_off]
                    | (self.data[p_off + 1] << 8)
                    | (self.data[p_off + 2] << 16)
                )
                raw_offset = val & 0x3FFFFF
            else:
                return ""

        if raw_offset == 0:
            return ""

        if raw_offset in self._cache:
            return self._cache[raw_offset]

        byte_off = raw_offset * self.mult
        if byte_off >= self.s1_len:
            return ""
        abs_off = self.s1_off + byte_off
        if abs_off >= len(self.data):
            return ""

        if self.coding == 6:
            text = self._decode_6bit(abs_off)
        else:
            s1_end = min(len(self.data), self.s1_off + self.s1_len)
            nul = self.data.find(b"\x00", abs_off, s1_end)
            if nul == -1:
                nul = s1_end
            raw_bytes = self.data[abs_off:nul]
            try:
                decoded = raw_bytes.decode(self.encoding, errors="replace")
            except Exception:
                decoded = raw_bytes.decode("utf-8", errors="replace")
            text = _clean_garmin_label(decoded)

        self._cache[raw_offset] = text
        return text
