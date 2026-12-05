"""特性ハンドラの単体テスト"""
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    pass

import pytest

from jpoke import Pokemon
from jpoke.enums import Interrupt, LogCode

from .. import test_utils as t


def test_ナイトメア_ぜったいねむりのゆめうつつ状態でもダメージを受ける():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ナイトメア")],
        team1=[Pokemon("カビゴン")],
        ailment1=("ゆめうつつ", None)
    )
    mon, foe = battle.actives
    t.end_turn(battle)
    assert mon.ability.revealed
    assert foe.hp == foe.max_hp - foe.max_hp // 8


def test_ナイトメア_ダメージ量は最大HPの1_8切り捨て():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ナイトメア")],
        team1=[Pokemon("カビゴン")],
        ailment1=("ねむり", 3)
    )
    _, foe = battle.actives
    t.end_turn(battle)
    assert foe.hp == foe.max_hp - foe.max_hp // 8


def test_ナイトメア_ねむりでないとき発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ナイトメア")],
        team1=[Pokemon("カビゴン")],
    )
    mon, foe = battle.actives
    t.end_turn(battle)
    assert not mon.ability.revealed
    assert foe.hp == foe.max_hp


def test_ナイトメア_ねむり中相手のHPを削る():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ナイトメア")],
        team1=[Pokemon("カビゴン")],
        ailment1=("ねむり", 3)
    )
    mon, foe = battle.actives
    t.end_turn(battle)
    assert mon.ability.revealed
    assert foe.hp < foe.max_hp


def test_ナイトメア_マジックガードでダメージ無効():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ナイトメア")],
        team1=[Pokemon("カビゴン", ability_name="マジックガード")],
        ailment1=("ねむり", 3)
    )
    _, foe = battle.actives
    t.end_turn(battle)
    assert foe.hp == foe.max_hp


def test_なまけ_1ターン行動して次のターンはさぼる():
    """なまけ: 1ターン行動すると次のターンは行動スキップになる"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="なまけ", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    _, defender = battle.actives

    # ターン1: 行動できる
    t.run_move(battle, 0)
    assert defender.hp < defender.max_hp

    # ターン2: 行動できない
    hp = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp

    # ターン3: 行動できる
    t.run_move(battle, 0)
    assert defender.hp < hp


def test_なまけ_ねむり中は行動可否のカウントが消費されない():
    """なまけ: ねむり状態で行動できないターンはXを消費しない（第五世代以降仕様）。
    起きたターンには通常通り行動でき、その後は行動→なまけの交互パターンに戻る。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="なまけ", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
        ailment0=("ねむり", 3),
        accuracy=100,
    )
    mon, defender = battle.actives

    # ねむり中（2ターン）はなまけの行動可否状態が変化しない
    t.run_move(battle, 0)
    assert mon.ability.state == "can_act"
    assert defender.hp == defender.max_hp
    t.run_move(battle, 0)
    assert mon.ability.state == "can_act"
    assert defender.hp == defender.max_hp

    # 起きたターンは通常通り行動できる（Xが消費されていなかったので行動可能）
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert not mon.has_ailment("ねむり")
    assert defender.hp < hp_before

    # 次のターンはなまけて行動できない
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_にげあし_かがくへんかガス下では交代できない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげあし"), Pokemon("イーブイ")],
        team1=[Pokemon("ピカチュウ", ability_name="かがくへんかガス")],
        volatile0={"にげられない": 3},
    )
    assert t.can_switch(battle, 0) is False


