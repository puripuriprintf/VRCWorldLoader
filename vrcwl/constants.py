"""アプリ全体で使う定数。"""

APP_NAME = "VRC World Loader"
APP_VERSION = "1.2.1"  # 配布するEXEのバージョン（build.py が埋め込む）
DATA_FOLDER_NAME = "VRCWorldLoader"
APP_USER_MODEL_ID = "VRCWorldLoader.App"

DEFAULT_GAME_EXE = r"C:\Program Files (x86)\Steam\steamapps\common\VRChat\VRChat.exe"
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
VRC_SEARCH_API = "https://search.vrcwwt.com/api"
VRC_SEARCH_HOME = "https://search.vrcwwt.com/"
VRC_SEARCH_USER_AGENT = "VRCWorldLoader/1.0 (+mailto:wagyupu@pngk.uk)"
GITHUB_RELEASES_URL = "https://github.com/puripuriprintf/VRCWorldLoader/releases"
GITHUB_LATEST_API = "https://api.github.com/repos/puripuriprintf/VRCWorldLoader/releases/latest"
# 「今すぐ確認」の待ち時間（秒）。前に確かめてからこの間は GitHub に問い合わせない
# （ログインしない問い合わせは 1 時間に 60 回まで。連打で弾かれないように）
UPDATE_CHECK_COOLDOWN = 60
API_MIN_INTERVAL = 12.5  # VRC Search API: max 5 requests/minute
API_MISS_RETRY_SECONDS = 7 * 24 * 60 * 60  # 見つからなかったワールドは 7 日間探し直さない
CUSTOM_THUMB_MAX = 640  # 設定したサムネイルの保存幅（高さは 16:9 で 360）

# ---- 保存ファイル名 -------------------------------------------------
SETTINGS_NAME = "VRCWorldLoader_settings.json"
SETTINGS_FORMAT = 2  # 設定ファイルの形式（1.2.0 から 2。1.1.0 までは番号なし）
SETTINGS_BACKUP_NAME = "VRCWorldLoader_settings.v1-backup.json"  # 乗り換え前の設定
CACHE_NAME = "thumbnail_cache"

# ---- UIの大きさ（ボタン・文字・余白に掛ける倍率） ---------------------
UI_SIZE_ORDER = ["standard", "large", "xlarge"]
UI_SIZES = {"standard": 1.0, "large": 1.3, "xlarge": 1.6}
POPUP_KEY = "#fe01fd"  # ポップアップの角を透過させるための色（Windows）
FONT = "Yu Gothic UI"

# ---- VRChat 解像度（レジストリ / Unity PlayerPrefs） -------------------
VRC_REG_PATH = r"Software\VRChat\VRChat"
RES_MODES = ["vr", "desktop"]
FULLSCREEN_ON_VALUE = 1    # Unity FullScreenWindow（ボーダーレス全画面）
FULLSCREEN_OFF_VALUE = 3   # Unity Windowed
RESOLUTION_PRESETS = [
    ("Minimal", 176, 72), ("144p", 256, 144), ("240p", 426, 240),
    ("360p", 640, 360), ("480p", 854, 480), ("540p", 960, 540),
    ("720p", 1280, 720), ("1080p", 1920, 1080), ("1440p", 2560, 1440),
    ("2160p", 3840, 2160),
]

# ---- 設定パネルのタブ -------------------------------------------------
SETTINGS_TABS = ["general", "resolution", "appearance"]

# ---- 表示・並び替え定義 -------------------------------------------
# Ctrl+スクロールで 大 → 中 → 小 → 一覧 → 詳細 と切り替わる
VIEW_LEVELS = ["large", "medium", "small", "list", "details"]
ICON_CONFIG = {
    "large": dict(tw=260, th=146, font=10, btn=10, bpad=8, lines=2),
    "medium": dict(tw=200, th=112, font=9, btn=9, bpad=6, lines=2),
    "small": dict(tw=150, th=84, font=8, btn=8, bpad=4, lines=1),
}
SORT_KEYS = ["name", "added", "modified", "size", "launched"]
