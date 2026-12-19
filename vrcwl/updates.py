"""新しいバージョンのお知らせ：GitHub の最新リリースと、今のバージョンを比べる。"""

import json
import re
import threading
import urllib.error
import urllib.request
from collections import namedtuple

from .constants import APP_VERSION, GITHUB_LATEST_API, GITHUB_RELEASES_URL

RELEASE_PAGE_PREFIX = GITHUB_RELEASES_URL + "/"
ASSET_URL_PREFIX = GITHUB_RELEASES_URL + "/download/"  # 添付ファイルはこのアプリのリリースのものだけ使う

# version：「1.2.0」、url：リリースのページ、assets：{ファイル名: Asset}
Release = namedtuple("Release", "version url assets")
# 添付ファイル。sha256 は GitHub が出すハッシュ（16 進の小文字。無ければ None）
Asset = namedtuple("Asset", "name url size sha256")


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


def parse_assets(items):
    """API の assets を {ファイル名: Asset} にする。このアプリのリリース以外の URL は捨てる。"""
    assets = {}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        name, url, size = item.get("name"), item.get("browser_download_url"), item.get("size")
        if not (isinstance(name, str) and isinstance(url, str) and url.startswith(ASSET_URL_PREFIX)
                and isinstance(size, int) and not isinstance(size, bool) and size > 0):
            continue
        digest = item.get("digest")
        sha256 = None
        if isinstance(digest, str):
            match = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", digest.strip())
            if match:
                sha256 = match.group(1).lower()
        assets[name] = Asset(name, url, size, sha256)
    return assets


def fetch_latest(timeout=10):
    """最新リリースの (バージョン, ページの URL)。取れなければ None（例外は出さない）。"""
    release = fetch_release(timeout)
    return None if release is None else (release.version, release.url)


def fetch_release(timeout=10):
    """最新リリース（Release）。取れなければ None（例外は出さない）。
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
    return Release(version, url, parse_assets(data.get("assets")))


def check_in_background(on_newer, post, on_done=None):
    """裏のスレッドで確かめ、新しい版があれば post(lambda: on_newer(Release)) を呼ぶ。
    on_done を渡すと、新しい版が無かったとき・確かめられなかったときに post(lambda: on_done(ok)) を呼ぶ
    （ok は確かめられたか）。post は画面のスレッドで実行させるための関数（root.after など）。"""
    def run():
        release = fetch_release()
        if release is not None and is_newer(release.version):
            post(lambda: on_newer(release))
        elif on_done is not None:
            post(lambda: on_done(release is not None))

    thread = threading.Thread(target=run, name="update-check", daemon=True)
    thread.start()
    return thread
