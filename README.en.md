# GSI Garmin Map Viewer (`gsi-garmin-map-viewer`)

[🇯🇵 日本語 README](README.md) | **🇺🇸 English README**

[![CI](https://github.com/my-devpj/gsi-garmin-map-viewer/actions/workflows/ci.yml/badge.svg)](https://github.com/my-devpj/gsi-garmin-map-viewer/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A **zero-dependency Python 3 + HTML5 Canvas** local web viewer for rapidly previewing and debugging unencrypted Garmin `.img` maps (multi-layer `draw-priority` TRE/RGN/LBL/NET + embedded TYP + CP932 / UTF-8 / CP1252 labels) right in your desktop browser — without needing to USB/MTP-transfer builds to a watch on every iteration.

Designed as the companion viewer for **[`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map)** (Japan GSI Vector Map → Garmin `.img` compiler, supporting both Japanese CP932 and English/Romaji CP1252 editions), and also works out of the box with general unencrypted `mkgmap`-generated `.img` files — including **4 GB nationwide multi-thousand-tile maps**.

---

## Preview Gallery

| 🗺 Web Map Mode (Kamikochi · Tashiro Pond / Day) | ⌚ Fenix 8 Mode (Kamikochi · Sawando / AMOLED Night) |
| :---: | :---: |
| ![Web Map Mode - Kamikochi Tashiro Pond Day](docs/images/web_map_kamikochi_day.png) | ![Fenix 8 AMOLED Night Mode - Sawando](docs/images/fenix8_sawando_night.png) |

**◫ Split Sync Mode (Kamakura · Zaimokuza Coast to Kotsubo / 6-Layer `P26..P31` · Web Map + Fenix 8 Side-by-Side)**

![Split Sync Mode - Kamakura 6-layer](docs/images/split_kamakura_6layer.png)

*Maps shown above were generated with [`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map). Source: Geospatial Information Authority of Japan (processed from GSI Vector Map experimental tiles).*

---

## Key Features

- **Zero External Dependencies & 4 GB Nationwide `.img` Support**: Python 3 standard library only + Vanilla HTML5 Canvas / CSS / ES6 JavaScript (no `pip install`, no Node.js; works on Windows, macOS, and Linux). On-demand lazy random-access block reads + LRU tile cache + `.NET` road-name resolution open **4 GB / 2,000+ tile nationwide `.img` files** in under a second with low memory usage (with a tile-footprint overview when zoomed wide).
- **3 View Modes (`1` / `2` / `3` / `M` keys)**:
  - **🗺 Web Map (default)**: Spacious rectangular slippy map in the style of GSI Web Maps, with full-bleed **`⛶ Map Only`** zen mode (`F` key / `Esc` to exit).
  - **⌚ Fenix 8**: 454×454 px circular AMOLED watch simulator with titanium bezel, 5 interactive hardware side buttons (`LIGHT` / `UP +` / `DN −` / `START` / `BACK`), and **`Life-size` / `0.75×` / `1:1` / `1.25×`** display scale selector.
  - **◫ Split**: Web Map on the left + Fenix 8 circular AMOLED on the right with real-time synchronized pan & zoom.
- **Hardware-Accurate Multi-Layer Compositing (4–6 Layers)**:
  - Auto-detects arbitrary multi-layer `draw-priority` stacks (e.g., `gsi-garmin-map`'s 6-layer stack `P26 · BG` → `P27 · C0` → `P28 · Main` → `P29 · M0` → `P30 · L1` → `P31 · L2`).
  - **Global 4-pass Garmin rendering**: All Polygons (sorted by TYP Section 7 draw order) → All Polylines (2-pass same-layer road casings, open-ended `butt`-capped bridges, Fenix 8 `UseOrientation=Y` XPM Y-axis orientation) → All POI Icons → Collision-avoided & deduplicated Labels.
  - **Fenix 8 DPI Line Width Scaling**: One-click toggle between `Auto` (Web Map: Bitmap 0.5× / Fenix 8: Vector 2.0×), `Fenix 2×`, `Bmp 0.5×`, and `Raw 1:1`.
  - **Day / AMOLED Night Theme (`D` key)**: Follows embedded TYP Day/Night colors, bitmap patterns, and night POI icons.
- **Chrome-Like UI, Bilingual JP/EN Switcher & DevTools Inspector**:
  - **Japanese / English UI (`JP` / `EN` toggle or `L` key)**: Auto-detects browser language on first visit and remembers your preference in `localStorage`.
  - **`🔗 Sync View` (`S` key, ON by default)**: Preserves center coordinates, zoom scale, and Day/Night theme when switching between `.img` tabs for effortless A/B comparison (automatically fits extent if out of bounds).
  - **2-Stage Loading Indicator**: Centered card on cold `.img` loads and a subtle top pill on incremental tile fetches (delayed 120 ms so fast queries never flicker).
  - Multi-tab comparison, omnibar label search (CP932 / UTF-8 / CP1252) & `lat,lon` jump, disk-change reload (`R` key), and local `.img` drag-and-drop.
  - Right-hand DevTools drawer: **per-layer Draw-Priority ON/OFF**, **manual TRE zoom (`bits`) lock**, **click-to-inspect features**, **TYP palette explorer & highlight**, and **TRE Subdivision grid overlay (`G` key)**.

---

## Requirements

- **Python 3.10+** (standard library only)
- Modern web browser (Chrome / Edge / Firefox / Safari)

---

## Quick Start

```bash
git clone https://github.com/my-devpj/gsi-garmin-map-viewer.git
cd gsi-garmin-map-viewer

# 1. Scan current directory (plus ./output/img and ../gsi-garmin-map/output/img if present)
python server.py

# 2. Specify one or more .img folders or files (--dir can be repeated)
python server.py --dir /path/to/img_folder
python server.py --dir /path/to/img_a --dir /path/to/img_b
python server.py /path/to/map.img

# 3. Set default directory via environment variable
GARMIN_IMG_DIR=/path/to/img_folder python server.py

# 4. Custom port / suppress auto-opening browser
python server.py --port 8765 --no-browser
```

Your browser opens automatically at `http://127.0.0.1:8765/`. Even if no `.img` files exist in the startup folder, you can drag & drop any local `.img` onto the window (or click **📂 Open**) to preview it immediately.

### Pairing with `gsi-garmin-map`

Clone [`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map) alongside this repository in the same parent folder and simply run `python server.py` with no arguments — it automatically detects `../gsi-garmin-map/output/img/`. After rebuilding an `.img` (Japanese or English edition), press **`R`** (or click `↻`) in the viewer to reload the latest binary instantly.

---

## Keyboard Shortcuts

| Key | Action |
|---|---|
| `1` / `2` / `3` | Switch view mode (`1`: Web Map / `2`: Fenix 8 / `3`: Split) |
| `M` | Cycle view mode (Web Map → Fenix 8 → Split) |
| `F` / `Esc` | Toggle `⛶ Map Only` full-bleed view (`Esc` exits) |
| `S` | Toggle `🔗 Sync View` (preserve area & zoom across `.img` switches) |
| `D` | Toggle Day / AMOLED Night theme |
| `R` | Reload current tab's `.img` from disk |
| `G` | Toggle TRE Subdivision debug grid |
| `I` | Toggle right Inspector drawer |
| `L` | Switch UI language (`JP` / `EN`) |
| `+` / `-` | Zoom in / Zoom out |
| `0` | Fit full map extent |
| Arrow keys | Pan map |

---

## Project Structure

| Path | Responsibility |
|---|---|
| `server.py` | Zero-dependency `ThreadingHTTPServer` + REST API (gzip, mtime cache, search, upload, path restrictions) |
| `img_parser/__init__.py` | `GarminImgMap` (lightweight TRE index, LRU tile cache, nationwide footprint overview, label search) |
| `img_parser/container.py` | IMG FAT container reader (lazy random-access block reads, XOR un-obfuscation, MPS & GMP parsing) |
| `img_parser/tre_rgn.py` | TRE (Sec 1/2/7) + RGN (standard Sec 1 / extended Sec 2–4) + `.NET` road names + bitstream delta decoder |
| `img_parser/lbl.py` | LBL text decoder (CP932 / UTF-8 65001 / CP1252 / 6-bit packed ASCII, Sec 6 POI properties indirection) |
| `img_parser/typ.py` | TYP stylesheet parser (Sec 1–7: BGR, 4-bit alpha POI, 32×32 / 32×H patterns, `UseOrientation`, pure-Python PNG) |
| `static/` | `index.html` / `style.css` / `app.js` (bilingual Web Map, Fenix 8 & Split UI + HTML5 Canvas renderer) |
| `tests/` | Zero-dependency `unittest` suite using synthetic binary fixtures (parser, bitstream, API, path security) |
| `docs/images/` | Preview screenshots for README |
| `CONTRIBUTING.md` | Notes for contributors and personal forks |
| `THIRD_PARTY_NOTICES.md` | Specification references, screenshot attributions, and trademark notices |

### Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## Disclaimer & Notices

- **Unofficial Project**: This is an independent, unofficial open-source tool not affiliated with Garmin Ltd. or the Geospatial Information Authority of Japan (GSI). "Garmin" and "fēnix" are registered trademarks of Garmin Ltd. or its subsidiaries.
- **Unencrypted Files Only**: Designed strictly for **unencrypted, unlocked `.img` files** produced by tools such as `mkgmap`. Contains no DRM/lock circumvention or unlocking code and explicitly refuses to load locked subfiles.
- **Clean-Room Implementation & No Bundled Map Data**: The binary parser is implemented from scratch based on public format documentation (Herbert Oppmann, *Garmin Image (IMG) Subfiles File Format*, etc.). No proprietary code, `.img` map binaries, or `.typ` style files are included in this repository.
- **Not for Navigation**: Provided solely as a map-authoring and debugging preview tool. Visual accuracy and completeness are not guaranteed; never rely on it for hiking, marine, aviation, or safety-critical navigation.
- See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for full details.

---

## License

[MIT License](LICENSE)
