"""Garmin IMG/GMP container reader (zero-dependency, pure Python).

Based on Garmin Image (IMG) Subfiles File Format specification.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class MpsSegment:
    product_id: int
    family_id: int
    segment_id: int
    name: str
    segment_name: str
    area_name: str


@dataclass
class MpsInfo:
    mapset_name: str = ""
    products: List[Tuple[int, int, str]] = field(default_factory=list)
    segments: Dict[int, MpsSegment] = field(default_factory=dict)


@dataclass
class ImgContainer:
    path: str
    description: str
    block_size: int
    xor_byte: int
    subfiles: Dict[str, bytes]
    mps: MpsInfo


def _decode_str(raw: bytes, codepage: int = 932) -> str:
    enc = {65001: "utf-8", 932: "cp932", 1252: "cp1252"}.get(codepage, f"cp{codepage}")
    try:
        return raw.decode(enc)
    except Exception:
        try:
            return raw.decode("utf-8", errors="replace")
        except Exception:
            return raw.decode("latin-1", errors="replace")


def parse_mps(raw: bytes, codepage: int = 932) -> MpsInfo:
    """Parse MPS subfile records (PDF pages 22-24)."""
    info = MpsInfo()
    pos = 0
    n = len(raw)
    while pos + 3 <= n:
        rtype = chr(raw[pos])
        rlen = struct.unpack_from("<H", raw, pos + 1)[0]
        rec = raw[pos + 3 : pos + 3 + rlen]
        pos += 3 + rlen
        if len(rec) < rlen:
            break
        if rtype == "L" and len(rec) >= 16:
            pid, fid, seg_id = struct.unpack_from("<HHI", rec, 0)
            str_block = rec[8:-8]
            parts = str_block.split(b"\x00")
            s0 = _decode_str(parts[0], codepage).strip() if len(parts) > 0 else ""
            s1 = _decode_str(parts[1], codepage).strip() if len(parts) > 1 else ""
            s2 = _decode_str(parts[2], codepage).strip() if len(parts) > 2 else ""
            info.segments[seg_id] = MpsSegment(
                product_id=pid,
                family_id=fid,
                segment_id=seg_id,
                name=s0,
                segment_name=s1,
                area_name=s2,
            )
        elif rtype == "F" and len(rec) >= 4:
            pid, fid = struct.unpack_from("<HH", rec, 0)
            name = _decode_str(rec[4:].split(b"\x00", 1)[0], codepage).strip()
            info.products.append((pid, fid, name))
        elif rtype == "V" and len(rec) >= 1:
            info.mapset_name = _decode_str(rec[:-1].split(b"\x00", 1)[0], codepage).strip()
    return info


def read_img_container(path: str | Path) -> ImgContainer:
    """Read a Garmin .img container and extract all subfiles from its FAT."""
    p = Path(path)
    data = p.read_bytes()
    if len(data) < 0x600:
        raise ValueError(f"File too small to be a Garmin IMG: {p}")

    xor_byte = data[0]
    if xor_byte != 0:
        data = bytes(b ^ xor_byte for b in data)

    sig = data[0x10:0x17]
    if sig[:6] != b"DSKIMG":
        raise ValueError(f"Invalid Garmin IMG signature: {sig!r}")

    e1 = data[0x61]
    e2 = data[0x62]
    block_size = 1 << (e1 + e2)

    desc1 = data[0x49:0x5D].decode("ascii", errors="replace")
    desc2 = data[0x65:0x83].decode("ascii", errors="replace")
    description = (desc1 + desc2).replace("\x00", "").strip()

    # Locate FAT start (first 512-byte sector starting with flag byte 0x01)
    fat_start = None
    for off in range(0x200, min(len(data), 0x4000), 0x200):
        if data[off] == 0x01:
            fat_start = off
            break
    if fat_start is None:
        raise ValueError("Could not locate FAT in Garmin IMG")

    # Root entry (part 0 with empty name) stores end offset of FAT area
    root_size = struct.unpack_from("<I", data, fat_start + 0x0C)[0]
    fat_end = min(len(data), max(root_size, fat_start + 0x200))

    raw_entries: Dict[str, dict] = {}
    pos = fat_start
    while pos + 512 <= fat_end:
        blk = data[pos : pos + 512]
        pos += 512
        if blk[0] != 0x01:
            continue
        name = blk[1:9].decode("ascii", errors="replace").strip()
        ext = blk[9:12].decode("ascii", errors="replace").strip()
        if not name and not ext:
            # Root FAT block
            continue
        key = f"{name}.{ext}".upper()
        size = struct.unpack_from("<I", blk, 0x0C)[0]
        part = struct.unpack_from("<H", blk, 0x10)[0]
        entry = raw_entries.setdefault(key, {"size": 0, "parts": {}})
        if part == 0:
            entry["size"] = size
        blocks = []
        for i in range(0x20, 0x200, 2):
            b = struct.unpack_from("<H", blk, i)[0]
            if b == 0xFFFF:
                break
            blocks.append(b)
        entry["parts"][part] = blocks

    subfiles: Dict[str, bytes] = {}
    for key, entry in raw_entries.items():
        all_blocks = []
        for part_idx in sorted(entry["parts"].keys()):
            all_blocks.extend(entry["parts"][part_idx])
        chunks = [data[b * block_size : (b + 1) * block_size] for b in all_blocks]
        blob = b"".join(chunks)
        if entry["size"] > 0:
            blob = blob[: entry["size"]]
        subfiles[key] = blob

    # Determine codepage from TYP or LBL before parsing MPS
    codepage = 932
    for key, blob in subfiles.items():
        if key.endswith(".TYP") and len(blob) >= 0x17:
            cp = struct.unpack_from("<H", blob, 0x15)[0]
            if cp:
                codepage = cp
                break
        elif key.endswith(".LBL") and len(blob) >= 0xAC:
            hlen = struct.unpack_from("<H", blob, 0)[0]
            if hlen >= 196:
                cp = struct.unpack_from("<H", blob, 0xAA)[0]
                if cp:
                    codepage = cp

    mps = MpsInfo()
    for key, blob in subfiles.items():
        if key.endswith(".MPS"):
            mps = parse_mps(blob, codepage=codepage)
            break

    return ImgContainer(
        path=str(p),
        description=description,
        block_size=block_size,
        xor_byte=xor_byte,
        subfiles=subfiles,
        mps=mps,
    )


def extract_gmp_offsets(gmp_data: bytes) -> Dict[str, int]:
    """Extract sub-header offsets from a GMP subfile (PDF page 10)."""
    hlen = struct.unpack_from("<H", gmp_data, 0)[0]
    offsets: Dict[str, int] = {}
    if hlen >= 49:
        for name, off in [
            ("TRE", 0x19),
            ("RGN", 0x1D),
            ("LBL", 0x21),
            ("NET", 0x25),
            ("NOD", 0x29),
            ("DEM", 0x2D),
        ]:
            val = struct.unpack_from("<I", gmp_data, off)[0]
            if val:
                offsets[name] = val
    return offsets
