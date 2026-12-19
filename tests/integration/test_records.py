"""ワールドの記録：移動・名前の変更・作り直しをしても、お気に入りなどが付いていくか。"""

import os
import time

from tests.helpers import TempDirTest

from vrcwl.records import FP_CHUNK, WorldRecords, fingerprint
from vrcwl.utils import fav_key


class FingerprintTest(TempDirTest):
    def test_same_content_same_fingerprint(self):
        a = self.make_file("a.vrcw", data=b"hello world")
        b = self.make_file("sub", "b.vrcw", data=b"hello world")
        self.assertEqual(fingerprint(a), fingerprint(b))

    def test_different_content(self):
        a = self.make_file("a.vrcw", data=b"hello world")
        b = self.make_file("b.vrcw", data=b"hello there")
        self.assertNotEqual(fingerprint(a), fingerprint(b))

    def test_large_file_reads_head_and_tail(self):
        big = self.make_file("big.vrcw", size=FP_CHUNK * 5)
        before = fingerprint(big)
        with open(big, "r+b") as f:  # 末尾を 1 バイト変えると指紋も変わる
            f.seek(-1, os.SEEK_END)
            last = f.read(1)
            f.seek(-1, os.SEEK_END)
            f.write(bytes([last[0] ^ 0xFF]))
        self.assertNotEqual(before, fingerprint(big))
        self.assertTrue(before.startswith(f"{FP_CHUNK * 5}:"))

    def test_missing_file(self):
        self.assertIsNone(fingerprint(self.path("none.vrcw")))


