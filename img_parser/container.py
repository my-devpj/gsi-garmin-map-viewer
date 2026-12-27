"""Garmin IMG/GMP container reader (zero-dependency, pure Python).

Supports multi-GB (up to 4 GB FAT32) Garmin .img files via lazy random-access
block reads without loading the entire container or unused subfiles (NOD/DEM/MDR)
into RAM.
"""
from __future__ import annotations

import struct
import threading
from collections import Counter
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
class SubfileEntry:
    name: str
    size: int
    blocks: Tuple[int, ...]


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


class LazySubfileMap:
    """Dict-like lazy view over subfiles for backwards compatibility with ImgContainer.subfiles."""

    def __init__(self, container: "ImgContainer"):
        self._c = container

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and key.upper() in self._c.entries

    def __len__(self) -> int:
        return len(self._c.entries)

    def __iter__(self):
        return iter(self._c.entries)

    def keys(self):
        return self._c.entries.keys()

    def __getitem__(self, key: str) -> bytes:
        return self._c.read_subfile(key)

    def get(self, key: str, default: Optional[bytes] = None) -> Optional[bytes]:
        if key.upper() in self._c.entries:
            return self._c.read_subfile(key)
        return default

    def items(self):
        for k in self._c.entries:
            yield k, self._c.read_subfile(k)


class ImgContainer:
    """Random-access Garmin .img container (reads FAT upfront, subfiles on demand).

    Opens the file handle per read/batch and closes it immediately so Windows
    never holds an exclusive lock (allowing mkgmap to overwrite .img files while
    the preview server is running).
    """

    def __init__(
        self,
        path: str,
        file_size: int,
        description: str,
        block_size: int,
        xor_byte: int,
        entries: Dict[str, SubfileEntry],
        mps: MpsInfo,
    ):
        self.path = path
        self.file_size = file_size
        self.description = description
        self.block_size = block_size
        self.xor_byte = xor_byte
        self.entries = entries
        self.mps = mps
        self._lock = threading.Lock()
        self.subfiles = LazySubfileMap(self)

    def close(self) -> None:
        pass

    def _read_entry_from_fp(self, fp, entry: SubfileEntry, max_bytes: Optional[int]) -> bytes:
        want = entry.size if max_bytes is None else min(entry.size, max_bytes)
        if want <= 0:
            return b""

        bs = self.block_size
        xor = self.xor_byte
        out = bytearray()
        blocks = entry.blocks
        n_blks = len(blocks)
        idx = 0

        while idx < n_blks and len(out) < want:
            start_b = blocks[idx]
            run = 1
            while idx + run < n_blks and blocks[idx + run] == start_b + run:
                if (len(out) + run * bs) >= want:
                    break
                run += 1
            to_read = min(run * bs, want - len(out))
            fp.seek(start_b * bs)
            chunk = fp.read(to_read)
            if not chunk:
                break
            if xor:
                chunk = bytes(b ^ xor for b in chunk)
            out.extend(chunk)
            idx += run

        return bytes(out[:want])

    def read_subfile(self, name: str, max_bytes: Optional[int] = None) -> bytes:
        """Read a subfile (or its first max_bytes) directly from disk by block list."""
        entry = self.entries[name.upper()]
        with open(self.path, "rb") as fp:
            return self._read_entry_from_fp(fp, entry, max_bytes)

    def read_subfiles_batch(
        self, names: List[str], max_bytes: Optional[int] = None
    ) -> Dict[str, bytes]:
        """Read multiple subfiles (e.g. 2,000 TRE headers) using a single open/close."""
        result: Dict[str, bytes] = {}
        with open(self.path, "rb") as fp:
            for name in names:
                key = name.upper()
                ent = self.entries.get(key)
                if ent is not None:
                    result[key] = self._read_entry_from_fp(fp, ent, max_bytes)
        return result

    def summarize_subfiles(self, max_list: int = 120) -> Tuple[List[dict], List[dict]]:
        """Return (extension_summary, individual_entries_capped)."""
        ext_counts: Counter[str] = Counter()
        ext_sizes: Counter[str] = Counter()
        for k, ent in self.entries.items():
            ext = k.rsplit(".", 1)[1] if "." in k else ""
            ext_counts[ext] += 1
            ext_sizes[ext] += ent.size

        summary = [
            {"ext": ext, "count": cnt, "size": ext_sizes[ext]}
            for ext, cnt in ext_counts.most_common()
        ]
        listed = [
            {"name": k, "size": self.entries[k].size}
            for k in sorted(self.entries.keys())[:max_list]
        ]
        return summary, listed


