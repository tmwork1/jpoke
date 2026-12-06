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
    for key, val in old.__dict__.items():
        if key in skip_keys:
            continue
        if keys_to_deepcopy and key in keys_to_deepcopy:
            setattr(new, key, deepcopy(val, memo))
        else:
            setattr(new, key, recursive_copy(val))
    return new


def recursive_copy(obj):
    """オブジェクトを再帰的にコピーする

    Args:
        obj: コピーするオブジェクト

    Returns:
        コピーされたオブジェクト
    """
    if isinstance(obj, list):
        return [recursive_copy(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: recursive_copy(v) for k, v in obj.items()}
    elif isinstance(obj, set):
        # frozenset は不変なので共有してよい（isinstance(frozenset(), set) は False）
        return {recursive_copy(item) for item in obj}
    else:
        return obj
