"""保存場所：設定とキャッシュの場所、古い版（アプリの場所）からの引き継ぎ。"""

import os

from tests.helpers import TempDirTest

from vrcwl.paths import DataPaths


class DataPathsTest(TempDirTest):
    def test_given_data_dir(self):
        dp = DataPaths(self.path("dp"))
        self.assertEqual(dp.settings_path, self.path("dp", "VRCWorldLoader_settings.json"))
        self.assertEqual(dp.cache_dir, self.path("dp", "thumbnail_cache"))
        self.assertFalse(dp.fallback)

    def test_migrate_legacy_files(self):
        self.make_file("legacy", "VRCWorldLoader_settings.json", data=b'{"theme": "dark_forest"}')
        self.make_file("legacy", "thumbnail_cache", "a.jpg", data=b"img")
        dp = DataPaths(self.make_dir("dp"))
        dp.app_dir = self.path("legacy")
        dp.migrate_legacy_files()
        self.assertTrue(os.path.isfile(dp.settings_path))
        self.assertTrue(os.path.isfile(os.path.join(dp.cache_dir, "a.jpg")))
        self.assertFalse(os.path.exists(self.path("legacy", "thumbnail_cache", "a.jpg")))
        # 新しい場所に設定があれば上書きしない
        with open(dp.settings_path, "w") as f:
            f.write('{"theme": "light_mint"}')
        dp.migrate_legacy_files()
        with open(dp.settings_path) as f:
            self.assertIn("light_mint", f.read())

    def test_default_is_documents(self):
        real = DataPaths()
        self.assertTrue(real.data_dir.lower().endswith("documents\\vrcworldloader") or real.fallback,
                        real.data_dir)
