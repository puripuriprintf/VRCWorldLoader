"""ワールドごとの記録（お気に入り・メモ・最終起動日時）。

ファイルの場所だけで覚えると、移動や名前の変更で記録が消えてしまう。そこで記録ごとに
次の 3 つを持ち、読み込んだファイルと照らし合わせる。

- path：最後に見つけた場所。同じ場所にあれば、作り直して中身が変わっても同じワールド
- fp：ファイルの指紋（サイズと、先頭・末尾の一部のハッシュ）。場所が変わっても中身が
  同じなら一致する
- world_id：ファイル名（または同じ名前の JSON）にある wrld_...

場所で見つからない記録（移動・名前の変更・削除）は、まだ記録の無いファイルと指紋、
次にワールド ID で照らし合わせて、一致したらその場所へ付け替える。
"""

import hashlib
import os
import time
import uuid

from .utils import fav_key, world_id_from_path

FP_CHUNK = 64 * 1024  # 指紋に使う先頭・末尾の大きさ


def fingerprint(path):
    """ファイルの指紋。読めなければ None。大きなファイルでも先頭と末尾だけ読む。"""
    try:
        size = os.path.getsize(path)
        digest = hashlib.sha1()
        with open(path, "rb") as f:
            digest.update(f.read(FP_CHUNK))
            if size > FP_CHUNK:
                f.seek(max(FP_CHUNK, size - FP_CHUNK))
                digest.update(f.read(FP_CHUNK))
    except OSError:
        return None
    return f"{size}:{digest.hexdigest()}"


def _stat_key(path):
    """指紋を計算し直すかどうかの目安（サイズと更新日時）。"""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_size, round(st.st_mtime, 3)]


def _clean_record(data):
    """読み込んだ 1 件の記録を確かめる。使えなければ None。"""
    if not isinstance(data, dict) or not isinstance(data.get("path"), str) or not data["path"]:
        return None
    rec = {"path": data["path"]}
    if isinstance(data.get("fp"), str):
        rec["fp"] = data["fp"]
    stat = data.get("stat")
    if (isinstance(stat, list) and len(stat) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in stat)):
        rec["stat"] = list(stat)
    if isinstance(data.get("world_id"), str) and data["world_id"].startswith("wrld_"):
        rec["world_id"] = data["world_id"]
    if data.get("favorite") is True:
        rec["favorite"] = True
    memo = data.get("memo")
    if isinstance(memo, str) and memo.strip():
        rec["memo"] = memo
    launched = data.get("last_launched")
    if isinstance(launched, (int, float)) and not isinstance(launched, bool) and launched > 0:
        rec["last_launched"] = launched
    return rec


def _has_data(rec):
    return bool(rec.get("favorite") or rec.get("memo") or rec.get("last_launched"))


