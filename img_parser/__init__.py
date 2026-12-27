"""High-level Garmin IMG map loader with lazy on-demand tile loading & LRU cache.

Scales smoothly from single-sheet ~1 MB maps to 4 GB nationwide Japan maps
(2,000+ tiles) with sub-second startup and bounded RAM usage.
"""
from __future__ import annotations

import struct
import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .container import ImgContainer, extract_gmp_offsets, read_img_container
from .lbl import LblParser
from .tre_rgn import TileData, TileHeaderSummary, parse_tre_header_summary, parse_tre_rgn
from .typ import TypStyles, parse_typ

# Maximum number of full RGN/LBL/NET tiles kept decoded in RAM at once
MAX_CACHED_TILES = 48
# Above this many intersecting tiles in one viewport, return tile-footprint overview instead of decoding all
MAX_TILES_PER_QUERY = 48


@dataclass
class LogicalLayer:
    """Group of map tiles sharing the same draw_priority."""
    draw_priority: int
    transparent: bool
    label: str
    tiles: List[TileHeaderSummary]


class GarminImgMap:
    def __init__(self, path: str | Path, max_cached_tiles: int = MAX_CACHED_TILES):
        self.path = str(path)
        self.container: ImgContainer = read_img_container(path)
        self.typ: TypStyles = TypStyles()
        self.tile_headers: List[TileHeaderSummary] = []
        self.layers: List[LogicalLayer] = []
        self.bbox: Tuple[float, float, float, float] = (139.0, 35.0, 140.0, 36.0)
        self.available_bits: List[int] = []
        self.codepages: List[int] = []

        self._max_cached_tiles = max(8, max_cached_tiles)
        self._tile_cache: "OrderedDict[str, TileData]" = OrderedDict()
        self._cache_lock = threading.RLock()
        self._tile_stems: Dict[str, Dict[str, str]] = {}
        self._gmp_stems: Dict[str, str] = {}

        self._load_index()

    def close(self) -> None:
        self.container.close()

    def _load_index(self) -> None:
        entries = self.container.entries

        # 1. Load embedded TYP (typically a few KB to ~250 KB)
        for key in entries:
            if key.endswith(".TYP"):
                self.typ = parse_typ(self.container.read_subfile(key))
                break

        # 2. Index TRE/RGN/LBL/NET and GMP stems from FAT (no bulk RGN reads!)
        stems: Dict[str, Dict[str, str]] = {}
        gmp_files: Dict[str, str] = {}
        for key in entries:
            if "." not in key:
                continue
            stem, ext = key.rsplit(".", 1)
            if ext in ("TRE", "RGN", "LBL", "NET"):
                stems.setdefault(stem, {})[ext] = key
            elif ext == "GMP":
                gmp_files[stem] = key

        self._tile_stems = stems
        self._gmp_stems = gmp_files

        # 3. Read ONLY the first 160 bytes of each TRE in a single file open/close
        sample_tre_for_levels: List[Tuple[str, bool]] = []
        valid_stems = [
            stem for stem in sorted(stems.keys()) if "TRE" in stems[stem] and "RGN" in stems[stem]
        ]
        tre_headers_raw = self.container.read_subfiles_batch(
            [stems[stem]["TRE"] for stem in valid_stems], max_bytes=160
        )
        for stem in valid_stems:
            parts = stems[stem]
            mps_seg = None
            try:
                mps_seg = self.container.mps.segments.get(int(stem))
            except ValueError:
                pass
            mps_name = mps_seg.segment_name if mps_seg else stem
            tre_head = tre_headers_raw[parts["TRE"]]
            summary = parse_tre_header_summary(stem, tre_head, mps_name=mps_name, is_gmp=False)
            self.tile_headers.append(summary)
            if len(sample_tre_for_levels) < 6:
                sample_tre_for_levels.append((stem, False))

        for stem in sorted(gmp_files.keys()):
            gmp_key = gmp_files[stem]
            gmp_head = self.container.read_subfile(gmp_key, max_bytes=2048)
            offs = extract_gmp_offsets(gmp_head)
            if "TRE" in offs and "RGN" in offs:
                tre_off = offs["TRE"]
                if len(gmp_head) < tre_off + 160:
                    gmp_head = self.container.read_subfile(gmp_key, max_bytes=tre_off + 160)
                summary = parse_tre_header_summary(
                    stem, gmp_head, tre_base=tre_off, mps_name=stem, is_gmp=True
                )
                self.tile_headers.append(summary)
                if len(sample_tre_for_levels) < 6:
                    sample_tre_for_levels.append((stem, True))

        if not self.tile_headers:
            raise ValueError(f"No TRE/RGN map tiles found inside {self.path}")

        # 4. Compute overall bbox
        west = min(t.bbox[0] for t in self.tile_headers)
        south = min(t.bbox[1] for t in self.tile_headers)
        east = max(t.bbox[2] for t in self.tile_headers)
        north = max(t.bbox[3] for t in self.tile_headers)
        self.bbox = (west, south, east, north)

        # 5. Inspect map levels & LBL codepage from a small representative sample of tiles
        bits_set = set()
        inherited_bits = set()
        cp_set = set()
        for stem, is_gmp in sample_tre_for_levels:
            if not is_gmp:
                parts = stems[stem]
                tre_raw = self.container.read_subfile(parts["TRE"], max_bytes=1024)
                s1_off, s1_len = struct.unpack_from("<II", tre_raw, 0x21)
                if len(tre_raw) < s1_off + s1_len:
                    tre_raw = self.container.read_subfile(parts["TRE"], max_bytes=s1_off + s1_len)
                for i in range(0, s1_len, 4):
                    z_byte, bits, _ = struct.unpack_from("<BBH", tre_raw, s1_off + i)
                    if z_byte & 0x80:
                        inherited_bits.add(bits)
                    else:
                        bits_set.add(bits)
                if "LBL" in parts:
                    lbl_head = self.container.read_subfile(parts["LBL"], max_bytes=196)
                    if len(lbl_head) >= 0xAC:
                        hl = struct.unpack_from("<H", lbl_head, 0)[0]
                        if hl >= 196:
                            cp = struct.unpack_from("<H", lbl_head, 0xAA)[0]
                            if cp:
                                cp_set.add(cp)
            else:
                td = self._get_tile_data(stem, is_gmp=True)
                for lv in td.levels:
                    (inherited_bits if lv.inherited else bits_set).add(lv.bits)
                if td.lbl:
                    cp_set.add(td.lbl.codepage)

        self.available_bits = sorted(bits_set or inherited_bits or {24})
        self.codepages = sorted(cp_set) if cp_set else ([self.typ.codepage] if self.typ.codepage else [932])

        # 6. Group tiles into logical layers sorted by draw_priority ascending
        by_prio: Dict[int, List[TileHeaderSummary]] = {}
        for t in self.tile_headers:
            by_prio.setdefault(t.draw_priority, []).append(t)

        for prio in sorted(by_prio.keys()):
            group = by_prio[prio]
            transparent = all(t.transparent for t in group)
            label = self._infer_layer_label(prio, group, transparent)
            self.layers.append(
                LogicalLayer(
                    draw_priority=prio,
                    transparent=transparent,
                    label=label,
                    tiles=group,
                )
            )

    def _get_tile_data(self, stem: str, is_gmp: bool = False) -> TileData:
        """Load and cache one tile's full TRE + RGN + LBL (+ NET) on demand (LRU)."""
        with self._cache_lock:
            cached = self._tile_cache.get(stem)
            if cached is not None:
                self._tile_cache.move_to_end(stem)
                return cached

        # Load outside cache lock (container.read_subfile has its own I/O lock)
        mps_name = stem
        try:
            seg = self.container.mps.segments.get(int(stem))
            if seg:
                mps_name = seg.segment_name
        except ValueError:
            pass

        if is_gmp:
            blob = self.container.read_subfile(self._gmp_stems[stem])
            offs = extract_gmp_offsets(blob)
            lbl = LblParser(blob, base_offset=offs["LBL"]) if "LBL" in offs else None
            net_base = offs.get("NET", 0)
            tile = parse_tre_rgn(
                stem,
                blob,
                blob,
                lbl,
                tre_base=offs["TRE"],
                rgn_base=offs["RGN"],
                mps_name=mps_name,
                net_data=blob if net_base else None,
                net_base=net_base,
            )
        else:
            parts = self._tile_stems[stem]
            tre_bytes = self.container.read_subfile(parts["TRE"])
            rgn_bytes = self.container.read_subfile(parts["RGN"])
            lbl = LblParser(self.container.read_subfile(parts["LBL"])) if "LBL" in parts else None
            net_bytes = self.container.read_subfile(parts["NET"]) if "NET" in parts else None
            tile = parse_tre_rgn(
                stem,
                tre_bytes,
                rgn_bytes,
                lbl,
                mps_name=mps_name,
                net_data=net_bytes,
            )

        with self._cache_lock:
            self._tile_cache[stem] = tile
            self._tile_cache.move_to_end(stem)
            while len(self._tile_cache) > self._max_cached_tiles:
                self._tile_cache.popitem(last=False)
        return tile

    @staticmethod
    def _infer_layer_label(prio: int, tiles: List[TileHeaderSummary], transparent: bool) -> str:
        sample = tiles[0].mps_name.strip()
        suffix = sample.split()[-1] if sample else ""
        if suffix in ("BG", "C0", "C1", "L0", "L1", "L2", "L3", "M0", "M1", "BASE", "CONTOUR"):
            role = suffix
        elif not transparent:
            role = "Base / BG"
        else:
            role = "Main / Overlay"
        return f"P{prio} · {role}"

    def get_meta(self) -> Dict[str, Any]:
        ext_summary, subfiles_listed = self.container.summarize_subfiles(max_list=120)
        # Compact tile bbox array for rendering nationwide tile coverage footprints
        # [[w, s, e, n], ...] deduplicated across draw_priority layers
        seen_boxes = set()
        footprint: List[List[float]] = []
        for t in self.tile_headers:
            box_key = (round(t.bbox[0], 3), round(t.bbox[1], 3), round(t.bbox[2], 3), round(t.bbox[3], 3))
            if box_key not in seen_boxes:
                seen_boxes.add(box_key)
                footprint.append(list(box_key))

        return {
            "path": self.path,
            "filename": Path(self.path).name,
            "fileSize": self.container.file_size,
            "blockSize": self.container.block_size,
            "description": self.container.description,
            "mapsetName": self.container.mps.mapset_name,
            "products": [
                {"pid": pid, "fid": fid, "name": name}
                for pid, fid, name in self.container.mps.products
            ],
            "bbox": list(self.bbox),
            "availableBits": self.available_bits,
            "codepages": self.codepages,
            "tileCount": len(self.tile_headers),
            "subfileTotalCount": len(self.container.entries),
            "subfileSummary": ext_summary,
            "subfiles": subfiles_listed,
            "tileFootprint": footprint,
            "layers": [
                {
                    "priority": ly.draw_priority,
                    "label": ly.label,
                    "transparent": ly.transparent,
                    "tileCount": len(ly.tiles),
                }
                for ly in self.layers
            ],
            "typ": self.typ.to_json_dict(),
        }

    def query_features(
        self,
        bits: int,
        west: Optional[float] = None,
        south: Optional[float] = None,
        east: Optional[float] = None,
        north: Optional[float] = None,
        include_subdivs: bool = False,
    ) -> Dict[str, Any]:
        """Return viewport-culled features grouped by draw_priority layer (on-demand)."""
        if west is None or south is None or east is None or north is None:
            west, south, east, north = self.bbox

        target_bits = min(self.available_bits, key=lambda b: abs(b - bits))

        # Count matching tiles first so zoomed-out views on 2,000-tile nationwide maps stay instant
        matching_by_layer: List[Tuple[LogicalLayer, List[TileHeaderSummary]]] = []
        total_matching_tiles = 0
        for ly in self.layers:
            matched = [
                th
                for th in ly.tiles
                if not (th.bbox[2] < west or th.bbox[0] > east or th.bbox[3] < south or th.bbox[1] > north)
            ]
            matching_by_layer.append((ly, matched))
            total_matching_tiles += len(matched)

        if total_matching_tiles > MAX_TILES_PER_QUERY:
            return {
                "bits": target_bits,
                "bbox": [west, south, east, north],
                "overviewOnly": True,
                "matchingTiles": total_matching_tiles,
                "counts": {"polygons": 0, "polylines": 0, "points": 0},
                "layers": [
                    {
                        "priority": ly.draw_priority,
                        "label": ly.label,
                        "transparent": ly.transparent,
                        "polygons": [],
                        "polylines": [],
                        "points": [],
                    }
                    for ly in self.layers
                ],
                "subdivs": [],
            }

        layers_out = []
        subdiv_boxes = []
        total_polys = total_lines = total_pts = 0
        draw_order = self.typ.draw_order

        for ly, matched_headers in matching_by_layer:
            ly_polys: List[dict] = []
            ly_lines: List[dict] = []
            ly_pts: List[dict] = []

            for th in matched_headers:
                tile = self._get_tile_data(th.name, is_gmp=th.is_gmp)
                tile_bits_list = sorted(tile.subdivs_by_bits.keys())
                if not tile_bits_list:
                    continue
                chosen_bits = min(tile_bits_list, key=lambda b: abs(b - target_bits))

                for sd in tile.subdivs_by_bits[chosen_bits]:
                    if sd.east < west or sd.west > east or sd.north < south or sd.south > north:
                        continue
                    if include_subdivs:
                        subdiv_boxes.append([
                            round(sd.west, 6),
                            round(sd.south, 6),
                            round(sd.east, 6),
                            round(sd.north, 6),
                            ly.draw_priority,
                        ])
                    decoded = tile.decode_subdiv(sd)
                    ly_polys.extend(decoded["polygons"])
                    ly_lines.extend(decoded["polylines"])
                    ly_pts.extend(decoded["points"])

            if ly_polys:
                ly_polys.sort(key=lambda pg: draw_order.get(int(pg["t"], 16), 50))

            total_polys += len(ly_polys)
            total_lines += len(ly_lines)
            total_pts += len(ly_pts)

            layers_out.append({
                "priority": ly.draw_priority,
                "label": ly.label,
                "transparent": ly.transparent,
                "polygons": ly_polys,
                "polylines": ly_lines,
                "points": ly_pts,
            })

        return {
            "bits": target_bits,
            "bbox": [west, south, east, north],
            "overviewOnly": False,
            "matchingTiles": total_matching_tiles,
            "counts": {
                "polygons": total_polys,
                "polylines": total_lines,
                "points": total_pts,
            },
            "layers": layers_out,
            "subdivs": subdiv_boxes if include_subdivs else [],
        }

    def search_labels(
        self,
        query: str,
        limit: int = 40,
        near_lon: Optional[float] = None,
        near_lat: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Search labels safely even on 2,000-tile nationwide maps."""
        q = query.strip().lower()
        if not q:
            return []
        max_bits = max(self.available_bits)
        hits: List[Dict[str, Any]] = []
        seen = set()

        # 1. For large multi-tile maps, first search MPS segment/area names (zero disk I/O!)
        for th in self.tile_headers:
            if th.mps_name and q in th.mps_name.lower():
                cx = round((th.bbox[0] + th.bbox[2]) / 2, 6)
                cy = round((th.bbox[1] + th.bbox[3]) / 2, 6)
                key = (th.mps_name, round(cx, 3), round(cy, 3))
                if key not in seen:
                    seen.add(key)
                    hits.append({
                        "label": th.mps_name,
                        "kind": "tile",
                        "type": f"Tile {th.name}",
                        "typLabel": "Map Segment",
                        "lon": cx,
                        "lat": cy,
                        "priority": th.draw_priority,
                    })
                    if len(hits) >= limit:
                        return hits

        # 2. Choose tiles to scan: all tiles if small map (<= 32 tiles),
        #    otherwise prioritize cached tiles + tiles nearest the current viewport center
        if len(self.tile_headers) <= 32:
            scan_headers = self.tile_headers
        else:
            with self._cache_lock:
                cached_names = list(reversed(self._tile_cache.keys()))
            by_name = {th.name: th for th in self.tile_headers}
            ordered: List[TileHeaderSummary] = [by_name[n] for n in cached_names if n in by_name]
            if near_lon is not None and near_lat is not None:
                nearby = sorted(
                    self.tile_headers,
                    key=lambda th: ((th.bbox[0] + th.bbox[2]) / 2 - near_lon) ** 2
                    + ((th.bbox[1] + th.bbox[3]) / 2 - near_lat) ** 2,
                )[:12]
                seen_stems = {th.name for th in ordered}
                for th in nearby:
                    if th.name not in seen_stems:
                        ordered.append(th)
                        seen_stems.add(th.name)
            scan_headers = ordered[:16]

        for th in scan_headers:
            tile = self._get_tile_data(th.name, is_gmp=th.is_gmp)
            subdivs = tile.subdivs_by_bits.get(max_bits)
            if not subdivs:
                continue
            for sd in subdivs:
                decoded = tile.decode_subdiv(sd)
                for pt in decoded["points"]:
                    lbl = pt.get("l", "")
                    if lbl and q in lbl.lower():
                        key = (lbl, pt["lon"], pt["lat"])
                        if key not in seen:
                            seen.add(key)
                            typ_info = self.typ.points.get(int(pt["t"], 16), {})
                            hits.append({
                                "label": lbl,
                                "kind": "point",
                                "type": pt["t"],
                                "typLabel": typ_info.get("label", ""),
                                "lon": pt["lon"],
                                "lat": pt["lat"],
                                "priority": th.draw_priority,
                            })
                            if len(hits) >= limit:
                                return hits
                for kind_name, arr, typ_map in (
                    ("polyline", decoded["polylines"], self.typ.lines),
                    ("polygon", decoded["polygons"], self.typ.polygons),
                ):
                    for obj in arr:
                        lbl = obj.get("l", "")
                        if lbl and q in lbl.lower() and len(obj["c"]) >= 2:
                            mid = (len(obj["c"]) // 4) * 2
                            lon, lat = obj["c"][mid], obj["c"][mid + 1]
                            key = (lbl, round(lon, 4), round(lat, 4))
                            if key not in seen:
                                seen.add(key)
                                typ_info = typ_map.get(int(obj["t"], 16), {})
                                hits.append({
                                    "label": lbl,
                                    "kind": kind_name,
                                    "type": obj["t"],
                                    "typLabel": typ_info.get("label", ""),
                                    "lon": lon,
                                    "lat": lat,
                                    "priority": th.draw_priority,
                                })
                                if len(hits) >= limit:
                                    return hits
        return hits
