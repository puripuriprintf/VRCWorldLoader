"""自動更新：ダウンロードの確かめ方・ZIP の展開・EXE とフォルダーの差し替え・後片付け（通信はしない）。
本物の EXE を起動し直すところ（spawn）は差し替えて、呼ばれた引数だけ確かめる。"""

import hashlib
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from unittest import mock

from tests.helpers import TempDirTest

from vrcwl import selfupdate
from vrcwl.constants import GITHUB_RELEASES_URL
from vrcwl.updates import Asset, Release

DOWNLOAD = GITHUB_RELEASES_URL + "/download/v9.0.0/"


def asset_for(name, data, sha=None, size=None):
    return Asset(name, DOWNLOAD + name, len(data) if size is None else size,
                 sha or hashlib.sha256(data).hexdigest())


class FakeResp(io.BytesIO):
    pass


class DownloadTest(TempDirTest):
    def download(self, asset, body):
        with mock.patch.object(selfupdate.urllib.request, "urlopen", lambda req, timeout=None: FakeResp(body)):
            return selfupdate.download(asset, self.make_dir("dl"), chunk=7)

    def test_ok_with_progress(self):
        data = os.urandom(100)
        seen = []
        with mock.patch.object(selfupdate.urllib.request, "urlopen", lambda req, timeout=None: FakeResp(data)):
            path = selfupdate.download(asset_for("a.exe", data), self.make_dir("dl"),
                                       progress=lambda d, t: seen.append((d, t)), chunk=30)
        with open(path, "rb") as f:
            self.assertEqual(f.read(), data)
        self.assertEqual(seen[-1], (100, 100))

    def test_wrong_hash(self):
        with self.assertRaisesRegex(selfupdate.UpdateError, "sha256"):
            self.download(asset_for("a.exe", b"good", sha="0" * 64), b"good")

    def test_wrong_size(self):
        with self.assertRaisesRegex(selfupdate.UpdateError, "size"):
            self.download(asset_for("a.exe", b"short"), b"short!!")  # 書いてある大きさより長い
        with self.assertRaisesRegex(selfupdate.UpdateError, "size"):
            self.download(asset_for("a.exe", b"longer data"), b"longer")

    def test_network_error(self):
        def boom(req, timeout=None):
            raise OSError("offline")
        with mock.patch.object(selfupdate.urllib.request, "urlopen", boom):
            with self.assertRaises(selfupdate.UpdateError):
                selfupdate.download(asset_for("a.exe", b"x"), self.make_dir("dl"))


class UpdatableTest(TempDirTest):
    def release(self, **assets):
        return Release("9.0.0", GITHUB_RELEASES_URL + "/tag/v9.0.0", assets)

    def test_needs_frozen_app(self):
        self.assertIsNone(selfupdate.install_kind())  # テストは Python から動かしている
        exe = self.make_file("app", "VRCWorldLoader.exe")
        asset = asset_for("VRCWorldLoader-9.0.0.exe", b"x")
        release = self.release(**{asset.name: asset})
        self.assertIsNone(selfupdate.updatable_asset(release, exe=exe))
        self.assertEqual(selfupdate.updatable_asset(release, kind="exe", exe=exe), asset)
        self.assertIsNone(selfupdate.updatable_asset(release, kind="zip", exe=exe))  # ZIP が無い

    def test_needs_hash(self):
        exe = self.make_file("app", "VRCWorldLoader.exe")
        asset = Asset("VRCWorldLoader-9.0.0.zip", DOWNLOAD + "x.zip", 5, None)
        self.assertIsNone(selfupdate.updatable_asset(self.release(**{asset.name: asset}), kind="zip", exe=exe))

    def test_needs_writable_folder(self):
        exe = self.make_file("app", "VRCWorldLoader.exe")
        asset = asset_for("VRCWorldLoader-9.0.0.exe", b"x")
        with mock.patch.object(selfupdate, "folder_writable", lambda folder: False):
            self.assertIsNone(selfupdate.updatable_asset(self.release(**{asset.name: asset}), kind="exe", exe=exe))


