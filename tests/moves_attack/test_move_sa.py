"""攻撃技ハンドラの単体テスト（さ行）。"""

import pytest
from jpoke import Pokemon
from jpoke.core import AttackContext
from jpoke.data.move import MOVES
from jpoke.enums import Command
from .. import test_utils as t


def test_10まんばりき_相手にダメージを与える():
    """10まんばりき: 追加効果なしの物理じめん技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["10まんばりき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_10まんボルト_まひが発動しない():
    """10まんボルト: secondary_chanceが0のときまひを付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["10まんボルト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_10まんボルト_まひが発動する():
    """10まんボルト: 10%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["10まんボルト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_Gのちから_じゅうりょくなしでは通常威力():
    """Gのちから: じゅうりょくがない場合は威力補正が1.0倍（4096）のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["Gのちから"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_Gのちから_ぼうぎょ1段階低下が発動する():
    """Gのちから: 100%の確率で相手のぼうぎょを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["Gのちから"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_Gのちから_相手を瀕死にした場合はぼうぎょ低下が発動しない():
    """Gのちから: このダメージで相手を瀕死にした場合、追加効果のぼうぎょ低下は発動しない
    （実機仕様）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["Gのちから"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = 1
    t.fix_damage(battle, 1)
    t.run_move(battle, 0)
    assert defender.fainted
    assert defender.boosts["def"] == 0


def test_サイケこうせん_こんらんが発動する():
    """サイケこうせん: 10%でこんらんを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイケこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("こんらん")


def test_サイコカッター_きれあじで威力1_5倍():
    """サイコカッター: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", ability_name="きれあじ", move_names=["サイコカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_サイコカッター_急所ランクが1():
    """サイコカッター: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_サイコカッター_急所ランクが1_乱数大で急所なし():
    """サイコカッター: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_サイコキネシス_ちからずくで威力が上がり追加効果が発動しない():
    """サイコキネシス: ちからずく所持時は威力1.3倍になり追加効果が無効化される。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコキネシス"], ability_name="ちからずく")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 5325
    assert battle.actives[1].boosts["spd"] == 0


def test_サイコキネシス_とくぼう1段階低下が発動しない():
    """サイコキネシス: 追加効果不発時はとくぼうランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコキネシス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == 0


def test_サイコキネシス_とくぼう1段階低下が発動する():
    """サイコキネシス: 10%の確率で相手のとくぼうを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコキネシス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == -1


def test_サイコキネシス_相手にダメージを与える():
    """サイコキネシス: 特殊エスパー技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコキネシス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_サイコショック_ワンダールーム下ではとくぼう実数値とぼうぎょランクを参照する():
    """サイコショック: physical_damage フラグにより、ワンダールーム下でも
    物理技と同様に『とくぼう実数値×ぼうぎょランク補正』でダメージ計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコショック"])],
        team1=[Pokemon("カビゴン")],
        field={"ワンダールーム": 99},
        accuracy=100,
    )
    defender = battle.actives[1]
    ctx = AttackContext(
        attacker=battle.actives[0],
        defender=defender,
        move=battle.actives[0].moves[0],
    )
    expected = defender.stats["spd"]
    actual = battle.damage_calculator._calc_final_defense(ctx)
    assert actual == expected


def test_サイコショック_相手にダメージを与える():
    """サイコショック: 特殊エスパー技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコショック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_サイコショック_相手のとくぼうランク変化の影響を受けない():
    """サイコショック: 相手の『とくぼう』ランクが上がっていてもダメージが変わらない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコショック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"spd": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_spd6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコショック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_spd6 == damage_no_rank


def test_サイコショック_相手のぼうぎょランク変化の影響を受ける():
    """サイコショック: 相手の『ぼうぎょ』ランクが上がっているとダメージが減る。"""
    battle1 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコショック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"def": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_def6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコショック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_def6 < damage_no_rank


def test_サイコノイズ_2ターン後にかいふくふうじ状態が解除される():
    """サイコノイズ: 付与したかいふくふうじ揮発状態は2ターン後（count=2）に解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコノイズ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("かいふくふうじ")
    # 1ターン終了後はまだ揮発状態が続く
    t.end_turn(battle)
    assert defender.has_volatile("かいふくふうじ")
    # 2ターン終了後は揮発状態が解除される
    t.end_turn(battle)
    assert not defender.has_volatile("かいふくふうじ")


def test_サイコノイズ_かいふくふうじ状態中はHP回復技が無効になる():
    """サイコノイズ: 付与したかいふくふうじ状態中はじこさいせい等のHP回復技を使っても回復できない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコノイズ"])],
        team1=[Pokemon("カビゴン", move_names=["じこさいせい"])],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = defender.max_hp // 2

    t.run_move(battle, 0)
    assert defender.has_volatile("かいふくふうじ")
    hp_before = defender.hp

    t.run_move(battle, 1)
    assert defender.hp == hp_before


def test_サイコノイズ_ちからずくで威力が上がりかいふくふうじ状態にできない():
    """サイコノイズ: 特性ちからずくで使用すると威力が1.3倍になるが、かいふくふうじ状態にできない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコノイズ"], ability_name="ちからずく")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 5325
    assert not battle.actives[1].has_volatile("かいふくふうじ")


def test_サイコノイズ_まもるで防がれた場合かいふくふうじ状態にできない():
    """サイコノイズ: まもるで無効化された場合はかいふくふうじ状態を付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコノイズ"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert not defender.has_volatile("かいふくふうじ")


def test_サイコノイズ_みがわり状態でも貫通してかいふくふうじ状態を付与する():
    """サイコノイズ: 音の技のためみがわりを貫通し、みがわり状態の相手にもかいふくふうじ状態を付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコノイズ"])],
        team1=[Pokemon("カビゴン", move_names=["みがわり"])],
        accuracy=100,
    )
    t.run_move(battle, 1)
    t.end_turn(battle)
    defender = battle.actives[1]
    assert defender.has_volatile("みがわり")
    t.run_move(battle, 0)
    assert defender.has_volatile("かいふくふうじ")


def test_サイコノイズ_命中後にかいふくふうじ状態が付与される():
    """サイコノイズ: 命中後、相手が2ターンの間かいふくふうじ状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコノイズ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("かいふくふうじ")
    assert defender.volatiles["かいふくふうじ"].count == 2


def test_サイコファング_オーロラベールを解除する():
    """サイコファング: 命中時に相手側のオーロラベールを解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"オーロラベール": 1},
        accuracy=100,
    )
    assert battle.side_managers[1].fields["オーロラベール"].is_active
    t.run_move(battle, 0)
    assert not battle.side_managers[1].fields["オーロラベール"].is_active


def test_サイコファング_ひかりのかべを解除する():
    """サイコファング: 命中時に相手側のひかりのかべを解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"ひかりのかべ": 1},
        accuracy=100,
    )
    assert battle.side_managers[1].fields["ひかりのかべ"].is_active
    t.run_move(battle, 0)
    assert not battle.side_managers[1].fields["ひかりのかべ"].is_active


def test_サイコファング_まもるで防がれたとき壁を解除しない():
    """サイコファング: まもるで無効化された場合はリフレクターを解除しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"リフレクター": 1},
        volatile1={"まもる": 1},
        accuracy=100,
    )
    assert battle.side_managers[1].fields["リフレクター"].is_active
    t.run_move(battle, 0)
    assert battle.side_managers[1].fields["リフレクター"].is_active


def test_サイコファング_リフレクターがあってもダメージは軽減されない():
    """サイコファング: 壁はダメージ計算前に解除されるため、このターンのダメージ自体は軽減されない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"リフレクター": 1},
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.damage_modifier == 4096


def test_サイコファング_リフレクターを解除する():
    """サイコファング: 命中時に相手側のリフレクターを解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"リフレクター": 1},
        accuracy=100,
    )
    assert battle.side_managers[1].fields["リフレクター"].is_active
    t.run_move(battle, 0)
    assert not battle.side_managers[1].fields["リフレクター"].is_active


def test_サイコファング_命中が外れたとき壁を解除しない():
    """サイコファング: 命中判定に外れた場合はリフレクターを解除しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"リフレクター": 1},
        accuracy=0,
    )
    assert battle.side_managers[1].fields["リフレクター"].is_active
    t.run_move(battle, 0)
    assert battle.side_managers[1].fields["リフレクター"].is_active


def test_サイコファング_壁3種を同時に解除する():
    """サイコファング: 命中時にリフレクター・ひかりのかべ・オーロラベールを同時に解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        side1={"リフレクター": 1, "ひかりのかべ": 1, "オーロラベール": 1},
        accuracy=100,
    )
    assert battle.side_managers[1].fields["リフレクター"].is_active
    assert battle.side_managers[1].fields["ひかりのかべ"].is_active
    assert battle.side_managers[1].fields["オーロラベール"].is_active
    t.run_move(battle, 0)
    assert not battle.side_managers[1].fields["リフレクター"].is_active
    assert not battle.side_managers[1].fields["ひかりのかべ"].is_active
    assert not battle.side_managers[1].fields["オーロラベール"].is_active