def read_img_container(path: str | Path) -> ImgContainer:
    """Open a Garmin .img container and parse only its header, FAT, and MPS."""
    p = Path(path)
    file_size = p.stat().st_size
    if file_size < 0x600:
        raise ValueError(f"File too small to be a Garmin IMG: {p}")

    with p.open("rb") as fp:
        head_probe = fp.read(min(file_size, 0x4000))
        xor_byte = head_probe[0]
        if xor_byte != 0:
            head_probe = bytes(b ^ xor_byte for b in head_probe)

        sig = head_probe[0x10:0x17]
        if sig[:6] != b"DSKIMG":
            raise ValueError(f"Invalid Garmin IMG signature: {sig!r}")

        e1 = head_probe[0x61]
        e2 = head_probe[0x62]
        block_size = 1 << (e1 + e2)

        desc1 = head_probe[0x49:0x5D].decode("ascii", errors="replace")
        desc2 = head_probe[0x65:0x83].decode("ascii", errors="replace")
        description = (desc1 + desc2).replace("\x00", "").strip()

        # Locate FAT start (first 512-byte sector starting with flag byte 0x01)
        fat_start = None
        for off in range(0x200, len(head_probe), 0x200):
            if head_probe[off] == 0x01:
                fat_start = off
                break
        if fat_start is None:
            raise ValueError("Could not locate FAT in Garmin IMG")

        root_size = struct.unpack_from("<I", head_probe, fat_start + 0x0C)[0]
        fat_end = min(file_size, max(root_size, fat_start + 0x200))

        # Read ONLY the FAT region (typically a few KB to ~6 MB even on 4 GB maps)
        fp.seek(fat_start)
        fat_raw = fp.read(fat_end - fat_start)
        if xor_byte != 0:
            fat_raw = bytes(b ^ xor_byte for b in fat_raw)

    raw_entries: Dict[str, dict] = {}
    n_sectors = len(fat_raw) // 512
    for si in range(n_sectors):
        blk = fat_raw[si * 512 : (si + 1) * 512]
        if blk[0] != 0x01:
            continue
        name = blk[1:9].decode("ascii", errors="replace").strip()
        ext = blk[9:12].decode("ascii", errors="replace").strip()
        if not name and not ext:
            continue
        key = f"{name}.{ext}".upper()
        size = struct.unpack_from("<I", blk, 0x0C)[0]
        part = struct.unpack_from("<H", blk, 0x10)[0]
        entry = raw_entries.setdefault(key, {"size": 0, "parts": {}})
        if part == 0:
            entry["size"] = size
        blocks: List[int] = []
        for i in range(0x20, 0x200, 2):
            b = struct.unpack_from("<H", blk, i)[0]
            if b == 0xFFFF:
                break
            blocks.append(b)
        entry["parts"][part] = blocks

    entries: Dict[str, SubfileEntry] = {}
    for key, raw in raw_entries.items():
        all_blocks: List[int] = []
        for part_idx in sorted(raw["parts"].keys()):
            all_blocks.extend(raw["parts"][part_idx])
        entries[key] = SubfileEntry(name=key, size=raw["size"], blocks=tuple(all_blocks))

    container = ImgContainer(
        path=str(p),
        file_size=file_size,
        description=description,
        block_size=block_size,
        xor_byte=xor_byte,
        entries=entries,
        mps=MpsInfo(),
    )

    # Determine codepage from TYP or first LBL before parsing MPS
    codepage = 932
    typ_key = next((k for k in entries if k.endswith(".TYP")), None)
    if typ_key:
        typ_hdr = container.read_subfile(typ_key, max_bytes=0x20)
        if len(typ_hdr) >= 0x17:
            cp = struct.unpack_from("<H", typ_hdr, 0x15)[0]
            if cp:
                codepage = cp
    else:
        lbl_key = next((k for k in entries if k.endswith(".LBL")), None)
        if lbl_key:
            lbl_hdr = container.read_subfile(lbl_key, max_bytes=0xC4)
            if len(lbl_hdr) >= 0xAC:
                hlen = struct.unpack_from("<H", lbl_hdr, 0)[0]
                if hlen >= 196:
                    cp = struct.unpack_from("<H", lbl_hdr, 0xAA)[0]
                    if cp:
                        codepage = cp

    mps_key = next((k for k in entries if k.endswith(".MPS")), None)
    if mps_key:
        container.mps = parse_mps(container.read_subfile(mps_key), codepage=codepage)

    return container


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
