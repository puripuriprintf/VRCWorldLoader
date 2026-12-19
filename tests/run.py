"""テストの入口。機能を選んで、関係する画面のテストだけを回す。

    python tests/run.py                  画面を出さないテスト（単体・結合）だけ。約 2 秒
    python tests/run.py memo launch      上に加えて、選んだ機能の画面のテスト
    python tests/run.py --changed        上に加えて、まだコミットしていない変更に関係する機能
    python tests/run.py --all            すべて（ビルドの前などに回す）
    python tests/run.py --list           機能の一覧と、ファイルとの対応
    -v を付けると、画面のテストの結果を 1 件ずつ表示する

テストの種類：
- tests/unit/         単体テスト。ファイルも画面も使わない（1 秒かからない）
- tests/integration/  結合テスト。一時フォルダー・テスト用のレジストリ・COM を使う。画面は出さない
- tests/system/       総合テスト。実際にアプリを起動して操作する。1 ファイルが 1 つの機能で、単独でも動く
                      （python tests/system/memo.py）。実行中はマウスやキーボードを触らない
画面を出さないテストはいつも全部回す（速いので）。画面のテストは機能で選ぶ。
"""
import os
import subprocess
import sys
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

# 機能 → (説明, その機能のソース, 画面のテスト（tests/system/ の中）, 画面を出さないテスト)
# 画面を出さないテストは、どの機能を選んでもすべて回る。ここでは「どこに書いてあるか」の案内
FEATURES = {
    "startup": ("起動・終了・再起動、設定の保存と 1.1.0 までの形式からの乗り換え",
                ["VRCWorldLoader.py", "vrcwl/settings.py", "vrcwl/paths.py"],
                ["startup.py"], ["integration/test_settings.py", "integration/test_paths.py"]),
    "records": ("お気に入り・メモ・最終起動の記録と、移動・名前の変更の追跡",
                ["vrcwl/records.py"],
                ["moves.py"], ["integration/test_records.py"]),
    "views": ("表示の大きさ・並び替え・お気に入り・右クリックメニュー",
              ["vrcwl/library.py", "vrcwl/ui/world_views.py", "vrcwl/ui/popup.py"],
              ["views.py"], ["integration/test_library.py"]),
    "search": ("検索・キーボード操作・再読み込み",
               ["vrcwl/utils.py"],
               ["search_keys.py"], ["unit/test_utils.py", "integration/test_world_id.py"]),
    "memo": ("メモの画面と、メモの吹き出し",
             ["vrcwl/ui/memo_dialog.py", "vrcwl/ui/tooltip.py"],
             ["memo.py", "tooltip.py"], []),
    "thumbnails": ("サムネイル（設定・隣の画像・VRC Search）",
                   ["vrcwl/thumbnails.py", "vrcwl/imaging.py"],
                   ["thumbnails.py"], ["integration/test_thumbnails.py", "integration/test_thumbnail_search.py"]),
    "launch": ("VRChat の起動と解像度の書き込み",
               ["vrcwl/vrchat.py"],
               ["launch.py"], ["unit/test_vrchat.py", "integration/test_vrchat_registry.py"]),
    "settings": ("設定パネル（検索フォルダー・一般・解像度）",
                 ["vrcwl/ui/settings_panel.py"],
                 ["settings_panel.py"], []),
    "appearance": ("テーマ・言語・UI の大きさ",
                   ["vrcwl/themes.py", "vrcwl/strings.py", "vrcwl/i18n.py", "vrcwl/icons.py"],
                   ["appearance.py"], ["unit/test_themes.py", "unit/test_strings.py"]),
    "dragdrop": ("ドラッグ＆ドロップ",
                 ["vrcwl/ui/dragdrop.py"],
                 ["dragdrop.py"], ["integration/test_dragdrop.py"]),
    "updates": ("更新のお知らせと自動更新",
                ["vrcwl/updates.py", "vrcwl/selfupdate.py"],
                ["updates.py"], ["unit/test_updates.py", "integration/test_selfupdate.py"]),
}

# どの機能にも関わる共通の部分。変わったら、まず起動と表示を回し、まとめて確かめるときは --all
SHARED = ["vrcwl/app.py", "vrcwl/constants.py", "vrcwl/ui/graphics.py", "vrcwl/ui/kit.py",
          "vrcwl/ui/widgets.py", "tests/system/harness.py", "tests/tk_wait.py", "tests/monitor.py"]
SHARED_FEATURES = ["startup", "views"]


def norm(path):
    return path.replace("\\", "/").strip()


