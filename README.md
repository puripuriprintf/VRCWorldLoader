# VRC World Loader

<details open>
<summary><b>日本語</b></summary>

ローカルにある VRChat のワールドファイル（`.vrcw`）を一覧表示して、ワンクリックで VRChat で開くための Windows 向けアプリです。

![アイコン表示（大）・ライト](docs/images/01_light_large.png)

## できること

- 登録したフォルダー（いくつでも。サブフォルダー含む）の `.vrcw` を一覧表示。再読み込みボタン（または F5）で読み込み直し
- ドラッグ＆ドロップ：ワールドファイルをウィンドウにドロップするとすぐ起動、フォルダーをドロップすると検索フォルダーに追加。ドラッグ中は、落とすと何が起きるか（起動・追加・ドロップできない）をウィンドウに表示します
- ワールドファイルを移動したり名前を変えたりしても、お気に入り・メモ・最終起動日時・設定したサムネイルが付いていきます（ファイルの中身とワールド ID で見分けます）
- 検索：ワールド名とメモで絞り込み（空白で区切ると、すべての語を含むものだけ。全角・半角や大文字・小文字は区別しない）
- 表示の切り替え：アイコン（大・中・小）／一覧／詳細（Ctrl+ホイールでも切り替え）
- 並び替え：名前・追加日・更新日・サイズ・最終起動。お気に入りは常に上に表示
- サムネイル：ワールドと同じ名前の画像、右クリックで設定した画像、[VRC Search](https://search.vrcwwt.com/) で見つかった公開ワールドの画像（名前が完全に一致したものだけ。見つからなかったワールドは 7 日間探し直しません。右クリックの「サムネイルを取り直す」ですぐに探し直せます）
- 右クリックの「エクスプローラーで表示」で、ワールドファイルの場所を開く
- メモ：右クリックでワールドごとにメモを書けます。ワールド名の下に1行で表示し、長いメモは「…」で省略してマウスを乗せると全文を表示
- 起動モード（VR／デスクトップ）とプロファイル（0〜5）を選んで起動
- 起動時の解像度・フルスクリーン・モニター・ウィンドウ位置の指定（起動直前にレジストリへ書き込み）
- 起動引数の追加、テーマ（8種類）、UIの大きさ、表示言語（日本語・English・한국어）
- 更新のお知らせと自動更新：起動したときに新しいバージョンがあれば、画面の右下に表示。クリックすると設定が開き、「更新して再起動」で新しいバージョンをダウンロードして入れ替えます（配布している EXE・ZIP のとき。ダウンロードしたファイルは GitHub のハッシュで確かめます。お知らせは設定で止められます）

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

初回は右上の設定ボタン（⚙）から、ワールドファイルを探すフォルダーと `VRChat.exe` の場所を設定してください（フォルダーはウィンドウにドロップしても追加できます）。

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

テストは `tests/run.py` から回します。自分の設定や VRChat には触れず、ネットワークにも出ません。

```
python tests/run.py                  画面を出さないテストだけ（2 秒ほど）
python tests/run.py memo launch      上に加えて、選んだ機能の画面のテスト
python tests/run.py --changed        上に加えて、まだコミットしていない変更に関係する機能
python tests/run.py --all            すべて（1 分半ほど）
python tests/run.py --list           機能の一覧と、どのファイルがどの機能か
```

テストは 3 種類に分かれています。

| 場所 | 種類 | 中身 |
|---|---|---|
| `tests/unit/` | 単体テスト | ファイルも画面も使わない処理（検索の判定・起動引数・文言・テーマ・更新の確認） |
| `tests/integration/` | 結合テスト | 一時フォルダー・テスト用のレジストリ・ドラッグ＆ドロップの COM を使う処理（設定・記録・サムネイルなど）。画面は出さない |
| `tests/system/` | 総合テスト | 実際にアプリを起動して操作する。1 ファイルが 1 つの機能で、`python tests/system/memo.py` のように単独でも動く |

画面を出さないテストは速いので、いつも全部回ります。画面のテストは機能で選びます。機能とファイルの対応は `tests/run.py` の `FEATURES` にまとめています。

画面を開くテストの実行中は、ウィンドウの上に何も重ねず、マウスも動かさないでください。

画面を開くテストは、アプリが予約した処理（アニメーションなど）が終わった時点で次へ進みます。また、テストの間だけ吹き出しが出るまでの待ち時間を短くしています。早く進めたせいで失敗していないか確かめるときは、環境変数 `VRCWL_TEST_SLOW=1` を付けると、決まった時間を毎回待つ以前の待ち方で動きます。

ウィンドウはメインのモニターに出ます。ほかのモニターに出すときは、環境変数 `VRCWL_TEST_MONITOR` に Windows の表示番号（`\\.\DISPLAY2` なら `2`）を入れます。スクリーンショットの撮影（`tools/make_screenshots.py`）も同じです。

```
$env:VRCWL_TEST_MONITOR = "2"   # PowerShell
set VRCWL_TEST_MONITOR=2        # コマンドプロンプト
```

## 設定の保存場所

設定とサムネイルのキャッシュは `ドキュメント\VRCWorldLoader` に保存されます（書き込めない場合はアプリと同じフォルダー）。

1.2.0 で設定ファイルの形式が変わりました。1.1.0 までの設定は、初めて起動したときに一度だけ新しい形式に移し、元のファイルは同じフォルダーに `VRCWorldLoader_settings.v1-backup.json` として残します。古いバージョンに戻すときは、このファイルの名前を `VRCWorldLoader_settings.json` に戻してください。

## ファイル構成

| ファイル | 内容 |
|---|---|
| `VRCWorldLoader.py` | 起動用スクリプト |
| `tools/make_screenshots.py` | README のスクリーンショットを作るスクリプト |
| `tests/run.py` | テストの入口（機能を選んで回す） |
| `tests/unit/`, `tests/integration/`, `tests/system/` | 単体・結合・総合テスト |
| `tests/monitor.py` | テストのウィンドウを出すモニターの指定 |
| `tests/tk_wait.py` | 画面を開くテストの待ち方（予約された処理が終わったら進む） |
| `docs/images/` | スクリーンショット（`en/` は README の English の部分で使う） |
| `build.py` | 配布用のZIPとEXEを作るスクリプト |
| `vrcwl/app.py` | メイン画面（全体の組み立てと各機能のつなぎ） |
| `vrcwl/settings.py` | 設定の読み込み・保存（古い形式からの乗り換えも） |
| `vrcwl/records.py` | ワールドごとの記録（お気に入り・メモ・最終起動）と、移動・名前の変更の追跡 |
| `vrcwl/updates.py` | 更新のお知らせ（GitHub の最新リリースの確認） |
| `vrcwl/selfupdate.py` | 自動更新（ダウンロード・確かめ・差し替え・起動し直し） |
| `vrcwl/paths.py` | 保存場所の決定 |
| `vrcwl/library.py` | ワールドファイルの検索と並び替え |
| `vrcwl/thumbnails.py` | サムネイルの検索・キャッシュ |
| `vrcwl/vrchat.py` | VRChat の起動と解像度の書き込み |
| `vrcwl/i18n.py`, `strings.py` | 多言語の文字列 |
| `vrcwl/themes.py`, `icons.py`, `constants.py` | テーマ・アイコン・定数 |
| `vrcwl/ui/` | 画面の部品（角丸ウィジェット、候補一覧、設定パネル、ワールド表示、メモの入力画面、吹き出し、ドラッグ＆ドロップ） |

</details>

<details>
<summary><b>English</b></summary>

A Windows app that lists the VRChat world files (`.vrcw`) on your PC and opens them in VRChat with one click.

![Large icon view, light theme](docs/images/en/01_light_large.png)

## Features

- Lists every `.vrcw` file in the folders you add (as many as you like), including subfolders. The reload button (or F5) reads them again
- Drag and drop: drop a world file onto the window to launch it right away, or drop a folder to add it to the search folders. While you drag, the window shows what will happen (launch, add, or can't drop)
- Moving or renaming a world file keeps its favorite, memo, last launched date and the thumbnail you set (the app recognizes worlds by their file contents and world ID)
- Search by world name and memo. Separate words with spaces to find worlds that contain all of them. Case and full-width/half-width characters are ignored
- Views: icons (large, medium, small), list, and details. Ctrl+scroll also switches the view
- Sorting by name, date added, date modified, size or last launched. Favorites always stay at the top
- Thumbnails from an image with the same name as the world, an image you set by right-clicking, or the public world's image found on [VRC Search](https://search.vrcwwt.com/). Only exact name matches are used. Worlds that weren't found aren't searched again for 7 days; right-click and choose "Fetch thumbnail again" to search right away
- Right-click a world and choose "Show in Explorer" to open the folder it's in
- Memos: right-click a world to add a memo. It appears on one line under the world name; long memos are shortened with "…" and shown in full when you hover over them
- Launch in VR or desktop mode, with profile 0 to 5
- Resolution, fullscreen, monitor and window position at launch (written to the registry just before VRChat starts)
- Extra launch arguments, 8 themes, UI size, and display language (English, 日本語, 한국어)
- Update notifications and automatic updates: when a new version is out, a notice appears at the bottom right when the app starts. Click it to open the settings, then choose "Update and restart" to download the new version and replace the app (for the released EXE and ZIP; the download is checked against GitHub's hash). You can turn the notice off in the settings

### Keyboard shortcuts

| Key | Action |
|---|---|
| ← → ↑ ↓ / Home / End / Page Up / Page Down | Select a world |
| Enter | Launch the selected world |
| Ctrl+F | Go to the search box (press ↓ or Enter there to move to the results) |
| Esc (in the search box) | Clear the search |
| F5 | Reload |
| Menu key / Shift+F10 | Open the right-click menu for the selected world |

## Screenshots

All screenshots use made-up worlds.

| | |
|---|---|
| ![Medium icon view, Dark · Purple](docs/images/en/02_dark_purple_medium.png) | ![Small icon view, Dark · Ocean](docs/images/en/03_dark_ocean_small.png) |
| Medium icons, Dark · Purple | Small icons, Dark · Ocean |
| ![List view, Light · Warm](docs/images/en/04_light_warm_list.png) | ![Details view, Dark · Material Blue](docs/images/en/05_dark_details.png) |
| List, Light · Warm | Details, Dark · Material Blue |
| ![Settings, General tab](docs/images/en/06_settings_general.png) | ![Settings, Appearance tab, Dark · Forest](docs/images/en/07_settings_appearance.png) |
| Settings (General). The panel slides in from the right | Settings (Appearance). 8 themes to choose from |
| ![Sort menu, Light · Mint](docs/images/en/08_english_sort.png) | |
| Sort menu, Light · Mint | |

## Download

Get the latest version from [Releases](https://github.com/puripuriprintf/VRCWorldLoader/releases). Python is not required.

| File | How to use |
|---|---|
| `VRCWorldLoader-<version>.zip` (recommended) | Extract it and run `VRCWorldLoader.exe` inside. Keep the whole folder. Antivirus software is less likely to flag it by mistake |
| `VRCWorldLoader-<version>.exe` | Runs on its own as a single file. It unpacks itself on every launch, so it takes a few seconds to start |

## Getting started

On first launch, click the settings button (⚙) at the top right. Set the folder to search for world files and the location of `VRChat.exe`. You can also add a folder by dropping it onto the window.

## Running from source

Requirements:

- Windows
- Python 3.10 or later, with tkinter
- [Pillow](https://pypi.org/project/Pillow/), used to show thumbnails. Without it, the details view still works

```
pip install -r requirements.txt
python VRCWorldLoader.py
```

## Building the release files

```
python build.py
```

This creates two files in the `dist` folder. Both run on PCs without Python.

| File | Contents |
|---|---|
| `VRCWorldLoader-<version>.zip` | A folder build. Run `VRCWorldLoader.exe` in the extracted folder. Less likely to be flagged by antivirus software, so this is the recommended format |
| `VRCWorldLoader-<version>.exe` | A single-file build. Convenient, but more likely to be flagged and slower to start |

- To build only one of them, run `python build.py zip` or `python build.py exe`
- Set the version with `APP_VERSION` in `vrcwl/constants.py`. It is used in the EXE properties and the file names
- To reduce false positives, the EXE's startup code (the PyInstaller bootloader) is rebuilt from source on your PC. The first build creates a build environment in `build\venv`, which takes a few minutes. This needs the "Desktop development with C++" workload in Visual Studio
- Without a compiler, run `pip install pyinstaller` and then `python build.py --stock` to build with the stock bootloader. Antivirus software is more likely to flag the result
- UPX compression is not used, and version information is embedded in the EXE

To regenerate the screenshots, run `python tools/make_screenshots.py`. Don't place other windows over the app while it takes them.

## Tests

Run the tests through `tests/run.py`. They don't touch your own settings or VRChat, and don't use the network.

```
python tests/run.py                  only the tests that don't open any windows (about 2 seconds)
python tests/run.py memo launch      those, plus the window tests for the features you name
python tests/run.py --changed        those, plus the features touched by changes not yet committed
python tests/run.py --all            everything (about a minute and a half)
python tests/run.py --list           the features, and which files belong to each
```

The tests come in three kinds.

| Folder | Kind | What it covers |
|---|---|---|
| `tests/unit/` | Unit tests | Code that uses no files and no windows (search matching, launch arguments, text, themes, update checks) |
| `tests/integration/` | Integration tests | Code that uses temporary folders, a test registry key or the drag-and-drop COM interfaces (settings, world records, thumbnails and more). No windows open |
| `tests/system/` | System tests | Start the real app and operate it. Each file covers one feature and also runs on its own, for example `python tests/system/memo.py` |

The tests that don't open windows are fast, so they always all run. Window tests are chosen by feature. The mapping between features and files is the `FEATURES` table in `tests/run.py`.

While window tests run, don't place other windows over the app or move the mouse.

Window tests move on as soon as the work the app has scheduled (animations and so on) is done, and they shorten the delay before tooltips appear. To check that a failure isn't caused by moving on too early, set the environment variable `VRCWL_TEST_SLOW=1`. The tests then wait the full fixed time at every step, as they used to.

The window opens on the main monitor. To use another monitor, set the environment variable `VRCWL_TEST_MONITOR` to the Windows display number (`2` for `\\.\DISPLAY2`). This also applies to taking screenshots with `tools/make_screenshots.py`.

```
$env:VRCWL_TEST_MONITOR = "2"   # PowerShell
set VRCWL_TEST_MONITOR=2        # Command Prompt
```

## Where settings are stored

Settings and the thumbnail cache are saved in `Documents\VRCWorldLoader`. If that folder can't be written to, they are saved next to the app.

The settings file format changed in 1.2.0. Settings from 1.1.0 or earlier are converted once, the first time the app starts, and the original file is kept in the same folder as `VRCWorldLoader_settings.v1-backup.json`. To go back to an older version, rename that file to `VRCWorldLoader_settings.json`.

## Project layout

| File | Contents |
|---|---|
| `VRCWorldLoader.py` | Entry point |
| `build.py` | Builds the release ZIP and EXE |
| `tools/make_screenshots.py` | Takes the README screenshots |
| `tests/run.py` | Entry point for the tests (choose features to run) |
| `tests/unit/`, `tests/integration/`, `tests/system/` | Unit, integration and system tests |
| `tests/monitor.py` | Chooses the monitor the test window opens on |
| `tests/tk_wait.py` | How the tests that open the app wait (they move on once scheduled work is done) |
| `docs/images/` | Screenshots (`en/` holds the English ones) |
| `vrcwl/app.py` | Main window: builds the screen and connects the features |
| `vrcwl/settings.py` | Loading and saving settings, including converting the old format |
| `vrcwl/records.py` | Per-world records (favorites, memos, last launched) and tracking moved or renamed files |
| `vrcwl/updates.py` | Update notifications (checks the latest release on GitHub) |
| `vrcwl/selfupdate.py` | Automatic updates (download, check, replace and restart) |
| `vrcwl/paths.py` | Decides where data is stored |
| `vrcwl/library.py` | Finding and sorting world files |
| `vrcwl/thumbnails.py` | Finding and caching thumbnails |
| `vrcwl/vrchat.py` | Launching VRChat and writing the resolution |
| `vrcwl/i18n.py`, `strings.py` | Translated strings |
| `vrcwl/themes.py`, `icons.py`, `constants.py` | Themes, icons and constants |
| `vrcwl/ui/` | UI parts: rounded widgets, popup menu, settings panel, world views, memo editor, tooltip, drag and drop |

</details>