@pytest.mark.parametrize(
    "trap_kind",
    ["かげふみ", "ありじごく", "じりょく", "にげられない", "バインド", "ねをはる", "フェアリーロック"],
)
def test_にげあし_交代を邪魔する効果を無視して交代できる(trap_kind: str):
    """にげあし: かげふみ・ありじごく・じりょく・にげられない・バインド・ねをはる・フェアリーロックを無視して交代できる。"""
    kwargs: dict = {}
    foe = Pokemon("ピカチュウ")
    mon_name = "ピカチュウ"
    if trap_kind in ("かげふみ", "ありじごく"):
        foe = Pokemon("ピカチュウ", ability_name=trap_kind)
    elif trap_kind == "じりょく":
        foe = Pokemon("ピカチュウ", ability_name=trap_kind)
        mon_name = "コイル"
    elif trap_kind == "フェアリーロック":
        kwargs["field"] = {"フェアリーロック": 2}
    else:
        kwargs["volatile0"] = {trap_kind: 3}

    def make_battle(ability_name: str):
        return t.start_battle(
            team0=[Pokemon(mon_name, ability_name=ability_name), Pokemon("イーブイ")],
            team1=[foe],
            **kwargs,
        )

    # 対照: にげあしでなければ交代できない
    assert t.can_switch(make_battle("ふみん"), 0) is False
    assert t.can_switch(make_battle("にげあし"), 0) is True


def test_にげごし_HPが半分以下になると交代():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp // 2 + 1
    battle.step()

    assert battle.actives[0] is not defender


def test_にげごし_こんらん自傷では発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp // 2 + 1
    battle.modify_hp(defender, v=-1, reason="self_attack")

    assert battle.actives[0] is defender


def test_にげごし_ちからずくの技のダメージでも発動する():
    """相手がちからずくで追加効果技（secondary_effect フラグ持ち）を使用した場合の
    ダメージ(move_damage)でも、Championsではにげごしが通常どおり発動する
    （第七世代からSVまでは不発だったが、Championsではこの制限が撤廃されている。
    .internal/spec/abilities/にげごし.md参照）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン", ability_name="ちからずく", move_names=["かえんほうしゃ"])],
    )
    defender = battle.actives[0]
    attacker = battle.actives[1]
    attacker.last_move = attacker.moves[0]
    defender.hp = defender.max_hp
    battle.modify_hp(defender, v=-(defender.max_hp // 2 + 1), source=attacker, reason="move_damage")

    player = battle.players[0]
    assert battle.player_states[player].interrupt == Interrupt.EMERGENCY


def test_にげごし_にげられない付与と同時にHP半分以下になっても交代できる():
    """くらいつくのようにダメージ付与とにげられない付与を同時に行う技を受けた場合でも、
    .internal/spec/abilities/にげごし.md「特性かげふみ/ありじごく/じりょくの影響や、
    にげられない/バインド/ねをはる/フェアリーロック状態の効果を無視して発動する」の通り
    緊急交代できる（fuzz seed=3318 で発見された IndexError の回帰確認。実際の再現要因技は
    かげぬいだが、ダメージとにげられない付与を同時に行う点が同じくらいつくで代替する）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン", move_names=["くらいつく"])],
        accuracy=100,
    )
    defender = battle.actives[0]
    # ひんしにせずHP半分をちょうど跨ぐ量だけダメージを与える（にげごし発動には
    # 生存が必須のため、ダメージ量を固定して確実に半分超から半分以下へ遷移させる）。
    defender.hp = defender.max_hp // 2 + 1
    t.fix_damage(battle, 1)
    battle.step()

    assert battle.actives[0] is not defender


def test_にげごし_はらだいこの自己HP消費では発動しない():
    """はらだいこのHP消費(self_cost)ではにげごしが発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし", move_names=["はらだいこ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    attacker.hp = attacker.max_hp * 9 // 10
    t.run_move(battle, 0)

    player = battle.players[0]
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_にげごし_バインド状態でも交代できる():
    """既にバインド状態でにげごしの発動条件（HP半分以下）を満たした場合も、
    .internal/spec/abilities/にげごし.md の記載通りとらわれ状態を無視して交代が発動する
    （`_trigger_emergency_switch` が `can_switch` ではなく `has_available_bench` で
    判定するようにした回帰確認）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"バインド": 4},
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp // 2 + 1
    battle.modify_hp(defender, v=-1, source=battle.actives[1], reason="move_damage")

    player = battle.players[0]
    assert battle.player_states[player].interrupt == Interrupt.EMERGENCY


