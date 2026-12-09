"""バトル計算で使う共通数学関数。"""

from __future__ import annotations

import math

from jpoke.utils.constants import (
    STAT_RANK_MIN,
    STAT_RANK_MAX,
    CRITICAL_RANK_MIN,
    CRITICAL_RANK_MAX,
    FIXED_POINT_BASE,
)


def clamp_stats(value: int) -> int:
    """能力ランクを-6～+6の範囲に収める。"""
    return max(STAT_RANK_MIN, min(STAT_RANK_MAX, value))


def clamp_critic(value: int) -> int:
    """クリティカルランクを0～3の範囲に収める。"""
    return max(CRITICAL_RANK_MIN, min(CRITICAL_RANK_MAX, value))


def round_half_down(v: float) -> int:
    """五捨五超入で丸める。

    旧実装の ``Decimal(str(v)).quantize(...)`` と等価（``str(float)`` は float に
    丸め戻る最短10進表現のため、実質 float が表す実数値の丸めと一致する）。
    ``Decimal`` はダメージ計算のホットパスで重いため ``math.ceil`` で計算する。
    """
    return math.ceil(v - 0.5)


def round_half_up(v: float) -> int:
    """四捨五入で丸める（ちょうど0.5は切り上げ）。

    HP吸収技（ドレイン技）の回復量計算など、第五世代以降の四捨五入仕様に合わせる。
    """
    return math.floor(v + 0.5)


def apply_modifier_half_down(value: int | float, modifier: int | float) -> int:
    """4096基準の固定小数点補正を五捨五超入で適用する。

    ``round_half_down(value * modifier / 4096)`` と等価。両方が整数のときは
    ``(value * modifier + 2047) >> 12`` の整数演算で求める
    （五捨五超入 ``ceil(x - 0.5)`` に ``x = value * modifier / 4096`` を代入して整理した式）。
    ハンドラが float の補正値を返した場合は従来どおり float 経由で丸める。
    """
    if type(value) is int and type(modifier) is int:
        return (value * modifier + 2047) >> 12
    return round_half_down(value * modifier / FIXED_POINT_BASE)


def apply_fixed_modifier(value: int, modifier: int) -> int:
    """4096基準の固定小数点補正を適用する。"""
    return value * modifier // FIXED_POINT_BASE
