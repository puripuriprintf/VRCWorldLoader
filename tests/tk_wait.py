"""画面を開くテストの待ち方：決めた時間を待つ代わりに、予約された処理が終わったら進む。

pump(root, ms) は、Tk の予約（after）と描き直しの処理がすべて終わった時点で戻る。
ms は「最大でここまで待つ」上限。ずっと繰り返す処理（ドラッグ＆ドロップの受け取りの
poll など、名前が IGNORED_SUFFIXES で終わる予約）は、終わるのを待たない。

VRCWL_TEST_SLOW=1 にすると、以前と同じく毎回 ms だけ待つ（早く進めると失敗するときの確認用）。
speed_up_app() は、吹き出しが出るまでの待ち時間など、アプリの決まった待ち時間を短くする。
"""
import os
import time

IGNORED_SUFFIXES = ("poll",)  # 待たない予約（コマンド名の終わり）
QUIET_ROUNDS = 2              # 予約が無い状態が何回続いたら終わりとみなすか
SLOW = os.environ.get("VRCWL_TEST_SLOW") == "1"
TOOLTIP_DELAY_MS = 60         # テストの間の吹き出しの待ち時間（アプリでは 450）


def pending_work(root):
    """待つべき予約が残っているか。"""
    try:
        ids = root.tk.splitlist(root.tk.call("after", "info"))
    except Exception:
        return False
    for after_id in ids:
        try:
            script = root.tk.splitlist(root.tk.call("after", "info", after_id))[0]
        except Exception:
            continue
        if not str(script).endswith(IGNORED_SUFFIXES):
            return True
    return False


def pump(root, ms=300):
    """予約された処理がすべて終わるまで（最大 ms ミリ秒）Tk を動かす。"""
    end = time.time() + ms / 1000
    quiet = 0
    while time.time() < end:
        root.update()
        time.sleep(0.01)
        if SLOW:
            continue
        quiet = quiet + 1 if not pending_work(root) else 0
        if quiet >= QUIET_ROUNDS:
            root.update()
            return


def wait_until(root, condition, ms=2000):
    """condition() が真になるまで（最大 ms ミリ秒）Tk を動かす。なったら True。
    繰り返す処理（poll）が拾うもの（ウィンドウに送ったドロップなど）を待つときに使う。"""
    end = time.time() + ms / 1000
    while time.time() < end:
        root.update()
        if condition():
            return True
        time.sleep(0.01)
    return bool(condition())


def speed_up_app():
    """テストの間だけ、アプリの決まった待ち時間を短くする（確かめる中身は変わらない）。"""
    from vrcwl.ui.tooltip import Tooltip
    Tooltip.DELAY_MS = TOOLTIP_DELAY_MS