def test_にげごし_みがわりの自己HP消費では発動しない():
    """みがわりのHP消費(self_cost)ではにげごしが発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし", move_names=["みがわり"]), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    attacker.hp = attacker.max_hp * 6 // 10
    t.run_move(battle, 0)

    player = battle.players[0]
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_にげごし_やけどダメージでも発動する():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
        ailment0=("やけど", None),
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp // 2 + 1
    battle.step()

    assert battle.actives[0] is not defender


def test_にげごし_控えがいない場合は発動しない():
    """交代先の控えがいない場合はにげごしが発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし")],
        team1=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp // 2 + 1
    battle.step()

    assert battle.actives[0] is defender


def test_にげごし_相手のいたみわけを受けても発動しない():
    """相手のいたみわけによるHP均等化(pain_split)ではにげごしが発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン", move_names=["いたみわけ"])],
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp
    attacker = battle.actives[1]
    attacker.hp = 1
    t.run_move(battle, 1)

    player = battle.players[0]
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_にげごし_被弾前HPが半分以下なら発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="にげごし"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
    )
    defender = battle.actives[0]
    defender.hp = defender.max_hp // 2
    battle.step()

    assert battle.actives[0] is defender


def test_ぬめぬめ_すばやさが最低ランクのときは特性が発動しない():
    """ぬめぬめ: 攻撃者のすばやさがすでに最低ランクのときは、ランクが変化せず特性バーも現れない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ぬめぬめ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    defender, attacker = battle.actives
    attacker.boosts["spe"] = -6
    t.run_move(battle, 1)

    assert not defender.ability.revealed
    assert attacker.boosts["spe"] == -6


def test_ぬめぬめ_ひんしになっても発動する():
    """ぬめぬめ: 自身が直接攻撃でひんしになったときも攻撃者のすばやさを下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ぬめぬめ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender, attacker = battle.actives
    battle.modify_hp(defender, v=-(defender.max_hp - 1))
    t.run_move(battle, 1)

    assert defender.fainted
    assert attacker.boosts["spe"] == -1


def test_ぬめぬめ_みがわりで防いだときは発動しない():
    """ぬめぬめ: 自身のみがわりが技を防いだとき（実HPダメージ0）は発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ぬめぬめ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    defender, attacker = battle.actives
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    t.run_move(battle, 1)

    assert not defender.ability.revealed
    assert attacker.boosts["spe"] == 0


def test_ぬめぬめ_直接攻撃で攻撃者のSが1段階下がる():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ぬめぬめ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    defender, attacker = battle.actives
    t.run_move(battle, 1)
    assert defender.ability.revealed
    assert attacker.boosts["spe"] == -1


def test_ぬめぬめ_非接触技では発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ぬめぬめ")],
        team1=[Pokemon("カビゴン", move_names=["でんきショック"])],
    )
    defender, attacker = battle.actives
    t.run_move(battle, 1)

    assert not defender.ability.revealed
    assert attacker.boosts["spe"] == 0


def test_ねつこうかん_こうげきがすでに最大なら発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつこうかん")],
        team1=[Pokemon("ピカチュウ", move_names=["ひのこ"])],
    )
    defender = battle.actives[0]
    defender.boosts["atk"] = 6
    t.fix_random(battle, 1.0)
    t.run_move(battle, 1)

    assert defender.boosts["atk"] == 6
    assert not defender.ability.revealed