class RecordsTest(TempDirTest):
    def test_set_and_get(self):
        w = self.make_file("w", "Alpha.vrcw", size=1000)
        r = WorldRecords()
        self.assertFalse(r.is_favorite(w))
        r.set_favorite(w, True)
        r.set_memo(w, "  メモ  ")
        r.mark_launched(w, when=100)
        self.assertTrue(r.is_favorite(w))
        self.assertEqual(r.memo(w), "メモ")
        self.assertEqual(r.last_launched(w), 100)
        # 大文字・小文字や区切りの違いは同じファイル
        self.assertTrue(r.is_favorite(w.upper().replace("\\", "/")))
        self.assertEqual(len(r.records), 1)

    def test_empty_records_are_dropped(self):
        w = self.make_file("Alpha.vrcw")
        r = WorldRecords()
        r.set_favorite(w, True)
        r.set_memo(w, "x")
        r.set_favorite(w, False)
        self.assertEqual(len(r.records), 1)
        r.set_memo(w, "   ")
        self.assertEqual(r.records, {})

    def test_round_trip_and_cleaning(self):
        w = self.make_file("Alpha.vrcw")
        r = WorldRecords()
        r.set_memo(w, "memo")
        again = WorldRecords(r.to_dict())
        self.assertEqual(again.memo(w), "memo")
        bad = WorldRecords({"a": "x", "b": {"path": ""}, "c": {"path": w},
                            "d": {"path": w, "favorite": "yes", "last_launched": True},
                            5: {"path": w, "memo": "m"}})
        self.assertEqual(bad.records, {})

    def test_from_legacy(self):
        a = self.make_file("w", "Alpha.vrcw", size=500)
        gone = self.path("w", "Gone_wrld_12345678-aaaa.vrcw")
        r = WorldRecords.from_legacy(
            {fav_key(a), fav_key(gone)}, {fav_key(a): "メモ", "x": "  "}, {fav_key(a): 5, "y": 0})
        self.assertTrue(r.is_favorite(a))
        self.assertEqual(r.memo(a), "メモ")
        self.assertEqual(r.last_launched(a), 5)
        self.assertTrue(r.is_favorite(gone))
        self.assertEqual(len(r.records), 2)  # 中身の無い "x" / "y" は捨てる
        rec_a = next(v for v in r.records.values() if fav_key(v["path"]) == fav_key(a))
        self.assertEqual(rec_a["fp"], fingerprint(a))
        rec_gone = next(v for v in r.records.values() if v is not rec_a)
        self.assertEqual(rec_gone["world_id"], "wrld_12345678-aaaa")

    def test_rename_keeps_record(self):
        old = self.make_file("w", "Alpha.vrcw", size=3000)
        r = WorldRecords()
        r.set_favorite(old, True)
        r.set_memo(old, "memo")
        new = self.path("w", "Alpha v2.vrcw")
        os.replace(old, new)
        moves = r.reconcile([new])
        self.assertEqual(moves, [(old, new)])
        self.assertTrue(r.is_favorite(new))
        self.assertEqual(r.memo(new), "memo")
        self.assertFalse(r.is_favorite(old))

    def test_move_to_other_folder(self):
        old = self.make_file("a", "Alpha.vrcw", size=3000)
        other = self.make_file("a", "Other.vrcw", size=3000)
        r = WorldRecords()
        r.mark_launched(old, when=42)
        new = self.path("b", "deep", "Alpha.vrcw")
        os.makedirs(os.path.dirname(new))
        os.replace(old, new)
        self.assertEqual(r.reconcile([other, new]), [(old, new)])
        self.assertEqual(r.last_launched(new), 42)
        self.assertEqual(r.last_launched(other), 0)

    def test_rebuild_in_place_keeps_record_and_updates_fingerprint(self):
        w = self.make_file("Alpha.vrcw", size=2000)
        r = WorldRecords()
        r.set_favorite(w, True)
        time.sleep(0.01)
        with open(w, "wb") as f:  # 同じ場所で作り直した（中身が変わった）
            f.write(os.urandom(2500))
        self.assertEqual(r.reconcile([w]), [])
        self.assertTrue(r.is_favorite(w))
        rec = next(iter(r.records.values()))
        self.assertEqual(rec["fp"], fingerprint(w))
        # 作り直した後に名前を変えても、新しい指紋で見つかる
        new = self.path("Alpha2.vrcw")
        os.replace(w, new)
        self.assertEqual(r.reconcile([new]), [(w, new)])

    def test_world_id_matches_after_move_and_rebuild(self):
        old = self.make_file("Alpha_wrld_0123abcd-1111.vrcw", size=1000)
        r = WorldRecords()
        r.set_memo(old, "memo")
        os.remove(old)  # 別の場所に、中身の違うファイルとして作り直した
        new = self.make_file("new", "Alpha2_wrld_0123abcd-1111.vrcw", size=1200)
        self.assertEqual(r.reconcile([new]), [(old, new)])
        self.assertEqual(r.memo(new), "memo")

    def test_no_match_for_unrelated_file(self):
        old = self.make_file("Alpha.vrcw", size=1000)
        r = WorldRecords()
        r.set_favorite(old, True)
        os.remove(old)
        other = self.make_file("Beta.vrcw", size=1000)
        self.assertEqual(r.reconcile([other]), [])
        self.assertFalse(r.is_favorite(other))
        self.assertEqual(len(r.records), 1)  # 元の記録は残す（あとで戻ってくるかもしれない）

    def test_file_outside_search_folders_is_not_taken(self):
        """記録のファイルがまだあるなら（検索フォルダーから外しただけ）付け替えない。"""
        kept = self.make_file("outside", "Alpha.vrcw", data=b"same")
        r = WorldRecords()
        r.set_favorite(kept, True)
        copy = self.make_file("inside", "Alpha.vrcw", data=b"same")
        self.assertEqual(r.reconcile([copy]), [])
        self.assertFalse(r.is_favorite(copy))
        self.assertTrue(r.is_favorite(kept))

    def test_copy_with_record_is_not_stolen(self):
        """記録のあるファイル同士は、指紋が同じでも入れ替えない。"""
        a = self.make_file("a", "Alpha.vrcw", data=b"same")
        b = self.make_file("b", "Alpha.vrcw", data=b"same")
        r = WorldRecords()
        r.set_memo(a, "A")
        r.set_memo(b, "B")
        os.remove(a)
        self.assertEqual(r.reconcile([b]), [])
        self.assertEqual(r.memo(b), "B")

    def test_two_moves_at_once(self):
        a = self.make_file("Alpha.vrcw", size=900)
        b = self.make_file("Beta.vrcw", size=900)
        r = WorldRecords()
        r.set_memo(a, "A")
        r.set_memo(b, "B")
        a2, b2 = self.path("x", "A.vrcw"), self.path("x", "B.vrcw")
        os.makedirs(self.path("x"))
        os.replace(a, a2)
        os.replace(b, b2)
        self.assertEqual(sorted(r.reconcile([b2, a2])), sorted([(a, a2), (b, b2)]))
        self.assertEqual((r.memo(a2), r.memo(b2)), ("A", "B"))