class WorldRecords:
    """お気に入り・メモ・最終起動日時を、ワールドごとの記録としてまとめて持つ。"""

    def __init__(self, data=None):
        self.records = {}  # 記録の ID -> 記録
        if isinstance(data, dict):
            for rid, rec in data.items():
                rec = _clean_record(rec)
                if isinstance(rid, str) and rec is not None and _has_data(rec):
                    self.records[rid] = rec
        self._index = {}
        self._reindex()

    # ---- 旧形式（1.1.0 まで）からの乗り換え ----------------------------------
    @classmethod
    def from_legacy(cls, favorites, memos, last_launched):
        """パスをキーにした 3 つの記録を、ワールドごとの記録にまとめる。
        ファイルがあれば、その時点の指紋とワールド ID も覚える。"""
        records = cls()
        keys = set(favorites) | set(memos) | set(last_launched)
        for key in sorted(keys):
            rec = {"path": key}
            if key in favorites:
                rec["favorite"] = True
            if memos.get(key, "").strip():
                rec["memo"] = memos[key]
            if last_launched.get(key):
                rec["last_launched"] = last_launched[key]
            if not _has_data(rec):
                continue
            if os.path.isfile(key):
                records._remember_file(rec, key)
            else:
                world_id = world_id_from_path(key)
                if world_id:
                    rec["world_id"] = world_id
            records.records[cls._new_id()] = rec
        records._reindex()
        return records

    def to_dict(self):
        return {rid: dict(rec) for rid, rec in sorted(self.records.items())}

    # ---- 内部 -----------------------------------------------------------------
    @staticmethod
    def _new_id():
        return uuid.uuid4().hex[:12]

    def _reindex(self):
        self._index = {fav_key(rec["path"]): rid for rid, rec in self.records.items()}

    def _remember_file(self, rec, path):
        """記録に、今のファイルの場所・指紋・ワールド ID を覚えさせる。"""
        rec["path"] = path
        stat = _stat_key(path)
        if stat is not None and (rec.get("stat") != stat or "fp" not in rec):
            fp = fingerprint(path)
            if fp is not None:
                rec["fp"] = fp
                rec["stat"] = stat
        world_id = world_id_from_path(path)
        if world_id:
            rec["world_id"] = world_id

    def _get(self, path):
        rid = self._index.get(fav_key(path))
        return self.records.get(rid) if rid is not None else None

    def _ensure(self, path):
        rec = self._get(path)
        if rec is None:
            rec = {"path": path}
            self._remember_file(rec, path)
            rid = self._new_id()
            self.records[rid] = rec
            self._index[fav_key(path)] = rid
        return rec

    def _drop_if_empty(self, path):
        key = fav_key(path)
        rid = self._index.get(key)
        if rid is not None and not _has_data(self.records[rid]):
            del self.records[rid]
            del self._index[key]

    # ---- 読み書き ---------------------------------------------------------------
    def is_favorite(self, path):
        rec = self._get(path)
        return bool(rec and rec.get("favorite"))

    def set_favorite(self, path, value):
        if value:
            self._ensure(path)["favorite"] = True
        else:
            rec = self._get(path)
            if rec is not None:
                rec.pop("favorite", None)
                self._drop_if_empty(path)

    def memo(self, path):
        rec = self._get(path)
        return rec.get("memo", "") if rec else ""

    def set_memo(self, path, text):
        text = (text or "").strip()
        if text:
            self._ensure(path)["memo"] = text
        else:
            rec = self._get(path)
            if rec is not None:
                rec.pop("memo", None)
                self._drop_if_empty(path)

    def last_launched(self, path):
        rec = self._get(path)
        return rec.get("last_launched", 0) if rec else 0

    def mark_launched(self, path, when=None):
        rec = self._ensure(path)
        rec["last_launched"] = time.time() if when is None else when
        self._remember_file(rec, path)

    # ---- 読み込んだファイルとの照らし合わせ -----------------------------------
    def reconcile(self, paths):
        """読み込んだワールドファイル（paths）と記録を照らし合わせる。

        - 同じ場所にある記録は、中身が変わっていれば指紋を覚え直す
        - 場所にファイルが無くなった記録は、記録の無いファイルと指紋 → ワールド ID の順に
          照らし合わせ、一致したらそのファイルの場所へ付け替える

        戻り値は付け替えた (前の場所, 新しい場所) のリスト。"""
        found = {}
        for path in paths:
            found.setdefault(fav_key(path), path)

        for key, rid in self._index.items():
            if key in found:
                self._remember_file(self.records[rid], found[key])

        orphans = [rid for key, rid in self._index.items()
                   if key not in found and not os.path.exists(self.records[rid]["path"])]
        moves = []
        if orphans:
            unclaimed = [path for key, path in found.items() if key not in self._index]
            moves += self._match(orphans, unclaimed, "fp", fingerprint)
            moves += self._match(orphans, unclaimed, "world_id", world_id_from_path)
        if moves:
            self._reindex()
        return moves

    def _match(self, orphans, unclaimed, field, compute):
        """orphans（場所を失った記録）と unclaimed（記録の無いファイル）を field で
        照らし合わせる。一致したものは両方のリストから外す。"""
        wanted = {}
        for rid in orphans:
            value = self.records[rid].get(field)
            if value:
                wanted.setdefault(value, rid)
        moves = []
        if not wanted:
            return moves
        for path in list(unclaimed):
            value = compute(path)
            rid = wanted.pop(value, None) if value else None
            if rid is None:
                continue
            rec = self.records[rid]
            moves.append((rec["path"], path))
            self._remember_file(rec, path)
            orphans.remove(rid)
            unclaimed.remove(path)
            if not wanted:
                break
        return moves
