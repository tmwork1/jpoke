"""オブジェクトのコピーを効率的に行うユーティリティ関数。

選択的にディープコピーとシャローコピーを使い分けることで、
パフォーマンスを最適化します。
"""
from copy import deepcopy
from typing import Any, Callable


def fast_copy(old, new, keys_to_deepcopy: list[str] | None = None,
              skip_keys: tuple[str, ...] | list[str] = (),
              memo: dict | None = None):
    """指定されたkeyのみdeep copyし、それ以外はshallow copyする

    Args:
        old: コピー元オブジェクト
        new: コピー先オブジェクト
        keys_to_deepcopy: deep copyする属性名のリスト
        skip_keys: コピーせず、コピー先へも設定しない属性名（呼び出し側が別途設定する）
        memo: deepcopy の memo 辞書。渡すと deep copy 対象キー間の同一性
            （例: last_move と moves[i] が同じ Move を指す関係）がコピー後も保たれる。
            None の場合は従来通りキーごとに独立して deepcopy する

    Returns:
        コピー先オブジェクト
    """
    # インスタンス辞書を丸ごと（C実装の dict.copy で）複製してから、可変な値だけを
    # 差し替える。setattr() を使わずインスタンス辞書へ直接書き込む（複製対象のクラスは
    # __setattr__ を上書きしておらず、__dict__ のキーはインスタンス属性なので
    # データディスクリプタとも衝突しない）
    state = old.__dict__.copy()
    for key in skip_keys:
        state.pop(key, None)
    for key, val in state.items():
        # 値の差し替えのみでキーは増減しないため、走査中の代入は安全。
        # 大半の属性はスカラー値なので、型の完全一致で判定してそのまま共有する
        t = type(val)
        if keys_to_deepcopy and key in keys_to_deepcopy:
            # tuple/frozenset は可変な要素を含みうるので deepcopy の対象に残す
            if t not in _DEEP_ATOMIC_TYPES:
                state[key] = _deepcopy_fast(val, {} if memo is None else memo)
        elif t not in _ATOMIC_TYPES:
            state[key] = recursive_copy(val)
    new.__dict__.update(state)
    return new


# deepcopy しても同一オブジェクトが返る不変スカラー型（tuple/frozenset は要素に
# 可変オブジェクトを含みうるため含めない）
_DEEP_ATOMIC_TYPES = frozenset({int, float, bool, str, bytes, type(None)})


def _deepcopy_fast(val, memo: dict):
    """``copy.deepcopy(val, memo)`` と同じ結果を返す高速版。

    盤面の複製で大量に現れる「素の dict / list」と「不変スカラー」を自前で処理し、
    ``__deepcopy__`` を持つオブジェクト（モデル・マネージャー・Enum 等）はそれを直接呼ぶ。
    それ以外（tuple・set 等）は ``copy.deepcopy`` に任せる。
    dict/list 自体も memo に登録するため、同一コンテナを複数箇所から参照している場合の
    同一性も ``copy.deepcopy`` と同じく保たれる。
    （``copy.deepcopy`` の ``_keep_alive`` は省くが、複製元は複製中ずっと元の盤面から
    参照され続けるため id の再利用は起きない）
    """
    t = type(val)
    if t in _DEEP_ATOMIC_TYPES:
        return val
    if t is dict:
        y = memo.get(id(val), _NIL)
        if y is not _NIL:
            return y
        y = {}
        memo[id(val)] = y
        for k, v in val.items():
            if type(k) not in _DEEP_ATOMIC_TYPES:
                k = deepcopy(k, memo)
            y[k] = v if type(v) in _DEEP_ATOMIC_TYPES else _deepcopy_fast(v, memo)
        return y
    if t is list:
        y = memo.get(id(val), _NIL)
        if y is not _NIL:
            return y
        y = []
        memo[id(val)] = y
        append = y.append
        for v in val:
            append(v if type(v) in _DEEP_ATOMIC_TYPES else _deepcopy_fast(v, memo))
        return y
    # __deepcopy__ を持つモデル・マネージャーは copy.deepcopy の汎用ディスパッチ
    # （_deepcopy_dispatch 参照・issubclass・getattr・_keep_alive）を通さず直接呼ぶ。
    # memo の確認と登録は copy.deepcopy と同じ手順で行う
    copier = getattr(t, "__deepcopy__", None)
    if copier is not None and not isinstance(val, type):
        y = memo.get(id(val), _NIL)
        if y is not _NIL:
            return y
        y = copier(val, memo)
        if y is not val:
            memo[id(val)] = y
        return y
    return deepcopy(val, memo)