def test_ねつこうかん_ひんし時は発動しない():
    """ねつこうかん: ほのお技でひんしになった場合はこうげきが上がらない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="ねつこうかん"), Pokemon("ピカチュウ")],
        team1=[Pokemon("ピカチュウ", move_names=["ひのこ"])],
        accuracy=100,
    )
    defender = battle.actives[0]
    t.fix_damage(battle, defender.max_hp)
    t.run_move(battle, 1)

    assert defender.fainted
    assert defender.boosts["atk"] == 0


def test_ねつこうかん_ほのお以外の技では発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつこうかん")],
        team1=[Pokemon("ピカチュウ", move_names=["でんきショック"])],
    )
    defender = battle.actives[0]
    t.run_move(battle, 1)

    assert defender.boosts["atk"] == 0
    assert not defender.ability.revealed


def test_ねつこうかん_ほのお技を受けるとこうげき1段階アップ():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつこうかん")],
        team1=[Pokemon("ピカチュウ", move_names=["ひのこ"])],
    )
    defender = battle.actives[0]
    t.run_move(battle, 1)

    assert defender.boosts["atk"] == 1
    assert defender.ability.revealed


def test_ねつこうかん_まもるで防がれたときは発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつこうかん")],
        team1=[Pokemon("ピカチュウ", move_names=["ひのこ"])],
        volatile0={"まもる": 1},
    )
    defender = battle.actives[0]
    t.run_move(battle, 1)

    assert defender.boosts["atk"] == 0
    assert not defender.ability.revealed


def test_ねつこうかん_みがわり状態では発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつこうかん")],
        team1=[Pokemon("ピカチュウ", move_names=["ひのこ"])],
    )
    defender = battle.actives[0]
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    t.run_move(battle, 1)

    assert defender.boosts["atk"] == 0
    assert not defender.ability.revealed


def test_ねつこうかん_やけど状態にならない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつこうかん")],
        team1=[Pokemon("ピカチュウ")],
    )
    assert not battle.ailment_manager.apply(battle.actives[0], "やけど")


def test_ねつぼうそう_やけど状態でない場合は倍率なし():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつぼうそう", move_names=["でんきショック"])],
        team1=[Pokemon("ピカチュウ")],
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


@pytest.mark.parametrize(
    "move_name, expected_modifier",
    [
        ("でんきショック", 6144),
        ("たいあたり", 4096),
    ]
)
def test_ねつぼうそう_やけど状態で特殊技の威力が1_5倍(move_name: str, expected_modifier: int):
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねつぼうそう", move_names=[move_name])],
        team1=[Pokemon("ピカチュウ")],
        ailment0=("やけど", None),
    )
    t.run_move(battle, 0)
    assert expected_modifier == battle.damage_calculator.power_modifier


def test_ねんちゃく_battle_swap_itemsでsourceが相手なら相手のねんちゃくが交換を阻止する():
    """`source` に対象自身以外（例: 交換元となった別のポケモン）を渡した場合は、
    `ItemManager.swap_items()` と同様にねんちゃくを持つポケモンの交換阻止が通常どおり
    機能する（id: r10-2）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねんちゃく", item_name="たべのこし")],
        team1=[Pokemon("コラッタ", item_name="いのちのたま")],
    )
    holder, other = battle.actives
    before = [mon.item.name for mon in battle.actives]
    assert not battle.swap_items(source=other)
    assert [mon.item.name for mon in battle.actives] == before


def test_ねんちゃく_battle_swap_itemsでsourceが自分自身なら自分のねんちゃくは無視される():
    """`Battle.swap_items()` に `source` 引数を渡す手段がなかった不具合の回帰テスト
    （id: r10-2）。`source` に対象自身を渡した場合、`ItemManager.swap_items()` と
    同様にその自分のねんちゃくは阻止条件から除外され、交換が成立する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねんちゃく", item_name="たべのこし")],
        team1=[Pokemon("コラッタ", item_name="いのちのたま")],
    )
    holder, other = battle.actives
    assert battle.swap_items(source=holder)
    assert holder.item.name == "いのちのたま"
    assert other.item.name == "たべのこし"


def test_ねんちゃく_相手による道具変更をブロックする():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねんちゃく", item_name="たべのこし")],
        team1=[Pokemon("ピカチュウ")],
    )
    target, source = battle.actives
    assert not battle.item_manager.can_change_item(target=target, source=source)


def test_ねんちゃく_自己起因の道具変更は阻害しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねんちゃく", item_name="たべのこし")],
        team1=[Pokemon("ピカチュウ")],
    )
    target, _ = battle.actives
    assert battle.item_manager.can_change_item(target=target, source=target)


def test_ねんちゃく_道具なしでも相手による道具変更をブロックする():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ねんちゃく")],
        team1=[Pokemon("ピカチュウ")],
    )
    target, source = battle.actives
    assert not battle.item_manager.can_change_item(source=source, target=target)


def test_のろわれボディ_ダメージがない技では発動しない():
    """変化技などダメージが発生しない技を受けても発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="のろわれボディ")],
        team1=[Pokemon("カビゴン", move_names=["なきごえ"])],
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 1)
    assert not battle.actives[1].has_volatile("かなしばり")


