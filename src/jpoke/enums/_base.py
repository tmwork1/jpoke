from enum import Enum


class IdentityHashEnum(Enum):
    """同一性ハッシュを使う Enum の基底クラス。

    標準の `Enum.__hash__` は Python で実装され（`hash(self._name_)`）、イベント発火や
    割り込み判定のたびに辞書のキーとして大量に呼ばれる。Enum のメンバーはシングルトンで、
    等価判定も同一性で行われるため、C 実装の `object.__hash__` に置き換えても
    辞書・集合での振る舞いは変わらない（ハッシュ値は名前に依らずプロセスごとに異なる）。
    """
    __hash__ = object.__hash__
