"""新しいバージョンのお知らせ：GitHub の最新リリースと、今のバージョンを比べる。"""

import json
import re
import threading
import urllib.error
import urllib.request

from .constants import APP_VERSION, GITHUB_LATEST_API, GITHUB_RELEASES_URL

RELEASE_PAGE_PREFIX = GITHUB_RELEASES_URL + "/"


def parse_version(text):
    """"v1.2.3" や "1.2" を (1, 2, 3) / (1, 2, 0) にする。読めなければ None。"""
    if not isinstance(text, str):
        return None
    match = re.fullmatch(r"\s*[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?\s*", text)
    if not match:
        return None
    return tuple(int(n or 0) for n in match.groups())


def is_newer(latest, current=APP_VERSION):
    a, b = parse_version(latest), parse_version(current)
    return a is not None and b is not None and a > b


def fetch_latest(timeout=10):
    """最新リリースの (バージョン, ページの URL)。取れなければ None（例外は出さない）。
    下書き・プレリリースは GitHub の API が最初から含めない。"""
    req = urllib.request.Request(GITHUB_LATEST_API, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"VRCWorldLoader/{APP_VERSION}",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    tag = data.get("tag_name")
    if parse_version(tag) is None:
        return None
    version = ".".join(str(n) for n in parse_version(tag))
    url = data.get("html_url")
    # 開くのはこのアプリのリリースのページだけ（応答に別の URL が入っていても開かない）
    if not isinstance(url, str) or not url.startswith(RELEASE_PAGE_PREFIX):
        url = GITHUB_RELEASES_URL + "/latest"
    return version, url


def check_in_background(on_newer, post):
    """裏のスレッドで確かめ、新しい版があれば post(lambda: on_newer(版, URL)) を呼ぶ。
    post は画面のスレッドで実行させるための関数（root.after など）。"""
    def run():
        latest = fetch_latest()
        if latest is not None and is_newer(latest[0]):
            post(lambda: on_newer(*latest))

    thread = threading.Thread(target=run, name="update-check", daemon=True)
    thread.start()
    return thread