def features_for(paths):
    """変わったファイルから、回す機能を選ぶ。戻り値は (機能のリスト, 共通の部分が変わったか, 対応の無いファイル)。"""
    chosen, shared, unknown = [], False, []
    for path in map(norm, paths):
        hit = [name for name, (_d, sources, system, headless) in FEATURES.items()
               if path in sources or path in ["tests/system/" + s for s in system]
               or path in ["tests/" + h for h in headless]]
        if path in SHARED:
            shared = True
            hit = SHARED_FEATURES
        if not hit and path.startswith(("vrcwl/", "tests/system/")) and not path.endswith("__init__.py"):
            unknown.append(path)
        chosen += [h for h in hit if h not in chosen]
    return chosen, shared, unknown


def changed_files():
    """まだコミットしていない変更（ステージ前後・新しいファイル）。"""
    out = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=REPO, capture_output=True,
                         text=True, encoding="utf-8")
    files = []
    for line in out.stdout.splitlines():
        path = line[3:]
        if " -> " in path:  # 名前の変更
            path = path.split(" -> ")[1]
        files.append(path.strip('"'))
    return files


def run_headless():
    """単体・結合テストをこのプロセスで回す。成功なら True。"""
    ok = True
    for kind in ("unit", "integration"):
        started = time.time()
        suite = unittest.defaultTestLoader.discover(os.path.join(REPO, "tests", kind), top_level_dir=REPO)
        result = unittest.TextTestRunner(verbosity=0, stream=sys.stdout).run(suite)
        good = result.wasSuccessful()
        ok &= good
        print(f"[{kind}] {result.testsRun} 件 {'OK' if good else 'NG'}  ({time.time() - started:.1f}s)\n")
    return ok


def run_system(script, verbose):
    """画面のテストを別のプロセスで回す。成功なら True。"""
    started = time.time()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, os.path.join(REPO, "tests", "system", script)], cwd=REPO,
                          env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = proc.stdout.splitlines()
    summary = [line for line in lines if line.startswith("[") and "passed" in line]
    if verbose:
        print(proc.stdout)
    else:
        for line in lines:
            if line.startswith("FAIL ") or (line.startswith("作業フォルダー") and proc.returncode):
                print("  " + line)
        print(summary[-1] if summary else f"[{script}] 途中で止まった（終了コード {proc.returncode}）")
    if proc.returncode and not summary:
        print(proc.stderr[-3000:])
    elif proc.stderr.strip() and verbose:
        print(proc.stderr[-3000:])
    if not summary:
        print(f"  ({time.time() - started:.1f}s)")
    return proc.returncode == 0


def list_features():
    print("機能（python tests/run.py <機能> ...）：\n")
    for name, (desc, sources, system, headless) in FEATURES.items():
        print(f"  {name:11} {desc}")
        print(f"  {'':11} ソース：{', '.join(sources)}")
        print(f"  {'':11} 画面：{', '.join('tests/system/' + s for s in system)}")
        if headless:
            print(f"  {'':11} 画面なし：{', '.join('tests/' + h for h in headless)}")
        print()
    print(f"  共通の部分（変わったら {', '.join(SHARED_FEATURES)} を回し、最後に --all）：")
    print("    " + ", ".join(SHARED))


def main(argv):
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    verbose = "-v" in argv
    args = [a for a in argv if a != "-v"]
    if "--list" in args:
        list_features()
        return 0
    chosen = []
    if "--all" in args:
        chosen = list(FEATURES)
    if "--changed" in args:
        files = changed_files()
        picked, shared, unknown = features_for(files)
        print(f"まだコミットしていない変更：{len(files)} ファイル → 機能：{', '.join(picked) or 'なし'}")
        if shared:
            print("  共通の部分が変わっている。まとめて確かめるなら python tests/run.py --all")
        if unknown:
            print("  対応表に無いファイル（tests/run.py の FEATURES に足す）：" + ", ".join(unknown))
        chosen += [p for p in picked if p not in chosen]
    for name in args:
        if name.startswith("--"):
            if name not in ("--all", "--changed"):
                print("知らないオプション：", name)
                return 2
            continue
        if name not in FEATURES:
            print(f"知らない機能：{name}（python tests/run.py --list で一覧）")
            return 2
        if name not in chosen:
            chosen.append(name)

    started = time.time()
    ok = run_headless()
    scripts = []
    for name in chosen:
        scripts += [s for s in FEATURES[name][2] if s not in scripts]
    if scripts:
        print("画面のテスト（実行中はマウスやキーボードを触らない）：")
    failed = [s for s in scripts if not run_system(s, verbose)]
    ok &= not failed
    print(f"\n{'すべて成功' if ok else '失敗あり'}  合計 {time.time() - started:.1f}s"
          + (f"  失敗：{', '.join(failed)}" if failed else ""))
    if not chosen:
        print("画面のテストは回していない。機能を選ぶか --changed / --all を付ける")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
