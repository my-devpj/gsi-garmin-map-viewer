# GSI Garmin Map Viewer (`gsi-garmin-map-viewer`)

**🇯🇵 日本語 README** | [🇺🇸 English README](README.en.md)

[![CI](https://github.com/my-devpj/gsi-garmin-map-viewer/actions/workflows/ci.yml/badge.svg)](https://github.com/my-devpj/gsi-garmin-map-viewer/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

`mkgmap` 等で生成した非暗号化 Garmin `.img`（複数 `draw-priority` レイヤーの TRE/RGN/LBL/NET＋内蔵 TYP＋CP932 / UTF-8 / CP1252 ラベル）を、実機へ USB（MTP）転送せずに PC のブラウザ上で高速プレビュー＆デバッグできる**ゼロ依存 Python 3 + HTML5 Canvas** ビューワです。

姉妹プロジェクト **[`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map)**（地理院地図 Vector → Garmin `.img` コンパイラ）の開発・見た目確認用途を主眼に設計していますが、一般的な非暗号化 `mkgmap` 生成 `.img`（4 GB 級の全国版マップを含む）にもそのまま利用できます。

> **English Summary**: A zero-dependency Python 3 + HTML5 Canvas local web viewer for inspecting unencrypted Garmin `.img` files (from regional multi-layer `gmapsupp.img` built with [`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map) / `mkgmap` up to 4 GB nationwide multi-thousand-tile maps, complete with embedded TYP styles, `.NET` road labels, and CP932/UTF-8/CP1252 text). Features lazy random-access loading with an LRU tile cache, a GSI-style rectangular Web Map view, a Garmin Fenix 8 (454×454 circular AMOLED) simulator, synchronized split-screen comparison, **Sync View** to keep coordinates and zoom across `.img` switches, Day/Night theme switching, Fenix 8 HiDPI line-width scaling, and a DevTools-style feature/TYP inspector.

---

## プレビューギャラリー

| 🗺 Web地図モード（上高地・田代池 / Day） | ⌚ Fenix 8 モード（上高地・沢渡 / AMOLED Night） |
| :---: | :---: |
| ![Web Map Mode - Kamikochi Tashiro Pond Day](docs/images/web_map_kamikochi_day.png) | ![Fenix 8 AMOLED Night Mode - Sawando](docs/images/fenix8_sawando_night.png) |

**◫ 2画面同期モード（鎌倉・材木座海岸〜小坪 / 6層 `P26..P31`・Web地図＋Fenix 8 同時確認）**

![Split Sync Mode - Kamakura 6-layer](docs/images/split_kamakura_6layer.png)

*※上記スクリーンショットの地図は [`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map) で生成した `.img` を表示した例です。出典：国土地理院（地理院地図Vector提供実験を加工して作成）*

---

## 主な特徴

- **完全ゼロ依存＆4 GB 級全国 `.img` 対応**：Python 3 標準ライブラリのみ + Vanilla HTML5 Canvas / CSS / ES6 JavaScript（`pip install`・Node.js 不要、Windows / macOS / Linux 対応）。オンデマンド遅延ランダムアクセス読み込み＋LRU タイルキャッシュ＋`.NET` 道路名解決により、**4 GB 級・2,000 タイル超の日本全国版 `.img`** でも 1 秒未満・低メモリで起動・閲覧可能（広域ズーム時はタイル被覆オーバービュー表示に対応）
- **3つの表示モード（`1` / `2` / `3` / `M` キーで即切替）**：
  - **🗺 Web地図（デフォルト）**：地理院地図 Web 版ライクな広い四角い地図ボックス表示。上部バーと右パネルを隠して純粋な全画面地図にできる **`⛶ 地図のみ`**（`F` キー / `Esc` で解除）対応
  - **⌚ Fenix 8**：454×454 px 円形 AMOLED＋チタンベゼル＋操作可能な側面 5 ボタン（`LIGHT` / `UP +` / `DN −` / `START` / `BACK`）＋実機サイズ感を確認できる **`実寸風` / `0.75×` / `1:1` / `1.25×`** 切替
  - **◫ 2画面**：左に広い Web 地図、右に Fenix 8 円形 AMOLED を並べてリアルタイム同期パン＆ズーム
- **実機準拠のマルチレイヤー合成＆描画（4〜6 層対応）**：
  - 任意の複数層 `draw-priority`（例：`gsi-garmin-map` の 6 層構成 `P26 · BG` → `P27 · C0` → `P28 · Main` → `P29 · M0` → `P30 · L1` → `P31 · L2`）を自動検出
  - Garmin 実機準拠の **グローバル 4 パス描画**（全層ポリゴン → 全層ポリライン［同層内 2 パス道路枠線・橋のオープンエンド `butt` 描画・Fenix 8 準拠の `UseOrientation=Y` XPM 上下向き］→ 全層 POI アイコン → 衝突回避付きラベル）で合成
  - **線幅スケール（Fenix 8 DPI 補正）**：`Auto`（Web地図: Bitmap 0.5× / Fenix 8: Vector 2.0×）、`Fenix 2×`、`Bmp 0.5×`、`Raw 1:1` をワンクリック切替
  - **Day / AMOLED Night 切替（`D` キー）**：内蔵 TYP の Day/Night カラー・ビットマップパターン・夜間 POI アイコンに完全追従
- **Chrome ライク UI・日英切替 ＆ 開発者向けインスペクタ**：
  - **日本語 / 英語 UI 切替（右上 `JP` / `EN` または `L` キー）**：初回はブラウザ言語を自動判定し、切替設定は `localStorage` に保存
  - **`🔗 位置同期`（`S` キー、デフォルト ON）**：別の `.img` へタブ切替・新規オープンしても、現在の表示中心座標・縮尺・Day/Night テーマをそのまま引き継いで同一エリアを即座に比較（表示中の座標が切替先 `.img` の範囲外の場合は自動で全体表示にフォールバック）
  - **2 段階ローディング表示**：大容量 `.img` の初回読み込み時は中央カード、パン／ズームによる追加タイル読み込み時は画面上部のコンパクトなピルで進捗を表示（高速クエリ時はチラつきを防止）
  - マルチタブでの複数 `.img` 比較、オムニバーでの地名検索（CP932 / UTF-8 / CP1252）＆座標ジャンプ、ディスク変更検知付き再読み込み（`R` キー）、ローカル `.img` のドラッグ＆ドロップ読み込み対応
  - 右側 DevTools 風パネル：**Draw-Priority レイヤー個別 ON/OFF**、**TRE ズームレベル (`bits`) 手動ロック**、**地図クリックでの地物インスペクト**、**内蔵 TYP スタイル一覧＆強調表示**、**TRE Subdivision グリッド表示（`G` キー）**

---

## 必要環境

- **Python 3.10+**（標準ライブラリのみ）
- モダン Web ブラウザ（Chrome / Edge / Firefox / Safari 等）

---

## クイックスタート

```bash
git clone https://github.com/my-devpj/gsi-garmin-map-viewer.git
cd gsi-garmin-map-viewer

# 1. カレントディレクトリ（および ./output/img, ../gsi-garmin-map/output/img があれば自動検出）をスキャンして起動
python server.py

# 2. 任意の .img フォルダやファイルを指定して起動（--dir は複数指定可能）
python server.py --dir /path/to/img_folder
python server.py --dir /path/to/img_a --dir /path/to/img_b
python server.py /path/to/map.img

# 3. 環境変数でデフォルトフォルダを指定して起動
GARMIN_IMG_DIR=/path/to/img_folder python server.py

# 4. ポート変更・ブラウザ自動起動を抑止
python server.py --port 8765 --no-browser
```

起動後、ブラウザで `http://127.0.0.1:8765/` が自動的に開きます。ディレクトリに `.img` が無い状態でも、画面上へ `.img` ファイルをドラッグ＆ドロップ（または「📂 開く」ボタン）すれば即座にプレビューできます。

### `gsi-garmin-map` との連携ワークフロー

[`gsi-garmin-map`](https://github.com/my-devpj/gsi-garmin-map) と同じ親ディレクトリにクローンしておくと、引数なしで `python server.py` を起動するだけで `../gsi-garmin-map/output/img/` 内の `.img` を自動読み込みします。`gsi-garmin-map` 側で `.img` を再ビルドしたら、ビューワ上で **`R` キー（または `↻` ボタン）** を押すだけで即座に最新バイナリが反映されます。

---

## キーボードショートカット

| キー | 動作 |
|---|---|
| `1` / `2` / `3` | 表示モード切替（`1`: Web地図 / `2`: Fenix 8 / `3`: 2画面） |
| `M` | 表示モードを順番に切替（Web地図 → Fenix 8 → 2画面） |
| `F` / `Esc` | `⛶ 地図のみ`（全画面の四角い地図ボックス表示）ON/OFF（`Esc` で解除） |
| `S` | `🔗 位置同期`（`.img` 切替時に表示エリア・縮尺を保持）ON/OFF |
| `D` | Day / Night AMOLED テーマ切替 |
| `R` | 現在タブの `.img` をディスクから再読み込み |
| `G` | TRE Subdivision 分割グリッド表示 ON/OFF |
| `I` | 右インスペクタパネル開閉 |
| `L` | UI 言語切替（`JP` / `EN`） |
| `+` / `-` | ズームイン / ズームアウト |
| `0` | 地図全体を表示 |
| 矢印キー | 地図のパン移動 |

---

## ディレクトリ構成

| パス | 役割 |
|---|---|
| `server.py` | ゼロ依存 `ThreadingHTTPServer` + REST API（gzip / mtime キャッシュ / 地名検索 / アップロード / パス制限） |
| `img_parser/__init__.py` | `GarminImgMap`（軽量 TRE インデックス・LRU タイルキャッシュ・広域オーバービュー・検索） |
| `img_parser/container.py` | IMG FAT コンテナ展開（遅延ランダムアクセス読み込み・XOR 対応）・MPS 解析・GMP オフセット抽出 |
| `img_parser/tre_rgn.py` | TRE（Section 1/2/7）＋ RGN（標準 Sec 1 / 拡張 Sec 2–4）＋ `.NET` 道路名解決 ＋ ビットストリーム差分デコーダ |
| `img_parser/lbl.py` | LBL デコーダ（CP932 / UTF-8 65001 / CP1252 / 6-bit、Sec 6 POI プロパティ間接参照対応） |
| `img_parser/typ.py` | TYP パーサ（Sec 1–7：BGR、4-bit alpha POI、32×32 / 32×H パターン、描画順、純 Python PNG 生成） |
| `static/` | `index.html` / `style.css` / `app.js`（Web地図・Fenix 8・2画面 UI ＆ HTML5 Canvas レンダラ） |
| `tests/` | ゼロ依存 `unittest` スイート（合成バイナリによるパーサ・ビットストリーム・API・セキュリティ検証） |
| `docs/images/` | README 用プレビュー画像 |
| `CONTRIBUTING.md` | 個人改造・Fork 向け開発メモ |
| `THIRD_PARTY_NOTICES.md` | 仕様参照・スクリーンショット出典・商標表記 |

### テスト実行

```bash
python -m unittest discover -s tests -v
```

---

## 免責事項・商標・出典（Disclaimer & Notices）

- **非公式プロジェクト**：本プロジェクトは Garmin Ltd. および国土地理院とは一切関係のない独立した非公式ツールです。"Garmin" および "fēnix" は Garmin Ltd. またはその子会社の登録商標です。
- **非暗号化ファイル専用**：本ツールは `mkgmap` 等で作成された**非暗号化・非ロック（unlocked）の `.img` ファイルのみ**を対象としています。DRM・ロック・暗号化の解除（アンロック）機能は一切含まず、ロックされたサブファイルは読み込みを拒否します。
- **クリーンルーム実装＆データ非同梱**：パーサは公開フォーマット解説書（Herbert Oppmann, *Garmin Image (IMG) Subfiles File Format* 等）に基づきゼロから独自実装しています。本リポジトリにはメーカー製コード、地図データ（`.img`）、スタイルファイル（`.typ`）は一切含まれていません。
- **ナビゲーション用途での免責**：本ツールは地図制作・デバッグ用の簡易プレビューを目的としています。描画の正確性・完全性は保証されず、実際の登山・航行・ナビゲーション等の安全判断には使用しないでください。
- 詳細は [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) を参照してください。

---

## ライセンス

[MIT License](LICENSE)
