# GSI Garmin Map Viewer (`gsi-garmin-map-viewer`)

`mkgmap` 等で生成した非暗号化 Garmin `.img`（複数 `draw-priority` レイヤーの TRE/RGN/LBL＋内蔵 TYP＋CP932 / UTF-8 日本語ラベル）を、実機へ USB 転送せずに PC のブラウザ上で高速プレビュー＆デバッグできる**ゼロ依存 Python 3 + HTML5 Canvas** ビューワです。

姉妹プロジェクト **`gsi-garmin-map`**（地理院地図 Vector → Garmin `.img` コンパイラ）の開発・見た目確認用途を主眼に設計していますが、一般的な非暗号化 `mkgmap` 生成 `.img` にもそのまま利用できます。

> **English Summary**: A zero-dependency Python 3 + HTML5 Canvas local web viewer for inspecting unencrypted Garmin `.img` files (e.g. `mkgmap`-generated multi-layer `gmapsupp.img` with embedded TYP styles and CP932/UTF-8 Japanese labels). Features a GSI-style rectangular Web Map view, a Garmin Fenix 8 (454×454 circular AMOLED) simulator, synchronized split-screen comparison, Day/Night theme switching, Fenix 8 HiDPI line-width scaling, and a DevTools-style feature/TYP inspector.

---

## 主な特徴

- **完全ゼロ依存**：Python 3 標準ライブラリのみ + Vanilla HTML5 Canvas / CSS / ES6 JavaScript（`pip install`・Node.js 不要、Windows / macOS / Linux 対応）
- **3つの表示モード（`1` / `2` / `3` キーで即切替）**：
  - **🗺 Web地図（デフォルト）**：地理院地図 Web 版ライクな広い四角い地図ボックス表示。上部バーを隠して純粋な全画面地図にできる **`⛶ 地図のみ`**（`F` キー）対応
  - **⌚ Fenix 8**：454×454 px 円形 AMOLED＋チタンベゼル＋操作可能な側面 5 ボタン（`LIGHT` / `UP +` / `DN −` / `START` / `BACK`）＋実機サイズ感を確認できる **`実寸風` / `0.75×` / `1:1` / `1.25×`** 切替
  - **◫ 2画面**：左に広い Web 地図、右に Fenix 8 円形 AMOLED を並べてリアルタイム同期パン＆ズーム
- **実機準拠のマルチレイヤー合成＆描画**：
  - 任意の複数層 `draw-priority`（例：P26〜P31 の 4〜6 層透過オーバーレイ）を自動検出し、Garmin 実機準拠の **グローバル描画パス（全層ポリゴン → 全層ポリライン［同層内2パス道路枠線・橋のオープンエンド `butt` 描画］→ 全層 POI アイコン → 衝突回避付きラベル）** で合成
  - **線幅スケール（Fenix 8 DPI 補正）**：`Auto`（Web地図: Bitmap 0.5× / Fenix 8: Vector 2.0×）、`Fenix 2×`、`Bmp 0.5×`、`Raw 1:1` をワンクリック切替
  - **Day / AMOLED Night 切替（`D` キー）**：内蔵 TYP の Day/Night カラー・ビットマップパターン・夜間 POI アイコンに完全追従
- **Chrome ライク UI ＆ 開発者向けインスペクタ**：
  - マルチタブで複数の `.img` を同時比較、オムニバーでの地名検索（CP932 / UTF-8）＆座標ジャンプ、ディスク変更検知付き再読み込み（`R` キー）、ローカル `.img` のドラッグ＆ドロップ読み込み対応
  - 右側 DevTools 風パネル：**Draw-Priority レイヤー個別 ON/OFF**、**TRE ズームレベル (`bits`) 手動ロック**、**地図クリックでの地物インスペクト**、**内蔵 TYP スタイル一覧＆強調表示**、**TRE Subdivision グリッド表示（`G` キー）**

---

## 必要環境

- **Python 3.10+**（標準ライブラリのみ）
- モダン Web ブラウザ（Chrome / Edge / Firefox / Safari 等）

