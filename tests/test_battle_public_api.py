"""`Battle` の公開API（`active_side_fields` / Player 検証）に対する単体テスト。

- `Battle.active_side_fields()`: `battle.get_side(...).fields.values()` を
  `is_active` で絞り込む処理を外部コードに書かせず公開メソッド経由にするためのテスト。
- `Battle.__init__` の Player 検証: `Player` の hashability・同一性ベース `__eq__` が
  崩れているサブクラスを渡した場合に、分かりやすいメッセージ付きの `TypeError` が
  送出されることを確認する。
"""
from dataclasses import dataclass, field

import pytest

from jpoke import Battle, Player, Pokemon
from . import test_utils as t

def _make_team() -> list[Pokemon]:
    """Player検証テスト用の最小構成チームを作る。"""
    return [Pokemon("ピカチュウ", move_names=["たいあたり"])]

@dataclass
class _UnhashablePlayer(Player):
    """`eq=False` を指定していない `@dataclass` の Player サブクラス。

    dataclass はデフォルト（`eq=True`, `frozen=False`）だと `__hash__` を
    自動的に `None` にするため、意図せず unhashable になる典型例として使う。
    """
    username: str = ""
    team: list = field(default_factory=list)

@dataclass(eq=False)
class _HashableEqFalsePlayer(Player):
    """`@dataclass(eq=False)` を指定した Player サブクラス。

    `__eq__` が生成されないため `Player`（`object`）由来の同一性ベース比較・
    ハッシュがそのまま使われ、Battle に渡しても問題なく構築できることを確認する用途。
    """
    username: str = ""
    team: list = field(default_factory=list)

@dataclass(frozen=True)
class _ValueEqPlayer(Player):
    """値ベースの `__eq__`/`__hash__` を持つ Player サブクラス。

    `team` は `compare=False` にして比較対象から除外しているため、
    `username` が同じ2インスタンスは互いに `==` で等しくなる
    （＝同一性ベース比較が崩れている状態を再現する）。
    """
    username: str = ""
    team: list = field(default_factory=list, compare=False)


def test_Player_dataclass_eq_False指定サブクラスは正常にBattleを構築できる():
    """`@dataclass(eq=False)` の Player サブクラスは同一性ベースの比較・ハッシュを
    保持するため、Battle を問題なく構築できることを確認する"""
    player1 = _HashableEqFalsePlayer(username="P1", team=_make_team())
    player2 = _HashableEqFalsePlayer(username="P2", team=_make_team())

    battle = Battle(player1, player2)

    assert battle.players == (player1, player2)


def test_Player_eq指定なしのdataclassサブクラスを渡すとハッシュ不可を説明するTypeErrorが送出される():
    """`@dataclass` のみ（eq=False未指定）の Player サブクラスは __hash__ が
    None になるため、原因を説明する TypeError が送出されることを確認する"""
    player1 = _UnhashablePlayer(username="P1", team=_make_team())
    player2 = Player(username="P2")
    player2.team = _make_team()

    with pytest.raises(TypeError, match="ハッシュ可能"):
        Battle(player1, player2)


def test_Player_値ベースのeqを持つPlayer同士を渡すとTypeErrorが送出される():
    """互いに `==` で等しくなってしまう（値ベースの __eq__ を持つ）Player を
    渡すと、区別可能性の問題を説明する TypeError が送出されることを確認する"""
    player1 = _ValueEqPlayer(team=_make_team())
    player2 = _ValueEqPlayer(team=_make_team())
    assert player1 == player2  # 前提: 値ベースの eq により等値になる

    with pytest.raises(TypeError, match="区別可能"):
        Battle(player1, player2)


@pytest.mark.parametrize("name,amount", [("リフレクター", 10), ("ねがいごと", -1)])
def test_activate_side_field_不正な量はValueErrorで発動しない(name, amount: int):
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])

    with pytest.raises(ValueError):
        battle.activate_side_field(battle.players[0], name, 5, amount=amount)

    assert not battle.get_side(battle.players[0]).get(name).is_active


@pytest.mark.parametrize("name,sign", [("ねがいごと", 1), ("みらいよち", -1), ("はめつのねがい", -1)])
def test_activate_side_field_遅れて働く効果の量と残りターン(name, sign: int):
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    battle.modify_hp(mon, v=-100)
    before = mon.hp

    assert battle.activate_side_field(battle.players[0], name, 2, amount=30)
    assert not battle.activate_side_field(battle.players[0], name, 2, amount=50)

    t.end_turn(battle)
    assert mon.hp == before
    t.end_turn(battle)
    assert mon.hp == before + sign * 30