_NIL = object()


def deepcopy_effects(val: list | dict, memo: dict):
    """効果オブジェクト（`GameEffect`）を要素に持つ list / dict を複製する。

    ``_deepcopy_fast(val, memo)`` と同じ結果を返す。要素の効果オブジェクトは
    汎用ディスパッチを経ず ``__deepcopy__`` を直接呼ぶ（それ以外の要素は
    ``_deepcopy_fast`` に任せる）。コンテナ自体も memo に登録する。
    """
    y = memo.get(id(val), _NIL)
    if y is not _NIL:
        return y
    if isinstance(val, list):
        new_list: list = []
        memo[id(val)] = new_list
        for v in val:
            new_list.append(_copy_item(v, memo))
        return new_list
    new_dict: dict = {}
    memo[id(val)] = new_dict
    for k, v in val.items():
        if type(k) not in _DEEP_ATOMIC_TYPES:
            k = deepcopy(k, memo)
        new_dict[k] = _copy_item(v, memo)
    return new_dict


def _copy_item(v, memo: dict):
    """deepcopy_effects の要素の複製。"""
    copier = _EFFECT_COPIERS.get(type(v))
    if copier is None:
        return v if type(v) in _DEEP_ATOMIC_TYPES else _deepcopy_fast(v, memo)
    y = memo.get(id(v), _NIL)
    if y is not _NIL:
        return y
    return copier(v, memo)


# 効果オブジェクトの型 -> その __deepcopy__（GameEffect.__init_subclass__ が登録する）
_EFFECT_COPIERS: dict[type, Callable[[Any, dict], Any]] = {}


# recursive_copy がそのまま返す（複製不要な）型。型の完全一致で判定する高速経路用。
# 初期値は代表的な不変型で、recursive_copy が「list/dict/set の派生ではない」と判定した型
# （マスタデータの dataclass、Enum、Battle やモデルへの参照など）を実行時に追加していく。
# ここに無い型も従来どおり isinstance で判定されるため、結果は変わらない
_ATOMIC_TYPES: set[type] = {int, float, bool, str, bytes, type(None), tuple, frozenset}


def recursive_copy(obj):
    """オブジェクトを再帰的にコピーする

    Args:
        obj: コピーするオブジェクト

    Returns:
        コピーされたオブジェクト
    """
    t = type(obj)
    if t in _ATOMIC_TYPES:
        return obj
    if t is list:
        return [item if type(item) in _ATOMIC_TYPES else recursive_copy(item) for item in obj]
    if t is dict:
        return {
            k: v if type(v) in _ATOMIC_TYPES else recursive_copy(v)
            for k, v in obj.items()
        }
    # 以下は list/dict/set のサブクラスを含む従来の判定
    if isinstance(obj, list):
        return [recursive_copy(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: recursive_copy(v) for k, v in obj.items()}
    elif isinstance(obj, set):
        # frozenset は不変なので共有してよい（isinstance(frozenset(), set) は False）
        if not obj:
            return set()
        return {recursive_copy(item) for item in obj}
    else:
        # list/dict/set の派生でない型はそのまま返す型として記憶し、次回から判定を省く
        _ATOMIC_TYPES.add(t)
        return obj
