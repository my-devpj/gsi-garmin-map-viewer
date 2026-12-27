"""High-level Garmin IMG map loader and spatial query interface."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .container import ImgContainer, extract_gmp_offsets, read_img_container
from .lbl import LblParser
from .tre_rgn import TileData, parse_tre_rgn
from .typ import TypStyles, parse_typ


@dataclass
class LogicalLayer:
    """Group of map tiles sharing the same draw_priority."""
    draw_priority: int
    transparent: bool
    label: str
    tiles: List[TileData]


class GarminImgMap:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.container: ImgContainer = read_img_container(path)
        self.typ: TypStyles = TypStyles()
        self.tiles: List[TileData] = []
        self.layers: List[LogicalLayer] = []
        self.bbox: Tuple[float, float, float, float] = (139.0, 35.0, 140.0, 36.0)
        self.available_bits: List[int] = []
        self._load()

    def _load(self) -> None:
        sf = self.container.subfiles

        # 1. Load embedded TYP (if present)
        for key, blob in sf.items():
            if key.endswith(".TYP"):
                self.typ = parse_typ(blob)
                break

        # 2. Group TRE/RGN/LBL subfiles by stem (and handle GMP subfiles)
        stems: Dict[str, Dict[str, bytes]] = {}
        gmp_files: Dict[str, bytes] = {}
        for key, blob in sf.items():
            if "." not in key:
                continue
            stem, ext = key.rsplit(".", 1)
            if ext in ("TRE", "RGN", "LBL"):
                stems.setdefault(stem, {})[ext] = blob
            elif ext == "GMP":
                gmp_files[stem] = blob

        for stem, parts in sorted(stems.items()):
            if "TRE" not in parts or "RGN" not in parts:
                continue
            lbl = LblParser(parts["LBL"]) if "LBL" in parts else None
            mps_seg = None
            try:
                seg_id = int(stem)
                mps_seg = self.container.mps.segments.get(seg_id)
            except ValueError:
                pass
            mps_name = mps_seg.segment_name if mps_seg else stem
            tile = parse_tre_rgn(stem, parts["TRE"], parts["RGN"], lbl, mps_name=mps_name)
            self.tiles.append(tile)

        for stem, blob in sorted(gmp_files.items()):
            offs = extract_gmp_offsets(blob)
            if "TRE" in offs and "RGN" in offs:
                lbl = LblParser(blob, base_offset=offs["LBL"]) if "LBL" in offs else None
                tile = parse_tre_rgn(
                    stem,
                    blob,
                    blob,
                    lbl,
                    tre_base=offs["TRE"],
                    rgn_base=offs["RGN"],
                    mps_name=stem,
                )
                self.tiles.append(tile)

        if not self.tiles:
            raise ValueError(f"No TRE/RGN map tiles found inside {self.path}")

        # 3. Compute overall bbox & available detail bits
        west = min(t.bbox[0] for t in self.tiles)
        south = min(t.bbox[1] for t in self.tiles)
        east = max(t.bbox[2] for t in self.tiles)
        north = max(t.bbox[3] for t in self.tiles)
        self.bbox = (west, south, east, north)

        bits_set = set()
        for t in self.tiles:
            for lvl in t.levels:
                if not lvl.inherited:
                    bits_set.add(lvl.bits)
        if not bits_set:
            for t in self.tiles:
                for lvl in t.levels:
                    bits_set.add(lvl.bits)
        self.available_bits = sorted(bits_set)

        # 4. Group tiles into logical layers sorted by draw_priority ascending
        by_prio: Dict[int, List[TileData]] = {}
        for t in self.tiles:
            by_prio.setdefault(t.draw_priority, []).append(t)

        for prio in sorted(by_prio.keys()):
            group = by_prio[prio]
            transparent = all(t.transparent for t in group)
            # Infer nice short layer name from MPS segment names (e.g., BG, Main, M0, L1, L2)
            label = self._infer_layer_label(prio, group, transparent)
            self.layers.append(
                LogicalLayer(
                    draw_priority=prio,
                    transparent=transparent,
                    label=label,
                    tiles=group,
                )
            )

    @staticmethod
    def _infer_layer_label(prio: int, tiles: List[TileData], transparent: bool) -> str:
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
        subfiles_summary = [
            {"name": k, "size": len(v)}
            for k, v in sorted(self.container.subfiles.items())
        ]
        # Collect codepages
        codepages = sorted({t.lbl.codepage for t in self.tiles if t.lbl})
        return {
            "path": self.path,
            "filename": Path(self.path).name,
            "description": self.container.description,
            "mapsetName": self.container.mps.mapset_name,
            "products": [
                {"pid": pid, "fid": fid, "name": name}
                for pid, fid, name in self.container.mps.products
            ],
            "bbox": list(self.bbox),
            "availableBits": self.available_bits,
            "codepages": codepages,
            "tileCount": len(self.tiles),
            "subfiles": subfiles_summary,
            "layers": [
                {
                    "priority": ly.draw_priority,
                    "label": ly.label,
                    "transparent": ly.transparent,
                    "tileCount": len(ly.tiles),
                    "tiles": [
                        {
                            "name": t.name,
                            "mpsName": t.mps_name,
                            "bbox": list(t.bbox),
                            "levels": [
                                {
                                    "zoom": lv.zoom,
                                    "bits": lv.bits,
                                    "inherited": lv.inherited,
                                    "subdivs": lv.n_subdivs,
                                }
                                for lv in t.levels
                            ],
                        }
                        for t in ly.tiles
                    ],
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
        """Return viewport-culled features grouped by draw_priority layer."""
        if west is None or south is None or east is None or north is None:
            west, south, east, north = self.bbox

        # Snap requested bits to nearest available level
        target_bits = min(self.available_bits, key=lambda b: abs(b - bits))

        layers_out = []
        subdiv_boxes = []
        total_polys = total_lines = total_pts = 0

        for ly in self.layers:
            ly_polys: List[dict] = []
            ly_lines: List[dict] = []
            ly_pts: List[dict] = []

            for tile in ly.tiles:
                tw, ts, te, tn = tile.bbox
                if te < west or tw > east or tn < south or ts > north:
                    continue

                # Choose best matching bits in this tile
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

            # Sort polygons inside this layer by TYP Section 7 draw order
            draw_order = self.typ.draw_order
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
            "counts": {
                "polygons": total_polys,
                "polylines": total_lines,
                "points": total_pts,
            },
            "layers": layers_out,
            "subdivs": subdiv_boxes if include_subdivs else [],
        }

    def search_labels(self, query: str, limit: int = 40) -> List[Dict[str, Any]]:
        """Search points/polylines/polygons by label text across most-detailed level."""
        q = query.strip().lower()
        if not q:
            return []
        max_bits = max(self.available_bits)
        hits: List[Dict[str, Any]] = []
        seen = set()

        for ly in self.layers:
            for tile in ly.tiles:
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
                                    "priority": ly.draw_priority,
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
                                        "priority": ly.draw_priority,
                                    })
                                    if len(hits) >= limit:
                                        return hits
        return hits
