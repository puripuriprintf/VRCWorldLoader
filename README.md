# VRC World Loader

ローカルにある VRChat のワールドファイル（`.vrcw`）を一覧表示して、ワンクリックで VRChat で開くための Windows 向けアプリです。

## できること

- 指定したフォルダー（サブフォルダー含む）の `.vrcw` を一覧表示
- 表示の切り替え：アイコン（大・中・小）／一覧／詳細（Ctrl+ホイールでも切り替え）
- 並び替え：名前・追加日・更新日・サイズ・最終起動。お気に入りは常に上に表示
- サムネイル：ワールドと同じ名前の画像、右クリックで設定した画像、[VRC Search](https://search.vrcwwt.com/) で見つかった公開ワールドの画像
- 起動モード（VR／デスクトップ）とプロファイル（0〜5）を選んで起動
- 起動時の解像度・フルスクリーン・モニター・ウィンドウ位置の指定（起動直前にレジストリへ書き込み）
- 起動引数の追加、テーマ（8種類）、UIの大きさ、表示言語（日本語・English・한국어）

## 必要なもの

- Windows
- Python 3.10 以降（tkinter を含むもの）
- [Pillow](https://pypi.org/project/Pillow/)（サムネイルの表示に使用。無くても詳細表示は使えます）

## 起動方法

```
pip install -r requirements.txt
python VRCWorldLoader.py
```

初回は右上の設定ボタン（⚙）から、ワールドファイルを探すフォルダーと `VRChat.exe` の場所を設定してください。

## 配布用ZIPの作り方

```
pip install pyinstaller
python build.py
```

`dist\VRCWorldLoader-<バージョン>.zip` ができます。展開したフォルダーの中の `VRCWorldLoader.exe` を実行すれば、Python のないPCでも動きます（フォルダーごと必要です）。

- バージョンは `vrcwl/constants.py` の `APP_VERSION` で変えられます（EXEのプロパティとZIPの名前に使われます）
- ウイルス対策ソフトの誤検知を減らすため、1ファイル型のEXEや UPX 圧縮は使わず、バージョン情報を埋め込んでいます

## 設定の保存場所

設定とサムネイルのキャッシュは `ドキュメント\VRCWorldLoader` に保存されます（書き込めない場合はアプリと同じフォルダー）。

## ファイル構成

| ファイル | 内容 |
|---|---|
| `VRCWorldLoader.py` | 起動用スクリプト |
| `build.py` | 配布用ZIPを作るスクリプト |
| `vrcwl/app.py` | メイン画面（全体の組み立てと各機能のつなぎ） |
| `vrcwl/settings.py` | 設定の読み込み・保存 |
| `vrcwl/paths.py` | 保存場所の決定 |
| `vrcwl/library.py` | ワールドファイルの検索と並び替え |
| `vrcwl/thumbnails.py` | サムネイルの検索・キャッシュ |
| `vrcwl/vrchat.py` | VRChat の起動と解像度の書き込み |
| `vrcwl/i18n.py`, `strings.py` | 多言語の文字列 |
| `vrcwl/themes.py`, `icons.py`, `constants.py` | テーマ・アイコン・定数 |
| `vrcwl/ui/` | 画面の部品（角丸ウィジェット、候補一覧、設定パネル、ワールド表示） |
