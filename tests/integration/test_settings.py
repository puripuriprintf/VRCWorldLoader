"""設定ファイル：読み込み・保存と、1.1.0 までの形式からの乗り換え（初回だけ）。"""

import json
import os

from tests.helpers import TempDirTest

from vrcwl.constants import SETTINGS_BACKUP_NAME, SETTINGS_FORMAT
from vrcwl.settings import AppSettings, clean_dirs, sanitize_res_config
from vrcwl.utils import fav_key


class SettingsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.app_dir = self.make_dir("app")
        self.settings_path = self.path("data", "settings.json")
        os.makedirs(os.path.dirname(self.settings_path))

    def write(self, data):
        with open(self.settings_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def read(self):
        with open(self.settings_path, encoding="utf-8") as f:
            return json.load(f)

    def load(self):
        return AppSettings(self.settings_path, self.app_dir)

    def backup(self):
        return os.path.join(os.path.dirname(self.settings_path), SETTINGS_BACKUP_NAME)

    def test_defaults_without_file(self):
        s = self.load()
        self.assertFalse(s.migrated)
        self.assertEqual(s.search_dirs, [self.app_dir])
        self.assertTrue(s.check_updates)
        self.assertIsNone(s.save())
        saved = self.read()
        self.assertEqual(saved["format"], SETTINGS_FORMAT)
        self.assertFalse(os.path.exists(self.backup()))

    def test_migrate_from_v1_once(self):
        worlds = self.make_dir("worlds")
        a = self.make_file("worlds", "Alpha.vrcw", size=800)
        b = self.path("worlds", "Gone.vrcw")
        v1 = {"search_dir": worlds, "language": "ja", "theme": "dark_ocean",
              "favorites": [fav_key(a)], "memos": {fav_key(a): "メモ", fav_key(b): "消えた"},
              "last_launched": {fav_key(a): 10, fav_key(b): 20}}
        self.write(v1)

        s = self.load()
        self.assertTrue(s.migrated)
        self.assertEqual(s.search_dirs, [worlds])
        self.assertEqual((s.language, s.theme), ("ja", "dark_ocean"))
        self.assertTrue(s.worlds.is_favorite(a))
        self.assertEqual(s.worlds.memo(a), "メモ")
        self.assertEqual(s.worlds.last_launched(b), 20)
        self.assertIsNone(s.save())
        self.assertFalse(s.migrated)

        saved = self.read()
        self.assertEqual(saved["format"], SETTINGS_FORMAT)
        self.assertEqual(saved["search_dirs"], [worlds])
        for old_key in ("search_dir", "favorites", "memos", "last_launched"):
            self.assertNotIn(old_key, saved)
        self.assertEqual(len(saved["worlds"]), 2)
        with open(self.backup(), encoding="utf-8") as f:
            self.assertEqual(json.load(f), v1)  # 元の設定がそのまま残っている

        # 2 回目からは乗り換えない（バックアップも作り直さない）
        os.remove(self.backup())
        s2 = self.load()
        self.assertFalse(s2.migrated)
        self.assertEqual(s2.worlds.memo(a), "メモ")
        s2.save()
        self.assertFalse(os.path.exists(self.backup()))

    def test_backup_not_overwritten(self):
        with open(self.backup(), "w", encoding="utf-8") as f:
            f.write("older backup")
        self.write({"search_dir": self.app_dir})
        self.load().save()
        with open(self.backup(), encoding="utf-8") as f:
            self.assertEqual(f.read(), "older backup")

    def test_v1_missing_folder_falls_back_to_app_dir(self):
        self.write({"search_dir": self.path("nothing"), "favorites": "x", "memos": [],
                    "last_launched": {"a": "x"}})
        s = self.load()
        self.assertEqual(s.search_dirs, [self.app_dir])
        self.assertEqual(s.worlds.records, {})

    def test_v2_keeps_missing_folders(self):
        here = self.make_dir("here")
        gone = self.path("gone")
        self.write({"format": 2, "search_dirs": [here, gone, here, 3, ""],
                    "check_updates": False})
        s = self.load()
        self.assertFalse(s.migrated)
        self.assertEqual(s.search_dirs, [here, gone])
        self.assertFalse(s.check_updates)

    def test_v2_empty_folders_use_app_dir(self):
        self.write({"format": 2, "search_dirs": []})
        self.assertEqual(self.load().search_dirs, [self.app_dir])

    def test_broken_file_uses_defaults(self):
        with open(self.settings_path, "w", encoding="utf-8") as f:
            f.write("{broken")
        s = self.load()
        self.assertFalse(s.migrated)
        self.assertEqual(s.search_dirs, [self.app_dir])

    def test_clean_dirs(self):
        self.assertEqual(clean_dirs(None), [])
        self.assertEqual(clean_dirs([r"C:\A\\", "c:/a", " ", r"D:\B"]),
                         [os.path.normpath(r"C:\A"), os.path.normpath(r"D:\B")])


class ValuesTest(SettingsTest):
    """値の確かめ方と保存（形式によらない部分）。"""

    def test_defaults(self):
        s = self.load()
        self.assertEqual((s.theme, s.ui_size, s.window_size, s.mode, s.profile, s.sort_key,
                          s.sort_desc, s.view_level),
                         ("material_light", "standard", "1200x800", "vr", 0, "name", False, 1))

    def test_bad_values_become_defaults(self):
        self.write({"theme": "nope", "language": "xx", "ui_size": "huge", "window_size": "big",
                    "search_dir": self.path("nothing"), "game_exe": "", "launch_args": 5,
                    "mode": "vr2", "profile": True, "sort_key": "color", "view_level": 9,
                    "favorites": "x", "last_launched": {"a": "x", "b": 1},
                    "memos": {"a": "  ", "b": "ok", "c": 3},
                    "resolution": {"vr": {"width": -5, "height": 99999, "monitor": True,
                                          "pos_x": "1", "enabled": 1}}})
        s = self.load()
        self.assertEqual((s.theme, s.ui_size, s.window_size, s.mode, s.profile, s.sort_key,
                          s.view_level, s.launch_args),
                         ("material_light", "standard", "1200x800", "vr", 0, "name", 1, ""))
        self.assertTrue(s.migrated)
        self.assertEqual(s.search_dirs, [self.app_dir])
        self.assertFalse(any(r.get("favorite") for r in s.worlds.records.values()))
        self.assertTrue(s.game_exe.lower().endswith("vrchat.exe"))
        self.assertEqual((s.worlds.last_launched("a"), s.worlds.last_launched("b")), (0, 1))
        self.assertEqual((s.worlds.memo("a"), s.worlds.memo("b"), s.worlds.memo("c")), ("", "ok", ""))
        self.assertEqual(s.resolution["vr"], dict(enabled=True, fullscreen=False, width=0, height=0,
                                                  monitor=0, pos_x=None, pos_y=None))
        self.assertIs(s.resolution["desktop"]["enabled"], False)

    def test_not_a_dict(self):
        with open(self.settings_path, "w", encoding="utf-8") as f:
            f.write("[1, 2]")
        self.assertEqual(self.load().theme, "material_light")

    def test_save_and_load(self):
        s = self.load()
        s.theme, s.language, s.profile, s.view_level = "dark_ocean", "ko", 3, 4
        s.worlds.set_favorite(self.path("x.vrcw"), True)
        s.worlds.set_memo(self.path("k.vrcw"), "改行\nあり メモ")
        s.resolution["desktop"].update(enabled=True, width=1920, height=1080, pos_x=-10)
        self.assertIsNone(s.save())
        self.assertFalse(os.path.exists(self.settings_path + ".tmp"))
        self.assertEqual(self.load().to_dict(), s.to_dict())
        with open(self.settings_path, encoding="utf-8") as f:
            self.assertIn("改行", f.read())  # 日本語はエスケープしない

    def test_save_error_is_returned(self):
        s = AppSettings(self.path("no_such_dir", "s.json"), self.app_dir)
        self.assertIsInstance(s.save(), OSError)

    def test_sanitize_res_config(self):
        self.assertEqual(sanitize_res_config(None)["width"], 0)
        self.assertEqual(sanitize_res_config({"width": 16384, "monitor": -1, "pos_x": -100000}),
                         dict(enabled=False, fullscreen=False, width=16384, height=0, monitor=-1,
                              pos_x=-100000, pos_y=None))