def test_サイコファング_壁がなくても動作する():
    """サイコファング: 相手側に壁が張られていない場合もエラーなく動作する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコファング"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_サイコブレイク_相手のとくぼうランク変化の影響を受けない():
    """サイコブレイク: 相手の『とくぼう』ランクが上がっていてもダメージが変わらない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"spd": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_spd6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_spd6 == damage_no_rank


def test_サイコブレイク_相手のぼうぎょランク変化の影響を受ける():
    """サイコブレイク: 相手の『ぼうぎょ』ランクが上がっているとダメージが減る。"""
    battle1 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"def": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_def6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_def6 < damage_no_rank


def test_サイコブレイド_エレキフィールドで威力1_5倍になる():
    """サイコブレイド: エレキフィールド中は威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイド"])],
        team1=[Pokemon("カビゴン")],
        terrain=("エレキフィールド", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_サイコブレイド_きれあじで威力1_5倍():
    """サイコブレイド: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", ability_name="きれあじ", move_names=["サイコブレイド"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_サイコブレイド_フィールドなしのとき威力補正なし():
    """サイコブレイド: エレキフィールドが発動していない場合、威力補正はない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイド"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_サイコブレイド_使用者が浮いていても威力補正が乗る():
    """サイコブレイド: 他のフィールド依存技と異なり接地判定を行わないため、
    使用者が浮遊している（ひこうタイプ等）場合でも威力1.5倍が乗る。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピジョット", move_names=["サイコブレイド"])],
        team1=[Pokemon("カビゴン")],
        terrain=("エレキフィールド", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_サイコブレイド_対象が浮いていても威力補正が乗る():
    """サイコブレイド: 対象が浮遊している（ひこうタイプ等）場合でも威力1.5倍が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["サイコブレイド"])],
        team1=[Pokemon("ピジョット")],
        terrain=("エレキフィールド", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_サイコブースト_とくこう2段階低下が発動する():
    """サイコブースト: 命中後、確定で自分の『とくこう』ランクが2段階下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("デオキシス(アタック)", move_names=["サイコブースト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spa"] == -2


def test_さばきのつぶて_せいれいプレートでフェアリータイプになる():
    """さばきのつぶて: せいれいプレートを持っているとき技のタイプがフェアリーになる。"""
    battle = t.start_battle(
        team0=[Pokemon("アルセウス", item_name="せいれいプレート", move_names=["さばきのつぶて"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "フェアリー"


def test_さばきのつぶて_プレートなしはノーマルタイプのまま():
    """さばきのつぶて: プレートを持っていないとき技のタイプはノーマルのまま。"""
    battle = t.start_battle(
        team0=[Pokemon("アルセウス", move_names=["さばきのつぶて"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "ノーマル"


def test_さばきのつぶて_マジックルーム中はプレートを持っていてもノーマルタイプになる():
    """さばきのつぶて: マジックルーム状態でアイテムが無効化されている間はノーマルタイプになる。"""
    battle = t.start_battle(
        team0=[Pokemon("アルセウス", item_name="せいれいプレート", move_names=["さばきのつぶて"])],
        team1=[Pokemon("カビゴン")],
        field={"マジックルーム": 5},
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "ノーマル"


def test_さわぐ_命中したときさわぐ揮発性状態を付与する():
    """さわぐ: 命中したときは使用者にさわぐ揮発性状態（count=3）を付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["さわぐ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("さわぐ")
    assert attacker.volatiles["さわぐ"].count == 3


def test_さわぐ_外れたときさわぐ状態を付与しない():
    """さわぐ: 命中しなかったときはさわぐ揮発性状態を付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["さわぐ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("さわぐ")


def test_サンダーダイブ_recoilフラグを持つ():
    """サンダーダイブ: flagsに"recoil"が含まれること（失敗反動技もすてみの対象であるため）。"""
    move_data = MOVES["サンダーダイブ"]
    assert "recoil" in move_data.flags


def test_サンダーダイブ_いしあたまでも失敗反動ダメージを受ける():
    """サンダーダイブ: reason=fixed_recoilのためいしあたまでも防げない。"""
    battle = t.start_battle(
        team0=[Pokemon("ゴンベ", ability_name="いしあたま", move_names=["サンダーダイブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    expected_damage = max(1, attacker.max_hp // 2)
    t.run_move(battle, 0)
    assert attacker.hp == hp_before - expected_damage


def test_サンダーダイブ_マジックガードでは失敗反動ダメージを受けない():
    """サンダーダイブ: reason=fixed_recoilのためマジックガードでは防げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ラッキー", ability_name="マジックガード", move_names=["サンダーダイブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp == hp_before


def test_サンダーダイブ_命中時は失敗反動ダメージを受けない():
    """サンダーダイブ: 命中したときはON_MISSが発火しないため失敗反動はない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["サンダーダイブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # 命中時は使用者のHPは変わらない（反動なし）
    assert attacker.hp == hp_before


def test_サンダーダイブ_外れたとき失敗反動ダメージを受ける():
    """サンダーダイブ: 外れたとき自分の最大HPの1/2ダメージを受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["サンダーダイブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    expected_damage = max(1, attacker.max_hp // 2)
    t.run_move(battle, 0)
    assert attacker.hp == hp_before - expected_damage


def test_サンダーダイブ_外れて残HPが半分未満でもひんしになる():
    """サンダーダイブ: 残HPが失敗反動ダメージ未満でもひんし処理が行われる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["サンダーダイブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    # 残HPを1にしてから外す → 失敗反動でひんしになる
    battle.modify_hp(attacker, v=-(attacker.hp - 1), reason="self_cost", source=attacker)
    assert attacker.hp == 1
    t.run_move(battle, 0)
    assert not attacker.alive


def test_サンダーダイブ_威力命中率PPが仕様通り():
    """サンダーダイブ: 威力100・命中率95・PP16（champions基準の値）であること。"""
    move_data = MOVES["サンダーダイブ"]
    assert move_data.power == 100
    assert move_data.accuracy == 95
    assert move_data.pp == 16


def test_サンダープリズン_バインド中は相手が交代できない():
    """サンダープリズン: バインド状態の間、ゴーストタイプでない相手は交代できない。"""
    battle = t.start_battle(
        team0=[Pokemon("レジエレキ", move_names=["サンダープリズン"])],
        team1=[Pokemon("カビゴン"), Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("バインド")
    assert not t.can_switch(battle, 1)


def test_サンダープリズン_バインド中は相手が毎ターン最大HPの8分の1ダメージを受ける():
    """サンダープリズン: バインド状態のターン終了時に相手が最大HPの1/8ダメージを受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("レジエレキ", move_names=["サンダープリズン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    hp_after_attack = defender.hp
    t.end_turn(battle)
    expected_damage = defender.max_hp // 8
    assert defender.hp == hp_after_attack - expected_damage


def test_サンダープリズン_命中後にバインド状態になる():
    """サンダープリズン: 命中時に相手がバインド揮発状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("レジエレキ", move_names=["サンダープリズン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")


def test_サンダープリズン_攻撃者が交代するとバインドが解除される():
    """サンダープリズン: 技を使った側が交代するとバインド状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("レジエレキ", move_names=["サンダープリズン"]), Pokemon("ヤドン")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")
    t.run_switch(battle, 0, 1)
    assert not defender.has_volatile("バインド")


@pytest.mark.parametrize(("attacker_name", "expected"), [
    ("カイリキー", "physical"),
    ("フーディン", "special"),
])
def test_シェルアームズ_AがCより高いとき物理技になる(attacker_name: str, expected: str):
    """シェルアームズ: 補正込みAがCより高いとき物理技、そうでなければ特殊技として計算する。"""
    battle = t.start_battle(
        team0=[Pokemon(attacker_name, move_names=["シェルアームズ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    move = attacker.moves[0]
    move.register_handlers(battle.events, attacker)
    assert battle.move_executor.resolve_move_category(attacker, move) == expected
    move.unregister_handlers(battle.events, attacker)


def test_シェルアームズ_どくが発動する():
    """シェルアームズ: 20%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["シェルアームズ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


@pytest.mark.parametrize(("attacker_name", "expect_contact"), [
    ("カイリキー", True),
    ("フーディン", False),
])
def test_シェルアームズ_物理技のときのみ直接攻撃になる(attacker_name: str, expect_contact: bool):
    """シェルアームズ: 物理技のときのみ直接攻撃になり、さめはだ等の接触反応技が発動する。
    特殊技のときは接触扱いにならず反動を受けない。"""
    battle = t.start_battle(
        team0=[Pokemon(attacker_name, move_names=["シェルアームズ"])],
        team1=[Pokemon("ピカチュウ", ability_name="さめはだ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    if expect_contact:
        assert attacker.hp < hp_before
    else:
        assert attacker.hp == hp_before


def test_シェルアームズ_相手の防御実数値も分類判定に影響する():
    """シェルアームズ: 使用者の特攻が攻撃より高くても、相手の防御を大幅に下げ
    特防を大幅に上げると、攻撃/防御の比が特攻/特防の比を上回り物理技になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["シェルアームズ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    move = attacker.moves[0]
    move.register_handlers(battle.events, attacker)
    # 通常時（相手の防御・特防が変化なし）は特殊技のまま
    assert battle.move_executor.resolve_move_category(attacker, move) == "special"
    # 相手の防御を大幅に下げ特防を大幅に上げると、比較が逆転し物理技になる
    battle.modify_stats(defender, {"def": -6, "spd": +6}, source=defender)
    assert battle.move_executor.resolve_move_category(attacker, move) == "physical"
    move.unregister_handlers(battle.events, attacker)


def test_シェルブレード_ぼうぎょ1段階低下が発動しない():
    """シェルブレード: 追加効果不発時はぼうぎょランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("パルシェン", move_names=["シェルブレード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == 0


def test_シェルブレード_ぼうぎょ1段階低下が発動する():
    """シェルブレード: 50%の確率で相手のぼうぎょを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("パルシェン", move_names=["シェルブレード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_シェルブレード_相手にダメージを与える():
    """シェルブレード: 物理みず技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("パルシェン", move_names=["シェルブレード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_しおづけ_しおづけ揮発状態が付与される():
    """しおづけ: 100%の確率で相手をしおづけ揮発状態にする。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["しおづけ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("しおづけ")


def test_しおづけ_ターン終了後にダメージを受ける():
    """しおづけ: しおづけ状態付与後、ターン終了時に最大HPの1/16のダメージを受ける（カビゴンはみず・はがねタイプではない）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["しおづけ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    max_hp = defender.max_hp
    t.run_move(battle, 0)
    hp_after_hit = defender.hp
    # しおづけ状態付与後、ターン終了時ダメージが発生する
    t.end_turn(battle)
    assert hp_after_hit - defender.hp == max_hp // 16


def test_しおふき_HP半分のとき威力約75():
    """しおふき: 使用者のHPが半分のとき威力が約75になる。
    modifier = floor(half_hp * 4096 / max_hp) ≈ 2039、final_power = round_half_down(150 * 2039 / 4096) = 75。
    """
    battle = t.start_battle(
        team0=[Pokemon("カイオーガ", move_names=["しおふき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = attacker.max_hp // 2
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power < 150
    assert battle.damage_calculator.final_power >= 1


def test_しおふき_HP満タンのとき威力150():
    """しおふき: 使用者のHPが満タンのとき威力150（modifier=4096）。"""
    battle = t.start_battle(
        team0=[Pokemon("カイオーガ", move_names=["しおふき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = attacker.max_hp  # 満タン
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_しおふき_ものしりメガネの補正が乗る():
    """HP満タン時の基礎威力150にものしりメガネの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ものしりメガネ", move_names=["しおふき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 165


def test_しおみず_相手HPが半分より多いとき威力補正なし():
    """しおみず: 相手の現在HPが最大HPの半分より多いとき威力補正なし。"""
    battle = t.start_battle(
        team0=[Pokemon("カイオーガ", move_names=["しおみず"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = defender.max_hp  # 満タン
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_しおみず_相手HPが半分以下のとき威力2倍():
    """しおみず: 相手の現在HPが最大HPの半分以下（境界値含む）のとき威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイオーガ", move_names=["しおみず"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = defender.max_hp // 2  # ちょうど半分（境界値）
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 8192


def test_シザークロス_相手にダメージを与える():
    """シザークロス: 追加効果なしの物理むし技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイロス", move_names=["シザークロス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_したでなめる_まひが発動する():
    """したでなめる: 30%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["したでなめる"])],
        team1=[Pokemon("リザードン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_しっとのほのお_ランクが上がった相手にやけどが付与される():
    """しっとのほのお: そのターンにランクが上昇した相手をやけど状態にする。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["しっとのほのお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    # 事前にdefenderのランクを上げてstat_raised_this_turnをTrueにする
    battle.modify_stats(defender, {"atk": 1}, source=defender)
    assert defender.stat_raised_this_turn
    t.run_move(battle, 0)
    assert defender.ailment.name == "やけど"


def test_しっとのほのお_ランクが上がっていない相手にはやけどが付与されない():
    """しっとのほのお: そのターンにランクが上昇していない相手にはやけどを付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["しっとのほのお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    assert not defender.stat_raised_this_turn
    t.run_move(battle, 0)
    assert not defender.ailment.is_active


def test_しっぺがえし_交代直後の相手には威力補正が乗らない():
    """しっぺがえし: そのターンに交代してきたばかりで技を未使用の相手には
    威力補正が乗らない（第五世代以降の仕様）。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["しっぺがえし"])],
        team1=[Pokemon("ピカチュウ"), Pokemon("コイル")],
        accuracy=100,
    )
    t.reserve_command(battle, command0=Command.MOVE_0, command1=Command.SWITCH_1)
    battle.step()
    assert battle.damage_calculator.final_power == 50


def test_しっぺがえし_先攻のとき通常威力():
    """しっぺがえし: 先攻で行動する場合、威力補正なし。
    ピカチュウ(高速)がしっぺがえし、カビゴン(低速)がはねるでターンを進めると
    ピカチュウが先攻になるため final_power = 50 になる。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["しっぺがえし"])],
        team1=[Pokemon("カビゴン", move_names=["はねる"])],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    battle.step()
    assert battle.damage_calculator.final_power == 50


def test_しっぺがえし_後攻のとき威力2倍():
    """しっぺがえし: 同ターン後攻で行動する場合、威力が2倍になる。
    カビゴン(低速)がしっぺがえし、ピカチュウ(高速)がはねるでターンを進めると
    カビゴンが後攻になるため final_power = 100 になる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["しっぺがえし"])],
        team1=[Pokemon("ピカチュウ", move_names=["はねる"])],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    battle.step()
    assert battle.damage_calculator.final_power == 100


def test_しねんのずつき_ひるみが発動する():
    """しねんのずつき: 20%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["しねんのずつき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_しめつける_ゴーストタイプの相手には命中せずバインドも付与されない():
    """しめつける: ゴーストタイプの相手にはノーマル技が無効なため命中せず、バインドも付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["しめつける"])],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert not defender.has_volatile("バインド")


def test_しめつける_バインド中は相手が交代できない():
    """しめつける: バインド状態の間、ゴーストタイプでない相手は交代できない。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["しめつける"])],
        team1=[Pokemon("カビゴン"), Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("バインド")
    assert not t.can_switch(battle, 1)


def test_しめつける_バインド中は相手が毎ターン最大HPの8分の1ダメージを受ける():
    """しめつける: バインド状態のターン終了時に相手が最大HPの1/8ダメージを受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["しめつける"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    hp_after_attack = defender.hp
    t.end_turn(battle)
    expected_damage = defender.max_hp // 8
    assert defender.hp == hp_after_attack - expected_damage


def test_しめつける_命中後にバインド状態になる():
    """しめつける: 命中時に相手がバインド揮発状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["しめつける"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")


def test_しめつける_攻撃者が交代するとバインドが解除される():
    """しめつける: 技を使った側が交代するとバインド状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["しめつける"]), Pokemon("ヤドン")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")
    t.run_switch(battle, 0, 1)
    assert not defender.has_volatile("バインド")


def test_シャカシャカほう_こおり状態で使うと解凍されて攻撃できる():
    """シャカシャカほう: こおり状態でも使用でき、使うと解凍される。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["シャカシャカほう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # こおり状態を付与してから使用
    t.apply_ailment(battle, 0, "こおり")
    assert attacker.ailment.name == "こおり"
    hp_before = defender.hp
    t.run_move(battle, 0)
    # こおりが解除されてダメージを与えられる
    assert not attacker.ailment.is_active
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before


def test_シャカシャカほう_こおり状態の相手に当てると解凍する():
    """シャカシャカほう: くさタイプだが、被弾した相手のこおりを解凍する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["シャカシャカほう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    battle.ailment_manager.apply(defender, "こおり")
    t.run_move(battle, 0)
    assert not defender.ailment.is_active


def test_シャカシャカほう_やけどが発動する():
    """シャカシャカほう: 20%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["シャカシャカほう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_シャカシャカほう_やけど追加効果も発動する():
    """シャカシャカほう: ドレイン回復と同時に20%でやけども付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギダネ", move_names=["シャカシャカほう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_シャカシャカほう_使用後に攻撃者のHPが回復する():
    """シャカシャカほう: 与えたダメージの半分だけ攻撃者のHPを回復する（heal_ratio=0.5）。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギダネ", move_names=["シャカシャカほう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = 1
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp > hp_before


def test_シャドークロー_PPは16():
    """シャドークロー: チャンピオンズでのPPは16（.internal/champions/move_list.txt準拠）。"""
    assert MOVES["シャドークロー"].pp == 16


def test_シャドークロー_きれあじで威力1_5倍():
    """シャドークロー: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", ability_name="きれあじ", move_names=["シャドークロー"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_シャドークロー_急所ランクが1():
    """シャドークロー: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドークロー"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_シャドークロー_急所ランクが1_乱数大で急所なし():
    """シャドークロー: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドークロー"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_シャドークロー_相手にダメージを与える():
    """シャドークロー: 追加効果なしの物理ゴースト技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドークロー"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_シャドーダイブ_2ターンで攻撃する():
    """1ターン目はダメージを与えず、2ターン目にダメージを与えて揮発状態が解除される"""
    battle = t.start_battle(
        # ノーマルタイプはゴースト無効なのでどくタイプを使用
        team0=[Pokemon("ゲンガー", move_names=["シャドーダイブ"])],
        team1=[Pokemon("ドガース")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: 揮発状態付与のみ、ダメージなし
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.actives[0].has_volatile("シャドーダイブ")

    # 2ターン目: ダメージあり、揮発状態解除
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not battle.actives[0].has_volatile("シャドーダイブ")


def test_シャドーダイブ_2ターン目がタイプ相性で無効化されると溜め状態が解除され3ターン目は改めて溜める():
    """シャドーダイブ: 2ターン目の攻撃がタイプ相性で無効化された場合でも揮発状態が解除され、
    3ターン目は改めて溜めから始まる（ダメージを与えない）。
    move_executor._execute_moveのタイプ相性判定（_check_hit_by_type）による早期return経路
    （ON_HITにもON_MISSにも到達しない）でも解除ハンドラが発火することの回帰確認。
    ON_HIT/ON_MISSの個別登録ではこの経路に対応できず、揮発状態が永久に残留して
    行動不能になる不具合があったため、Event.ON_MOVE_ENDへ解除ハンドラを一本化した。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドーダイブ"])],
        # ノーマルタイプはゴースト技（シャドーダイブ）を無効化する
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: 揮発状態付与のみ
    t.run_move(battle, 0)
    assert attacker.has_volatile("シャドーダイブ")

    # 2ターン目: タイプ相性で無効化される
    t.run_move(battle, 0)
    assert not attacker.has_volatile("シャドーダイブ")
    assert defender.hp == hp_before

    # 3ターン目: 改めて溜める（直接攻撃しない）
    t.run_move(battle, 0)
    assert attacker.has_volatile("シャドーダイブ")
    assert defender.hp == hp_before


def test_シャドーパンチ_タイプ分類威力が正しく反映される():
    """シャドーパンチ: ゴースト・物理・威力60が正しく反映される。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドーパンチ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    move = t.run_move(battle, 0)
    assert move.type == "ゴースト"
    assert move.category == "physical"
    assert move.base_power == 60


def test_シャドーパンチ_相手の回避率が高くても必ず命中する():
    """シャドーパンチ: 自分の命中率、相手の回避率に関係なく必ず命中する。

    ノーマルタイプはゴーストタイプの技を受けても無効化するため、
    対象はゴースト技が通るポケモン（ピカチュウ）を使う。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドーパンチ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    defender = battle.actives[1]
    battle.modify_stats(defender, {"evasion": 6}, source=defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_シャドーボール_とくぼう1段階低下が発動する():
    """シャドーボール: 20%の確率で相手のとくぼうを1段階下げる。

    急所ヒットでこのダメージが相手を瀕死にすると、実機仕様により追加効果の
    ランク低下は発動しない（`modify_defender_stats` の瀕死ガード）ため、
    ダメージを固定して瀕死にならないようにする。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドーボール"])],
        team1=[Pokemon("ミュウツー")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.fix_damage(battle, 1)
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == -1


def test_シャドーレイ_ハードロックの効果抜群軽減を無視する():
    """シャドーレイ: 相手の特性を無視するため、ハードロックによる効果抜群ダメージ軽減が発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドーレイ"])],
        team1=[Pokemon("ミュウツー", ability_name="ハードロック")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.damage_modifier == 4096


def test_シャドーレイ_攻撃後に相手の特性が有効に戻る():
    """シャドーレイ: 攻撃終了後は相手の特性の無効化が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["シャドーレイ"])],
        team1=[Pokemon("ミュウツー", ability_name="ハードロック")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.ability.enabled is True


def test_しんくうは_相手にダメージを与える():
    """しんくうは: 優先度+1の先制特殊技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["しんくうは"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_しんそく_相手にダメージを与える():
    """しんそく: 優先度+2の先制物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("エーフィ", move_names=["しんそく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_しんぴのちから_特攻1段階上昇が発動する():
    """しんぴのちから: 命中時に使用者のCが1段階上昇する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["しんぴのちから"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spa"] == 1


def test_しんぴのつるぎ_相手のとくぼうランク変化の影響を受けない():
    """しんぴのつるぎ: 相手の『とくぼう』ランクが上がっていてもダメージが変わらない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["しんぴのつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"spd": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_spd6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["しんぴのつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_spd6 == damage_no_rank


def test_しんぴのつるぎ_相手のぼうぎょランク変化の影響を受ける():
    """しんぴのつるぎ: 相手の『ぼうぎょ』ランクが上がっているとダメージが減る。"""
    battle1 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["しんぴのつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"def": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_def6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["しんぴのつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_def6 < damage_no_rank


def test_シードフレア_ちからずくで威力が上がり追加効果が発動しない():
    """シードフレア: ちからずく使用時は威力が1.3倍になる代わりにとくぼうダウンが発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("シェイミ(ランド)", ability_name="ちからずく", move_names=["シードフレア"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == 0


def test_シードフレア_とくぼう2段階低下が発動しない():
    """シードフレア: 追加効果不発時はとくぼうランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("シェイミ(ランド)", move_names=["シードフレア"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == 0


def test_シードフレア_とくぼう2段階低下が発動する():
    """シードフレア: 40%の確率で相手のとくぼうを2段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("シェイミ(ランド)", move_names=["シードフレア"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == -2


def test_シードフレア_相手にダメージを与える():
    """シードフレア: 特殊くさ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("シェイミ(ランド)", move_names=["シードフレア"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ジェットパンチ_相手にダメージを与える():
    """ジェットパンチ: 優先度+1の先制物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["ジェットパンチ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_じごくぐるま_使用後に攻撃者が反動ダメージを受ける():
    """じごくぐるま: 与えたダメージの1/4を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["じごくぐるま"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_じごくぐるま_反動ダメージが与ダメの4分の1になる():
    """じごくぐるま: 反動量は max(1, int(与ダメ * 1/4)) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["じごくぐるま"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, int(100 * 1/4)) = 25
    assert attacker.hp == hp_before - 25


def test_じごくづき_2ターン後にじごくづき揮発状態が解除される():
    """じごくづき: 付与したじごくづき揮発状態は2ターン後（count=2）に解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["じごくづき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("じごくづき")
    # 1ターン終了後はまだ揮発状態が続く
    t.end_turn(battle)
    assert defender.has_volatile("じごくづき")
    # 2ターン終了後は揮発状態が解除される
    t.end_turn(battle)
    assert not defender.has_volatile("じごくづき")


def test_じごくづき_じごくづき状態の相手は音技を使えない():
    """じごくづき: 命中後、同ターン内に相手が音技を使おうとするとON_TRY_ACTIONでブロックされる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["じごくづき"])],
        team1=[Pokemon("カビゴン", move_names=["ハイパーボイス"])],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("じごくづき")
    # カビゴンがハイパーボイス（音技）を使おうとするとブロックされる
    t.run_move(battle, 1)
    assert not battle.move_executor.action_success


def test_じごくづき_ちからずくで威力が上がるがじごくづき状態にできない():
    """じごくづき: 特性ちからずくで使用すると威力が1.3倍になるが、追加効果（じごくづき状態）が発動しない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("ゲンガー", ability_name="ちからずく", move_names=["じごくづき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.0
    mon1 = battle1.actives[1]
    hp_before1 = mon1.hp
    t.run_move(battle1, 0)
    damage_with_ちからずく = hp_before1 - mon1.hp
    assert not mon1.has_volatile("じごくづき")

    battle2 = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["じごくづき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.0
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_without_ちからずく = hp_before2 - mon2.hp
    assert mon2.has_volatile("じごくづき")

    assert damage_with_ちからずく > damage_without_ちからずく


def test_じごくづき_みがわりに防がれた場合じごくづき状態にできない():
    """じごくづき: みがわりに防がれた場合、相手の本体はじごくづき状態にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["じごくづき"])],
        team1=[Pokemon("カビゴン", move_names=["みがわり"])],
        accuracy=100,
    )
    t.run_move(battle, 1)
    t.end_turn(battle)
    defender = battle.actives[1]
    assert defender.has_volatile("みがわり")
    t.run_move(battle, 0)
    assert not defender.has_volatile("じごくづき")


def test_じごくづき_命中後にじごくづき揮発状態が付与される():
    """じごくづき: 命中後、相手がじごくづき揮発状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["じごくづき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("じごくづき")


def test_じしん_相手にダメージを与える():
    """じしん: 追加効果なしの物理じめん技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", move_names=["じしん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_じたばた_ちからのハチマキの補正が乗る():
    """HP満タン時の基礎威力20にちからのハチマキの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ちからのハチマキ", move_names=["じたばた"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 22


def test_じだんだ_タイプ相性で無効化された場合威力2倍になる():
    """じだんだ: 前のターンにタイプ相性(ひこうタイプ)で技が無効化された場合も、威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じだんだ"])],
        team1=[Pokemon("ピジョット"), Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is False
    t.end_turn(battle)

    # 無効化されないポケモンに交代してから、じだんだを再度使用
    t.run_switch(battle, 1, 1)
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_じだんだ_まひで行動不能だった場合威力2倍になる():
    """じだんだ: 前のターンにまひで行動できなかった場合、威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じだんだ"])],
        team1=[Pokemon("カビゴン")],
        ailment0=("まひ", None),
        accuracy=100,
    )
    battle.test_option.trigger_ailment = True
    t.run_move(battle, 0)
    assert battle.move_executor.action_success is False
    t.end_turn(battle)

    battle.test_option.trigger_ailment = False
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_じだんだ_まもるで防がれた場合威力2倍になる():
    """じだんだ: 前のターンに相手のまもるで防がれた場合、威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じだんだ"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is False
    t.end_turn(battle)

    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_じだんだ_交代直後は前のターンの失敗を引き継がない():
    """じだんだ: 交代して控えに下がった後、再度出てきたときは前の失敗状態を引き継がない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じだんだ"]), Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.failed_or_immobile_last_turn
    t.end_turn(battle)

    # 控えに下がってから、再度出す
    t.run_switch(battle, 0, 1)
    t.run_switch(battle, 0, 0)
    assert not attacker.failed_or_immobile_last_turn

    battle.test_option.accuracy = 100
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 75


def test_じだんだ_技が外れた場合威力2倍になる():
    """じだんだ: 前のターンに技が外れた場合、威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じだんだ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_missed
    t.end_turn(battle)

    battle.test_option.accuracy = 100
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_じだんだ_通常成功時は次のターン威力2倍にならない():
    """じだんだ: 前のターンに技が通常通り成功した場合、威力補正はかからない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じだんだ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    t.end_turn(battle)

    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 75


def test_じならし_すばやさ低下が発動する():
    """じならし: 100%の確率で相手のすばやさを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", move_names=["じならし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spe"] == -1


def test_じならし_ちからずくで威力上昇しすばやさ低下は発動しない():
    """じならし: ちからずく使用時は威力が1.3倍になる代わりに、すばやさ低下が発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", ability_name="ちからずく", move_names=["じならし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert 5325 == battle.damage_calculator.power_modifier
    assert battle.actives[1].boosts["spe"] == 0


def test_じばく_HP消費後も攻撃が相手に届く():
    """じばく: ON_PAY_HPはヒット処理より前に発火するため、HP0でも攻撃が相手に届く。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じばく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_じばく_しめりけ持ちには技が失敗する():
    """じばく: labels=["explosion"]のため、しめりけ持ちには技が失敗する。ON_PAY_HPは発火しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じばく"])],
        team1=[Pokemon("ニョロモ", ability_name="しめりけ")],
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is False
    assert attacker.hp == hp_before


def test_じばく_タイプ無効で不発でも攻撃者がひんしになる():
    """じばく: seed=781 (LogInconsistency@move_executor.py:_execute_move:472) の回帰テスト。

    修正前は Event.ON_PAY_HP（HP全消費）の発火が、タイプ相性判定（_check_hit_by_type）
    より後に置かれていたため、ノーマル無効のゴーストタイプ相手にじばくを使うと
    タイプ相性0倍で技が不発になり、ON_PAY_HP自体が一度も発火せず使用者のHPが
    消費されなかった（.internal/spec/moves/じばく.md「命中判定・タイプ相性・まもるなどにより
    攻撃が不発になった場合であっても、使用者は必ずひんしになる」に違反）。

    修正後は ON_PAY_HP がタイプ相性判定より前に発火するため、技自体は不発になっても
    使用者は必ずひんしになる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じばく"])],
        team1=[Pokemon("ゲンガー")],  # ゴーストタイプはノーマル技を無効化する
        accuracy=100,
    )
    attacker, defender = battle.actives
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is False  # 技自体は不発
    assert defender.hp == hp_before  # 相手にダメージは通らない
    assert attacker.hp == 0
    assert not attacker.alive  # それでも使用者は必ずひんしになる


def test_じばく_使用後に攻撃者がひんしになる():
    """じばく: ON_PAY_HPで現在HPを全消費し、技使用後に使用者がひんし状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["じばく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.hp == 0
    assert not attacker.alive


def test_ジャイロボール_ちからのハチマキの補正が乗る():
    """カビゴン対ピカチュウの基礎威力56にちからのハチマキの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ちからのハチマキ", move_names=["ジャイロボール"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 62


def test_ジャイロボール_まひで実効素早さが半減すると威力が増加する():
    """ジャイロボール: まひにより攻撃側の実効素早さが半減すると威力が増加する。

    カビゴン(S=50、まひ適用後実効S=25) vs ピカチュウ(S=110) → 威力111。
    まひなし同組み合わせ(実効S=50) → 威力56。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ジャイロボール"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.apply_ailment(battle, 0, "まひ")
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 111


def test_ジャイロボール_威力の上限は150():
    """ジャイロボール: 計算結果が150を超える場合は150で頭打ちになる（ヤドンS=35 vs レジエレキS=220）。"""
    battle = t.start_battle(
        team0=[Pokemon("ヤドン", move_names=["ジャイロボール"])],
        team1=[Pokemon("レジエレキ")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_ジャイロボール_速い攻撃側が遅い防御側に対して低い威力になる():
    """ジャイロボール: 攻撃側S(110) > 防御側S(35) のとき威力8（floor(25×35÷110)+1）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ジャイロボール"])],
        team1=[Pokemon("ヤドン")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 8


def test_ジャイロボール_遅い攻撃側が速い防御側に対して高い威力になる():
    """ジャイロボール: 攻撃側S(35) < 防御側S(110) のとき威力79（floor(25×110÷35)+1）。"""
    battle = t.start_battle(
        team0=[Pokemon("ヤドン", move_names=["ジャイロボール"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 79


def test_じゃどくのくさり_もうどくが発動する():
    """じゃどくのくさり: 50%でもうどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["じゃどくのくさり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "もうどく"


def test_じゃれつく_こうげき1段階低下が発動しない():
    """じゃれつく: 追加効果不発時はこうげきランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ニンフィア", move_names=["じゃれつく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == 0


def test_じゃれつく_こうげき1段階低下が発動する():
    """じゃれつく: 10%の確率で相手のこうげきを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ニンフィア", move_names=["じゃれつく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == -1


def test_じゃれつく_相手にダメージを与える():
    """じゃれつく: 物理フェアリー技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ニンフィア", move_names=["じゃれつく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_じんつうりき_ひるみが発動する():
    """じんつうりき: 10%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["じんつうりき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_じんらい_後攻時に相手が行動済みで失敗():
    """じんらい: 相手がすでに行動済み（後攻）の場合は失敗する。

    ゲンガー（素早さ130）がでんこうせっか（優先度+1）を使い、
    タケルライコ（素早さ75）がじんらい（優先度+1）を使う場合、
    同優先度でゲンガーが先行するため、ゲンガー行動後にじんらいを使うと失敗する。
    """
    battle = t.start_battle(
        team0=[Pokemon("タケルライコ", move_names=["じんらい"])],
        team1=[Pokemon("ゲンガー", move_names=["でんこうせっか"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    # じんらいが失敗するためゲンガーにダメージはない
    assert battle.actives[1].hp == defender_hp_before


def test_じんらい_相手がねむり状態で攻撃技選択時に成功():
    """じんらい: 相手がねむり状態でも攻撃技を選択していれば成功する。

    ねむり状態では攻撃技が実行されない場合があるが、
    コマンドが残っていれば攻撃技選択と判定されじんらいは成功する。
    """
    battle = t.start_battle(
        team0=[Pokemon("タケルライコ", move_names=["じんらい"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        ailment1=("ねむり", 3),
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    assert battle.actives[1].hp < defender_hp_before


def test_じんらい_相手が変化技選択時に失敗():
    """じんらい: 相手が変化技を選択したターンは失敗してダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("タケルライコ", move_names=["じんらい"])],
        team1=[Pokemon("カビゴン", move_names=["なきごえ"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    assert battle.actives[1].hp == defender_hp_before


def test_じんらい_相手が攻撃技選択時に成功():
    """じんらい: 相手が攻撃技を選択したターンはダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("タケルライコ", move_names=["じんらい"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    assert battle.actives[1].hp < defender_hp_before


def test_すいとる_使用後に攻撃者のHPが回復する():
    """すいとる: 与えたダメージの半分だけ攻撃者のHPを回復する（heal_ratio=0.5）。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギダネ", move_names=["すいとる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = 1
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp > hp_before


def test_すいりゅうれんだ_3回固定でヒットする():
    """すいりゅうれんだ: 常に3回連続でヒットする固定回数の連続攻撃技である。"""
    battle = t.start_battle(
        team0=[Pokemon("ウーラオス(れんげき)", move_names=["すいりゅうれんだ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    assert hit_count == 3


def test_すいりゅうれんだ_必ず急所に当たる():
    """すいりゅうれんだ: 急所ランク3のため乱数によらず常に急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("ウーラオス(れんげき)", move_names=["すいりゅうれんだ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、急所は確定ランク3で必ず発生
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_すいりゅうれんだ_相手にダメージを与える():
    """すいりゅうれんだ: 3ヒットで相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ウーラオス(れんげき)", move_names=["すいりゅうれんだ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_スイープビンタ_複数ヒットする():
    """スイープビンタ: 2～5回連続でヒットする複数ヒット技である。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["スイープビンタ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    assert 2 <= hit_count <= 5


def test_スケイルショット_最終ヒット時にぼうぎょマイナス1_すばやさプラス1():
    """スケイルショット: 全ヒット終了後に使用者のぼうぎょが1段階下がり、すばやさが1段階上がる。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["スケイルショット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == -1
    assert attacker.boosts["spe"] == 1


def test_スケイルショット_相手がひんしで連続ヒットが打ち切られてもランク変化する():
    """スケイルショット: 連続ヒットの途中で相手がひんしになり残りのヒットが行われなくても、
    「全ての攻撃が終了した後、当たった回数に関係なく」発動する仕様のため、
    使用者のぼうぎょ低下・すばやさ上昇は発動する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["スケイルショット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker, defender = battle.actives
    defender.hp = 1
    t.run_move(battle, 0)
    assert defender.fainted
    assert attacker.boosts["def"] == -1
    assert attacker.boosts["spe"] == 1


def test_スケイルショット_複数ヒットする():
    """スケイルショット: 2～5回連続でヒットする複数ヒット技である。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["スケイルショット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    assert 2 <= hit_count <= 5


def test_スケイルノイズ_secondary_effectフラグを持たない():
    """スケイルノイズ: 自分の能力ランクダウンは追加効果に分類されないため、ちからずく等と
    相互作用する secondary_effect フラグを持たない。"""
    move_data = MOVES["スケイルノイズ"]
    assert "secondary_effect" not in move_data.flags


def test_スケイルノイズ_みがわりを貫通して本体にダメージを与える():
    """スケイルノイズ: soundフラグを持つため、みがわり状態の相手の本体にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ジャラランガ", move_names=["スケイルノイズ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    # みがわりにHPを設定（貫通しなければこのHPが削られる）
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    t.run_move(battle, 0)
    # 音技はみがわりを無視して本体にダメージを与えるため、本体HPが減る
    assert defender.hp < hp_before
    # みがわりのHPは変化しない
    assert defender.volatiles["みがわり"].hp == 999


def test_スケイルノイズ_命中後にぼうぎょが1段階下がる():
    """スケイルノイズ: 技が成功した後、使用者のぼうぎょランクが1段階下がる（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("ジャラランガ", move_names=["スケイルノイズ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == -1


def test_スターアサルト_チャンピオンズの威力とPP():
    """スターアサルト: 威力170・命中100・PP8・非接触（剣盾の威力150から変更）。"""
    data = MOVES["スターアサルト"]
    assert (data.type, data.category, data.power, data.accuracy, data.pp) == ("かくとう", "physical", 170, 100, 8)
    assert "contact" not in data.flags


def test_スターアサルト_まもるで防がれた場合はリチャージ状態にならない():
    battle = t.start_battle(
        team0=[Pokemon("ネギガナイト", move_names=["スターアサルト"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
    )
    t.run_move(battle, 0)
    assert not battle.actives[0].has_volatile("リチャージ")


def test_スターアサルト_命中後にリチャージ状態が付与される():
    battle = t.start_battle(
        team0=[Pokemon("ネギガナイト", move_names=["スターアサルト"])],
        team1=[Pokemon("カビゴン")],
    )
    t.run_move(battle, 0)
    assert battle.actives[1].hp < battle.actives[1].max_hp
    assert battle.actives[0].has_volatile("リチャージ")


def test_スチームバースト_こおり状態で使うと解凍されて攻撃できる():
    """スチームバースト: こおり状態でも使用でき、使うと解凍される。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["スチームバースト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # こおり状態を付与してから使用
    t.apply_ailment(battle, 0, "こおり")
    assert attacker.ailment.name == "こおり"
    hp_before = defender.hp
    t.run_move(battle, 0)
    # こおりが解除されてダメージを与えられる
    assert not attacker.ailment.is_active
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before


def test_スチームバースト_こおり状態の相手に当てると解凍する():
    """スチームバースト: みずタイプだが、被弾した相手のこおりを解凍する（第六世代以降）。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["スチームバースト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    battle.ailment_manager.apply(defender, "こおり")
    t.run_move(battle, 0)
    assert not defender.ailment.is_active


def test_スチームバースト_やけどが発動する():
    """スチームバースト: 30%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["スチームバースト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_すてみタックル_使用後に攻撃者が反動ダメージを受ける():
    """すてみタックル: 与えたダメージの1/3を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["すてみタックル"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_すてみタックル_反動ダメージが与ダメの3分の1になる():
    """すてみタックル: 反動量は max(1, round_half_down(与ダメ / 3)) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["すてみタックル"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, round_half_down(100 * 1/3)) = max(1, round_half_down(33.33...)) = 33
    assert attacker.hp == hp_before - 33


def test_すてみタックル_反動ダメージの端数が0_5を超える場合は切り上げられる():
    """すてみタックル: 端数処理はround_half_downのため、端数が0.5を超える場合は切り捨てず繰り上がる。

    101 * 1/3 = 33.66... のため、単純な切り捨て(int())では33になるが、
    round_half_down（五捨五超入）では34になる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["すてみタックル"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 101)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp == hp_before - 34


def test_ストーンエッジ_急所ランクが1():
    """ストーンエッジ: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["ストーンエッジ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_ストーンエッジ_急所ランクが1_乱数大で急所なし():
    """ストーンエッジ: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["ストーンエッジ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_ストーンエッジ_相手にダメージを与える():
    """ストーンエッジ: 追加効果なしの物理いわ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["ストーンエッジ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_すなじごく_バインド中は相手が交代できない():
    """すなじごく: バインド状態の間、相手は交代できない。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", move_names=["すなじごく"])],
        team1=[Pokemon("カビゴン"), Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("バインド")
    assert not t.can_switch(battle, 1)


def test_すなじごく_バインド中は相手が毎ターン最大HPの8分の1ダメージを受ける():
    """すなじごく: バインド状態のターン終了時に相手が最大HPの1/8ダメージを受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", move_names=["すなじごく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    hp_after_attack = defender.hp
    t.end_turn(battle)
    expected_damage = defender.max_hp // 8
    assert defender.hp == hp_after_attack - expected_damage


def test_すなじごく_命中後にバインド状態になる():
    """すなじごく: 命中時に相手がバインド揮発状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", move_names=["すなじごく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")


def test_すなじごく_攻撃者が交代するとバインドが解除される():
    """すなじごく: 技を使った側が交代するとバインド状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("サンドパン", move_names=["すなじごく"]), Pokemon("ヤドン")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")
    t.run_switch(battle, 0, 1)
    assert not defender.has_volatile("バインド")


def test_スパーク_まひが発動しない():
    """スパーク: secondary_chanceが0のときまひを付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["スパーク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_スパーク_まひが発動する():
    """スパーク: 30%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["スパーク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_スピードスター_相手の回避率が高くても必ず命中する():
    """スピードスター: 自分の命中率、相手の回避率に関係なく必ず命中する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["スピードスター"])],
        team1=[Pokemon("カビゴン")],
    )
    defender = battle.actives[1]
    battle.modify_stats(defender, {"evasion": 6}, source=defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_スマートホーン_はがねタイプの物理接触技である():
    """スマートホーン: はがねタイプ・物理・威力70・contactラベルを持つ。"""
    move_data = MOVES["スマートホーン"]
    assert move_data.type == "はがね"
    assert move_data.category == "physical"
    assert move_data.power == 70
    assert "contact" in move_data.flags


def test_スマートホーン_相手の回避率が高くても必ず命中する():
    """スマートホーン: 自分の命中率、相手の回避率に関係なく必ず命中する。"""
    battle = t.start_battle(
        team0=[Pokemon("カミツルギ", move_names=["スマートホーン"])],
        team1=[Pokemon("カビゴン")],
    )
    defender = battle.actives[1]
    battle.modify_stats(defender, {"evasion": 6}, source=defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_スモッグ_どくが発動しない():
    """スモッグ: secondary_chanceが0のときどくを付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["スモッグ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_スモッグ_どくが発動する():
    """スモッグ: 40%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["スモッグ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_ずつき_ひるみが発動する():
    """ずつき: 30%でひるみを付与する。

    防御側はカビゴン（高耐久）にする。防御側がピカチュウ等の低耐久だと、まれに発生する
    急所判定でその一撃により瀕死になり、ひるみが付与されず flaky になるため。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ずつき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_せいなるつるぎ_相手のぼうぎょランクを無視する():
    """せいなるつるぎ: 相手のぼうぎょランクが上がっていてもダメージが変わらない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["せいなるつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"def": 6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_b6 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["せいなるつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_b6 == damage_no_rank


def test_せいなるつるぎ_相手のぼうぎょランク低下も無視する():
    """せいなるつるぎ: 相手のぼうぎょランクが下がっていてもダメージが変わらない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["せいなるつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    mon1 = battle1.actives[1]
    battle1.modify_stats(mon1, {"def": -6}, source=mon1)
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_with_neg = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["せいなるつるぎ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_with_neg == damage_no_rank


def test_せいなるつるぎ_相手の回避率ランクを無視する():
    """せいなるつるぎ: 相手の回避率ランクが上がっていても命中率が変わらない。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["せいなるつるぎ"])],
        team1=[Pokemon("カビゴン")],
    )
    battle.actives[1].boosts["evasion"] = 6
    move = t.run_move(battle, 0)
    assert battle.move_executor.accuracy == move.accuracy


def test_せいなるほのお_こおり状態で使うと解凍されて攻撃できる():
    """せいなるほのお: こおり状態でも使用でき、使うと解凍される。"""
    battle = t.start_battle(
        team0=[Pokemon("ビクティニ", move_names=["せいなるほのお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # こおり状態を付与してから使用
    t.apply_ailment(battle, 0, "こおり")
    assert attacker.ailment.name == "こおり"
    hp_before = defender.hp
    t.run_move(battle, 0)
    # こおりが解除されてダメージを与えられる
    assert not attacker.ailment.is_active
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before


def test_せいなるほのお_やけどが発動する():
    """せいなるほのお: 50%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ビクティニ", move_names=["せいなるほのお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ぜったいれいど_こおりタイプでない使用者は命中率が20になる():
    """ぜったいれいど: 使用者がこおりタイプでない場合、基礎命中率が20に下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ぜったいれいど"])],
        team1=[Pokemon("カビゴン")],
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy == 20


def test_ぜったいれいど_こおりタイプの使用者は命中率が30のまま():
    """ぜったいれいど: 使用者がこおりタイプの場合、基礎命中率は30のまま下がらない。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["ぜったいれいど"])],
        team1=[Pokemon("カビゴン")],
    )
    t.run_move(battle, 0)
    assert battle.move_executor.accuracy == 30


def test_ぜったいれいど_こおりタイプの相手には無効():
    """ぜったいれいど: 対象がこおりタイプの場合、通常のタイプ相性表では無効にならないが本技専用の判定で無効化される。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ぜったいれいど"])],
        team1=[Pokemon("ジュゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is False
    assert battle.actives[1].hp == battle.actives[1].max_hp


def test_ぜったいれいど_命中時は相手を一撃で倒す():
    """ぜったいれいど: 命中した場合、対象のHPを0にする。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["ぜったいれいど"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].hp == 0


def test_ソウルクラッシュ_secondary_effectフラグを持つ():
    """ソウルクラッシュ: ちからずくとの相互作用のためsecondary_effectフラグを持つこと。"""
    move_data = MOVES["ソウルクラッシュ"]
    assert "secondary_effect" in move_data.flags


def test_ソウルクラッシュ_ちからずくで追加効果が発動せず威力が1_3倍():
    """ソウルクラッシュ: ちからずく所持時は追加効果が無効化され、威力が1.3倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("オーロンゲ", ability_name="ちからずく", move_names=["ソウルクラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spa"] == 0
    assert 5325 == battle.damage_calculator.power_modifier


def test_ソウルクラッシュ_とくこう1段階低下が発動する():
    """ソウルクラッシュ: 100%の確率で相手のとくこうを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("オーロンゲ", move_names=["ソウルクラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spa"] == -1


def test_そらをとぶ_2ターンで攻撃する():
    """そらをとぶ: 1ターン目はダメージを与えず揮発状態を付与し、2ターン目にダメージを与えて揮発状態を解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["そらをとぶ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: 揮発状態付与のみ、ダメージなし
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert "そらをとぶ" in attacker.volatiles

    # 2ターン目: ダメージあり、揮発状態解除
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert "そらをとぶ" not in attacker.volatiles


def test_そらをとぶ_2ターン目が外れると溜め状態が解除され3ターン目は改めて溜める():
    """そらをとぶ: 2ターン目の攻撃が外れた場合でも揮発状態が解除され、
    3ターン目は改めて溜めから始まる（ダメージを与えない）。
    ON_HITのみに解除ハンドラを登録していると命中失敗時に解除されず、
    3ターン目も強制続行の攻撃コマンドが再選択され続けてしまう不具合の回帰確認。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["そらをとぶ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]

    # 1ターン目: 揮発状態付与のみ、ダメージなし
    t.run_move(battle, 0)
    assert "そらをとぶ" in attacker.volatiles

    hp_before = defender.hp
    # 2ターン目: 攻撃が外れる
    t.run_move(battle, 0)
    assert "そらをとぶ" not in attacker.volatiles
    assert defender.hp == hp_before

    # 3ターン目: 改めて溜める（直接攻撃しない）
    t.run_move(battle, 0)
    assert "そらをとぶ" in attacker.volatiles
    assert defender.hp == hp_before


def test_そらをとぶ_2ターン目にわるあがきへすり替わらない():
    """そらをとぶ: 1ターン目で付与される揮発状態のmove_nameが「わるあがき」に
    すり替わらず、そらをとぶ自身が設定されること（charge_into_volatileが
    move_nameを正しく揮発状態に設定していることの回帰確認）。
    Command.FORCEDで解決される2ターン目の技もそらをとぶであることを確認する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["そらをとぶ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]

    # 1ターン目: 揮発状態付与（charge_into_volatileが呼ばれる）
    t.run_move(battle, 0)
    assert attacker.volatiles["そらをとぶ"].move_name == "そらをとぶ"

    # 2ターン目に強制実行される技を実際のコマンド解決経路で確認する
    with battle.phase_context("action"):
        assert battle.available_commands(battle.players[0]) == [Command.FORCED]
    move = battle.command_manager.resolve_move_from_command(battle.players[0], Command.FORCED)
    assert move.name == "そらをとぶ"


def test_そらをとぶ_PPは1ターン目のみ消費され2ターン目は消費しない():
    """そらをとぶ: 1ターン目にPPを1消費し、強制続行される2ターン目はPPを消費しない
    （2ターン合計でPP消費は1のみ）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["そらをとぶ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    move = attacker.moves[0]
    pp_before = move.pp
    # 1ターン目: 揮発状態付与（PPを1消費）
    t.run_move(battle, 0)
    assert move.pp == pp_before - 1
    # 2ターン目: 強制続行で攻撃（PPは消費しない）
    t.run_move(battle, 0)
    assert move.pp == pp_before - 1


def test_そらをとぶ_かみなりは命中する():
    """そらをとぶ: そらをとぶ状態でもかみなりは命中する（許可リスト技）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["かみなり"])],
        team1=[Pokemon("カビゴン", move_names=["そらをとぶ"])],
        accuracy=100,
    )
    defender = battle.actives[1]

    # 1ターン目: defenderがそらをとぶ（揮発状態付与）
    t.run_move(battle, 1)
    assert "そらをとぶ" in defender.volatiles

    # かみなりが命中する
    t.run_move(battle, 0)
    assert battle.move_executor.move_success
    assert defender.hp < defender.max_hp


def test_そらをとぶ_ごりむちゅう持ちが使用すると1ターン目でロックされる():
    """そらをとぶ: charge_into_volatile系2ターン技のためターン（1ターン目）で、
    ごりむちゅう特性のロックが同ターン中に付与されることを確認する
    （fuzz_log seed=1408の回帰。こだわり系アイテムと同根の不具合）。

    ためターンはEvent.ON_MOVE_CHARGEがFalseを返してmove_executor._execute_moveが
    早期returnするため、Event.ON_MOVE_ENDが発火しない。以前はごりむちゅうロックが
    ON_MOVE_ENDにのみ登録されていたため、1ターン目ではロックされず、2ターン目
    （実際に攻撃が発動した後）まで遅延していた。Event.ON_PP_CONSUMED
    （PP消費確定直後、ON_MOVE_CHARGEより前に必ず発火する）でもロックするよう
    修正し、1ターン目の時点で確実にロックされることを確認する。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ごりむちゅう", move_names=["そらをとぶ", "でんこうせっか"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # 1ターン目: 揮発状態付与。この時点でごりむちゅうロックが付与されるべき
    t.run_move(battle, 0)
    assert "そらをとぶ" in attacker.volatiles
    assert attacker.has_volatile("ごりむちゅう")
    assert attacker.volatiles["ごりむちゅう"].move_name == "そらをとぶ"


def test_そらをとぶ_空中は通常技を回避する():
    """そらをとぶ: 1ターン目のそらをとぶ中は通常技を受けない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["そらをとぶ"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp

    # 1ターン目: そらをとぶを使用（揮発状態付与）
    t.run_move(battle, 0)
    # 相手のたいあたりはミスする
    t.run_move(battle, 1)
    assert attacker.hp == hp_before


def test_ソーラービーム_1ターン目は溜めてダメージを与えない():
    """ソーラービーム: 1ターン目は光を吸収して溜めるだけで、相手にダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert attacker.has_volatile("ソーラービーム")
    assert defender.hp == hp_before


def test_ソーラービーム_2ターン目が外れると溜め状態が解除され3ターン目は改めて溜める():
    """ソーラービーム: 2ターン目の攻撃が外れた場合でも揮発状態が解除され、
    3ターン目は改めて溜めから始まる（ダメージを与えない）。
    ON_HITのみに解除ハンドラを登録していると命中失敗時に解除されず、
    3ターン目も強制続行の攻撃コマンドが再選択され続けてしまう不具合の回帰確認。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)  # 1ターン目: 溜め
    assert attacker.has_volatile("ソーラービーム")

    hp_before = defender.hp
    t.run_move(battle, 0)  # 2ターン目: 攻撃が外れる
    assert not attacker.has_volatile("ソーラービーム")
    assert defender.hp == hp_before

    t.run_move(battle, 0)  # 3ターン目: 改めて溜める
    assert attacker.has_volatile("ソーラービーム")
    assert defender.hp == hp_before


def test_ソーラービーム_2ターン目に攻撃して揮発状態が解除される():
    """ソーラービーム: 2ターン目に攻撃が発動し、ダメージを与えて揮発状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)  # 1ターン目: 溜め
    hp_before = defender.hp
    t.run_move(battle, 0)  # 2ターン目: 攻撃
    assert not attacker.has_volatile("ソーラービーム")
    assert defender.hp < hp_before


def test_ソーラービーム_2ターン目をコマンド経由で強制続行しても正しく発動する():
    """ソーラービーム: 2ターン目の強制続行をコマンド解決経由
    （battle.get_available_commands→battle.step）で行った場合でも、
    正しくソーラービームが発動する（move_name未設定でわるあがきに
    フォールバックしていた不具合の回帰）。

    t.run_move() は Command 解決層を経由しないため、この不具合は検出できない。
    """
    battle = t.start_battle(
        # player1側は攻撃を持たせずつるぎのまいのみ使わせ、attacker（player0側）の
        # HP変化がわるあがき反動の有無だけで判定できるようにする。
        team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
        team1=[Pokemon("カビゴン", move_names=["つるぎのまい"])],
        accuracy=100,
    )
    player0, player1 = battle.players
    attacker = battle.actives[0]
    defender = battle.actives[1]

    # 1ターン目: コマンド経由で選択し溜める
    battle.step({
        player0: Command.get_move_command(0),
        player1: Command.get_move_command(0),
    })
    assert attacker.has_volatile("ソーラービーム")
    assert attacker.volatiles["ソーラービーム"].move_name == "ソーラービーム"

    # 2ターン目: 強制続行コマンドのみが選択可能になっているはず
    with battle.phase_context("action"):
        commands = battle.available_commands(player0)
    assert commands == [Command.FORCED]

    hp_before = defender.hp
    battle.step({player0: Command.FORCED, player1: Command.get_move_command(0)})
    # わるあがきにフォールバックしていれば反動でHPが減るが、ソーラービームなら反動なし
    assert attacker.hp == attacker.max_hp
    assert defender.hp < hp_before
    assert not attacker.has_volatile("ソーラービーム")


def test_ソーラービーム_PPは1ターン目のみ消費され2ターン目は消費しない():
    """ソーラービーム: 1ターン目にPPを1消費し、強制続行される2ターン目はPPを消費しない
    （2ターン合計でPP消費は1のみ）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    move = attacker.moves[0]
    pp_before = move.pp
    t.run_move(battle, 0)  # 1ターン目: 溜め（PPを1消費）
    assert move.pp == pp_before - 1
    t.run_move(battle, 0)  # 2ターン目: 攻撃（PPは消費しない）
    assert move.pp == pp_before - 1


@pytest.mark.parametrize("weather_name", ["あめ", "おおあめ", "すなあらし", "ゆき"])
def test_ソーラービーム_あめ_おおあめ_すなあらし_ゆき下では威力が半減する(weather_name):
    """ソーラービーム: あめ/おおあめ/すなあらし/ゆき状態のときは威力が半分になる。"""
    def damage_with_weather(weather):
        battle = t.start_battle(
            team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
            team1=[Pokemon("カビゴン")],
            weather=weather,
            accuracy=100,
        )
        t.fix_random(battle, 0.9)  # 急所判定・ダメージロールを固定し、威力差だけを見る
        defender = battle.actives[1]
        hp_before = defender.hp
        t.run_move(battle, 0)  # 1ターン目: 溜め
        t.run_move(battle, 0)  # 2ターン目: 攻撃
        return hp_before - defender.hp

    damage_normal = damage_with_weather(None)
    damage_halved = damage_with_weather((weather_name, 5))
    assert damage_halved < damage_normal
    assert damage_halved == pytest.approx(damage_normal / 2, rel=0.1)


@pytest.mark.parametrize("weather_name", ["はれ", "おおひでり"])
def test_ソーラービーム_はれ_おおひでり下では溜めずに1ターンで攻撃する(weather_name):
    """ソーラービーム: にほんばれ/おおひでり状態のときは溜めずにそのターンに攻撃できる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
        team1=[Pokemon("カビゴン")],
        weather=(weather_name, 5),
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    move = attacker.moves[0]
    pp_before = move.pp
    t.run_move(battle, 0)
    assert not attacker.has_volatile("ソーラービーム")
    assert defender.hp < hp_before
    # 天候により溜めをスキップして単ターンで発動した場合もPP消費は1のみ
    assert move.pp == pp_before - 1


def test_ソーラービーム_らんきりゅう下では威力が変化しない():
    """ソーラービーム: らんきりゅう状態は威力半減の対象外で、通常時と同じ威力になる。"""
    def damage_with_weather(weather):
        battle = t.start_battle(
            team0=[Pokemon("カビゴン", move_names=["ソーラービーム"])],
            team1=[Pokemon("カビゴン")],
            weather=weather,
            accuracy=100,
        )
        t.fix_random(battle, 0.9)  # 急所判定・ダメージロールを固定し、威力差だけを見る
        defender = battle.actives[1]
        hp_before = defender.hp
        t.run_move(battle, 0)  # 1ターン目: 溜め
        t.run_move(battle, 0)  # 2ターン目: 攻撃
        return hp_before - defender.hp

    damage_normal = damage_with_weather(None)
    damage_gale = damage_with_weather(("らんきりゅう", 5))
    assert damage_gale == damage_normal


def test_ソーラーブレード_2ターンで攻撃する():
    """ソーラーブレード: 1ターン目はダメージを与えず揮発状態を付与し、2ターン目にダメージを与えて揮発状態を解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: 揮発状態付与のみ、ダメージなし
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert attacker.has_volatile("ソーラーブレード")

    # 2ターン目: ダメージあり、揮発状態解除
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not attacker.has_volatile("ソーラーブレード")


def test_ソーラーブレード_2ターン目をコマンド経由で強制続行しても正しく発動する():
    """ソーラーブレード: 2ターン目の強制続行をコマンド解決経由
    （battle.get_available_commands→battle.step）で行った場合でも、
    正しくソーラーブレードが発動する（move_name未設定でわるあがきに
    フォールバックしていた不具合の回帰）。

    t.run_move() は Command 解決層を経由しないため、この不具合は検出できない。
    """
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン", move_names=["つるぎのまい"])],
        accuracy=100,
    )
    player0, player1 = battle.players
    attacker = battle.actives[0]
    defender = battle.actives[1]

    # 1ターン目: コマンド経由で選択し溜める
    battle.step({
        player0: Command.get_move_command(0),
        player1: Command.get_move_command(0),
    })
    assert attacker.has_volatile("ソーラーブレード")
    assert attacker.volatiles["ソーラーブレード"].move_name == "ソーラーブレード"

    # 2ターン目: 強制続行コマンドのみが選択可能になっているはず
    with battle.phase_context("action"):
        commands = battle.available_commands(player0)
    assert commands == [Command.FORCED]

    hp_before = defender.hp
    battle.step({player0: Command.FORCED, player1: Command.get_move_command(0)})
    # わるあがきにフォールバックしていれば反動でHPが減るが、ソーラーブレードなら反動なし
    assert attacker.hp == attacker.max_hp
    assert defender.hp < hp_before
    assert not attacker.has_volatile("ソーラーブレード")


def test_ソーラーブレード_あめ下では威力が半減する():
    """ソーラーブレード: 攻撃時の天気があめ状態だと威力が半分になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        weather=("あめ", 5),
        accuracy=100,
    )
    # 1ターン目は溜めのみ（天気があめのためスキップされない）
    t.run_move(battle, 0)
    # 2ターン目: 攻撃時に威力半減が適用される
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 2048


def test_ソーラーブレード_きれあじで威力1_5倍():
    """ソーラーブレード: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", ability_name="きれあじ", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_ソーラーブレード_すなあらし下では威力が半減する():
    """ソーラーブレード: 攻撃時の天気がすなあらし状態だと威力が半分になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        weather=("すなあらし", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 2048


def test_ソーラーブレード_にほんばれ下では1ターンで攻撃する():
    """ソーラーブレード: 天気がはれ状態のとき、溜めずに1ターンで攻撃する。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not attacker.has_volatile("ソーラーブレード")


def test_ソーラーブレード_パワフルハーブで1ターンで攻撃する():
    """ソーラーブレード: パワフルハーブを持っていると溜めをスキップして即座に攻撃し、道具を消費する。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", item_name="パワフルハーブ", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    move = attacker.moves[0]
    pp_before = move.pp
    t.run_move(battle, 0)
    assert not attacker.has_item()
    assert defender.hp < hp_before
    assert not attacker.has_volatile("ソーラーブレード")
    # パワフルハーブで即時発動した場合もPP消費は1のみ
    assert move.pp == pp_before - 1


def test_ソーラーブレード_ゆき下では威力が半減する():
    """ソーラーブレード: 攻撃時の天気がゆき状態だと威力が半分になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ラランテス", move_names=["ソーラーブレード"])],
        team1=[Pokemon("カビゴン")],
        weather=("ゆき", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 2048