class ZipTest(TempDirTest):
    def make_zip(self, entries):
        path = self.path("new.zip")
        with zipfile.ZipFile(path, "w") as zf:
            for name, data in entries.items():
                zf.writestr(name, data)
        return path

    def test_extract(self):
        path = self.make_zip({"VRCWorldLoader/VRCWorldLoader.exe": b"exe",
                              "VRCWorldLoader/_internal/python.dll": b"dll"})
        exe = selfupdate.extract_zip(path, self.make_dir("out"))
        self.assertEqual(exe, self.path("out", "VRCWorldLoader", "VRCWorldLoader.exe"))
        self.assertTrue(os.path.isfile(self.path("out", "VRCWorldLoader", "_internal", "python.dll")))

    def test_bad_zips(self):
        for entries in ({"VRCWorldLoader/../evil.exe": b"x", "VRCWorldLoader/VRCWorldLoader.exe": b"e"},
                        {"Other/app.exe": b"x"}):
            with self.subTest(entries=list(entries)), self.assertRaises(selfupdate.UpdateError):
                selfupdate.extract_zip(self.make_zip(entries), self.make_dir("out"))
        broken = self.make_file("broken.zip", data=b"not a zip")
        with self.assertRaises(selfupdate.UpdateError):
            selfupdate.extract_zip(broken, self.make_dir("out2"))


class ReplaceExeTest(TempDirTest):
    def test_replace_and_old_name(self):
        exe = self.make_file("app", "VRCWorldLoader.exe", data=b"old")
        new = self.make_file("dl", "VRCWorldLoader-9.0.0.exe", data=b"new")
        old = selfupdate.replace_exe(new, exe)
        self.assertEqual(old, exe + ".old")
        with open(exe, "rb") as f:
            self.assertEqual(f.read(), b"new")
        with open(old, "rb") as f:
            self.assertEqual(f.read(), b"old")

    def test_copy_failure_restores(self):
        exe = self.make_file("app", "VRCWorldLoader.exe", data=b"old")
        with self.assertRaises(selfupdate.UpdateError):
            selfupdate.replace_exe(self.path("dl", "missing.exe"), exe)
        with open(exe, "rb") as f:
            self.assertEqual(f.read(), b"old")
        self.assertFalse(os.path.exists(exe + ".old"))

    def test_start_update_exe_spawns_with_cleanup(self):
        exe = self.make_file("app", "VRCWorldLoader.exe", data=b"old")
        new = self.make_file("dl", "VRCWorldLoader-9.0.0.exe", data=b"new")
        with mock.patch.object(selfupdate, "spawn") as spawn:
            selfupdate.start_update("exe", new, self.path("dl"), exe=exe)
        spawn.assert_called_once_with([exe, selfupdate.CLEANUP_ARG, exe + ".old", self.path("dl")])


class FolderUpdateTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.target_exe = self.make_file("app", "My Loader.exe", data=b"old exe")  # 名前を変えていても
        self.make_file("app", "_internal", "old.dll", data=b"old dll")
        self.make_file("app", "VRCWorldLoader_settings.json", data=b"{}")  # 利用者のファイル
        self.source = self.make_dir("staging", "VRCWorldLoader")
        self.make_file("staging", "VRCWorldLoader", "VRCWorldLoader.exe", data=b"new exe")
        self.make_file("staging", "VRCWorldLoader", "_internal", "new.dll", data=b"new dll")

    def read(self, *parts):
        with open(self.path(*parts), "rb") as f:
            return f.read()

    def test_replace(self):
        old = selfupdate.apply_folder_update(self.target_exe, self.source, pid=0)
        self.assertEqual(self.read("app", "My Loader.exe"), b"new exe")
        self.assertTrue(os.path.isfile(self.path("app", "_internal", "new.dll")))
        self.assertFalse(os.path.exists(self.path("app", "_internal", "old.dll")))
        self.assertEqual(self.read("app", "VRCWorldLoader_settings.json"), b"{}")
        self.assertEqual(sorted(old), sorted([self.target_exe + ".old", self.path("app", "_internal.old")]))
        for path in old:
            self.assertTrue(selfupdate.safe_to_remove(path, exe=self.target_exe))

    def test_failure_rolls_back(self):
        real_copytree = selfupdate.shutil.copytree

        def broken_copytree(src, dst, *a, **k):
            real_copytree(src, dst, *a, **k)
            raise OSError("disk full")

        with mock.patch.object(selfupdate.shutil, "copytree", broken_copytree):
            with self.assertRaises(selfupdate.UpdateError):
                selfupdate.apply_folder_update(self.target_exe, self.source, pid=0)
        self.assertEqual(self.read("app", "My Loader.exe"), b"old exe")
        self.assertEqual(self.read("app", "_internal", "old.dll"), b"old dll")
        self.assertFalse(os.path.exists(self.path("app", "_internal", "new.dll")))
        self.assertEqual(sorted(os.listdir(self.path("app"))),
                         ["My Loader.exe", "VRCWorldLoader_settings.json", "_internal"])

    def test_command_line_apply(self):
        with mock.patch.object(selfupdate.sys, "executable", os.path.join(self.source, "VRCWorldLoader.exe")), \
                mock.patch.object(selfupdate, "spawn") as spawn:
            state = selfupdate.handle_command_line(
                [selfupdate.APPLY_ARG, self.target_exe, "0", self.path("staging")])
        self.assertEqual(state, "applied")
        args = spawn.call_args[0][0]
        self.assertEqual(args[:2], [self.target_exe, selfupdate.CLEANUP_ARG])
        self.assertEqual(args[-1], self.path("staging"))
        self.assertEqual(self.read("app", "My Loader.exe"), b"new exe")

    def test_command_line_apply_failure_starts_old(self):
        with mock.patch.object(selfupdate.sys, "executable", os.path.join(self.source, "VRCWorldLoader.exe")), \
                mock.patch.object(selfupdate, "apply_folder_update", side_effect=selfupdate.UpdateError("x")), \
                mock.patch.object(selfupdate, "spawn") as spawn:
            state = selfupdate.handle_command_line(
                [selfupdate.APPLY_ARG, self.target_exe, "0", self.path("staging")])
        self.assertEqual(state, "applied")
        spawn.assert_called_once_with([self.target_exe, selfupdate.FAILED_ARG, self.path("staging")])


class WaitTest(TempDirTest):
    def test_wait_for_exit(self):
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait()
        self.assertTrue(selfupdate.wait_for_exit(proc.pid, seconds=5))
        running = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(5)"])
        try:
            self.assertFalse(selfupdate.wait_for_exit(running.pid, seconds=0.2))
        finally:
            running.kill()
            running.wait()


class CleanupTest(TempDirTest):
    def test_only_safe_paths(self):
        exe = self.make_file("app", "VRCWorldLoader.exe")
        self.assertTrue(selfupdate.safe_to_remove(exe + ".old", exe=exe))
        self.assertFalse(selfupdate.safe_to_remove(exe, exe=exe))
        self.assertFalse(selfupdate.safe_to_remove(self.path("other", "x.old"), exe=exe))
        staging = selfupdate.new_staging()
        self.addCleanup(selfupdate.remove_path, staging)
        self.assertTrue(selfupdate.safe_to_remove(staging, exe=exe))
        self.assertFalse(selfupdate.safe_to_remove(tempfile.gettempdir(), exe=exe))

    def test_cleanup_and_states(self):
        exe = self.make_file("app", "VRCWorldLoader.exe")
        old = self.make_file("app", "VRCWorldLoader.exe.old")
        keep = self.make_file("app", "keep.txt")
        selfupdate.cleanup_later([old, keep], exe=exe).join(5)
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(keep))
        with mock.patch.object(selfupdate, "cleanup_later") as cleanup:
            self.assertEqual(selfupdate.handle_command_line([selfupdate.CLEANUP_ARG, old]), "updated")
            self.assertEqual(selfupdate.handle_command_line([selfupdate.FAILED_ARG]), "failed")
            self.assertIsNone(selfupdate.handle_command_line([]))
            self.assertIsNone(selfupdate.handle_command_line(["something"]))
        self.assertEqual(cleanup.call_count, 2)
