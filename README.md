# VRC World Loader

**日本語** | [English](README.en.md)

ローカルにある VRChat のワールドファイル（`.vrcw`）を一覧表示して、ワンクリックで VRChat で開くための Windows 向けアプリです。

![アイコン表示（大）・ライト](docs/images/01_light_large.png)

## できること

- 指定したフォルダー（サブフォルダー含む）の `.vrcw` を一覧表示。再読み込みボタン（または F5）で読み込み直し
- 検索：ワールド名とメモで絞り込み（空白で区切ると、すべての語を含むものだけ。全角・半角や大文字・小文字は区別しない）
- 表示の切り替え：アイコン（大・中・小）／一覧／詳細（Ctrl+ホイールでも切り替え）
- 並び替え：名前・追加日・更新日・サイズ・最終起動。お気に入りは常に上に表示
- サムネイル：ワールドと同じ名前の画像、右クリックで設定した画像、[VRC Search](https://search.vrcwwt.com/) で見つかった公開ワールドの画像（名前が完全に一致したものだけ。見つからなかったワールドは 7 日間探し直しません。右クリックの「サムネイルを取り直す」ですぐに探し直せます）
- 右クリックの「エクスプローラーで表示」で、ワールドファイルの場所を開く
- メモ：右クリックでワールドごとにメモを書けます。ワールド名の下に1行で表示し、長いメモは「…」で省略してマウスを乗せると全文を表示
- 起動モード（VR／デスクトップ）とプロファイル（0〜5）を選んで起動
- 起動時の解像度・フルスクリーン・モニター・ウィンドウ位置の指定（起動直前にレジストリへ書き込み）
- 起動引数の追加、テーマ（8種類）、UIの大きさ、表示言語（日本語・English・한국어）

### キーボード操作

| キー | 動作 |
|---|---|
| ← → ↑ ↓ / Home / End / PageUp / PageDown | ワールドを選ぶ |
| Enter | 選んだワールドを起動 |
| Ctrl+F | 検索欄へ（検索欄で ↓ か Enter を押すと結果へ移る） |
| Esc（検索欄で） | 検索をクリア |
| F5 | 再読み込み |
| アプリケーションキー / Shift+F10 | 選んだワールドの右クリックメニュー |

## スクリーンショット

画像はすべて架空のワールドで撮ったものです。

| | |
|---|---|
| ![アイコン表示（中）・ダーク・パープル](docs/images/02_dark_purple_medium.png) | ![アイコン表示（小）・ダーク・オーシャン](docs/images/03_dark_ocean_small.png) |
| アイコン表示（中）・ダーク・パープル | アイコン表示（小）・ダーク・オーシャン |
| ![一覧表示・ライト・ウォーム](docs/images/04_light_warm_list.png) | ![詳細表示・ダーク・マテリアルブルー](docs/images/05_dark_details.png) |
| 一覧表示・ライト・ウォーム | 詳細表示・ダーク・マテリアルブルー |
| ![設定（一般）](docs/images/06_settings_general.png) | ![設定（外観）・ダーク・フォレスト](docs/images/07_settings_appearance.png) |
| 設定（一般）。右からパネルが出ます | 設定（外観）。テーマは8種類 |
| ![英語表示と並び替えメニュー](docs/images/08_english_sort.png) | |
| 英語表示（ライト・ミント）と並び替えメニュー | |

画像は `python tools/make_screenshots.py` で作り直せます（撮影中はウィンドウの上に何も重ねないでください）。

## ダウンロード

[Releases](https://github.com/puripuriprintf/VRCWorldLoader/releases) から最新版をダウンロードできます。Python のインストールは不要です。

| ファイル | 使い方 |
|---|---|
| `VRCWorldLoader-<バージョン>.zip`（おすすめ） | 展開して、中の `VRCWorldLoader.exe` を実行します。フォルダーごと必要です。ウイルス対策ソフトに誤検知されにくい形式です |
| `VRCWorldLoader-<バージョン>.exe` | 1ファイルだけで動きます。起動のたびに中身を展開するため、起動に数秒かかります |

## 必要なもの（ソースから動かす場合）

- Windows
- Python 3.10 以降（tkinter を含むもの）
- [Pillow](https://pypi.org/project/Pillow/)（サムネイルの表示に使用。無くても詳細表示は使えます）

## 起動方法

```
pip install -r requirements.txt
python VRCWorldLoader.py
```

初回は右上の設定ボタン（⚙）から、ワールドファイルを探すフォルダーと `VRChat.exe` の場所を設定してください。

## 配布用ファイルの作り方

```
python build.py
```

`dist` フォルダーに次の2つができます。どちらも Python のないPCで動きます。

| ファイル | 内容 |
|---|---|
| `VRCWorldLoader-<バージョン>.zip` | 展開したフォルダーの中の `VRCWorldLoader.exe` を実行します（フォルダーごと必要です）。ウイルス対策ソフトに誤検知されにくい、おすすめの形式です |
| `VRCWorldLoader-<バージョン>.exe` | 1ファイルだけで動きます。手軽ですが、誤検知されやすく、起動も少し遅くなります |

- 片方だけ作るときは `python build.py zip` または `python build.py exe`
- バージョンは `vrcwl/constants.py` の `APP_VERSION` で変えられます（EXEのプロパティとファイル名に使われます）
- 誤検知を減らすため、EXEの起動部分（PyInstaller の bootloader）を自分のPCでソースから作り直しています。初回だけ `build\venv` にビルド用の環境を作るので数分かかります。Visual Studio の「C++ によるデスクトップ開発」が必要です
- コンパイラーが無いときは `pip install pyinstaller` のあと `python build.py --stock` で、作り直さずにビルドできます（誤検知されやすくなります）
- ほかにも、UPX 圧縮は使わず、バージョン情報を埋め込んでいます

## テスト

```
python tests/full_check.py
python tests/memo_thumbnail_check.py
python tests/search_keys_check.py
```

実際にアプリの画面を開いて操作するテストです（自分の設定や VRChat には触れません）。実行中はウィンドウの上に何も重ねないでください。

ウィンドウはメインのモニターに出ます。ほかのモニターに出すときは、環境変数 `VRCWL_TEST_MONITOR` に Windows の表示番号（`\\.\DISPLAY2` なら `2`）を入れます。スクリーンショットの撮影（`tools/make_screenshots.py`）も同じです。

```
$env:VRCWL_TEST_MONITOR = "2"   # PowerShell
set VRCWL_TEST_MONITOR=2        # コマンドプロンプト
```

## 設定の保存場所

設定とサムネイルのキャッシュは `ドキュメント\VRCWorldLoader` に保存されます（書き込めない場合はアプリと同じフォルダー）。

## ファイル構成

| ファイル | 内容 |
|---|---|
| `VRCWorldLoader.py` | 起動用スクリプト |
| `README.en.md` | 英語版の README |
| `tools/make_screenshots.py` | README のスクリーンショットを作るスクリプト |
| `tests/` | テスト（`monitor.py` はテストのウィンドウを出すモニターの指定） |
| `docs/images/` | スクリーンショット（`en/` は英語版 README 用） |
| `build.py` | 配布用のZIPとEXEを作るスクリプト |
| `vrcwl/app.py` | メイン画面（全体の組み立てと各機能のつなぎ） |
| `vrcwl/settings.py` | 設定の読み込み・保存 |
| `vrcwl/paths.py` | 保存場所の決定 |
| `vrcwl/library.py` | ワールドファイルの検索と並び替え |
| `vrcwl/thumbnails.py` | サムネイルの検索・キャッシュ |
| `vrcwl/vrchat.py` | VRChat の起動と解像度の書き込み |
| `vrcwl/i18n.py`, `strings.py` | 多言語の文字列 |
| `vrcwl/themes.py`, `icons.py`, `constants.py` | テーマ・アイコン・定数 |
| `vrcwl/ui/` | 画面の部品（角丸ウィジェット、候補一覧、設定パネル、ワールド表示、メモの入力画面、吹き出し） |