def test_のろわれボディ_ひんしになっても発動する():
    """のろわれボディ: 攻撃技を受けて自身がひんしになったときも発動する
    （.internal/spec/abilities/のろわれボディ.md「その攻撃で自身がひんしになったときでも発動する」）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="のろわれボディ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender = battle.actives[0]
    defender.hp = 1
    t.fix_random(battle, 0.0)
    t.run_move(battle, 1)
    assert defender.fainted
    assert battle.actives[1].has_volatile("かなしばり")


def test_のろわれボディ_接触技を受けたとき30パーセントでかなしばり():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="のろわれボディ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    t.fix_damage(battle, 1)
    t.fix_random(battle, 0.29)
    t.run_move(battle, 1)
    assert battle.actives[1].has_volatile("かなしばり")


def test_のろわれボディ_相手が既にかなしばり状態のときは発動ログが出ない():
    """のろわれボディ: 相手が既にかなしばり状態のときは揮発性状態の再付与に失敗し、
    発動ログ（ABILITY_TRIGGERED）自体が出ない（fuzzログ seed=519 の回帰）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="のろわれボディ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    attacker = battle.actives[1]
    battle.volatile_manager.apply(attacker, "かなしばり", move_name="たいあたり")
    t.fix_damage(battle, 1)
    t.fix_random(battle, 0.0)
    t.run_move(battle, 1)
    triggered = [
        log for log in battle.event_logger.logs
        if log.log == LogCode.ABILITY_TRIGGERED
        and log.payload is not None
        and getattr(log.payload, "ability", None) == "のろわれボディ"
    ]
    assert triggered == []


def test_のろわれボディ_確率を外れた場合は発動しない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="のろわれボディ")],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
    )
    t.fix_damage(battle, 1)
    t.fix_random(battle, 0.31)
    t.run_move(battle, 1)
    assert not battle.actives[1].has_volatile("かなしばり")


def test_のろわれボディ_非接触技でも発動する():
    """のろわれボディは接触技かどうかを問わず、攻撃技のダメージを受ければ発動する
    （一次情報: 非直接攻撃に対しても発動する）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="のろわれボディ")],
        team1=[Pokemon("カビゴン", move_names=["でんきショック"])],
    )
    t.fix_damage(battle, 1)
    t.fix_random(battle, 0.29)
    t.run_move(battle, 1)
    assert battle.actives[1].has_volatile("かなしばり")


def test_ノーガード_すながくれの命中率低下を無視して必中になる():
    """攻撃側ノーガード（すばやさで勝る）・防御側すながくれ、すなあらし下。
    ON_MODIFY_ACCURACYの実行順（すばやさ順）次第でノーガードが先に必中確定し、
    後続のすながくれハンドラがNoneに乗算してクラッシュしないことの回帰テストも兼ねる。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーガード", move_names=["たいあたり"])],
        team1=[Pokemon("カビゴン", ability_name="すながくれ")],
        weather=("すなあらし", 5),
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy is None


def test_ノーガード_はりきりの命中率低下を無視して必中になる():
    """防御側ノーガード（すばやさで劣る）・攻撃側はりきりの物理技。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="はりきり", move_names=["たいあたり"])],
        team1=[Pokemon("カビゴン", ability_name="ノーガード")],
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy is None


def test_ノーガード_ミラクルスキンの変化技命中率低下を無視して必中になる():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーガード", move_names=["どくどく"])],
        team1=[Pokemon("カビゴン", ability_name="ミラクルスキン")],
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy is None
    assert battle.actives[1].has_ailment("もうどく")


def test_ノーガード_一撃必殺技でも必中になる():
    """こおりタイプでない攻撃側がぜったいれいどを使っても必中になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーガード", move_names=["ぜったいれいど"])],
        team1=[Pokemon("カビゴン")],
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy is None
    assert battle.actives[1].fainted