def test_active_side_fields_PlayerとPokemonのどちらを渡しても同じ結果になる():
    """source に Player を渡した場合と、その場に出ているPokemonを渡した場合で
    結果が一致することを確認する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        side0={"リフレクター": 5},
    )

    by_player = battle.active_side_fields(battle.players[0])
    by_pokemon = battle.active_side_fields(battle.actives[0])

    assert by_player == by_pokemon
    assert {f.name for f in by_player} == {"リフレクター"}


def test_active_side_fields_何も張っていない場合は空リストを返す():
    """サイドフィールドを何も設置していない状態では空リストが返ることを確認する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
    )

    assert battle.active_side_fields(battle.players[0]) == []


def test_active_side_fields_壁や設置技を張った状態でアクティブなものだけ返す():
    """リフレクターとまきびしを張った状態で、その2つだけが返ることを確認する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        side0={"リフレクター": 5, "まきびし": 1},
    )

    fields = battle.active_side_fields(battle.players[0])

    assert {f.name for f in fields} == {"リフレクター", "まきびし"}
    assert all(f.is_active for f in fields)


def test_active_side_fields_非アクティブなFieldが混ざらない():
    """設置していないサイドフィールドの Field（name が空文字列）が
    戻り値に含まれないことを確認する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        side0={"リフレクター": 5},
    )

    fields = battle.active_side_fields(battle.players[0])

    # get_side().fields は全SideFieldName分のFieldを常時保持しているため、
    # 設置していないフィールドが1つでもあれば全件より返り値の方が少なくなる
    assert len(fields) < len(battle.get_side(battle.players[0]).fields)
    assert all(f.name != "" for f in fields)


def test_set_ability_activated_使用済みにするとへんげんじざいが発動せず交代で戻る():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="へんげんじざい", move_names=["たいあたり"]), Pokemon("カビゴン")],
        team1=[Pokemon("カビゴン")],
    )
    mon = battle.actives[0]
    n_logs = len(battle.event_logger.logs)

    battle.set_ability_activated(mon)

    assert battle.get_ability_activated(mon)
    assert len(battle.event_logger.logs) == n_logs
    t.run_move(battle, 0, 0)
    assert mon.types == ["でんき"]
    t.run_switch(battle, 0, 1)
    t.run_switch(battle, 0, 0)
    assert not battle.get_ability_activated(mon)


@pytest.mark.parametrize("open_sheet", [True, False])
def test_set_ability_count_そうだいしょうは威力だけ変わり交代で延べ回数から決め直す(open_sheet: bool):
    battle = t.start_battle(
        team0=[Pokemon("ドドゲザン", ability_name="そうだいしょう", move_names=["ドゲザン"]), Pokemon("カビゴン")],
        team1=[Pokemon("カビゴン")], open_sheet=open_sheet)
    player, mon = battle.players[0], battle.actives[0]
    before, n_logs = battle.calc_damages(mon, battle.actives[1], "ドゲザン"), len(battle.event_logger.logs)

    battle.set_ability_count(mon, 2)
    battle.set_fainted_count(player, 1)

    assert (battle.get_ability_count(mon), battle.get_fainted_count(player)) == (2, 1)
    assert len(battle.event_logger.logs) == n_logs
    assert 1.15 < battle.calc_damages(mon, battle.actives[1], "ドゲザン")[0] / before[0] < 1.25
    seen = battle.build_observation(battle.players[1])
    assert seen.get_ability_count(seen.actives[0]) == 2       # 相手の観測にも引き継ぐ
    t.run_switch(battle, 0, 1)
    t.run_switch(battle, 0, 0)
    assert battle.get_ability_count(mon) == 1