---

## 起動方法

```bash
# 1. カレントディレクトリ（および ./output/img, ../gsi-garmin-map/output/img があれば自動検出）をスキャンして起動
python server.py

# 2. 任意の .img フォルダやファイルを指定して起動
python server.py --dir /path/to/img_folder
python server.py /path/to/map.img

# 3. 環境変数でデフォルトフォルダを指定して起動
GARMIN_IMG_DIR=/path/to/img_folder python server.py

# 4. ポート変更・ブラウザ自動起動を抑止
python server.py --port 8765 --no-browser
```

起動後、ブラウザで `http://127.0.0.1:8765/` が自動的に開きます。ディレクトリに `.img` が無い状態でも、画面上へ `.img` ファイルをドラッグ＆ドロップ（または「📂 開く」ボタン）すれば即座にプレビューできます。

---

## キーボードショートカット

| キー | 動作 |
|---|---|
| `1` / `2` / `3` | 表示モード切替（`1`: Web地図 / `2`: Fenix 8 / `3`: 2画面） |
| `F` | `⛶ 地図のみ`（全画面の四角い地図ボックス表示）ON/OFF |
| `D` | Day / Night AMOLED テーマ切替 |
| `R` | 現在タブの `.img` をディスクから再読み込み |
| `G` | TRE Subdivision 分割グリッド表示 ON/OFF |
| `I` | 右インスペクタパネル開閉 |
| `+` / `-` | ズームイン / ズームアウト |
| `0` | 地図全体を表示 |
| 矢印キー | 地図のパン移動 |

---

## 対応フォーマットと技術構成

```text
gsi-garmin-map-viewer/
├── server.py             # ゼロ依存 ThreadingHTTPServer + REST API (gzip / mtimeキャッシュ / 検索)
├── img_parser/
│   ├── container.py      # IMG FAT コンテナ展開・MPS 解析・GMP オフセット抽出
│   ├── tre_rgn.py        # TRE (Section 1/2/7) + RGN (標準 Sec 1 / 拡張 Sec 2-4) + ビットストリーム差分デコーダ
│   ├── lbl.py            # LBL デコーダ (CP932 / UTF-8 65001 / CP1252 / 6-bit, Sec 6 POI プロパティ対応)
│   └── typ.py            # TYP パーサ (Sec 1-7: BGR, 4-bit alpha POI, 32x32/32xH パターン, 描画順, 純Python PNG生成)
└── static/
    ├── index.html        # Web地図 / Fenix 8 / 2画面 + Chrome ライクシェル + インスペクタ
    ├── style.css         # スタイル定義
    └── app.js            # HTML5 Canvas レンダラ
```

---

## 仕様参照・謝辞

- 本ツールのバイナリパーサは、公開フォーマット解説書 **Herbert Oppmann, *Garmin Image (IMG) Subfiles File Format*** 等の公開仕様に基づきゼロから独自実装（クリーンルーム実装）しています。

---

## 免責事項・商標について（Disclaimer & Trademarks）

- **非公式プロジェクト**：本プロジェクトは Garmin Ltd. およびその関連会社とは一切関係のない独立した非公式ツールです。"Garmin" および "fēnix" は Garmin Ltd. またはその子会社の登録商標です。
- **非暗号化ファイル専用**：本ツールは `mkgmap` 等で作成された**非暗号化・非ロック（unlocked）の `.img` ファイルのみ**を対象としています。DRM・ロック・暗号化の解除（アンロック）機能は一切含まず、ロックされたサブファイルは読み込みを拒否します。
- **データ非同梱**：本リポジトリにはメーカー製コード、地図データ（`.img`）、スタイルファイル（`.typ`）は一切含まれていません。
- **ナビゲーション用途での免責**：本ツールは地図制作・デバッグ用の簡易プレビューを目的としています。描画の正確性・完全性は保証されず、実際の登山・航行・ナビゲーション等の安全判断には使用しないでください。

---

## ライセンス

[MIT License](LICENSE)