def test_ノーガード_半無敵状態の相手にも命中する():
    """そらをとぶ中の相手にも、技限定の回避判定を経由せず命中する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーガード", move_names=["たいあたり"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"そらをとぶ": 1},
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ノーガード_攻撃側で必中化():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーガード", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ")]
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy is None


def test_ノーガード_防御側で必中化():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ", ability_name="ノーガード")]
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy is None


def test_ノーてんき_かたやぶりでも天候効果無効化は貫通されない():
    """ノーてんき: 天候の影響を無くす効果はかたやぶりでも無視されない
    （エアロック・ノーてんきは mold_breaker_ignorable フラグを持たない）"""
    battle = t.start_battle(
        team0=[Pokemon("ヒトカゲ", ability_name="かたやぶり", move_names=["ほのおのちかい"])],
        team1=[Pokemon("ピカチュウ", ability_name="ノーてんき")],
        weather=("はれ", 99),
    )
    t.run_move(battle, 0)
    assert 4096 == battle.damage_calculator.power_modifier


@pytest.mark.parametrize("weather,pokemon_name,move_name", [
    ("はれ", "ヒトカゲ", "ほのおのちかい"),
    ("あめ", "ゼニガメ", "みずでっぽう"),
])
def test_ノーてんき_はれあめ威力補正が無効化される(weather: str, pokemon_name: str, move_name: str):
    """ノーてんき: 場にいる間ははれ/あめによるタイプ一致技の威力補正が無効になる"""
    battle = t.start_battle(
        team0=[Pokemon(pokemon_name, move_names=[move_name])],
        team1=[Pokemon("ピカチュウ", ability_name="ノーてんき")],
        weather=(weather, 99),
    )
    t.run_move(battle, 0)
    assert 4096 == battle.damage_calculator.power_modifier


def test_ノーてんき_場から退場すると天候効果が復活する():
    """ノーてんき: 交代して場から去ると天候の効果（威力補正）が復活する"""
    battle = t.start_battle(
        team0=[Pokemon("ヒトカゲ", move_names=["ほのおのちかい"])],
        team1=[Pokemon("ピカチュウ", ability_name="ノーてんき"), Pokemon("コイル")],
        weather=("はれ", 99),
    )
    t.run_move(battle, 0)
    assert 4096 == battle.damage_calculator.power_modifier

    t.run_switch(battle, 1, 1)  # ノーてんき持ちを引っ込める
    t.run_move(battle, 0)
    assert 6144 == battle.damage_calculator.power_modifier


def test_ノーてんき_天候自体は解除されない():
    """ノーてんき: 天候の効果を無くすだけで天候自体は解除されず、経過ターンもカウントされ続ける。
    既に発動している天候をあまごい等で発動させようとすると失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["あまごい"])],
        team1=[Pokemon("カビゴン", ability_name="ノーてんき")],
        weather=("あめ", 3),
    )
    assert battle.raw_weather.name == "あめ"
    t.run_move(battle, 0)
    # 既にあめが降っているためあまごいは失敗し、天候・カウントとも変化しない
    assert battle.raw_weather.name == "あめ"
    assert battle.raw_weather.count == 3


def test_ノーマルスキン_ノーマルタイプに変えた技は強化される():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーマルスキン", move_names=["ひのこ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    t.run_move(battle, 0)
    assert "ノーマル" == battle.move_executor.move_type
    assert 4915 == battle.damage_calculator.power_modifier


def test_ノーマルスキン_わるあがきはタイプ変換も威力補正も対象外():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーマルスキン", move_names=["わるあがき"])],
        team1=[Pokemon("カビゴン")],
    )
    t.run_move(battle, 0)
    assert "" == battle.move_executor.move_type
    assert 4096 == battle.damage_calculator.power_modifier


def test_ノーマルスキン_元からノーマルタイプの技は威力補正なし():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ノーマルスキン", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
    )
    t.run_move(battle, 0)
    assert 4096 == battle.damage_calculator.power_modifier


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
