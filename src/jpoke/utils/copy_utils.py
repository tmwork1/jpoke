"""オブジェクトのコピーを効率的に行うユーティリティ関数。

選択的にディープコピーとシャローコピーを使い分けることで、
パフォーマンスを最適化します。
"""
from copy import deepcopy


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
    # setattr() ではなくインスタンス辞書へ直接書き込む（属性ごとの関数呼び出しを省く。
    # 複製対象のクラスは __setattr__ を上書きしておらず、__dict__ のキーは
    # インスタンス属性なのでデータディスクリプタとも衝突しない）
    new_dict = new.__dict__
    for key, val in old.__dict__.items():
        if key in skip_keys:
            continue
        if keys_to_deepcopy and key in keys_to_deepcopy:
            new_dict[key] = _deepcopy_fast(val, {} if memo is None else memo)
        elif type(val) in _ATOMIC_TYPES:
            # 大半の属性はスカラー値なので recursive_copy の呼び出し自体を省く
            new_dict[key] = val
        else:
            new_dict[key] = recursive_copy(val)
    return new


# deepcopy しても同一オブジェクトが返る不変スカラー型（tuple/frozenset は要素に
# 可変オブジェクトを含みうるため含めない）
_DEEP_ATOMIC_TYPES = frozenset({int, float, bool, str, bytes, type(None)})


def _deepcopy_fast(val, memo: dict):
    """``copy.deepcopy(val, memo)`` と同じ結果を返す高速版。

    盤面の複製で大量に現れる「素の dict / list」と「不変スカラー」だけを自前で処理し、
    それ以外（__deepcopy__ を持つモデル・tuple・set・Enum 等）は ``copy.deepcopy`` に任せる。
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
    return deepcopy(val, memo)


_NIL = object()


# recursive_copy がそのまま返す（複製不要な）代表的な型。型の完全一致で判定する
# 高速経路用で、ここに無い型も従来どおり isinstance で判定されるため結果は変わらない
_ATOMIC_TYPES = frozenset({int, float, bool, str, bytes, type(None), tuple, frozenset})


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
        return {recursive_copy(item) for item in obj}
    else:
        return obj