def test_set_ability_count_スロースタートは残りのターンだけ続く():
    battle = t.start_battle(
        team0=[Pokemon("レジギガス", ability_name="スロースタート"), Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    slow = battle.speed_calculator.calc_effective_speed(mon)

    battle.set_ability_count(mon, 4)

    assert battle.speed_calculator.calc_effective_speed(mon) == slow
    t.end_turn(battle)
    assert battle.speed_calculator.calc_effective_speed(mon) > slow
    t.run_switch(battle, 0, 1)
    t.run_switch(battle, 0, 0)
    assert (battle.get_ability_count(mon), battle.speed_calculator.calc_effective_speed(mon)) == (0, slow)


def test_特性のカウントとひんしの回数は控えや負の値を受け付けない():
    battle = t.start_battle(team0=[Pokemon("カビゴン"), Pokemon("ドドゲザン", ability_name="そうだいしょう")], team1=[Pokemon("カビゴン")])
    player = battle.players[0]

    with pytest.raises(ValueError):
        battle.set_ability_count(battle.get_team(player)[1], 1)
    with pytest.raises(ValueError):
        battle.set_ability_count(battle.actives[0], -1)
    with pytest.raises(ValueError):
        battle.set_fainted_count(player, -1)

    battle.set_ability_count(battle.actives[0], 9)
    battle.set_fainted_count(player, 7)
    t.run_switch(battle, 0, 1)
    assert battle.get_ability_count(battle.actives[0]) == 5


def test_set_times_hitは観測に引き継ぎへんしんで写り控えや負の値を受け付けない():
    battle = t.start_battle(
        team0=[Pokemon("メタモン", move_names=["へんしん"]), Pokemon("ピカチュウ")],
        team1=[Pokemon("コノヨザル", move_names=["ふんどのこぶし"])])
    n_logs = len(battle.event_logger.logs)
    battle.set_times_hit(battle.actives[1], 3)
    assert len(battle.event_logger.logs) == n_logs
    seen = battle.build_observation(battle.players[0])
    assert seen.get_times_hit(seen.actives[1]) == 3
    t.run_move(battle, 0)
    assert battle.get_times_hit(battle.actives[0]) == 3
    with pytest.raises(ValueError):
        battle.set_times_hit(battle.get_team(battle.players[0])[1], 1)
    with pytest.raises(ValueError):
        battle.set_times_hit(battle.actives[0], -1)


def test_set_ailment_forceで入れた状態異常はターン末に働き空文字列で消せる():
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    battle.set_ailment(mon, "まひ", force=True)
    battle.set_ailment(mon, "どく", force=True)
    t.end_turn(battle)
    assert mon.hp == mon.max_hp - mon.max_hp // 8
    hp = mon.hp

    assert battle.set_ailment(mon, "", force=True)
    t.end_turn(battle)

    assert (mon.ailment.name, mon.hp) == ("", hp)


@pytest.mark.parametrize("species, ability, item, ailment", [
    ("カビゴン", "", "ラムのみ", "まひ"),
    ("カビゴン", "めんえき", "", "もうどく"),
    ("ハガネール", "", "", "どく"),
])
def test_set_ailment_forceは無効化や回復を働かせずそのまま入る(species: str, ability: str, item: str, ailment):
    battle = t.start_battle(
        team0=[Pokemon(species, ability_name=ability, item_name=item)], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    n_logs = len(battle.event_logger.logs)

    assert battle.set_ailment(mon, ailment, force=True)

    assert (mon.ailment.name, mon.item.name) == (ailment, item)
    assert len(battle.event_logger.logs) == n_logs


@pytest.mark.parametrize("force", [True, False])
@pytest.mark.parametrize("elapsed,roll,remaining", [
    (0, 0.1, 2), (0, 0.9, 3), (1, 0.1, 1), (1, 0.9, 2), (2, 0.1, 1), (2, 0.9, 1)])
def test_set_ailment_ねむりの経過から残りが決まる(force: bool, elapsed: int, roll: float, remaining: int):
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    t.fix_random(battle, roll)

    battle.set_ailment(mon, "ねむり", force=force, elapsed_turns=elapsed)

    assert (mon.ailment.count, mon.ailment.elapsed_turns) == (remaining, elapsed)


@pytest.mark.parametrize("elapsed,first", [(None, 1), (3, 4)])
def test_set_ailment_もうどくの経過ターンの続きからダメージが増える(elapsed: int | None, first: int):
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]

    battle.set_ailment(mon, "もうどく", force=True, elapsed_turns=elapsed)

    for n in (first, first + 1):
        before = mon.hp
        t.end_turn(battle)
        assert before - mon.hp == mon.max_hp * n // 16


@pytest.mark.parametrize("name,elapsed", [("もうどく", -1), ("ねむり", 3)])
def test_set_ailment_不正な経過はValueErrorで変わらない(name, elapsed: int):
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]

    with pytest.raises(ValueError):
        battle.set_ailment(mon, name, force=True, elapsed_turns=elapsed)

    assert not mon.ailment.is_active


def test_set_ailment_同じ状態異常でも経過を渡せば入れ直す():
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    battle.set_ailment(mon, "ねむり", count=3)

    assert not battle.set_ailment(mon, "ねむり", force=True)
    assert battle.set_ailment(mon, "ねむり", count=1, force=True, elapsed_turns=2)
    assert (mon.ailment.count, mon.ailment.elapsed_turns) == (1, 2)


def test_set_boosts_しろいきり状態でも指定値が入る():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")], side0={"しろいきり": 5})

    battle.set_boosts(battle.actives[0], {"def": -1})

    assert battle.actives[0].boosts["def"] == -1


@pytest.mark.parametrize("boosts", [{"atk": 7}, {"atk": -7}, {"hp": 1}, {"acc": 1}])
def test_set_boosts_不正な指定はValueErrorでランクは変わらない(boosts: dict):
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    battle.set_boosts(mon, {"def": 1})

    with pytest.raises(ValueError):
        battle.set_boosts(mon, {"spe": 1, **boosts})

    assert (mon.boosts["def"], mon.boosts["spe"]) == (1, 0)


def test_set_boosts_指定しない能力は0に戻る():
    """登場時のいかく等で既に変わっているランクも、指定した値に揃う"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン")], team1=[Pokemon("ギャラドス", ability_name="いかく")])
    mon = battle.actives[0]
    assert mon.boosts["atk"] == -1

    battle.set_boosts(mon, {"spe": 1})

    assert (mon.boosts["atk"], mon.boosts["spe"]) == (0, 1)


@pytest.mark.parametrize("ability, item", [
    ("まけんき", ""),
    ("かちき", ""),
    ("あまのじゃく", ""),
    ("たんじゅん", ""),
    ("クリアボディ", ""),
    ("ミラーアーマー", ""),
    ("", "しろいハーブ"),
    ("", "だっしゅつパック"),
    ("", "クリアチャーム"),
])
def test_set_boosts_特性や持ち物を働かせず指定値がそのまま入る(ability: str, item: str):
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name=ability, item_name=item), Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン", ability_name="びんじょう")],
    )
    mon, foe = battle.actives
    n_logs = len(battle.event_logger.logs)

    battle.set_boosts(mon, {"def": -1, "atk": 2, "accuracy": -6, "evasion": 6})

    assert mon.boosts == {"hp": 0, "atk": 2, "def": -1, "spa": 0, "spd": 0, "spe": 0,
                          "accuracy": -6, "evasion": 6}
    assert all(v == 0 for v in foe.boosts.values())
    assert mon.item.name == item
    assert battle.actives[0] is mon
    assert not mon.stat_lowered_this_turn
    assert len(battle.event_logger.logs) == n_logs


def test_set_last_move_アンコールの対象になり交代で消える():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["アンコール"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり", "のしかかり"]), Pokemon("ピカチュウ")],
    )
    foe = battle.actives[1]
    battle.set_last_move(foe, "のしかかり")
    assert foe.last_move is foe.moves[1]

    t.run_move(battle, 0, 0)
    assert foe.volatiles["アンコール"].move_name == "のしかかり"

    t.run_switch(battle, 1, 1)
    assert (foe.last_move, foe.pp_consumed_move_name, foe.acted_since_switch_in) == (None, None, False)


@pytest.mark.parametrize("name,used,succeeded,protected", [
    ("まもる", "みきり", True, False),
    ("まもる", "みきり", False, True),
    ("まもる", "たいあたり", True, True),
    ("まもる", None, True, True),
])
def test_set_last_move_まもる系の連続使用の判定に効く(name, used, succeeded: bool, protected: bool):
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=[name, "みきり", "たいあたり"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    mon = battle.actives[0]
    n_logs = len(battle.event_logger.logs)

    battle.set_last_move(mon, used, succeeded=succeeded)

    assert len(battle.event_logger.logs) == n_logs
    t.reserve_command(battle)
    battle.step()
    assert (mon.hp == mon.max_hp) == protected


def test_set_last_move_控えと不正な技名はValueError():
    battle = t.start_battle(team0=[Pokemon("カビゴン"), Pokemon("ピカチュウ")], team1=[Pokemon("カビゴン")])

    with pytest.raises(ValueError):
        battle.set_last_move(battle.get_team(battle.players[0])[1], "たいあたり")
    with pytest.raises(ValueError):
        battle.set_last_move(battle.actives[0], "ほげ")


def test_set_last_move_覚えていない技はPPを消費した技にしない():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ねごと"])], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]

    battle.set_last_move(mon, "のしかかり")

    assert (mon.last_move_name, mon.pp_consumed_move_name, mon.selected_move_name) == ("のしかかり", None, None)


def test_set_terrain_overwriteは同じ地形の残りターンを合わせる():
    battle = t.start_battle(team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    battle.set_terrain("エレキフィールド", 5)

    assert battle.set_terrain("エレキフィールド", 2, overwrite=True)
    assert (battle.terrain.name, battle.terrain.count) == ("エレキフィールド", 2)


def test_set_type_override_Noneは元のタイプに戻す():
    battle = t.start_battle(team0=[Pokemon("ゲッコウガ")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    battle.set_volatile(mon, "みずびたし")

    battle.set_type_override(mon, None)

    assert (mon.types, battle.get_type_override(mon)) == (["みず", "あく"], None)


@pytest.mark.parametrize("revealed", [True, False])
def test_set_type_override_と使用済みはコピーと相手の観測に引き継がれる(revealed: bool):
    battle = t.start_battle(
        team0=[Pokemon("カビゴン")],
        team1=[Pokemon("エースバーン", ability_name="リベロ", move_names=["かえんボール"])],
    )
    mon = battle.actives[1]
    mon.ability.revealed = revealed
    battle.set_type_override(mon, ["かくとう"])
    battle.set_ability_activated(mon)

    copied = battle.copy()
    observed = battle.build_observation(battle.players[0])

    for b in (copied, observed, observed.copy()):
        assert b.get_type_override(b.actives[1]) == ["かくとう"]
        assert b.get_ability_activated(b.actives[1])


@pytest.mark.parametrize("types", [["ほげ"], [""], ["ステラ"], ["みず", "みず"], ["みず", "あく", "くさ", "ゴースト", "ほのお"]])
def test_set_type_override_不正なタイプはValueErrorで変わらない(types: list):
    battle = t.start_battle(team0=[Pokemon("ゲッコウガ")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    battle.set_type_override(mon, ["こおり"])

    with pytest.raises(ValueError):
        battle.set_type_override(mon, types)

    assert mon.types == ["こおり"]


@pytest.mark.parametrize("types", [["こおり"], ["みず", "あく", "くさ"], []])
def test_set_type_override_指定値になりイベントもログも出ず交代で戻る(types: list):
    battle = t.start_battle(
        team0=[Pokemon("ゲッコウガ"), Pokemon("カビゴン")], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]
    assert battle.get_type_override(mon) is None
    battle.set_volatile(mon, "もりののろい")
    n_logs = len(battle.event_logger.logs)

    battle.set_type_override(mon, types)

    assert (mon.types, battle.get_type_override(mon)) == (types, types)
    assert len(battle.event_logger.logs) == n_logs
    t.run_switch(battle, 0, 1)
    assert (mon.types, battle.get_type_override(mon)) == (["みず", "あく"], None)


def test_set_type_override_控えにはValueError():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン"), Pokemon("ゲッコウガ")], team1=[Pokemon("カビゴン")])
    bench = battle.get_team(battle.players[0])[1]

    with pytest.raises(ValueError):
        battle.set_type_override(bench, ["こおり"])
    with pytest.raises(ValueError):
        battle.set_ability_activated(bench)


def test_set_volatile_バインドの割合とかけた側の退場():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン")], team1=[Pokemon("カビゴン"), Pokemon("ピカチュウ")])
    mon, foe = battle.actives

    battle.set_volatile(mon, "バインド", count=4, source=foe, bind_damage_ratio=1/6)
    t.end_turn(battle)

    assert mon.max_hp - mon.hp == mon.max_hp // 6
    t.run_switch(battle, 1, 1)
    assert not mon.has_volatile("バインド")


def test_set_volatile_技とみがわりのHPを渡せる():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["たいあたり", "のしかかり"])], team1=[Pokemon("カビゴン")])
    mon = battle.actives[0]

    battle.set_volatile(mon, "アンコール", count=2, move_name="のしかかり")
    battle.set_volatile(mon, "みがわり", hp=20)

    assert mon.volatiles["アンコール"].move_name == "のしかかり"
    assert mon.volatiles["みがわり"].hp == 20


def test_set_weather_overwriteは同じ天候の残りターンを合わせる():
    battle = t.start_battle(
        team0=[Pokemon("ペリッパー", ability_name="あめふらし")], team1=[Pokemon("カビゴン")])
    assert not battle.set_weather("あめ", 2)
    assert battle.weather.count == 5

    assert battle.set_weather("あめ", 2, overwrite=True)
    assert battle.weather.count == 2
    assert battle.set_weather("はれ", 3, overwrite=True)
    assert (battle.weather.name, battle.weather.count) == ("はれ", 3)
