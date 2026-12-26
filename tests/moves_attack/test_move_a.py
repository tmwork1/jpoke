"""攻撃技ハンドラの単体テスト（あ行）。"""

import pytest
from jpoke import Pokemon
from jpoke.data.move import MOVES
from jpoke.enums import Command, LogCode
from .. import test_utils as t


def test_3ぼんのや_ひるみが発動する():
    """3ぼんのや: 30%でひるみを付与する。

    追加効果は相手を瀕死にした場合は発動しないため、ダメージを固定して相手を生存させる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["3ぼんのや"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.fix_damage(battle, 1)
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_3ぼんのや_ぼうぎょ低下が発動する():
    """3ぼんのや: 50%で相手のぼうぎょを1段階下げる（ひるみとは独立判定）。

    追加効果は相手を瀕死にした場合は発動しないため、ダメージを固定して相手を生存させる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["3ぼんのや"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.fix_damage(battle, 1)
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_3ぼんのや_急所ランクが1():
    """3ぼんのや: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["3ぼんのや"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_3ぼんのや_急所ランクが1_乱数大で急所なし():
    """3ぼんのや: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["3ぼんのや"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_アイアンテール_ぼうぎょ1段階低下が発動しない():
    """アイアンテール: 追加効果不発時はぼうぎょランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンテール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == 0


def test_アイアンテール_ぼうぎょ1段階低下が発動する():
    """アイアンテール: 30%の確率で相手のぼうぎょを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンテール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_アイアンヘッド_ひるみが発動しない():
    """アイアンヘッド: 追加効果不発時はひるみが付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンヘッド"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].has_volatile("ひるみ")


def test_アイアンヘッド_ひるみが発動する():
    """アイアンヘッド: 20%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンヘッド"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_アイアンローラー_フィールドありのとき命中してフィールドが解除される():
    """アイアンローラー: フィールドが存在するとき命中してダメージを与え、フィールドを解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンローラー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("エレキフィールド", 5),
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before
    assert not battle.terrain.is_active


def test_アイアンローラー_フィールドなしのとき失敗する():
    """アイアンローラー: フィールドが存在しない場合は失敗し、ダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンローラー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is False
    assert defender.hp == hp_before


def test_アイアンローラー_まもるで防がれた場合はフィールドが解除されない():
    """アイアンローラー: まもるで防がれたときはフィールドを解除できない。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンローラー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("エレキフィールド", 5),
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.terrain.is_active


def test_アイアンローラー_みがわり状態でも実HPダメージ0でフィールドが解除される():
    """アイアンローラー: みがわりに被弾して実HPダメージが0でも、技は命中しているため
    フィールドは解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["アイアンローラー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("エレキフィールド", 5),
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is True
    # みがわりが肩代わりするため本体HPは変化しない
    assert defender.hp == hp_before
    assert defender.volatiles["みがわり"].hp < 999
    assert not battle.terrain.is_active


def test_アイススピナー_いのちのたまの反動でひんしになったときフィールドを解除しない():
    """アイススピナー: いのちのたまの反動で使用者がひんしになった場合、フィールドを解除しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", item_name="いのちのたま", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("グラスフィールド", 5),
        accuracy=100,
    )
    attacker, defender = battle.actives
    battle.modify_hp(attacker, v=-(attacker.hp - 1))
    t.run_move(battle, 0)
    assert attacker.fainted
    assert battle.terrain.is_active


def test_アイススピナー_ゴツゴツメットの反動でひんしになったときフィールドを解除しない():
    """アイススピナー: 対象の持ち物ゴツゴツメットの反動で使用者がひんしになった場合、
    フィールドを解除しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン", item_name="ゴツゴツメット")],
        terrain=("グラスフィールド", 5),
        accuracy=100,
    )
    attacker, defender = battle.actives
    battle.modify_hp(attacker, v=-(attacker.hp - 1))
    t.run_move(battle, 0)
    assert attacker.fainted
    assert battle.terrain.is_active


def test_アイススピナー_ばけのかわに肩代わりされてもフィールドを解除する():
    """アイススピナー: 対象の特性ばけのかわにダメージを肩代わりされても、フィールドは解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["アイススピナー"])],
        team1=[Pokemon("ピカチュウ", ability_name="ばけのかわ")],
        terrain=("グラスフィールド", 5),
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.ability.enabled is False
    assert not battle.terrain.is_active


def test_アイススピナー_フィールドありのとき命中してフィールドが解除される():
    """アイススピナー: フィールドが存在するとき命中してダメージを与え、フィールドを解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("グラスフィールド", 5),
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before
    assert not battle.terrain.is_active


def test_アイススピナー_フィールドなしでも命中する():
    """アイススピナー: フィールドが存在しない場合でも使用でき、ダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before


def test_アイススピナー_まもるで防がれたときフィールドを解除しない():
    """アイススピナー: まもるで無効化された場合はフィールドを解除しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("グラスフィールド", 5),
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.terrain.is_active


def test_アイススピナー_みがわりに肩代わりされてもいのちのたまの反動でひんしになったときフィールドを解除しない():
    """アイススピナー: 対象がみがわりで肩代わりした場合でも、いのちのたまの反動で
    使用者がひんしになったときはフィールドを解除しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", item_name="いのちのたま", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("グラスフィールド", 5),
        accuracy=100,
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    battle.modify_hp(attacker, v=-(attacker.hp - 1))
    t.run_move(battle, 0)
    assert attacker.fainted
    assert battle.terrain.is_active


def test_アイススピナー_みがわりに肩代わりされてもフィールドを解除する():
    """アイススピナー: 対象がみがわり状態でダメージを肩代わりしても、フィールドは解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["アイススピナー"])],
        team1=[Pokemon("カビゴン")],
        terrain=("グラスフィールド", 5),
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    hp_before = defender.hp
    t.run_move(battle, 0)
    # みがわりが肩代わりするため本体HPは変化しない
    assert defender.hp == hp_before
    assert defender.has_volatile("みがわり")
    assert not battle.terrain.is_active


