"""jpoke のコマンドラインインターフェース。

`pip install jpoke` で導入される `jpoke` コマンド（または `python -m jpoke`）の実装。
標準ライブラリの `argparse` のみを使い、追加の依存は持たない。

サブコマンド:
  damage  ダメージ計算（ダメージ幅・割合・確定数）
  info    ポケモン・技の図鑑データ（種族値・実数値・技の性能）
  type    タイプ相性（攻撃側→防御側の倍率、防御側の弱点一覧）

使用例::

    jpoke damage ガブリアス カイリュー じしん げきりん --atk-nature いじっぱり --atk-evs A32
    jpoke info ガブリアス --nature ようき --evs A32S32
    jpoke type でんき みず ひこう
    jpoke type --def はがね フェアリー
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections.abc import Iterable, Sequence
from typing import Any, get_args

from jpoke import Battle, Player, Move, Pokemon
from jpoke.data import (
    ABILITIES,
    ITEMS,
    MOVES,
    NATURES,
    POKEDEX,
    TYPES,
    get_type_effectiveness,
)
from jpoke.types.ailment import AilmentName
from jpoke.types.global_field import GlobalFieldName
from jpoke.types.side_field import SideFieldName
from jpoke.types.terrain import TerrainName
from jpoke.types.weather import WeatherName

# 能力値キー（HABCDS 表記と英字表記の両方を受け付ける）
_STAT_KEYS: dict[str, str] = {
    "H": "hp", "A": "atk", "B": "def", "C": "spa", "D": "spd", "S": "spe",
    "HP": "hp", "ATK": "atk", "DEF": "def", "SPA": "spa", "SPD": "spd", "SPE": "spe",
}
_STAT_ORDER = ["hp", "atk", "def", "spa", "spd", "spe"]
_STAT_LABEL = {"hp": "H", "atk": "A", "def": "B", "spa": "C", "spd": "D", "spe": "S"}
_STAT_SPEC_RE = re.compile(r"(hp|atk|def|spa|spd|spe|[HABCDS])\s*[=:]?\s*([+-]?\d+)", re.IGNORECASE)

# 特性・持ち物を「無し」にするための指定
_NONE_WORDS = {"なし", "無し", "-", "none"}

_WEATHERS = [w for w in get_args(WeatherName) if w]
_TERRAINS = [t for t in get_args(TerrainName) if t]
_AILMENTS = [a for a in get_args(AilmentName) if a]
_SIDE_FIELDS = list(get_args(SideFieldName))
_GLOBAL_FIELDS = list(get_args(GlobalFieldName))

# 割合ダメージの壁技（ダメージ計算に影響するサイドフィールド）の既定継続ターン
_SIDE_FIELD_COUNT = 5


class CLIError(Exception):
    """利用者の入力ミスを表す例外（終了コード2でメッセージを表示する）。"""


# ---------------------------------------------------------------------------
# 入力の解釈
# ---------------------------------------------------------------------------

def _kana_variants(value: str) -> list[str]:
    """ひらがな⇔カタカナを相互変換した表記揺れ候補を返す。"""
    to_kata = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in value)
    to_hira = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in value)
    return [v for v in (to_kata, to_hira) if v != value]


def resolve_name(value: str, candidates: Iterable[str], label: str) -> str:
    """名前を候補集合から解決する。

    完全一致しなければひらがな⇔カタカナの表記揺れを試し、それでも見つからなければ
    近い候補を添えて `CLIError` を送出する。
    """
    pool = [c for c in candidates if c]
    pool_set = set(pool)
    if value in pool_set:
        return value
    for variant in _kana_variants(value):
        if variant in pool_set:
            return variant
    close = difflib.get_close_matches(value, pool, n=5, cutoff=0.4)
    hint = f" 候補: {'、'.join(close)}" if close else ""
    raise CLIError(f"{label}「{value}」が見つかりません。{hint}")


def parse_stat_spec(spec: str | None, *, allow_sign: bool = False) -> dict[str, int]:
    """能力値指定文字列を `{"atk": 32, ...}` 形式に変換する。

    `A32S32`・`A32,S32`・`atk=32 spe=32`・`H2 B32` などを受け付ける。
    `allow_sign=True`（ランク指定用）なら `A+2 C-1` のような符号付き指定を許す。
    """
    if not spec:
        return {}
    result: dict[str, int] = {}
    for m in _STAT_SPEC_RE.finditer(spec):
        key = _STAT_KEYS[m.group(1).upper()]
        raw = m.group(2)
        if not allow_sign and raw[0] in "+-":
            raise CLIError(f"「{spec}」: 符号付きの値はランク指定でのみ使えます。")
        result[key] = int(raw)
    leftover = re.sub(r"[\s,、/]", "", _STAT_SPEC_RE.sub("", spec))
    if leftover:
        raise CLIError(f"能力値の指定「{spec}」を解釈できません（例: A32S32 / atk=32,spe=32 / A+2）。")
    return result


def parse_hp_percent(value: str | None) -> float | None:
    """残りHPの割合指定（`50`・`50%`・`0.5` 不可）を 0〜100 の数値に変換する。"""
    if value is None:
        return None
    try:
        percent = float(value.rstrip("%"))
    except ValueError as e:
        raise CLIError(f"残りHP「{value}」は 1〜100 の数値で指定してください。") from e
    if not 0 < percent <= 100:
        raise CLIError(f"残りHP「{value}」は 1〜100 の数値で指定してください。")
    return percent


def _resolve_optional(value: str | None, candidates: Iterable[str], label: str) -> str | None:
    """`None`（未指定）・「なし」・候補名のいずれかを解決する。"""
    if value is None:
        return None
    if value.lower() in _NONE_WORDS:
        return ""
    return resolve_name(value, candidates, label)


# ---------------------------------------------------------------------------
# 表示ヘルパー
# ---------------------------------------------------------------------------

def _format_stats(stats: dict[str, int]) -> str:
    return "-".join(str(stats[k]) for k in _STAT_ORDER)


def _format_spec(spec: dict[str, int], *, signed: bool = False) -> str:
    parts = []
    for k in _STAT_ORDER + ["accuracy", "evasion"]:
        v = spec.get(k, 0)
        if v:
            label = _STAT_LABEL.get(k, k)
            parts.append(f"{label}{v:+d}" if signed else f"{label}{v}")
    return "".join(parts)


def _describe_mon(mon: Pokemon) -> str:
    """ダメージ計算結果の見出し用にポケモンを1行で要約する。"""
    items = [mon.name, f"Lv{mon.level}", mon.nature]
    evs = _format_spec(dict(zip(_STAT_ORDER, mon.evs)))
    if evs:
        items.append(evs)
    items.append(f"特性:{mon.ability.name or 'なし'}")
    items.append(f"持ち物:{mon.item.name or 'なし'}")
    if mon.is_terastallized:
        items.append(f"テラス:{mon.tera_type}")
    if mon.ailment.name:
        items.append(f"状態:{mon.ailment.name}")
    rank = _format_spec(dict(mon.boosts), signed=True)
    if rank:
        items.append(f"ランク:{rank}")
    items.append(f"実数値:{_format_stats(mon.stats)}")
    return " ".join(items)


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# damage サブコマンド
# ---------------------------------------------------------------------------

def _build_side(parser_args: argparse.Namespace, prefix: str, name: str, move_names: list[str]) -> dict[str, Any]:
    """攻撃側／防御側の指定を `Player.add_pokemon()` の引数に変換する。"""
    get = lambda key: getattr(parser_args, f"{prefix}_{key}")  # noqa: E731
    pokemon = resolve_name(name, POKEDEX.keys(), "ポケモン")
    ability = _resolve_optional(get("ability"), ABILITIES.keys(), "特性")
    if ability is None:
        ability = POKEDEX[pokemon].abilities[0]
    item = _resolve_optional(get("item"), ITEMS.keys(), "持ち物") or ""
    nature = resolve_name(get("nature"), NATURES, "性格") if get("nature") else "まじめ"
    tera = resolve_name(get("tera"), TYPES, "テラスタイプ") if get("tera") else None
    level = get("level")
    if not 1 <= level <= 100:
        raise CLIError(f"レベル {level} は 1〜100 で指定してください。")
    return {
        "name": pokemon,
        "nature": nature,
        "level": level,
        "ability": ability,
        "item": item,
        "moves": move_names or ["はねる"],
        "tera_type": tera,
        "evs": parse_stat_spec(get("evs")) or None,
        "ivs": parse_stat_spec(get("ivs")) or None,
    }


def _apply_rank(battle: Battle, mon: Pokemon, spec: dict[str, int]) -> None:
    """ランクを指定値（絶対値）に合わせる。場に出た時点の補正（いかく等）は上書きされる。"""
    delta = {k: v - mon.boosts[k] for k, v in spec.items() if v != mon.boosts[k]}
    if delta:
        battle.modify_stats(mon, delta, reason="CLI指定")


def _ko_label(per_attack: list[tuple[int, float]], max_attack: int) -> tuple[str, int | None, float]:
    """攻撃回数ごとの致死率から「確定n発」「乱数n発」の表記を作る。"""
    for count, prob in per_attack:
        if prob >= 1 - 1e-12:
            return f"確定{count}発", count, 1.0
        if prob > 0:
            return f"乱数{count}発 ({prob:.1%})", count, prob
    return f"{max_attack}発で倒せない", None, 0.0


def calc_damage_report(args: argparse.Namespace) -> dict[str, Any]:
    """damage サブコマンドの計算本体。表示用・JSON出力用の辞書を返す。"""
    move_names = [resolve_name(m, MOVES.keys(), "技") for m in args.moves]
    atk_kwargs = _build_side(args, "atk", args.attacker, move_names)
    def_kwargs = _build_side(args, "def", args.defender, [])
    atk_rank = parse_stat_spec(args.atk_rank, allow_sign=True)
    def_rank = parse_stat_spec(args.def_rank, allow_sign=True)
    for key, v in {**atk_rank, **def_rank}.items():
        if not -6 <= v <= 6:
            raise CLIError(f"ランク {_STAT_LABEL[key]}{v:+d} は -6〜+6 で指定してください。")
    def_hp = parse_hp_percent(args.def_hp)

    weather = resolve_name(args.weather, _WEATHERS, "天候") if args.weather else None
    terrain = resolve_name(args.terrain, _TERRAINS, "フィールド") if args.terrain else None
    def_sides = [resolve_name(s, _SIDE_FIELDS, "場の状態") for s in args.def_side]
    globals_ = [resolve_name(g, _GLOBAL_FIELDS, "全体の場") for g in args.global_field]
    atk_ailment = resolve_name(args.atk_ailment, _AILMENTS, "状態異常") if args.atk_ailment else None
    def_ailment = resolve_name(args.def_ailment, _AILMENTS, "状態異常") if args.def_ailment else None

    atk_player = Player("攻撃側")
    atk_player.add_pokemon(**atk_kwargs)
    def_player = Player("防御側")
    def_player.add_pokemon(**def_kwargs)
    battle = Battle(atk_player, def_player, n_selected=1, seed=0)
    battle.start()
    attacker = battle.get_active(atk_player)
    defender = battle.get_active(def_player)
    assert attacker is not None and defender is not None

    warnings: list[str] = []
    # 場の状態 → 状態異常 → HP → ランク → テラスタルの順で盤面を組み立てる
    if weather is not None:
        battle.set_weather(weather)
    if terrain is not None:
        battle.set_terrain(terrain)
    for name in globals_:
        battle.activate_global_field(name, 5)
    for name in def_sides:
        battle.activate_side_field(def_player, name, _SIDE_FIELD_COUNT)
    for mon, ailment in ((attacker, atk_ailment), (defender, def_ailment)):
        if ailment and not battle.set_ailment(mon, ailment):
            warnings.append(f"{mon.name} を「{ailment}」にできませんでした（免疫など）。")
    if def_hp is not None:
        target_hp = max(1, int(defender.max_hp * def_hp / 100))
        battle.modify_hp(defender, v=target_hp - defender.hp, reason="CLI指定")
    _apply_rank(battle, attacker, atk_rank)
    _apply_rank(battle, defender, def_rank)
    if args.atk_tera:
        attacker.terastallize()
    if args.def_tera:
        defender.terastallize()

    results = []
    for move_name in move_names:
        move = Move(move_name)
        entry: dict[str, Any] = {
            "move": move_name,
            "type": move.type,
            "category": move.category,
        }
        if not move.is_attack:
            entry["note"] = "変化技のため計算対象外"
            results.append(entry)
            continue
        damages = battle.calc_damages(attacker, defender, move_name, critical=args.critical)
        hits = args.hits if args.hits is not None else move.max_hits
        if move.max_hits > 1:
            hits = max(move.min_hits, min(hits, move.max_hits))
        lethal = battle.calc_lethal(
            attacker, (move_name, hits) if hits > 1 else move_name,
            critical=args.critical, max_attack=args.max_attack,
        )
        per_attack: dict[int, float] = {}
        for hit in lethal:
            per_attack[hit.attack_count] = hit.lethal_probability
        label, ko_count, ko_prob = _ko_label(sorted(per_attack.items()), args.max_attack)
        lo, hi = min(damages), max(damages)
        entry.update({
            "hits": hits,
            "damages": damages,
            "min": lo,
            "max": hi,
            "min_percent": round(lo * hits / defender.max_hp * 100, 1),
            "max_percent": round(hi * hits / defender.max_hp * 100, 1),
            "ko": {"label": label, "count": ko_count, "probability": ko_prob},
        })
        if hi == 0:
            entry["ko"]["label"] = "ダメージなし"
        results.append(entry)

    return {
        "attacker": _mon_dict(attacker),
        "defender": _mon_dict(defender),
        "field": {
            "weather": battle.weather.name if battle.weather else "",
            "terrain": battle.terrain.name if battle.terrain else "",
            "defender_side": def_sides,
            "global": globals_,
        },
        "critical": args.critical,
        "results": results,
        "warnings": warnings,
        "_summary": {"attacker": _describe_mon(attacker), "defender": _describe_mon(defender)},
    }


def _mon_dict(mon: Pokemon) -> dict[str, Any]:
    return {
        "name": mon.name,
        "level": mon.level,
        "nature": mon.nature,
        "ability": mon.ability.name,
        "item": mon.item.name,
        "terastallized": mon.is_terastallized,
        "tera_type": mon.tera_type if mon.is_terastallized else "",
        "types": [t for t in mon.types if t],
        "ailment": mon.ailment.name,
        "rank": {k: v for k, v in mon.boosts.items() if v},
        "stats": dict(mon.stats),
        "hp": mon.hp,
        "max_hp": mon.max_hp,
    }


def cmd_damage(args: argparse.Namespace) -> int:
    report = calc_damage_report(args)
    summary = report.pop("_summary")
    if args.json:
        _print_json(report)
        return 0

    print(f"攻撃: {summary['attacker']}")
    print(f"防御: {summary['defender']} (HP {report['defender']['hp']}/{report['defender']['max_hp']})")
    field = report["field"]
    env = [x for x in (field["weather"], field["terrain"], *field["defender_side"], *field["global"]) if x]
    if args.critical:
        env.append("急所")
    if env:
        print(f"状況: {' / '.join(env)}")
    for w in report["warnings"]:
        print(f"注意: {w}")
    print()
    for r in report["results"]:
        if "note" in r:
            print(f"{r['move']}: {r['note']}")
            continue
        if r["hits"] > 1:
            n = r["hits"]
            damage = f"{r['min']}~{r['max']} ×{n}回 = {r['min'] * n}~{r['max'] * n}"
        else:
            damage = f"{r['min']}~{r['max']}"
        print(f"{r['move']}: {damage} ({r['min_percent']}%~{r['max_percent']}%) {r['ko']['label']}")
        if args.rolls:
            print(f"  乱数: {' '.join(str(d) for d in r['damages'])}")
    return 0


# ---------------------------------------------------------------------------
# info サブコマンド
# ---------------------------------------------------------------------------

def _pokemon_info(args: argparse.Namespace, name: str) -> dict[str, Any]:
    data = POKEDEX[name]
    nature = resolve_name(args.nature, NATURES, "性格") if args.nature else "まじめ"
    mon = Pokemon(name, nature=nature, level=args.level)
    evs = parse_stat_spec(args.evs)
    ivs = parse_stat_spec(args.ivs)
    if evs:
        mon.set_evs(evs)
    if ivs:
        mon.set_ivs(ivs)
    return {
        "kind": "pokemon",
        "name": name,
        "types": [t for t in data.types if t],
        "base_stats": dict(zip(_STAT_ORDER, data.base)),
        "base_total": sum(data.base),
        "abilities": [a for a in data.abilities if a],
        "weight": data.weight,
        "stats": {"level": args.level, "nature": nature, "evs": evs, "ivs": ivs, "values": dict(mon.stats)},
        "learnset": list(data.learnset) if args.moves else None,
        "learnset_count": len(data.learnset),
    }


def _move_info(name: str) -> dict[str, Any]:
    move = Move(name)
    return {
        "kind": "move",
        "name": name,
        "type": move.type,
        "category": move.category,
        "power": move.base_power,
        "accuracy": move.accuracy,
        "pp": move.max_pp,
        "priority": move.priority,
        "target": move.target,
        "hits": [move.min_hits, move.max_hits] if move.max_hits > 1 else None,
        "flags": sorted(MOVES[name].flags),
    }


def cmd_info(args: argparse.Namespace) -> int:
    name = args.name
    for variant in [name, *_kana_variants(name)]:
        if variant in POKEDEX:
            info = _pokemon_info(args, variant)
            break
        if variant in MOVES:
            info = _move_info(variant)
            break
    else:
        resolve_name(name, [*POKEDEX.keys(), *MOVES.keys()], "ポケモン・技")
        raise AssertionError("unreachable")

    if args.json:
        _print_json(info)
        return 0
    if info["kind"] == "pokemon":
        base = info["base_stats"]
        print(f"{info['name']}  タイプ:{'/'.join(info['types'])}  重さ:{info['weight']}kg")
        print(f"種族値: {_format_stats(base)} (合計{info['base_total']})")
        print(f"特性: {'、'.join(info['abilities']) or 'なし'}")
        st = info["stats"]
        cond = f"Lv{st['level']} {st['nature']}"
        if st["evs"]:
            cond += f" 努力値{_format_spec(st['evs'])}"
        if st["ivs"]:
            cond += f" 個体値{_format_spec(st['ivs'])}"
        print(f"実数値: {_format_stats(st['values'])} ({cond})")
        if info["learnset"] is not None:
            print(f"覚える技（{info['learnset_count']}）: {'、'.join(info['learnset'])}")
        else:
            print(f"覚える技: {info['learnset_count']}種（--moves で一覧表示）")
    else:
        category = {"physical": "物理", "special": "特殊", "status": "変化"}.get(info["category"], info["category"])
        print(f"{info['name']}  タイプ:{info['type']}  分類:{category}")
        power = info["power"] if info["power"] is not None else "-"
        accuracy = info["accuracy"] if info["accuracy"] is not None else "必中"
        print(f"威力:{power}  命中:{accuracy}  PP:{info['pp']}  優先度:{info['priority']:+d}  対象:{info['target']}")
        if info["hits"]:
            print(f"攻撃回数: {info['hits'][0]}〜{info['hits'][1]}回")
        if info["flags"]:
            print(f"フラグ: {', '.join(info['flags'])}")
    return 0


# ---------------------------------------------------------------------------
# type サブコマンド
# ---------------------------------------------------------------------------

_ATTACK_TYPES = [t for t in TYPES if t and t != "ステラ"]


def cmd_type(args: argparse.Namespace) -> int:
    if args.defense:
        def_types = [resolve_name(t, _ATTACK_TYPES, "タイプ") for t in args.types]
        if not 1 <= len(def_types) <= 2:
            raise CLIError("--def には防御側のタイプを1〜2個指定してください。")
        table: dict[float, list[str]] = {}
        for atk in _ATTACK_TYPES:
            table.setdefault(get_type_effectiveness(atk, def_types), []).append(atk)
        if args.json:
            _print_json({"defense": def_types, "table": {str(k): v for k, v in sorted(table.items(), reverse=True)}})
            return 0
        print(f"防御側 {'/'.join(def_types)} の被ダメージ倍率（静的な相性表のみ）")
        for mult, atks in sorted(table.items(), reverse=True):
            if mult != 1:
                print(f"  ×{mult:g}: {'、'.join(atks)}")
        return 0

    if not 2 <= len(args.types) <= 3:
        raise CLIError("攻撃タイプ1つと防御側のタイプ1〜2個を指定してください（例: jpoke type でんき みず ひこう）。")
    atk = resolve_name(args.types[0], _ATTACK_TYPES, "タイプ")
    def_types = [resolve_name(t, _ATTACK_TYPES, "タイプ") for t in args.types[1:]]
    mult = get_type_effectiveness(atk, def_types)
    if args.json:
        _print_json({"attack": atk, "defense": def_types, "multiplier": mult})
    else:
        print(f"{atk} → {'/'.join(def_types)}: ×{mult:g}")
    return 0


# ---------------------------------------------------------------------------
# パーサー
# ---------------------------------------------------------------------------

def _add_side_options(parser: argparse.ArgumentParser, prefix: str, label: str) -> None:
    group = parser.add_argument_group(f"{label}の指定")
    group.add_argument(f"--{prefix}-nature", metavar="性格", help="性格（既定: まじめ）")
    group.add_argument(f"--{prefix}-ability", metavar="特性", help="特性（既定: 図鑑の先頭。「なし」で無効）")
    group.add_argument(f"--{prefix}-item", metavar="持ち物", help="持ち物")
    group.add_argument(f"--{prefix}-evs", metavar="努力値", help="努力値（Champions形式0〜32。例: A32S32）")
    group.add_argument(f"--{prefix}-ivs", metavar="個体値", help="個体値（既定31。例: S0）")
    group.add_argument(f"--{prefix}-level", metavar="Lv", type=int, default=50, help="レベル（既定: 50）")
    group.add_argument(f"--{prefix}-rank", metavar="ランク", help="ランク（例: A+2 / B-1。場に出た時の補正を上書き）")
    group.add_argument(f"--{prefix}-tera", metavar="タイプ", help="テラスタルする（タイプを指定）")
    group.add_argument(f"--{prefix}-ailment", metavar="状態異常", help="状態異常（例: やけど）")


def build_parser() -> argparse.ArgumentParser:
    from jpoke import __version__

    parser = argparse.ArgumentParser(
        prog="jpoke",
        description="jpoke コマンドラインツール（ポケモンチャンピオンズ シングルバトル準拠）",
    )
    parser.add_argument("--version", action="version", version=f"jpoke {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    p = sub.add_parser(
        "damage", help="ダメージ計算",
        description="攻撃側が防御側に技を使ったときのダメージ幅と確定数を計算する。"
                    "両者が場に出た時点の効果（いかく・天候特性など）は自動で反映される。",
    )
    p.add_argument("attacker", help="攻撃側のポケモン")
    p.add_argument("defender", help="防御側のポケモン")
    p.add_argument("moves", nargs="+", help="技（複数可）")
    _add_side_options(p, "atk", "攻撃側")
    _add_side_options(p, "def", "防御側")
    p.add_argument("--def-hp", metavar="%", help="防御側の残りHP割合（例: 50）")
    env = p.add_argument_group("場の指定")
    env.add_argument("--weather", metavar="天候", help="天候（" + "・".join(_WEATHERS) + "）")
    env.add_argument("--terrain", metavar="フィールド", help="フィールド（" + "・".join(_TERRAINS) + "）")
    env.add_argument("--def-side", metavar="場の状態", action="append", default=[],
                     help="防御側の場の状態（リフレクター・ひかりのかべ・オーロラベール等。複数指定可）")
    env.add_argument("--global-field", metavar="場", action="append", default=[],
                     help="全体の場（" + "・".join(_GLOBAL_FIELDS) + "。複数指定可）")
    calc = p.add_argument_group("計算の指定")
    calc.add_argument("--critical", "-c", action="store_true", help="急所に当たった場合を計算する")
    calc.add_argument("--hits", type=int, metavar="N", help="連続技のヒット数（既定: 最大回数）")
    calc.add_argument("--max-attack", type=int, default=4, metavar="N", help="確定数を調べる最大攻撃回数（既定: 4）")
    calc.add_argument("--rolls", action="store_true", help="乱数16通りのダメージを表示する")
    p.add_argument("--json", action="store_true", help="JSONで出力する")
    p.set_defaults(func=cmd_damage)

    p = sub.add_parser("info", help="ポケモン・技の図鑑データ", description="ポケモンの種族値・実数値、または技の性能を表示する。")
    p.add_argument("name", help="ポケモン名または技名")
    p.add_argument("--nature", metavar="性格", help="実数値計算に使う性格（既定: まじめ）")
    p.add_argument("--evs", metavar="努力値", help="実数値計算に使う努力値（例: H32A32）")
    p.add_argument("--ivs", metavar="個体値", help="実数値計算に使う個体値（既定31）")
    p.add_argument("--level", type=int, default=50, metavar="Lv", help="レベル（既定: 50）")
    p.add_argument("--moves", action="store_true", help="覚える技を一覧表示する")
    p.add_argument("--json", action="store_true", help="JSONで出力する")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser(
        "type", help="タイプ相性",
        description="攻撃タイプ→防御タイプの倍率を表示する。--def では防御側の弱点・耐性一覧を表示する。"
                    "特性・持ち物・浮遊などのバトル文脈は考慮しない（それらは damage を使う）。",
    )
    p.add_argument("types", nargs="+", help="攻撃タイプ 防御タイプ [防御タイプ2]（--def 時は防御タイプのみ）")
    p.add_argument("--def", dest="defense", action="store_true", help="防御側タイプの相性一覧を表示する")
    p.add_argument("--json", action="store_true", help="JSONで出力する")
    p.set_defaults(func=cmd_type)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI のエントリポイント。終了コードを返す。"""
    # Windows のコンソール（cp932 等）でも日本語・記号を出力できるようにする
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(errors="replace")
            except (ValueError, OSError):
                pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except CLIError as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
