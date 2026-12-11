"""盤面の状態を保存し、同じオブジェクトへ書き戻して使い回す仕組み。

木探索では同じ親盤面から多数の分岐を作り、各分岐を1ステップ進めて評価する。
分岐ごとに `Battle.copy()` で盤面全体を新しく作るとコストが高いため、
最初の1回だけ複製した作業用盤面の状態を保存しておき、以降の分岐では
作業用盤面を保存状態へその場で書き戻して使い回す（`Battle.branch_copier()` 参照）。

保存の対象は「複製で新しく作られたオブジェクト」に限る。複製元と作業用盤面を
並行に辿り、同一オブジェクト（複製で共有された不変値・マスタデータ・Player 等）は
保存も復元もしない。これは `copy()` が共有するオブジェクトの扱いと一致する
（共有オブジェクトへの変更は `copy()` でも分岐間で持ち越される）。
"""
from __future__ import annotations
from enum import Enum
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .battle import Battle


# 不変で、保存・復元の対象にならない値の型（完全一致で判定する）
_ATOMIC_TYPES: frozenset[type] = frozenset({
    int, float, bool, str, bytes, type(None), frozenset, complex,
})


_MISSING = object()


class SnapshotError(Exception):
    """盤面の状態を保存できない（複製元との対応が取れない・書き戻せない型を含む）。"""


class BattleSnapshot:
    """作業用盤面が持つ可変オブジェクトの状態の保存。

    `restore()` は保存時に記録した各オブジェクトのインスタンス辞書・list・dict・set の
    中身を保存時の内容へ書き戻す。オブジェクトの同一性（参照関係）は変わらないため、
    盤面内の相互参照（ハンドラの主体・ポケモン間の参照・マネージャーの Battle 参照等）は
    そのまま保存時の状態に戻る。分岐の途中で新しく作られたオブジェクトは、それを
    参照していたコンテナ・属性が書き戻されることで盤面から外れる。

    Args:
        work: 保存対象の作業用盤面（`source` の複製直後のもの）
        source: `work` の複製元。共有オブジェクト（保存不要）の判定に使う
        skip_keys: `work` 自体の属性のうち、保存・復元の後で呼び出し側が
            個別に設定し直す属性名（乱数生成器・ログ）

    Raises:
        SnapshotError: 作業用盤面と複製元の構造の対応が取れない場合、または
            インスタンス辞書の外に状態を持つ型（書き戻せない型）を含む場合
    """

    def __init__(self, work: Battle, source: Battle, skip_keys: tuple[str, ...]) -> None:
        # インスタンス辞書と素の dict はどちらも clear()/update() で書き戻す
        self._dicts: list[dict] = []
        self._dict_saved: list[dict] = []
        self._lists: list[list] = []
        self._list_saved: list[list] = []
        self._sets: list[set] = []
        self._set_saved: list[set] = []
        self._capture(work, source, skip_keys)

    def _capture(self, work: Battle, source: Battle, skip_keys: tuple[str, ...]) -> None:
        """複製元と並行に作業用盤面を辿り、複製で新しく作られた可変オブジェクトを記録する。"""
        dicts, dict_saved = self._dicts, self._dict_saved
        lists, list_saved = self._lists, self._list_saved
        sets, set_saved = self._sets, self._set_saved
        visited: set[int] = {id(work)}
        atomic = _ATOMIC_TYPES

        def visit(w, s) -> None:
            if w is s:
                return  # 複製元と共有しているオブジェクトは保存しない
            t = type(w)
            if t in atomic or isinstance(w, (Enum, type)) or callable(w) and not hasattr(w, "__dict__"):
                return
            key = id(w)
            if key in visited:
                return
            visited.add(key)
            if t is tuple:
                # tuple 自体は不変。要素に複製されたオブジェクトがあれば辿る
                if type(s) is not tuple or len(s) != len(w):
                    raise SnapshotError(t)
                for a, b in zip(w, s):
                    visit(a, b)
            elif isinstance(w, list):
                if not isinstance(s, list) or len(s) != len(w):
                    raise SnapshotError(t)
                lists.append(w)
                list_saved.append(w[:])
                for a, b in zip(w, s):
                    visit(a, b)
            elif isinstance(w, dict):
                if not isinstance(s, dict):
                    raise SnapshotError(t)
                dicts.append(w)
                dict_saved.append(w.copy())
                visit_mapping(w, s)
            elif isinstance(w, set):
                for a in w:
                    if not (type(a) in atomic or isinstance(a, Enum)):
                        raise SnapshotError(type(a))
                sets.append(w)
                set_saved.append(set(w))
            else:
                d = getattr(w, "__dict__", None)
                sd = getattr(s, "__dict__", None)
                if (
                    type(d) is not dict
                    or not t.__module__.startswith("jpoke.")
                    or type(s) is not t
                    or type(sd) is not dict
                ):
                    # 内部状態をインスタンス辞書の外に持つ型（Random 等）は書き戻せない。
                    # また複製元と対応が取れないオブジェクトは保存の要否を判定できない
                    raise SnapshotError(t)
                dicts.append(d)
                dict_saved.append(d.copy())
                # インスタンス辞書は複製で属性の並びが変わりうるため属性名で照合する
                for name, value in d.items():
                    visit(value, sd.get(name, _MISSING))

        def visit_mapping(w: dict, s: dict) -> None:
            if len(s) != len(w):
                raise SnapshotError(dict)
            # 複製はキーの挿入順を保つため並びで照合する。不変なキーはキーで引き直し、
            # 並びの対応が崩れていても正しく照合する
            for (wk, wv), (sk, sv) in zip(w.items(), s.items()):
                if type(wk) in atomic or isinstance(wk, Enum):
                    if wk != sk:
                        sv = s.get(wk, _MISSING)
                else:
                    visit(wk, sk)
                visit(wv, sv)

        # 盤面自体は skip_keys を除いて保存する（呼び出し側が復元後に設定し直す）
        wd = work.__dict__
        sd = source.__dict__
        self._dicts.append(wd)
        self._dict_saved.append(wd.copy())
        for name, value in wd.items():
            if name in skip_keys:
                continue
            visit(value, sd.get(name))

    def restore(self) -> None:
        """記録した全オブジェクトを保存時の状態へ書き戻す。"""
        for d, saved in zip(self._dicts, self._dict_saved):
            d.clear()
            d.update(saved)
        for lst, saved_list in zip(self._lists, self._list_saved):
            lst[:] = saved_list
        for st, saved_set in zip(self._sets, self._set_saved):
            st.clear()
            st.update(saved_set)

    @property
    def n_objects(self) -> int:
        """保存しているオブジェクト（インスタンス辞書・コンテナ）の数（診断用）。"""
        return len(self._dicts) + len(self._lists) + len(self._sets)


