# Customization & Development Guide (`gsi-garmin-map-viewer`)

本プロジェクトは個人の趣味・開発支援ツールとして制作・公開しているため、Issue / Pull Request の個別対応やマージ管理は基本的に行っておりません。
**MIT ライセンスの範囲で自由に Fork・改造・機能拡張する際の開発メモ**としてご活用ください。

---

## 開発環境のセットアップ

Python 3.10+ があれば外部パッケージのインストールは一切不要です：

```bash
git clone https://github.com/my-devpj/gsi-garmin-map-viewer.git
cd gsi-garmin-map-viewer

# 単体テスト（実 .img ファイル不要・合成バイナリで全パーサ＆APIを検証）
python -m unittest discover -s tests -v

# ビューワ起動（任意の .img フォルダを指定）
python server.py --dir /path/to/img_folder
```

---

## 設計上のポリシー

1. **完全ゼロ依存を維持する**：Python 標準ライブラリのみ + Vanilla HTML5 Canvas / CSS / ES6 JavaScript（`pip install` や Node.js ビルド手順を増やさない）。
2. **非暗号化ファイル専用**：ロック／暗号化サブファイル（TRE header `0x0D != 0`）はエラーとして拒否し、アンロックや DRM 回避機能は実装しない。
3. **実機挙動の忠実な再現**：
   - RGN Section 2/3（拡張ポリゴン・拡張ポリライン）の先頭 1bit ヘッダ、および `same_sign`（継続なし）/ `var_sign`（`sign_bit` 継続）のビットストリーム仕様を維持する。
   - 複数 `draw-priority` 層（4〜6 層等）はグローバル 4 パス（全層ポリゴン → 全層ポリライン → 全層 POI アイコン → 衝突回避ラベル）で描画する。
   - `Fenix 8` AMOLED の HiDPI 比率（Vector 2.0× / Bitmap 1.0×）および Web 地図向けのスリム比率（Vector 1.0× / Bitmap 0.5×）の切替を維持する。
4. **ローカル安全性**：デフォルトバインドは `127.0.0.1` とし、`/api/map/*` は起動時に登録されたディレクトリ／ファイルおよび `/api/upload` 済みファイルのみ参照許可する。
