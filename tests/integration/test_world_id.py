"""ワールド ID：ファイル名か、隣の JSON から読む。"""

import json

from tests.helpers import TempDirTest

from vrcwl.utils import world_id_from_path


class WorldIdTest(TempDirTest):
    def test_from_name(self):
        self.assertEqual(world_id_from_path(r"C:\x\Cafe_wrld_0123abcd-9999.vrcw"),
                         "wrld_0123abcd-9999")
        self.assertIsNone(world_id_from_path(self.path("Cafe.vrcw")))

    def test_from_json(self):
        world = self.make_file("Cafe.vrcw")
        with open(self.path("Cafe.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "wrld_abcdef12-0000"}, f)
        self.assertEqual(world_id_from_path(world), "wrld_abcdef12-0000")

    def test_from_json_world_id_key(self):
        world = self.make_file("Four.vrcw")
        with open(self.path("Four.json"), "w", encoding="utf-8") as f:
            json.dump({"worldId": "wrld_abcdef12"}, f)
        self.assertEqual(world_id_from_path(world), "wrld_abcdef12")

    def test_broken_json(self):
        world = self.make_file("Cafe.vrcw")
        with open(self.path("Cafe.vrcw.json"), "w", encoding="utf-8") as f:
            f.write("{nope")
        self.assertIsNone(world_id_from_path(world))
