"""攻撃技ハンドラの単体テスト（ふ行）。"""

import pytest
from jpoke import Pokemon
from .. import test_utils as t


@pytest.mark.parametrize(("attacker_name", "expected"), [
    ("カイリキー", "physical"),
    ("フーディン", "special"),
])
def test_フォトンゲイザー_こうげき高い場合物理技になる(attacker_name: str, expected: str):
    """フォトンゲイザー: 補正込みAがCより高いとき物理技、そうでなければ特殊技として計算する。"""
    battle = t.start_battle(
        team0=[Pokemon(attacker_name, move_names=["フォトンゲイザー"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    move = attacker.moves[0]
    move.register_handlers(battle.events, attacker)
    assert battle.move_executor.resolve_move_category(attacker, move) == expected
    move.unregister_handlers(battle.events, attacker)


def test_フォトンゲイザー_とくこう高い場合特殊技のまま():
    """フォトンゲイザー: とくこうがこうげき以上のとき特殊技のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["フォトンゲイザー"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    move = attacker.moves[0]
    move.register_handlers(battle.events, attacker)
    assert battle.move_executor.resolve_move_category(attacker, move) == "special"
    move.unregister_handlers(battle.events, attacker)


def test_フォトンゲイザー_ハードロックの効果抜群軽減を無視する():
    """フォトンゲイザー: 相手の特性を無視するため、ハードロックによる効果抜群ダメージ軽減が発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["フォトンゲイザー"])],
        team1=[Pokemon("カイリキー", ability_name="ハードロック")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.damage_modifier == 4096


def test_フォトンゲイザー_攻撃後に相手の特性が有効に戻る():
    """フォトンゲイザー: 攻撃終了後は相手の特性の無効化が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["フォトンゲイザー"])],
        team1=[Pokemon("カイリキー", ability_name="ハードロック")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.ability.enabled is True


def test_ふくろだたき_ヒットごとに参加者の基礎こうげきから威力を決める():
    """3撃目はカビゴンの基礎こうげき110から威力16となる。"""
    battle = t.start_battle(
        team0=[
            Pokemon("ガブリアス", move_names=["ふくろだたき"]),
            Pokemon("ピカチュウ"),
            Pokemon("カビゴン"),
        ],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 16


def test_ふくろだたき_ヨワシはむれたすがたでもたんどくのすがたの種族値で計算される():
    """ふくろだたき: ヨワシはぎょぐんによるフォルムに関係なく「たんどくのすがた」の
    基礎こうげき種族値（A=20）で威力を計算する（20//10+5=7）。"""
    battle = t.start_battle(
        team0=[Pokemon("ヨワシ(むれ)", ability_name="ぎょぐん", move_names=["ふくろだたき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    mon = battle.actives[0]
    assert mon.name == "ヨワシ(むれ)"
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 7


def test_ふくろだたき_威力は基礎こうげきから計算される():
    """ふくろだたき: 各ヒットの威力 = 基礎こうげき種族値 / 10 + 5（ガブリアスA=130 → 威力18）。"""
    battle = t.start_battle(
        team0=[Pokemon("ガブリアス", move_names=["ふくろだたき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    # ガブリアス基礎こうげき=130 → 130//10+5=18
    assert battle.damage_calculator.final_power == 18


def test_ふくろだたき_状態異常ポケモンはカウントされない():
    """ふくろだたき: やけど状態のポケモンはカウントから除外され、3体中1体やけどなら2ヒットする。"""
    battle = t.start_battle(
        team0=[
            Pokemon("ガブリアス", move_names=["ふくろだたき"]),
            Pokemon("ピカチュウ"),
            Pokemon("カビゴン"),
        ],
        team1=[Pokemon("ピカチュウ")],
    )
    # 控えのポケモンにやけどを適用
    player = battle.players[0]
    bench_mon = battle.player_states[player].bench[0]
    battle.ailment_manager.apply(bench_mon, "やけど")
    attacker = battle.actives[0]
    move = attacker.moves[0]
    move.register_handlers(battle.events, attacker)
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    move.unregister_handlers(battle.events, attacker)
    assert hit_count == 2


def test_ふくろだたき_選出3体健康ならば3ヒット():
    """ふくろだたき: 3体選出でひんし・状態異常なしのとき3ヒットする。"""
    battle = t.start_battle(
        team0=[
            Pokemon("ガブリアス", move_names=["ふくろだたき"]),
            Pokemon("ピカチュウ"),
            Pokemon("カビゴン"),
        ],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker = battle.actives[0]
    move = attacker.moves[0]
    move.register_handlers(battle.events, attacker)
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    move.unregister_handlers(battle.events, attacker)
    assert hit_count == 3


def _ふんどのこぶし_battle(foe_moves: list[str], foe: str = "カビゴン"):
    return t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ふんどのこぶし", "みがわり"]), Pokemon("ピカチュウ")],
        team1=[Pokemon(foe, move_names=foe_moves)],
        accuracy=100,
    )


@pytest.mark.parametrize("count, power", [(0, 50), (1, 100), (5, 300), (6, 350), (9, 350)])
def test_ふんどのこぶし_受けた回数1回ごとに威力が50上がり350で止まる(count: int, power: int):
    battle = _ふんどのこぶし_battle(["はねる"], foe="ピカチュウ")
    battle.set_times_hit(battle.actives[0], count)
    battle.get_team(battle.players[0])[1].hp = 0   # 味方のひんしは関係しない
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == power


def test_ふんどのこぶし_連続技は当たった回数だけ数えターンをまたいで残り交代で0に戻る():
    battle = _ふんどのこぶし_battle(["ダブルアタック", "たいあたり"])
    mon = battle.actives[0]
    t.run_move(battle, 1)
    t.end_turn(battle)
    t.run_move(battle, 1, 1)
    assert mon.times_hit == 3
    t.run_switch(battle, 0, 1)
    t.run_switch(battle, 0, 0)
    assert mon.times_hit == 0


def test_ふんどのこぶし_みがわりが受けた攻撃は数えない():
    battle = _ふんどのこぶし_battle(["たいあたり"])
    t.run_move(battle, 0, 1)
    assert battle.actives[0].has_volatile("みがわり")
    t.run_move(battle, 1)
    assert battle.actives[0].times_hit == 0


def test_ふんどのこぶし_ダメージ0のみねうちも数える():
    battle = _ふんどのこぶし_battle(["みねうち"])
    battle.actives[0].hp = 1
    t.run_move(battle, 1)
    assert (battle.actives[0].hp, battle.actives[0].times_hit) == (1, 1)


def test_ふんどのこぶし_反動ダメージは数えない():
    battle = _ふんどのこぶし_battle(["すてみタックル"])
    t.run_move(battle, 1)
    assert [m.times_hit for m in battle.actives] == [1, 0]
    assert battle.actives[1].hits_taken == 1       # ダメおし等が見る値は従来どおり