class BranchCopier:
    """`Battle.copy(reseed, copy_logs)` と同じ盤面を、作業用盤面1つの使い回しで払い出す。

    `Battle.branch_copier()` から生成する。詳細と注意点は同メソッドの docstring を参照。
    """

    def __init__(self, source: Battle, reseed: bool, copy_logs: bool) -> None:
        self.source: Battle = source
        self.reseed: bool = reseed
        self.copy_logs: bool = copy_logs
        self._work: Battle | None = None
        self._snapshot: BattleSnapshot | None = None
        # 盤面を保存できなかった場合に True（以降は毎回 copy() する）
        self._fallback: bool = False

    def next(self) -> Battle:
        """次の分岐用の盤面を返す。

        1回目は `source.copy(reseed, copy_logs)` で作業用盤面を作り、その状態を保存する。
        2回目以降は同じ作業用盤面を保存状態へ書き戻し、乱数・ログを `copy()` と
        同じ規則で設定し直して返す（`source` の `_reseed_count` も同じだけ進む）。
        """
        source = self.source
        if self._fallback:
            return source.copy(reseed=self.reseed, copy_logs=self.copy_logs)
        work = self._work
        if work is None:
            work = source.copy(reseed=self.reseed, copy_logs=self.copy_logs)
            try:
                self._snapshot = BattleSnapshot(work, source, source._CLONE_KEYS)
            except SnapshotError:
                # 保存できない盤面では、毎回 copy() する従来の方式に切り替える
                self._fallback = True
                return work
            self._work = work
            return work
        assert self._snapshot is not None
        self._snapshot.restore()
        source._init_clone_runtime(work, copy_logs=self.copy_logs, reseed=self.reseed)
        return work