def test_アイスハンマー_ちからずくは無関係で発動する():
    """アイスハンマー: 自分のランクを下げる確定効果はちからずくの対象外のため、
    ちからずく所持時も威力上昇なし・すばやさ低下は通常通り発動する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", ability_name="ちからずく", move_names=["アイスハンマー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spe"] == -1
    assert battle.damage_calculator.power_modifier == 4096


def test_アイスハンマー_相手にダメージを与える():
    """アイスハンマー: こおりタイプの物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["アイスハンマー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_アイスハンマー_自分のすばやさが1段階下がる():
    """アイスハンマー: 攻撃後、100%の確率で自分のすばやさランクが1段階下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["アイスハンマー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spe"] == -1


def test_あおいほのお_やけどが発動する():
    """あおいほのお: 20%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("レシラム", move_names=["あおいほのお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_アクアカッター_急所ランクが1():
    """アクアカッター: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("サメハダー", move_names=["アクアカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_アクアカッター_急所ランクが1_乱数大で急所なし():
    """アクアカッター: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("サメハダー", move_names=["アクアカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_アクアジェット_相手にダメージを与える():
    """アクアジェット: 優先度+1の先制物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ラプラス", move_names=["アクアジェット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_アクアステップ_相手にダメージを与える():
    """アクアステップ: みずタイプの物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["アクアステップ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_アクアステップ_自分のすばやさが1段階上がる():
    """アクアステップ: 攻撃後、100%の確率で自分のすばやさランクが1段階上がる。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["アクアステップ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spe"] == 1


def test_アクアテール_相手にダメージを与える():
    """アクアテール: 追加効果なしの物理みず技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["アクアテール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_アクアブレイク_ぼうぎょ1段階低下が発動しない():
    """アクアブレイク: 追加効果不発時は相手のぼうぎょランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["アクアブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == 0


def test_アクアブレイク_ぼうぎょ1段階低下が発動する():
    """アクアブレイク: 20%の確率で相手のぼうぎょランクを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["アクアブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_あくうせつだん_急所ランクが1():
    """あくうせつだん: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("パルキア", move_names=["あくうせつだん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_あくうせつだん_急所ランクが1_乱数大で急所なし():
    """あくうせつだん: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("パルキア", move_names=["あくうせつだん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_あくうせつだん_追加効果なしでダメージのみ():
    """あくうせつだん: 追加効果を持たず、通常通りダメージのみ与える。"""
    battle = t.start_battle(
        team0=[Pokemon("パルキア", move_names=["あくうせつだん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert all(v == 0 for v in defender.boosts.values())


def test_アクセルブレイク_効果抜群のとき威力が4_3倍になる():
    """アクセルブレイク: 効果抜群（ノーマルに2倍）のとき威力が4/3倍（100→133）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["アクセルブレイク"])],
        team1=[Pokemon("カビゴン")],   # ノーマル: かくとう2倍
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 133


def test_アクセルブレイク_等倍のとき威力倍率なし():
    """アクセルブレイク: 等倍（でんきに1倍）のときは威力補正なし（100のまま）。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["アクセルブレイク"])],
        team1=[Pokemon("ピカチュウ")],   # でんき: かくとう等倍
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 100


def test_アクセルロック_相手にダメージを与える():
    """アクセルロック: 優先度+1の先制物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ガマゲロゲ", move_names=["アクセルロック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_あくのはどう_ひるみが発動する():
    """あくのはどう: 20%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["あくのはどう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_アクロバット_マジックルーム中に道具を持っていれば威力2倍にならない():
    """アクロバット: マジックルームで道具の効果が無効化されているだけでは、
    物理的に道具を持っているため威力は2倍にならない（55のまま）。"""
    battle = t.start_battle(
        team0=[Pokemon("チルタリス", item_name="たべのこし", move_names=["アクロバット"])],
        team1=[Pokemon("カビゴン")],
        field={"マジックルーム": 5},
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 55


def test_アクロバット_場に出た時点から道具がない場合も威力2倍になる():
    """アクロバット: かるわざと異なり、元々道具を持っていなくても威力2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("チルタリス", move_names=["アクロバット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    assert not battle.actives[0].has_item()
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 110


def test_アクロバット_道具を持っているとき威力は2倍にならない():
    """アクロバット: 道具を持っているときは威力55のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("チルタリス", item_name="たべのこし", move_names=["アクロバット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 55


def test_アシストパワー_ACCランク上昇もカウントする():
    """アシストパワー: ACC+1も威力に影響する（命中率・回避率もランク合計の対象）。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["アシストパワー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.modify_stats(attacker, {"accuracy": 1}, source=attacker)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_アシストパワー_ランク上昇なしのとき基本威力20():
    """アシストパワー: ランク上昇がないとき基本威力20のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["アシストパワー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 20


def test_アシストパワー_ランク上昇合計1段階で威力40():
    """アシストパワー: A+1のとき威力が40（20 + 20*1）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["アシストパワー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.modify_stats(attacker, {"atk": 1}, source=attacker)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_アシストパワー_ランク上昇合計3段階で威力80():
    """アシストパワー: A+2, B+1 の合計+3のとき威力が80（20 + 20*3）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["アシストパワー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.modify_stats(attacker, {"atk": 2, "def": 1}, source=attacker)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_アシストパワー_ランク低下はカウントしない():
    """アシストパワー: A-1 があっても正の合計がゼロならば威力は20のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["アシストパワー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.modify_stats(attacker, {"atk": -1}, source=attacker)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 20


def test_アシッドボム_とくぼう2段階低下が発動する():
    """アシッドボム: 100%の確率で相手のとくぼうランクを2段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ベトベトン", move_names=["アシッドボム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == -2


def test_アストラルビット_タイプ分類威力命中が正しく反映されダメージのみ与える():
    """アストラルビット: ゴースト・特殊・威力120・命中100の追加効果なし攻撃技。"""
    battle = t.start_battle(
        team0=[Pokemon("バドレックス(こくば)", move_names=["アストラルビット"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert all(v == 0 for v in defender.boosts.values())
    assert defender.ailment.name == ""


def test_あてみなげ_優先度がマイナス1のため素早さが低い相手より後攻になる():
    """あてみなげ: 優先度-1のため、すばやさが低い相手より後に行動する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["あてみなげ"])],
        team1=[Pokemon("ヤドン", move_names=["たいあたり"])],
    )
    order = t.get_action_order(battle)
    assert order[-1] == battle.actives[0]


def test_あてみなげ_相手の回避率が高くても必ず命中する():
    """あてみなげ: 自分の命中率、相手の回避率に関係なく必ず命中する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["あてみなげ"])],
        team1=[Pokemon("カビゴン")],
    )
    defender = battle.actives[1]
    battle.modify_stats(defender, {"evasion": 6}, source=defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_あなをほる_1ターン目は地中に潜りHPが変わらない():
    """あなをほる: 1ターン目はチャージ（あなをほる揮発状態）になり、相手へのダメージはない。"""
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", move_names=["あなをほる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    defender_hp_before = defender.hp
    t.run_move(battle, 0)
    assert attacker.has_volatile("あなをほる")
    assert defender.hp == defender_hp_before


def test_あなをほる_2ターン目がタイプ相性で無効化されると溜め状態が解除され3ターン目は改めて溜める():
    """あなをほる: 2ターン目の攻撃がタイプ相性で無効化された場合でも揮発状態が解除され、
    3ターン目は改めて溜めから始まる（ダメージを与えない）。
    move_executor._execute_moveのタイプ相性判定（_check_hit_by_type）による早期return経路
    （ON_HITにもON_MISSにも到達しない）でも解除ハンドラが発火することの回帰確認。
    ON_HIT/ON_MISSの個別登録ではこの経路に対応できず、揮発状態が永久に残留して
    行動不能になる不具合があったため、Event.ON_MOVE_ENDへ解除ハンドラを一本化した。
    """
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", move_names=["あなをほる"])],
        # ひこうタイプはじめん技（あなをほる）を無効化する
        team1=[Pokemon("ピジョット")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: チャージ
    t.run_move(battle, 0)
    assert attacker.has_volatile("あなをほる")

    # 2ターン目: タイプ相性で無効化される
    t.run_move(battle, 0)
    assert not attacker.has_volatile("あなをほる")
    assert defender.hp == hp_before

    # 3ターン目: 改めて溜める（直接攻撃しない）
    t.run_move(battle, 0)
    assert attacker.has_volatile("あなをほる")
    assert defender.hp == hp_before


def test_あなをほる_2ターン目にわるあがきへすり替わらない():
    """あなをほる: 1ターン目で付与される揮発状態のmove_nameが「わるあがき」に
    すり替わらず、あなをほる自身が設定されること（charge_into_volatileが
    move_nameを正しく揮発状態に設定していることの回帰確認）。
    Command.FORCEDで解決される2ターン目の技もあなをほるであることを確認する。"""
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", move_names=["あなをほる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # 1ターン目: チャージ（charge_into_volatileが呼ばれる）
    t.run_move(battle, 0)
    assert attacker.volatiles["あなをほる"].move_name == "あなをほる"

    # 2ターン目に強制実行される技を実際のコマンド解決経路で確認する
    with battle.phase_context("action"):
        assert battle.available_commands(battle.players[0]) == [Command.FORCED]
    move = battle.command_manager.resolve_move_from_command(battle.players[0], Command.FORCED)
    assert move.name == "あなをほる"


def test_あなをほる_2ターン目に攻撃して揮発状態が解除される():
    """あなをほる: 2ターン目に攻撃が発動し、揮発状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", move_names=["あなをほる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 1ターン目: チャージ
    t.run_move(battle, 0)
    assert attacker.has_volatile("あなをほる")
    hp_before = defender.hp
    # 2ターン目: 攻撃
    t.run_move(battle, 0)
    assert not attacker.has_volatile("あなをほる")
    assert defender.hp < hp_before


def test_あなをほる_こだわりメガネ持ちが使用すると1ターン目でロックされる():
    """あなをほる: charge_into_volatile系2ターン技のためターン（1ターン目）で、
    こだわり系アイテムのロックが同ターン中に付与されることを確認する
    （fuzz_log seed=1404の回帰）。

    ためターンはEvent.ON_MOVE_CHARGEがFalseを返してmove_executor._execute_moveが
    早期returnするため、Event.ON_MOVE_ENDが発火しない。以前はこだわり系ロックが
    ON_MOVE_ENDにのみ登録されていたため、1ターン目ではロックされず、2ターン目
    （実際に攻撃が発動した後）まで遅延していた。Event.ON_PP_CONSUMED
    （PP消費確定直後、ON_MOVE_CHARGEより前に必ず発火する）でもロックするよう
    修正し、1ターン目の時点で確実にロックされることを確認する。
    """
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", item_name="こだわりメガネ", move_names=["あなをほる", "でんこうせっか"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # 1ターン目: チャージ。この時点でこだわりロックが付与されるべき
    t.run_move(battle, 0)
    assert attacker.has_volatile("あなをほる")
    assert attacker.has_volatile("こだわり")
    assert attacker.volatiles["こだわり"].move_name == "あなをほる"


def test_あなをほる_じしんは地中の相手に命中し威力が2倍になる():
    """あなをほる状態の相手にじしんを使うと命中し威力補正が2倍（8192）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", move_names=["じしん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "あなをほる", count=1)
    t.run_move(battle, 0)
    assert battle.move_executor.move_success
    assert battle.damage_calculator.power_modifier == 8192


def test_あなをほる_じしんマグニチュード以外は命中しない():
    """あなをほる状態の相手にじしん・マグニチュード以外の技は命中しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["たいあたり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "あなをほる", count=1)
    t.run_move(battle, 0)
    assert not battle.move_executor.move_success


def test_あなをほる_チャージ中は一般技が命中しない():
    """あなをほる状態の相手に一般技は命中しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["たいあたり"])],
        team1=[Pokemon("ディグダ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "あなをほる", count=1)
    t.run_move(battle, 0)
    assert not battle.move_executor.move_success


@pytest.mark.skip(reason="マグニチュードは未実装")
def test_あなをほる_マグニチュードは地中の相手に命中し威力が2倍になる():
    """あなをほる状態の相手にマグニチュードを使うと命中し威力補正が2倍（8192）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ディグダ", move_names=["マグニチュード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "あなをほる", count=1)
    t.run_move(battle, 0)
    assert battle.move_executor.move_success
    assert battle.damage_calculator.power_modifier == 8192


def test_あばれる_あばれる状態中はON_HITで揮発状態を再付与しない():
    """あばれる: あばれる揮発状態がある場合ON_HITで再付与を試みない（countが2のまま維持される）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["あばれる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # 事前にcount=2の揮発状態を付与
    battle.volatile_manager.apply(attacker, "あばれる", count=2, source=attacker, move_name="あばれる")
    assert attacker.volatiles["あばれる"].count == 2
    # あばれるを使う（ON_HITで再付与を試みるが、has_volatileチェックで弾かれる）
    t.run_move(battle, 0)
    # countが1に減っているだけで、2ターン分減ったりしていない
    if attacker.has_volatile("あばれる"):
        assert attacker.volatiles["あばれる"].count == 1
    else:
        # count=1だったのでON_DAMAGE_HITでtickしてcountが0になりこんらんが付与された
        assert attacker.has_volatile("こんらん")


def test_あばれる_カウント終了後にこんらんが付与される():
    """あばれる: カウントが0になった後にこんらん状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["あばれる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # countを1に設定して次の命中でカウント終了させる
    battle.volatile_manager.apply(attacker, "あばれる", count=1, source=attacker, move_name="あばれる")
    t.run_move(battle, 0)
    # あばれる揮発状態が解除されてこんらんが付与されている
    assert not attacker.has_volatile("あばれる")
    assert attacker.has_volatile("こんらん")


def test_あばれる_初回命中時にあばれる揮発状態が付与される():
    """あばれる: 初回命中時にあばれる揮発状態（強制行動）が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["あばれる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("あばれる")


def test_アフロブレイク_使用後に攻撃者が反動ダメージを受ける():
    """アフロブレイク: 与えたダメージの1/4を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["アフロブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_アフロブレイク_反動ダメージが与ダメの4分の1になる():
    """アフロブレイク: 反動量は max(1, int(与ダメ * 1/4)) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["アフロブレイク"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, int(100 * 1/4)) = 25
    assert attacker.hp == hp_before - 25


def test_あやしいかぜ_全能力1段階上昇が発動する():
    """あやしいかぜ: 確率10%の副作用でA/B/C/D/Sが各1段階上昇する。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["あやしいかぜ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["atk"] == 1
    assert attacker.boosts["def"] == 1
    assert attacker.boosts["spa"] == 1
    assert attacker.boosts["spd"] == 1
    assert attacker.boosts["spe"] == 1


def test_あわ_すばやさ低下が発動する():
    """あわ: 10%で相手のすばやさを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゼニガメ", move_names=["あわ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spe"] == -1


def test_あんこくきょうだ_確定急所():
    """あんこくきょうだ: 急所ランク3のため乱数によらず常に急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("ウーラオス(いちげき)", move_names=["あんこくきょうだ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、急所は確定ランク3で必ず発生
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_アーマーキャノン_secondary_effectフラグを持たない():
    """アーマーキャノン: 自分の能力ランクダウンは追加効果に分類されないため、ちからずく等と
    相互作用する secondary_effect フラグを持たない。"""
    move_data = MOVES["アーマーキャノン"]
    assert "secondary_effect" not in move_data.flags


def test_アーマーキャノン_防御と特防が各1段階低下する():
    """アーマーキャノン: 命中時に使用者のBとDが各1段階低下する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("グレンアルマ", move_names=["アーマーキャノン"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == -1
    assert attacker.boosts["spd"] == -1


def test_アームハンマー_すばやさ1段階低下が発動する():
    """アームハンマー: 技が成功すると確定で自分の『すばやさ』ランクが1段階下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["アームハンマー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spe"] == -1


def test_アームハンマー_ちからずくは無関係で発動する():
    """アームハンマー: 自分のランクを下げる確定効果はちからずくの対象外のため、
    ちからずく所持時も威力上昇なし・すばやさ低下は通常通り発動する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", ability_name="ちからずく", move_names=["アームハンマー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spe"] == -1
    assert battle.damage_calculator.power_modifier == 4096


def test_イカサマ_使用者自身の攻撃ランク上昇はダメージに影響しない():
    """イカサマ: 使用者自身の攻撃ランクが上昇していてもダメージは変化しない。"""
    battle1 = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["イカサマ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    attacker1 = battle1.actives[0]
    battle1.modify_stats(attacker1, {"atk": 2}, source=attacker1)
    mon1 = battle1.actives[1]
    hp_before1 = mon1.hp
    t.run_move(battle1, 0)
    damage_with_boost = hp_before1 - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["イカサマ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_boost = hp_before2 - mon2.hp

    assert damage_with_boost == damage_no_boost


def test_イカサマ_相手の攻撃ランク上昇でダメージ増加する():
    """イカサマ: 相手の攻撃ランクが上昇しているとダメージが増加する。"""
    battle1 = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["イカサマ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    defender1 = battle1.actives[1]
    battle1.modify_stats(defender1, {"atk": 2}, source=defender1)
    hp_before1 = defender1.hp
    t.run_move(battle1, 0)
    damage_a_plus2 = hp_before1 - defender1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["イカサマ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_a_plus2 > damage_no_rank


def test_イカサマ_相手の攻撃実数値を攻撃として計算する():
    """イカサマ: 自分の攻撃ではなく、相手の攻撃実数値を攻撃として計算する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["イカサマ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_attack == defender.stats["atk"]


def test_いかりのまえば_こらえるで1HP残る():
    """いかりのまえば: 固定ダメージの計算がこらえるより先に行われ、瀕死を防げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いかりのまえば"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        volatile1={"こらえる": 1},
    )
    attacker, defender = battle.actives
    defender.hp = 1
    t.run_move(battle, 0)
    assert defender.hp == 1
    assert not defender.fainted


def test_いかりのまえば_ゴーストタイプに無効():
    """いかりのまえば: ノーマル技のためゴーストタイプにはダメージを与えられない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いかりのまえば"])],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    attacker, defender = battle.actives
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_いかりのまえば_みがわりは本体HP基準でダメージを計算する():
    """いかりのまえば: みがわりの残りHPではなく本体の残りHPを基準にダメージを計算し、
    みがわりのHPを上限として肩代わりされる（本体HPは減らない）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いかりのまえば"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, "みがわり", hp=50)
    hp_before = defender.hp
    t.run_move(battle, 0)
    # 本体HPを基準にした半減ダメージ(117)はみがわりのHP(50)を上回るため、みがわりが解除される
    assert not defender.has_volatile("みがわり")
    # 超過分は本体に持ち越されず、本体HPは変化しない
    assert defender.hp == hp_before


def test_いかりのまえば_最低1ダメージ():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いかりのまえば"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker, defender = battle.actives
    defender.hp = 1
    t.run_move(battle, 0)
    assert defender.hp == 0


@pytest.mark.parametrize(
    ("defender_hp", "expected_damage"),
    [
        (100, 50),
        (101, 50),
    ],
)
def test_いかりのまえば_相手HP半分のダメージ(defender_hp: int, expected_damage: int):
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いかりのまえば"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker, defender = battle.actives
    defender.hp = defender_hp
    t.run_move(battle, 0)
    assert defender.hp == defender_hp - expected_damage


def test_いじげんホール_まもる状態を解除して攻撃する():
    """いじげんホール: unprotectableフラグを持つため、まもる状態の相手を貫通してダメージを与え、
    まもる揮発状態自体も解除する。
    """
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["いじげんホール"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not defender.has_volatile("まもる")


def test_いじげんホール_みがわり状態の相手の本体にダメージを与える():
    """いじげんホール: bypass_substituteフラグを持つため、みがわり状態の相手の本体にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["いじげんホール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    # みがわりにHPを設定（貫通しなければこのHPが削られる）
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    t.run_move(battle, 0)
    # bypass_substitute技はみがわりを無視して本体にダメージを与えるため、本体HPが減る
    assert defender.hp < hp_before
    # みがわりのHPは変化しない
    assert defender.volatiles["みがわり"].hp == 999


def test_いじげんラッシュ_まもる状態を解除して攻撃する():
    """いじげんラッシュ: unprotectableフラグを持つため、まもる状態の相手を貫通してダメージを与え、
    まもる揮発状態自体も解除する。
    """
    battle = t.start_battle(
        team0=[Pokemon("イーブイ", move_names=["いじげんラッシュ"])],
        team1=[Pokemon("ピカチュウ")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not defender.has_volatile("まもる")


def test_いじげんラッシュ_みがわり状態の相手の本体にダメージを与える():
    """いじげんラッシュ: bypass_substituteフラグを持つため、みがわり状態の相手の本体にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("イーブイ", move_names=["いじげんラッシュ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    # みがわりにHPを設定（貫通しなければこのHPが削られる）
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    t.run_move(battle, 0)
    # bypass_substitute技はみがわりを無視して本体にダメージを与えるため、本体HPが減る
    assert defender.hp < hp_before
    # みがわりのHPは変化しない
    assert defender.volatiles["みがわり"].hp == 999


def test_いじげんラッシュ_相手の回避ランクが高くても必ず命中する():
    """いじげんラッシュ: 必中技のため、相手の回避ランクが高くても必ず命中する。"""
    battle = t.start_battle(
        team0=[Pokemon("イーブイ", move_names=["いじげんラッシュ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    defender = battle.actives[1]
    battle.modify_stats(defender, {"evasion": 6}, source=defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_いじげんラッシュ_防御1段階低下が発動する():
    """いじげんラッシュ: 命中時に使用者のBが1段階低下する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("イーブイ", move_names=["いじげんラッシュ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == -1


def test_いてつくしせん_こおりが発動する():
    """いてつくしせん: 10%でこおりを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["いてつくしせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "こおり"


def test_イナズマドライブ_効果抜群のとき威力が4_3倍になる():
    """イナズマドライブ: 効果抜群（みずに2倍）のとき威力が4/3倍（100→133）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["イナズマドライブ"])],
        team1=[Pokemon("カメックス")],   # みず: でんき2倍
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 133


def test_イナズマドライブ_等倍のとき威力倍率なし():
    """イナズマドライブ: 等倍（ノーマルに1倍）のときは威力補正なし（100のまま）。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["イナズマドライブ"])],
        team1=[Pokemon("カビゴン")],   # ノーマル: でんき等倍
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 100


def test_いにしえのうた_ねむりが発動しない():
    """いにしえのうた: 追加効果不発時はねむり状態にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["いにしえのうた"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_いにしえのうた_ねむりが発動する():
    """いにしえのうた: 10%の確率で相手をねむり状態にする。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["いにしえのうた"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "ねむり"


def test_いのちがけ_みがわり状態では実HPにダメージが貫通しない():
    """いのちがけ: 固定ダメージの計算はみがわりのダメージブロックより先に確定するため、
    みがわり状態の相手に対しては実HPではなくみがわりがダメージを吸収する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いのちがけ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker, defender = battle.actives
    attacker.hp = 40
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.has_volatile("みがわり")
    assert defender.volatiles["みがわり"].hp == 999 - 40
    assert defender.hp == hp_before
    assert attacker.hp == 0


def test_いのちがけ_与ダメージは現在HPで使用者はひんし():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いのちがけ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker, defender = battle.actives
    attacker.hp = 40
    t.run_move(battle, 0)
    assert defender.hp == defender.max_hp - 40
    assert attacker.hp == 0


def test_いのちがけ_外れた場合はひんしにならない():
    """いのちがけ: 攻撃が外れた場合、使用者はHPを消費せずひんしにもならない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["いのちがけ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker, defender = battle.actives
    t.run_move(battle, 0)
    assert attacker.hp == attacker.max_hp
    assert defender.hp == defender.max_hp


def test_いのちがけ_急所モードでもダメージ量は変化しない():
    """いのちがけ: 固定ダメージ（使用者の現在HP）は急所判定の有無に関わらず変化しない。"""
    battle_always = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いのちがけ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        critical_mode="always",
    )
    attacker_always, defender_always = battle_always.actives
    attacker_always.hp = 40
    t.run_move(battle_always, 0)

    battle_normal = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いのちがけ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker_normal, defender_normal = battle_normal.actives
    attacker_normal.hp = 40
    t.run_move(battle_normal, 0)

    damage_always = defender_always.max_hp - defender_always.hp
    damage_normal = defender_normal.max_hp - defender_normal.hp
    assert damage_always == damage_normal == 40


def test_いのちがけ_急所モード有効でも急所判定されない():
    """いのちがけ: 固定ダメージ技は急所判定自体を行わない（第2世代以降の仕様）ため、
    急所確定モードでも「急所に当たった」ログは記録されない（fuzzログ seed=1914で発見）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いのちがけ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        critical_mode="always",
    )
    attacker = battle.actives[0]
    attacker.hp = 40
    t.fix_random(battle, 0.0)  # 乱数を急所に当たりやすい値に固定しても判定自体が行われない
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False
    logs = battle.event_logger.logs
    assert not any(log.log == LogCode.CRITICAL_HIT for log in logs)


def test_いびき_ぜったいねむり特性なら成功する():
    """いびき: 特性ぜったいねむり（ゆめうつつ状態）のポケモンは、ねむり状態でなくても成功する。"""
    battle = t.start_battle(
        team0=[Pokemon("ネッコアラ", ability_name="ぜったいねむり", move_names=["いびき"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_いびき_ねむり状態でない場合は失敗する():
    """いびき: 自分がねむり状態でない場合は失敗し、相手にダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["いびき"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_いびき_ひるみが発動する():
    """いびき: 30%でひるみを付与する。ねむり状態でないと使えない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["いびき"])],
        team1=[Pokemon("ピカチュウ")],
        ailment0=("ねむり", 3),
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_いわおとし_相手にダメージを与える():
    """いわおとし: 追加効果なしの物理いわ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["いわおとし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_いわくだき_ぼうぎょ低下が発動しない():
    """いわくだき: 追加効果不発時はぼうぎょランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["いわくだき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == 0


def test_いわくだき_ぼうぎょ低下が発動する():
    """いわくだき: 50%の確率で相手の『ぼうぎょ』ランクを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["いわくだき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_いわくだき_相手にダメージを与える():
    """いわくだき: 物理かくとう技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["いわくだき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_いわなだれ_ひるみが発動する():
    """いわなだれ: 20%でひるみを付与する（チャンピオンズで30%から変更）。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["いわなだれ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_いわなだれ_ひるみ確率は20パーセント_乱数が閾値以上なら不発():
    """いわなだれ: 追加効果の乱数が0.2以上ならひるみは発動しない（旧30%なら発動していた境界）。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["いわなだれ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.2)
    t.run_move(battle, 0)
    assert not battle.actives[1].has_volatile("ひるみ")


def test_いわなだれ_ひるみ確率は20パーセント_乱数が閾値未満なら発動する():
    """いわなだれ: 追加効果の乱数が0.2未満（0.19）ならひるみが発動する。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["いわなだれ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.19)
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_いわなだれ_命中率は95():
    """いわなだれ: 命中率は95（チャンピオンズで90から変更）。"""
    assert MOVES["いわなだれ"].accuracy == 95


def test_インファイト_ちからずくは無関係で発動する():
    """インファイト: 自分のランクを下げる確定効果はちからずくの対象外のため、
    ちからずく所持時も威力上昇なし・ぼうぎょととくぼうの低下は通常通り発動する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", ability_name="ちからずく", move_names=["インファイト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    attacker = battle.actives[0]
    assert attacker.boosts["def"] == -1
    assert attacker.boosts["spd"] == -1
    assert battle.damage_calculator.power_modifier == 4096


def test_インファイト_ぼうぎょととくぼう1段階低下が発動する():
    """インファイト: 技が成功すると確定で自分の『ぼうぎょ』『とくぼう』ランクが1段階ずつ下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["インファイト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    attacker = battle.actives[0]
    assert attacker.boosts["def"] == -1
    assert attacker.boosts["spd"] == -1


def test_ウェザーボール_エアロックで天候無効化中はノーマルタイプのまま():
    """ウェザーボール: 場にエアロック持ちがいて天候が無効化されている場合、ノーマルタイプのまま威力も上がらない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("ボーマンダ", ability_name="エアロック")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "ノーマル"


def test_ウェザーボール_そうでん状態では天候に関係なくでんきタイプになる():
    """ウェザーボール: そうでん状態を受けている場合、天候に関係なくでんきタイプになる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
        volatile0={"そうでん": 1},
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "でんき"


def test_ウェザーボール_ばんのうがさ持ちははれでもノーマルタイプのまま():
    """ウェザーボール: 使用者がばんのうがさを持つ場合、はれ中でもノーマルタイプのまま。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ばんのうがさ", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "ノーマル"


def test_ウェザーボール_らんきりゅう中はタイプも威力も変化しない():
    """ウェザーボール: 天候がらんきりゅう（デルタストリーム）のとき、タイプ・威力いずれも変化しない。"""
    battle_none = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender_none = battle_none.actives[1]
    hp_before_none = defender_none.hp
    t.fix_random(battle_none, 0.0)
    t.run_move(battle_none, 0)
    damage_none = hp_before_none - defender_none.hp

    battle_turb = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        weather=("らんきりゅう", 5),
        accuracy=100,
    )
    defender_turb = battle_turb.actives[1]
    hp_before_turb = defender_turb.hp
    t.fix_random(battle_turb, 0.0)
    t.run_move(battle_turb, 0)
    damage_turb = hp_before_turb - defender_turb.hp

    assert battle_turb.move_executor.move_type == "ノーマル"
    assert damage_turb == damage_none


def test_ウェザーボール_天候なし時ノーマルタイプになる():
    """ウェザーボール: 天候がないとき、ノーマルタイプのまま。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "ノーマル"


@pytest.mark.parametrize("weather_name, expected_type", [
    ("はれ", "ほのお"),
    ("おおひでり", "ほのお"),
    ("あめ", "みず"),
    ("おおあめ", "みず"),
    ("すなあらし", "いわ"),
    ("ゆき", "こおり"),
])
def test_ウェザーボール_天候に応じてタイプが変化する(weather_name: str, expected_type: str):
    """ウェザーボール: 天候が有効なとき、天候に対応するタイプに変化する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        weather=(weather_name, 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == expected_type


def test_ウェザーボール_天候時威力が2倍になる():
    """ウェザーボール: 天候が有効なとき威力が2倍（50→100）になる。"""
    # 天候なし: ノーマルタイプ・威力50
    battle_no = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender_no = battle_no.actives[1]
    hp_before_no = defender_no.hp
    t.fix_random(battle_no, 0.0)
    t.run_move(battle_no, 0)
    damage_no = hp_before_no - defender_no.hp

    # すなあらし: いわタイプ・威力100（ノーマルへの等倍）
    battle_yes = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェザーボール"])],
        team1=[Pokemon("カビゴン")],
        weather=("すなあらし", 5),
        accuracy=100,
    )
    defender_yes = battle_yes.actives[1]
    hp_before_yes = defender_yes.hp
    t.fix_random(battle_yes, 0.0)
    t.run_move(battle_yes, 0)
    damage_yes = hp_before_yes - defender_yes.hp

    assert damage_yes > damage_no


def test_ウェーブタックル_使用後に攻撃者が反動ダメージを受ける():
    """ウェーブタックル: 与えたダメージの1/3を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウェーブタックル"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_うずしお_バインド中は相手が交代できない():
    """うずしお: バインド状態の間、ゴーストタイプでない相手は交代できない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うずしお"])],
        team1=[Pokemon("カビゴン"), Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("バインド")
    assert not t.can_switch(battle, 1)


def test_うずしお_バインド中は相手が毎ターン最大HPの8分の1ダメージを受ける():
    """うずしお: バインド状態のターン終了時に相手が最大HPの1/8ダメージを受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うずしお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    hp_after_attack = defender.hp
    t.end_turn(battle)
    expected_damage = defender.max_hp // 8
    assert defender.hp == hp_after_attack - expected_damage


def test_うずしお_命中後にバインド状態になる():
    """うずしお: 命中時に相手がバインド揮発状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うずしお"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")


def test_うずしお_攻撃者が交代するとバインドが解除される():
    """うずしお: 技を使った側が交代するとバインド状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うずしお"]), Pokemon("ヤドン")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")
    t.run_switch(battle, 0, 1)
    assert not defender.has_volatile("バインド")


def test_うたかたのアリア_おんみつマントの相手にはやけど回復が発動しない():
    """うたかたのアリア: 相手がおんみつマントを持つ場合、やけど回復は発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うたかたのアリア"])],
        team1=[Pokemon("カビゴン", item_name="おんみつマント")],
        ailment1=("やけど", None),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_うたかたのアリア_ちからずくで威力上昇しやけど回復は発動しない():
    """うたかたのアリア: ちからずく使用時は威力が1.3倍になる代わりにやけど回復が発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="ちからずく", move_names=["うたかたのアリア"])],
        team1=[Pokemon("カビゴン")],
        ailment1=("やけど", None),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert 5325 == battle.damage_calculator.power_modifier
    assert battle.actives[1].ailment.name == "やけど"


def test_うたかたのアリア_まひ状態の相手には影響しない():
    """うたかたのアリア: まひ状態の相手に使っても、まひは治らない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うたかたのアリア"])],
        team1=[Pokemon("カビゴン")],
        ailment1=("まひ", None),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_うたかたのアリア_やけど状態の相手のやけどが治る():
    """うたかたのアリア: 命中時に防御側のやけどを治す。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うたかたのアリア"])],
        team1=[Pokemon("カビゴン")],
        ailment1=("やけど", None),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_うたかたのアリア_りんぷんの相手にはやけど回復が発動しない():
    """うたかたのアリア: 相手の特性がりんぷんの場合、やけど回復は発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うたかたのアリア"])],
        team1=[Pokemon("カビゴン", ability_name="りんぷん")],
        ailment1=("やけど", None),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_うちおとす_おんみつマントでも揮発状態が付与される():
    """うちおとす: 揮発状態の付与は追加効果ではないため、おんみつマントでも防がれない。

    ポッポが瀕死になると揮発状態が付与されず判定できなくなるため、
    ダメージを固定して撃墜されないようにする（急所やダメージ乱数によるflaky化防止）。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うちおとす"])],
        team1=[Pokemon("ポッポ", item_name="おんみつマント")],
        accuracy=100,
    )
    t.fix_damage(battle, 10)
    # 急所（いわ→ひこうの効果抜群も重なる）でポッポが瀕死になると
    # 揮発性状態が付与されず判定できなくなるため、急所を固定して防ぐ
    t.fix_random(battle, 0.99)
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("うちおとす")


def test_うちおとす_ひこうタイプの浮遊が無効化される():
    """うちおとす: 命中後にひこうタイプの相手の浮遊状態が無効化される。

    ポッポが瀕死になると浮遊無効化の判定ができなくなるため、
    ダメージを固定して撃墜されないようにする（急所やダメージ乱数によるflaky化防止）。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うちおとす"])],
        team1=[Pokemon("ポッポ")],
        accuracy=100,
    )
    t.fix_damage(battle, 10)
    defender = battle.actives[1]
    assert battle.query.is_floating(defender)
    # 急所（いわ→ひこうの効果抜群も重なる）でポッポが瀕死になると
    # 揮発性状態が付与されず判定できなくなるため、急所を固定して防ぐ
    t.fix_random(battle, 0.99)
    t.run_move(battle, 0)
    assert not battle.query.is_floating(defender)


def test_うちおとす_りんぷんでも揮発状態が付与される():
    """うちおとす: 揮発状態の付与は追加効果ではないため、りんぷん特性でも防がれない。

    ポッポが瀕死になると揮発状態が付与されず判定できなくなるため、
    ダメージを固定して撃墜されないようにする（急所やダメージ乱数によるflaky化防止）。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うちおとす"])],
        team1=[Pokemon("ポッポ", ability_name="りんぷん")],
        accuracy=100,
    )
    t.fix_damage(battle, 10)
    # 急所（いわ→ひこうの効果抜群も重なる）でポッポが瀕死になると
    # 揮発性状態が付与されず判定できなくなるため、急所を固定して防ぐ
    t.fix_random(battle, 0.99)
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("うちおとす")


def test_うちおとす_命中後に揮発状態が付与される():
    """うちおとす: 命中時に浮いている相手に "うちおとす" 揮発性状態が付与される。

    ポッポが瀕死になると揮発状態が付与されず判定できなくなるため、
    ダメージを固定して撃墜されないようにする（急所やダメージ乱数によるflaky化防止）。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うちおとす"])],
        team1=[Pokemon("ポッポ")],
        accuracy=100,
    )
    t.fix_damage(battle, 10)
    # 急所（いわ→ひこうの効果抜群も重なる）でポッポが瀕死になると
    # 揮発性状態が付与されず判定できなくなるため、急所を固定して防ぐ
    t.fix_random(battle, 0.99)
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("うちおとす")


def test_うちおとす_地面にいる相手には揮発状態が付与されない():
    """うちおとす: 元々地面にいる相手（ひこうタイプでもふゆうでもない）には揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["うちおとす"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].has_volatile("うちおとす")


def test_ウッドハンマー_使用後に攻撃者が反動ダメージを受ける():
    """ウッドハンマー: 与えたダメージの1/3を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウッドハンマー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_ウッドホーン_使用後に攻撃者のHPが回復する():
    """ウッドホーン: 与えたダメージの半分だけ攻撃者のHPを回復する（heal_ratio=0.5）。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギダネ", move_names=["ウッドホーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = 1
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp > hp_before


def test_ウッドホーン_回復量が与ダメの半分になる():
    """ウッドホーン: 回復量は round_half_up(与えたダメージ * 0.5) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウッドホーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    attacker.hp = 1
    t.run_move(battle, 0)
    # round_half_up(100 * 0.5) = 50
    assert attacker.hp == 1 + 50


def test_ウッドホーン_回復量の端数は四捨五入で切り上げになる():
    """ウッドホーン: 与ダメが奇数のとき、回復量の端数は四捨五入（0.5は切り上げ）になる。

    第五世代以降の仕様（公式Wiki「技の仕様」節）に基づき、
    与ダメ101のときは round_half_up(101 * 0.5) = 51 になる
    （単純な切り捨て(int())なら50になってしまうバグを検出する）。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ウッドホーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 101)
    attacker.hp = 1
    t.run_move(battle, 0)
    assert attacker.hp == 1 + 51


def test_うっぷんばらし_ランクが下がったとき威力2倍():
    """うっぷんばらし: そのターン中にランクが下げられていたとき威力2倍。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["うっぷんばらし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # ターン内でランクを下げる（modify_statsを通すことでstat_lowered_this_turnが立つことを確認）
    battle.modify_stats(attacker, {"atk": -1}, source=attacker)
    assert attacker.stat_lowered_this_turn is True
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 8192


def test_うっぷんばらし_ランクが下がった後に上がっても威力2倍():
    """うっぷんばらし: 同ターン中に一度ランクが下がった後、別の能力が上がって
    差し引き下がっていない状態になっていても威力2倍になる（まけんき等を想定）。
    """
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["うっぷんばらし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.modify_stats(attacker, {"atk": -1}, source=attacker)
    battle.modify_stats(attacker, {"atk": +2}, source=attacker)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 8192


def test_うっぷんばらし_ランクが下がっていないとき通常威力():
    """うっぷんばらし: ランクが下がっていないとき威力補正なし。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["うっぷんばらし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_うらみつらみ_こうげき1段階低下が発動する():
    """うらみつらみ: 100%の確率で相手のこうげきを1段階下げる。

    追加効果は相手を瀕死にした場合は発動しないため、ダメージを固定して相手を生存させる。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["うらみつらみ"])],
        team1=[Pokemon("フーディン")],
        accuracy=100,
    )
    t.fix_damage(battle, 1)
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == -1


def test_エアカッター_急所ランクが1():
    """エアカッター: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("ファイヤー", move_names=["エアカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_エアカッター_急所ランクが1_乱数大で急所なし():
    """エアカッター: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("ファイヤー", move_names=["エアカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_エアスラッシュ_ひるみが発動する():
    """エアスラッシュ: 30%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ファイヤー", move_names=["エアスラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_エアロブラスト_急所ランクが1():
    """エアロブラスト: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("ルギア", move_names=["エアロブラスト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_エアロブラスト_急所ランクが1_乱数大で急所なし():
    """エアロブラスト: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("ルギア", move_names=["エアロブラスト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_エアロブラスト_相手にダメージを与える():
    """エアロブラスト: 追加効果なしの特殊ひこう技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ルギア", move_names=["エアロブラスト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_エコーボイス_初回使用時は威力40のまま():
    """エコーボイス: 初回使用時は基本威力40のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_エコーボイス_別のポケモンが使用しても連続使用として引き継がれる():
    """エコーボイス: 前のターンに使用したポケモンと異なるポケモンが使用しても、
    連続使用として威力が引き継がれる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        team1=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        accuracy=100,
    )
    t.run_move(battle, 0)
    battle.turn += 1
    t.run_move(battle, 1)
    assert battle.damage_calculator.final_power == 80


def test_エコーボイス_同じターン内で複数回使用されても威力上昇は1回分のみ():
    """エコーボイス: 同じターン内で自分・相手の両方が使用しても、
    どちらも同じ威力を参照し追加の上昇はしない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        team1=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        accuracy=100,
    )
    t.run_move(battle, 1)
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_エコーボイス_威力の上限は200():
    """エコーボイス: 連続使用を繰り返しても威力は200で頭打ちになる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    for _ in range(6):
        t.run_move(battle, 0)
        battle.turn += 1
    assert battle.damage_calculator.final_power == 200


def test_エコーボイス_次のターンも連続使用すると威力が80になる():
    """エコーボイス: 直前のターンから連続使用すると威力が40上昇する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エコーボイス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    battle.turn += 1
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_エコーボイス_間のターンに使用しないと威力が40に戻る():
    """エコーボイス: 使用が途切れると威力が基本値40にリセットされる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エコーボイス", "はたく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    battle.turn += 1
    t.run_move(battle, 0, move_idx=1)  # 別の技を使用（連続使用が途切れる）
    battle.turn += 1
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_えだづき_相手にダメージを与える():
    """えだづき: 追加効果なしの物理くさ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("オーロット", move_names=["えだづき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_エナジーボール_とくぼう1段階低下が発動しない():
    """エナジーボール: 追加効果不発時はとくぼうランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["エナジーボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == 0


def test_エナジーボール_とくぼう1段階低下が発動する():
    """エナジーボール: 10%の確率で相手のとくぼうを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["エナジーボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spd"] == -1


def test_エナジーボール_相手にダメージを与える():
    """エナジーボール: 特殊くさ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["エナジーボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_エレキネット_すばやさが下がる():
    """エレキネット: 100%の確率で相手のすばやさランクを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["エレキネット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spe"] == -1


def test_エレキネット_ちからずくで威力上昇しすばやさダウンは発動しない():
    """エレキネット: ちからずく使用時は威力が1.3倍になる代わりにすばやさダウンが発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="ちからずく", move_names=["エレキネット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert 5325 == battle.damage_calculator.power_modifier
    assert battle.actives[1].boosts["spe"] == 0


def test_エレキネット_相手にダメージを与える():
    """エレキネット: 特殊でんき技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["エレキネット"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_エレキボール_まひで実効素早さが半減すると威力が下がる():
    """エレキボール: まひにより攻撃側の実効素早さが半減すると威力が下がる。

    ジュカイン(S=140、まひ適用後実効S=70) vs ヤドン(S=35) → 比率2 → 威力80。
    まひなし同組み合わせ(実効S=140) → 比率4 → 威力150。
    """
    battle = t.start_battle(
        team0=[Pokemon("ジュカイン", move_names=["エレキボール"])],
        team1=[Pokemon("ヤドン")],
        accuracy=100,
    )
    t.apply_ailment(battle, 0, "まひ")
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_エレキボール_ものしりメガネの補正が乗る():
    """ピカチュウ対カビゴンの基礎威力80にものしりメガネの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", item_name="ものしりメガネ", move_names=["エレキボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 88


def test_エレキボール_比率0のとき威力40():
    """エレキボール: 攻撃者S // 防御者S が 0 のとき威力40。
    カビゴン(S=50) vs ピカチュウ(S=110) → 比率0 → 威力40。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレキボール"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_エレキボール_比率1のとき威力60():
    """エレキボール: 攻撃者S // 防御者S が 1 のとき威力60。
    ピカチュウ(S=110) vs ピカチュウ(S=110) → 比率1 → 威力60。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["エレキボール"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 60


def test_エレキボール_比率2のとき威力80():
    """エレキボール: 攻撃者S // 防御者S が 2 のとき威力80。
    ピカチュウ(S=110) vs カビゴン(S=50) → 比率2 → 威力80。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["エレキボール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_エレキボール_比率3のとき威力120():
    """エレキボール: 攻撃者S // 防御者S が 3 のとき威力120。
    ライコウ(S=135) vs ヤドン(S=35) → 比率3 → 威力120。
    """
    battle = t.start_battle(
        team0=[Pokemon("ライコウ", move_names=["エレキボール"])],
        team1=[Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 120


def test_エレキボール_比率4以上のとき威力150():
    """エレキボール: 攻撃者S // 防御者S が 4 以上のとき威力150。
    ジュカイン(S=140) vs ヤドン(S=35) → 比率4 → 威力150。
    """
    battle = t.start_battle(
        team0=[Pokemon("ジュカイン", move_names=["エレキボール"])],
        team1=[Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_エレクトロビーム_1ターン目にとくこうが上昇する():
    """エレクトロビーム: 1ターン目にとくこうが1段階上昇する（追加効果ではないため必ず発動）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]

    # 1ターン目: とくこう+1、ダメージなし
    t.run_move(battle, 0)
    assert attacker.boosts["spa"] == 1


def test_エレクトロビーム_2ターンで攻撃する():
    """エレクトロビーム: 1ターン目はダメージなしで揮発状態を付与し、2ターン目にダメージを与えて揮発状態を解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: 揮発状態付与のみ、ダメージなし
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert attacker.has_volatile("エレクトロビーム")

    # 2ターン目: ダメージあり、揮発状態解除
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not attacker.has_volatile("エレクトロビーム")


def test_エレクトロビーム_2ターン目の攻撃実行ターンにとくこうが重複上昇しない():
    """エレクトロビーム: とくこう上昇は1ターン目（充電ターン）のみで、2ターン目（攻撃実行ターン）
    には ON_MOVE_CHARGE が再度発火してもとくこうは重複して上昇しない
    （fuzz_log seed=231 で検出された不具合の回帰）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]

    # 1ターン目（充電ターン）: とくこう+1
    t.run_move(battle, 0)
    assert attacker.boosts["spa"] == 1

    # 2ターン目（攻撃実行ターン）: とくこうは上昇済みのまま変化しない
    t.run_move(battle, 0)
    assert attacker.boosts["spa"] == 1


def test_エレクトロビーム_2ターン目をコマンド経由で強制続行しても正しく発動する():
    """エレクトロビーム: 2ターン目の強制続行をコマンド解決経由
    （battle.get_available_commands→battle.step）で行った場合でも、
    正しくエレクトロビームが発動する（move_name未設定でわるあがきに
    フォールバックしていた不具合の回帰）。

    t.run_move() は Command 解決層を経由しないため、この不具合は検出できない。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレクトロビーム"])],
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
    assert attacker.has_volatile("エレクトロビーム")
    assert attacker.volatiles["エレクトロビーム"].move_name == "エレクトロビーム"

    # 2ターン目: 強制続行コマンドのみが選択可能になっているはず
    with battle.phase_context("action"):
        commands = battle.available_commands(player0)
    assert commands == [Command.FORCED]

    hp_before = defender.hp
    battle.step({player0: Command.FORCED, player1: Command.get_move_command(0)})
    # わるあがきにフォールバックしていれば反動でHPが減るが、エレクトロビームなら反動なし
    assert attacker.hp == attacker.max_hp
    assert defender.hp < hp_before
    assert not attacker.has_volatile("エレクトロビーム")


def test_エレクトロビーム_PPは1ターン目のみ消費され2ターン目は消費しない():
    """エレクトロビーム: 1ターン目にPPを1消費し、強制続行される2ターン目はPPを消費しない
    （2ターン合計でPP消費は1のみ）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレクトロビーム"])],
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


def test_エレクトロビーム_あめとパワフルハーブ両方所持時は天候優先で消費されない():
    """エレクトロビーム: あめによる溜めスキップがパワフルハーブの消費より優先される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="パワフルハーブ", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        weather=("あめ", 5),
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # あめによるスキップで1ターンで攻撃するが、パワフルハーブは消費されない
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert attacker.has_item()
    assert attacker.boosts["spa"] == 1


def test_エレクトロビーム_あめ時1ターンで攻撃してとくこうが上昇する():
    """エレクトロビーム+あめ: 天気があめのとき溜めをスキップして1ターンで攻撃する。とくこうも+1される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        weather=("あめ", 5),
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    move = attacker.moves[0]
    pp_before = move.pp

    # 1ターンで攻撃（あめによるスキップ）
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not attacker.has_volatile("エレクトロビーム")
    assert attacker.boosts["spa"] == 1
    # 溜めをスキップして単ターンで発動した場合もPP消費は1のみ
    assert move.pp == pp_before - 1


def test_エレクトロビーム_ばんのうがさ持ちはあめでも2ターンかかる():
    """エレクトロビーム: 使用者がばんのうがさを持つ場合、あめでも溜めをスキップしない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ばんのうがさ", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        weather=("あめ", 5),
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: ばんのうがさによりあめの恩恵を受けず、揮発状態を付与してダメージなし
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert attacker.has_volatile("エレクトロビーム")

    # 2ターン目: ダメージあり
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_エレクトロビーム_パワフルハーブ使用時1ターンで攻撃してとくこうが上昇する():
    """エレクトロビーム+パワフルハーブ: 1ターンで攻撃できる。とくこうも+1される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="パワフルハーブ", move_names=["エレクトロビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターンで攻撃（パワフルハーブ消費）
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not attacker.has_item()
    assert attacker.boosts["spa"] == 1


def test_おしゃべり_こんらんが発動する():
    """おしゃべり: 100%でこんらんを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("プリン", move_names=["おしゃべり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("こんらん")


def test_おどろかす_ひるみが発動する():
    """おどろかす: 30%でひるみを付与する。ゴーストタイプのため非ノーマル・非エスパーに有効。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["おどろかす"])],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_おはかまいり_味方ひんし0のとき威力50():
    """おはかまいり: 味方にひんしがいないとき基本威力50。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["おはかまいり"]), Pokemon("カビゴン")],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 50


def test_おはかまいり_味方ひんし1のとき威力100():
    """おはかまいり: 味方1体がひんしのとき威力100（50 × 2）。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["おはかまいり"]), Pokemon("カビゴン"), Pokemon("ピカチュウ")],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    player0 = battle.players[0]
    bench = battle.player_states[player0].bench
    bench[0].hp = 0  # カビゴンをひんし状態にする
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 100


def test_おはかまいり_味方ひんし2のとき威力150():
    """おはかまいり: 味方2体がひんしのとき威力150（50 × 3）。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["おはかまいり"]), Pokemon("カビゴン"), Pokemon("ピカチュウ")],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    player0 = battle.players[0]
    bench = battle.player_states[player0].bench
    bench[0].hp = 0  # カビゴンをひんし状態にする
    bench[1].hp = 0  # ピカチュウをひんし状態にする
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_おはかまいり_復活しても延べ回数で威力が決まる():
    """おはかまいり: ひんしの味方がいなくても、これまでにひんしになった回数だけ威力が上がる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["おはかまいり"]), Pokemon("カビゴン")],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    battle.set_fainted_count(battle.players[0], 2)
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_オーバードライブ_PPが12():
    """オーバードライブ: champions側のPP変換によりPPは12（本家Gen9基準は10）。"""
    battle = t.start_battle(
        team0=[Pokemon("ストリンダー(ハイ)", move_names=["オーバードライブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    assert attacker.moves[0].pp == 12


def test_オーバードライブ_相手にダメージを与える():
    """オーバードライブ: 追加効果なしの特殊でんき技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ストリンダー(ハイ)", move_names=["オーバードライブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_オーバーヒート_とくこう2段階低下が発動する():
    """オーバーヒート: 命中後、確定で自分の『とくこう』ランクが2段階下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["オーバーヒート"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spa"] == -2


def test_オーラウイング_素早さ1段階上昇が発動する():
    """オーラウイング: 命中時に使用者のSが1段階上昇する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["オーラウイング"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spe"] == 1


def test_オーラぐるま_すばやさ1段階上昇が発動する():
    """オーラぐるま: 命中時に使用者のSが1段階上昇する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("モルペコ(まんぷく)", move_names=["オーラぐるま"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spe"] == 1


def test_オーラぐるま_ちからずくで威力上昇しすばやさ上昇は発動しないがタイプ変更は発動する():
    """オーラぐるま: ちからずく使用時は威力が1.3倍になる代わりに、すばやさ上昇は発動しない。
    フォルムによるタイプ変更はちからずくの影響を受けず発動する。
    """
    battle = t.start_battle(
        team0=[Pokemon("モルペコ(まんぷく)", ability_name="ちからずく", move_names=["オーラぐるま"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.ability.is_hangry = True
    t.run_move(battle, 0)
    assert 5325 == battle.damage_calculator.power_modifier
    assert attacker.boosts["spe"] == 0
    assert battle.move_executor.move_type == "あく"


def test_オーラぐるま_はらぺこもようはあくタイプになる():
    """オーラぐるま: モルペコが『はらぺこもよう』のとき、あくタイプの技になる。"""
    battle = t.start_battle(
        team0=[Pokemon("モルペコ(まんぷく)", move_names=["オーラぐるま"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.ability.is_hangry = True
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "あく"


def test_オーラぐるま_まんぷくもようはでんきタイプになる():
    """オーラぐるま: モルペコが『まんぷくもよう』のとき、でんきタイプの技になる。"""
    battle = t.start_battle(
        team0=[Pokemon("モルペコ(まんぷく)", move_names=["オーラぐるま"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.move_executor.move_type == "でんき"


def test_オーロラビーム_こうげき1段階低下が発動しない():
    """オーロラビーム: 追加効果不発時は相手のこうげきランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ジュゴン", move_names=["オーロラビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == 0


def test_オーロラビーム_こうげき1段階低下が発動する():
    """オーロラビーム: 10%の確率で相手のこうげきランクを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ジュゴン", move_names=["オーロラビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == -1


def test_オーロラビーム_相手にダメージを与える():
    """オーロラビーム: こおりタイプの特殊技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ジュゴン", move_names=["オーロラビーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
