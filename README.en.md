# VRC World Loader

[日本語](README.md) | **English**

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
| `README.md` | Japanese README |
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
