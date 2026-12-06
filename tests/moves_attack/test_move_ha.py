"""攻撃技ハンドラの単体テスト（は行）。"""

import pytest
from jpoke import Pokemon
from jpoke.data.move import MOVES
from jpoke.enums import Interrupt
from .. import test_utils as t


def test_どろぼう_ねんちゃく持ちから奪えない():
    """どろぼう: defenderがねんちゃく持ちのとき奪取が失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["どろぼう"])],
        team1=[Pokemon("カビゴン", ability_name="ねんちゃく", item_name="オボンのみ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert not attacker.has_item()
    assert defender.has_item("オボンのみ")


def test_どろぼう_攻撃者がアイテムを得て防御者がアイテムを失う():
    """どろぼう: 命中するとattackerが相手のアイテムを奪う。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["どろぼう"])],
        team1=[Pokemon("カビゴン", item_name="たべのこし")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert attacker.item.name == "たべのこし"
    assert not defender.has_item()
    # 奪われた道具は場に存在したまま相手に渡っているため、
    # リサイクル・しゅうかく・ものひろいの復元/拾得対象にならない
    assert defender.last_lost_item_name == ""


def test_どろぼう_攻撃者がアイテムを持っているとき失敗():
    """どろぼう: 攻撃者がすでにアイテムを持っている場合は奪取しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["どろぼう"], item_name="たべのこし")],
        team1=[Pokemon("カビゴン", item_name="オボンのみ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert attacker.item.name == "たべのこし"
    assert defender.item.name == "オボンのみ"


def test_どろぼう_攻撃者がねんちゃく持ちでも道具を奪える():
    """どろぼう: ねんちゃくは自分からの道具変更を防がないため、
    攻撃者自身がねんちゃく持ちでも通常どおり奪取できる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="ねんちゃく", move_names=["どろぼう"])],
        team1=[Pokemon("ピカチュウ", item_name="たべのこし")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert attacker.item.name == "たべのこし"
    assert not defender.has_item()


def test_どろぼう_防御者がアイテムを持っていないとき失敗():
    """どろぼう: 相手がアイテムを持っていない場合は奪取しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["どろぼう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)

    assert not attacker.has_item()


def test_ハイドロカノン_まもるで防がれた場合はリチャージ状態にならない():
    """ハイドロカノン: まもるで防がれた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロカノン"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_ハイドロカノン_交代するとリチャージ状態が解除される():
    """ハイドロカノン: リチャージ状態中に交代するとリチャージ揮発状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロカノン"]), Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")
    t.run_switch(battle, 0, 1)
    assert not attacker.has_volatile("リチャージ")


def test_ハイドロカノン_命中後にリチャージ状態が付与される():
    """ハイドロカノン: 命中後に使用者にリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロカノン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")


def test_ハイドロカノン_外れた場合はリチャージ状態にならない():
    """ハイドロカノン: 外れた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロカノン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_ハイドロカノン_次ターン行動不能になる():
    """ハイドロカノン: 次のターンはリチャージ状態により行動不能になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロカノン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    battle.step()
    assert attacker.has_volatile("リチャージ")
    defender_hp_after_t1 = defender.hp
    battle.step()
    assert not attacker.has_volatile("リチャージ")
    assert defender.hp == defender_hp_after_t1


def test_ハイドロカノン_相手をひんしにしてもリチャージ状態が付与される():
    """ハイドロカノン: 相手をひんしにした場合でもリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロカノン"])],
        team1=[Pokemon("ピッピ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.fix_damage(battle, defender.hp)
    t.run_move(battle, 0)
    assert not defender.alive
    assert attacker.has_volatile("リチャージ")


def test_ハイドロスチーム_こおり状態で使うと解凍されて攻撃できる():
    """ハイドロスチーム: こおり状態でも使用でき、使うと解凍される。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.apply_ailment(battle, 0, "こおり")
    assert attacker.ailment.name == "こおり"
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert not attacker.ailment.is_active
    assert battle.move_executor.move_success is True
    assert defender.hp < hp_before


def test_ハイドロスチーム_こおり状態の相手に当てると解凍する():
    """ハイドロスチーム: みずタイプだが、被弾した相手のこおりを解凍する。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.ailment_manager.apply(defender, "こおり")
    t.run_move(battle, 0)
    assert not defender.ailment.is_active


def test_ハイドロスチーム_にほんばれで威力1_5倍():
    """ハイドロスチーム: にほんばれ中は晴れ弱体化をキャンセルし、威力が1.5倍（6144）になる。

    フィールドハンドラが0.5倍（2048）を適用後、ハイドロスチームハンドラが3倍（12288）を
    乗算して最終的に 6144（1.5x）になる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"])],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_ハイドロスチーム_両者ばんのうがさのとき晴れでも補正なし():
    """ハイドロスチーム: 攻撃側・防御側の両方がばんのうがさを持つ場合、晴れ中でも補正は等倍（4096）。

    攻撃側のばんのうがさによりハイドロスチーム固有の1.5倍化は発動せず、
    防御側のばんのうがさにより通常のみず技の0.5倍弱体化も発動しないため、結果1.0倍になる。
    """
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"], item_name="ばんのうがさ")],
        team1=[Pokemon("カビゴン", item_name="ばんのうがさ")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_ハイドロスチーム_攻撃側ばんのうがさのとき晴れで0_5倍():
    """ハイドロスチーム: 攻撃側がばんのうがさを持つ場合、晴れでも1.5倍効果は発動しない。

    通常みず技と同様に晴れの0.5倍弱体化（2048）のみが適用される。
    """
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"], item_name="ばんのうがさ")],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 2048


def test_ハイドロスチーム_晴れなしのとき補正なし():
    """ハイドロスチーム: 晴れ天候なしのとき威力補正は等倍（4096）のまま。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_ハイドロスチーム_防御側ばんのうがさのとき晴れでも1_5倍():
    """ハイドロスチーム: 防御側がばんのうがさを持つ場合でも、晴れ中は1.5倍（6144）になる。

    フィールドハンドラの0.5倍は防御側ばんのうがさで無効になるが、
    ハイドロスチームハンドラは攻撃側の天候認識で発動し、直接1.5倍（6144）を適用する。
    """
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロスチーム"])],
        team1=[Pokemon("カビゴン", item_name="ばんのうがさ")],
        weather=("はれ", 5),
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_ハイドロポンプ_相手にダメージを与える():
    """ハイドロポンプ: 追加効果なしの特殊みず技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ハイドロポンプ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ハイパードリル_まもる中の相手にダメージが入る():
    """ハイパードリル: unprotectableフラグを持つため、まもる状態の相手にもダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ハイパードリル"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ハイパーボイス_みがわりを貫通して本体にダメージを与える():
    """ハイパーボイス: soundラベルを持つため、みがわり状態の相手の本体にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ニンフィア", move_names=["ハイパーボイス"])],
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


def test_ハイパーボイス_相手にダメージを与える():
    """ハイパーボイス: 追加効果なしの特殊ノーマル技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ニンフィア", move_names=["ハイパーボイス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_はいよるいちげき_secondary_effectフラグを持つ():
    """はいよるいちげき: ちからずくとの相互作用のためsecondary_effectフラグを持つこと。"""
    move_data = MOVES["はいよるいちげき"]
    assert "secondary_effect" in move_data.flags


def test_はいよるいちげき_とくこう1段階低下が発動する():
    """はいよるいちげき: 100%の確率で相手のとくこうを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("メガヤンマ", move_names=["はいよるいちげき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spa"] == -1


def test_はかいこうせん_まもるで防がれた場合はリチャージ状態にならない():
    """はかいこうせん: まもるで防がれた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はかいこうせん"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_はかいこうせん_交代するとリチャージ状態が解除される():
    """はかいこうせん: リチャージ状態中に交代するとリチャージ揮発状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はかいこうせん"]), Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")
    t.run_switch(battle, 0, 1)
    assert not attacker.has_volatile("リチャージ")


def test_はかいこうせん_命中後にリチャージ状態が付与される():
    """はかいこうせん: 命中後に使用者にリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はかいこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")


def test_はかいこうせん_外れた場合はリチャージ状態にならない():
    """はかいこうせん: 外れた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はかいこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_はかいこうせん_次ターン行動不能になる():
    """はかいこうせん: 次のターンはリチャージ状態により行動不能になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はかいこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    battle.step()
    assert attacker.has_volatile("リチャージ")
    defender_hp_after_t1 = defender.hp
    battle.step()
    assert not attacker.has_volatile("リチャージ")
    assert defender.hp == defender_hp_after_t1


def test_はかいこうせん_相手をひんしにしてもリチャージ状態が付与される():
    """はかいこうせん: 相手をひんしにした場合でもリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はかいこうせん"])],
        team1=[Pokemon("ピッピ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.fix_damage(battle, defender.hp)
    t.run_move(battle, 0)
    assert not defender.alive
    assert attacker.has_volatile("リチャージ")


def test_はがねのつばさ_命中率は100():
    """はがねのつばさ: 命中率は100（チャンピオンズで90から変更）。"""
    assert MOVES["はがねのつばさ"].accuracy == 100


def test_はがねのつばさ_防御1段階上昇が発動する():
    """はがねのつばさ: 確率10%で使用者のBが1段階上昇する。"""
    battle = t.start_battle(
        team0=[Pokemon("スコルピ", move_names=["はがねのつばさ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == 1


def test_はきだす_おやこあいで2ヒットしてもランク低下は1回のみ():
    """はきだす: おやこあいで2ヒット化しても、ぼうぎょ・とくぼうのランク低下は1回のみ発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="おやこあい", move_names=["はきだす"])],
        team1=[Pokemon("カビゴン")],
        volatile0={"たくわえる": 2},
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # たくわえカウント2相当のランクを事前に設定
    attacker.boosts["def"] = 2
    attacker.boosts["spd"] = 2
    t.run_move(battle, 0)

    # 2ヒットしてもクラッシュせず、ランク低下は1回分のみ
    assert defender.hits_taken == 2
    assert not attacker.has_volatile("たくわえる")
    assert attacker.boosts["def"] == 0
    assert attacker.boosts["spd"] == 0


def test_はきだす_カウント0で失敗する():
    """はきだす: たくわえていない（カウント0）なら失敗する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はきだす"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)

    assert defender.hp == hp_before


def test_はきだす_ゴーストタイプに無効でもランクが低下する():
    """はきだす: 効果がないゴーストタイプに使用した場合でも、
    たくわえるで上がった分のぼうぎょ・とくぼうランクは低下する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はきだす"])],
        team1=[Pokemon("ムウマ")],
        volatile0={"たくわえる": 2},
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    attacker.boosts["def"] = 2
    attacker.boosts["spd"] = 2
    t.run_move(battle, 0)

    assert defender.hp == hp_before
    assert not attacker.has_volatile("たくわえる")
    assert attacker.boosts["def"] == 0
    assert attacker.boosts["spd"] == 0


@pytest.mark.parametrize("count", [1, 2, 3])
def test_はきだす_各カウントでダメージを与える(count):
    """はきだす: たくわえカウント1~3のいずれでも相手にダメージを与える（威力100~300）"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はきだす"])],
        team1=[Pokemon("カビゴン")],
        volatile0={"たくわえる": count},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)

    assert defender.hp < hp_before


def test_はきだす_命中後にたくわえる状態が消えランクが元に戻る():
    """はきだす: 命中後にたくわえる揮発状態が解除され、たくわえた回数分だけぼうぎょとくぼうが下がる"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はきだす"])],
        team1=[Pokemon("カビゴン")],
        volatile0={"たくわえる": 2},
        accuracy=100,
    )
    attacker = battle.actives[0]
    # たくわえカウント2相当のランクを事前に設定
    attacker.boosts["def"] = 2
    attacker.boosts["spd"] = 2
    t.run_move(battle, 0)

    assert not attacker.has_volatile("たくわえる")
    assert attacker.boosts["def"] == 0
    assert attacker.boosts["spd"] == 0


def test_はきだす_外れてもランクが低下する():
    """はきだす: 技を外した場合でも、たくわえるで上がった分のランクは低下する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はきだす"])],
        team1=[Pokemon("カビゴン")],
        volatile0={"たくわえる": 2},
        accuracy=0,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    attacker.boosts["def"] = 2
    attacker.boosts["spd"] = 2
    t.run_move(battle, 0)

    assert defender.hp == hp_before
    assert not attacker.has_volatile("たくわえる")
    assert attacker.boosts["def"] == 0
    assert attacker.boosts["spd"] == 0


def test_ハサミギロチン_ゴーストタイプに無効():
    """ハサミギロチン: ノーマルタイプ技のため、タイプ相性によりゴーストタイプの相手には無効。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ハサミギロチン"])],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.hp == defender.max_hp


def test_ハサミギロチン_タイプ分類命中率PPが仕様通り():
    """ハサミギロチン: ノーマルタイプの物理接触の一撃必殺技で、威力なし・命中30・PP8を持つ。"""
    move_data = MOVES["ハサミギロチン"]
    assert move_data.type == "ノーマル"
    assert move_data.category == "physical"
    assert move_data.power is None
    assert move_data.accuracy == 30
    assert move_data.pp == 8
    assert "ohko" in move_data.flags
    assert "contact" in move_data.flags


def test_ハサミギロチン_命中時は相手を一撃で倒す():
    """ハサミギロチン: 一撃必殺技であり、命中すると相手のHPを問わず即座にひんしにする。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ハサミギロチン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.hp == 0


def test_はさむ_相手にダメージを与える():
    """はさむ: 追加効果なしの物理ノーマル技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["はさむ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_はたきおとす_オーガポンのめんは奪えず威力補正もない():
    """はたきおとす: オーガポンが持つめんは奪えず、威力補正もかからない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("オーガポン(いしずえ)", item_name="いしずえのめん")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096
    assert defender.has_item("いしずえのめん")


def test_はたきおとす_ねんちゃく持ちは奪えないが威力補正はかかる():
    """はたきおとす: ねんちゃく持ちの相手からは道具を奪えないが、
    相手が道具を持っているため威力は1.5倍になる（第六世代以降の仕様）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("マタドガス", ability_name="ねんちゃく", item_name="たべのこし")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144
    assert defender.has_item("たべのこし")


def test_はたきおとす_メガストーンは奪えず威力補正もない():
    """はたきおとす: 対応する種族が持つメガストーンは奪えず、威力補正もかからない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("ガルーラ", item_name="ガルーラナイト")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096
    assert defender.has_item("ガルーラナイト")


def test_はたきおとす_奪えない専用道具は威力補正なし():
    """はたきおとす: だいこんごうだま等の奪えない専用道具を持つ相手には威力補正がかからず、
    アイテムも失われない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("ディアルガ", item_name="だいこんごうだま")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096
    assert defender.has_item("だいこんごうだま")


def test_はたきおとす_相手のアイテムがないとき威力補正なし():
    """はたきおとす: 相手がアイテムを持っていない場合は威力1倍のまま。"""
    battle_no_item = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle_with_item = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("カビゴン", item_name="たべのこし")],
        accuracy=100,
    )
    # 急所判定のブレで威力差（1.3倍）が逆転しないよう、両バトルとも急所なしに固定する
    t.fix_random(battle_no_item, 0.9)
    t.fix_random(battle_with_item, 0.9)
    defender_no = battle_no_item.actives[1]
    defender_with = battle_with_item.actives[1]

    t.run_move(battle_no_item, 0)
    t.run_move(battle_with_item, 0)

    # アイテムあり版のほうがダメージが大きい
    assert defender_with.hp < defender_no.hp


def test_はたきおとす_相手のアイテムを失わせる():
    """はたきおとす: 命中すると相手のアイテムを失わせる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はたきおとす"])],
        team1=[Pokemon("カビゴン", item_name="たべのこし")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert not defender.has_item()


def test_はたく_相手にダメージを与える():
    """はたく: 追加効果なしの物理ノーマル技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["はたく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_はっけい_まひが発動する():
    """はっけい: 30%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["はっけい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_はっぱカッター_急所ランクが1():
    """はっぱカッター: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["はっぱカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_はっぱカッター_急所ランクが1_乱数大で急所なし():
    """はっぱカッター: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["はっぱカッター"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_はどうだん_かくとうタイプの特殊技としてダメージを与える():
    """はどうだん: かくとうタイプの特殊技として通常通りダメージを与える。追加効果なし。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["はどうだん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    move = MOVES["はどうだん"]
    assert move.type == "かくとう"
    assert move.category == "special"
    assert move.power == 80
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_はどうだん_相手の回避率が高くても必ず命中する():
    """はどうだん: 自分の命中率、相手の回避率に関係なく必ず命中する。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["はどうだん"])],
        team1=[Pokemon("カビゴン")],
    )
    defender = battle.actives[1]
    battle.modify_stats(defender, {"evasion": 6}, source=defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_はなびらのまい_カウント終了後にこんらんが付与される():
    """はなびらのまい: カウントが0になった後にこんらん状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("フラージェス", move_names=["はなびらのまい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.volatile_manager.apply(attacker, "あばれる", count=1, source=attacker, move_name="はなびらのまい")
    t.run_move(battle, 0)
    assert not attacker.has_volatile("あばれる")
    assert attacker.has_volatile("こんらん")


def test_はなびらのまい_初回命中時にあばれる揮発状態が付与される():
    """はなびらのまい: 初回命中時にあばれる揮発状態（強制行動）が付与される。特殊くさ接触ダンス技。"""
    battle = t.start_battle(
        team0=[Pokemon("フラージェス", move_names=["はなびらのまい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("あばれる")


def test_はなふぶき_相手にダメージを与える():
    """はなふぶき: 追加効果なしの物理くさ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["はなふぶき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_はめつのねがい_2ターン後に相手にダメージが入る():
    """はめつのねがい: 使用ターンを含めず2ターン後（使用ターンをTurn1とするとTurn3）の
    ターン終了時に相手へダメージが発生する。count: 3 → 2 → 1 → 0 で発動するため、
    使用ターン・1ターン後の終了時点ではまだダメージが入らないことも確認する
    （1ターン早く着弾する不具合の回帰確認）。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["はめつのねがい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    t.end_turn(battle)  # count: 3 → 2、まだダメージなし
    assert defender.hp == hp_before
    t.end_turn(battle)  # count: 2 → 1、まだダメージなし（早期発動していないことを確認）
    assert defender.hp == hp_before
    t.end_turn(battle)  # count: 1 → 0 → フィールド解除 → ダメージ発生
    assert defender.hp < hp_before


def test_はめつのねがい_2回連続使用で失敗する():
    """はめつのねがい: 相手陣にすでにフィールドが存在する場合は失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["はめつのねがい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)  # 1回目: 成功してフィールド設置
    t.run_move(battle, 0)  # 2回目: フィールド存在により失敗
    assert battle.move_executor.move_success is False


def test_はめつのねがい_こだわりメガネ持ちが使用すると同ターンでロックされる():
    """はめつのねがい: フィールド設置に成功した使用ターン中に ON_MOVE_END が発火せず
    こだわり系アイテムのロックがかからない不具合の回帰確認。

    フィールド設置成功分岐は Event.ON_MOVE_CHARGE で stop_event=True を返して
    move_executor._execute_move を早期returnさせるため、明示的に ON_MOVE_END を
    発火しないとこだわりロックがかからなかった。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", item_name="こだわりメガネ", move_names=["はめつのねがい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("こだわり")
    assert attacker.volatiles["こだわり"].move_name == "はめつのねがい"


def test_はめつのねがい_ごりむちゅう持ちが使用すると同ターンでロックされる():
    """はめつのねがい: こだわり系アイテムと同様、Event.ON_MOVE_ENDでロックする
    ごりむちゅう特性についても使用ターン中にロックがかかることを確認する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="ごりむちゅう", move_names=["はめつのねがい"])],
        team1=[Pokemon("フーディン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("ごりむちゅう")
    assert attacker.volatiles["ごりむちゅう"].move_name == "はめつのねがい"


def test_はめつのねがい_使用ターンには攻撃が発動しない():
    """はめつのねがい: 使用ターンには即時攻撃が発動せず、相手にダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["はめつのねがい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_はめつのねがい_相手陣にフィールドが設置される():
    """はめつのねがい: 使用後に相手陣営に「はめつのねがい」サイドフィールドが設置される。"""
    battle = t.start_battle(
        team0=[Pokemon("ジバコイル", move_names=["はめつのねがい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    foe_side = battle.get_side(battle.actives[1])
    t.run_move(battle, 0)
    assert foe_side.get("はめつのねがい").is_active


def test_はめつのひかり_使用後に攻撃者が反動ダメージを受ける():
    """はめつのひかり: 与えたダメージの1/2を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["はめつのひかり"])],
        team1=[Pokemon("フーディン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_はめつのひかり_反動ダメージが与ダメの2分の1になる():
    """はめつのひかり: 反動量は max(1, int(与ダメ * 1/2)) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["はめつのひかり"])],
        team1=[Pokemon("フーディン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, int(100 * 1/2)) = 50
    assert attacker.hp == hp_before - 50


def test_はやてがえし_はやてのつばさが発動しない場合は失敗する():
    """はやてがえし: 相手がはやてのつばさを持っていてもHPが満タンでなければ優先度が上がらず失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はやてがえし"])],
        team1=[Pokemon("ピジョット", ability_name="はやてのつばさ", move_names=["つつく"])],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.modify_hp(defender, v=-1)
    before_foe_hp = defender.hp

    battle.step()

    assert battle.actives[1].hp == before_foe_hp


def test_はやてがえし_はやてのつばさによる優先度上昇技にも成功する():
    """はやてがえし: 特性はやてのつばさによりひこう技の優先度が+1になった場合でも成功する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はやてがえし"])],
        team1=[Pokemon("ピジョット", ability_name="はやてのつばさ", move_names=["つつく"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp

    battle.step()

    assert battle.actives[1].hp < defender_hp_before


def test_はやてがえし_ひるみが発動する():
    """はやてがえし: 命中時に100%でひるみを付与し、相手は行動できない。

    ひるみは付与された同ターンに消費されるため、step 後は既に解除されている。
    ひるみにより相手（でんこうせっか）は行動できず、こちらはダメージを受けないことで検証する。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はやてがえし"])],
        team1=[Pokemon("ピカチュウ", move_names=["でんこうせっか"])],
    )
    attacker_hp_before = battle.actives[0].max_hp
    battle.step()
    # ひるみにより相手（でんこうせっか）は行動できず、こちらはダメージを受けない
    assert battle.actives[0].hp == attacker_hp_before


def test_はやてがえし_先制変化技には失敗():
    """はやてがえし: 先制変化技（まもる）には失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はやてがえし"])],
        team1=[Pokemon("ピカチュウ", move_names=["まもる"])],
    )
    before_foe_hp = battle.actives[1].hp

    battle.step()

    assert battle.actives[1].hp == before_foe_hp


def test_はやてがえし_先制攻撃技に成功():
    """はやてがえし: 相手が先制攻撃技を選んだ時のみ成功し、ひるませる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はやてがえし"])],
        team1=[Pokemon("ピカチュウ", move_names=["でんこうせっか"])],
    )
    battle.step()
    assert battle.actives[0].hp == battle.actives[0].max_hp
    assert battle.actives[1].hp < battle.actives[1].max_hp


def test_はやてがえし_通常攻撃技には失敗():
    """はやてがえし: 優先度0の攻撃技を選んだ相手には失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["はやてがえし"])],
        team1=[Pokemon("ピカチュウ", move_names=["みずでっぽう"])],
    )
    before_foe_hp = battle.actives[1].hp
    before_ally_hp = battle.actives[0].hp

    battle.step()

    assert battle.actives[1].hp == before_foe_hp
    assert battle.actives[0].hp < before_ally_hp


def test_はるのあらし_secondary_effectフラグを持つ():
    """はるのあらし: ちからずく等との相互作用のためsecondary_effectフラグを持つこと。"""
    move_data = MOVES["はるのあらし"]
    assert "wind" in move_data.flags
    assert "secondary_effect" in move_data.flags


def test_はるのあらし_こうげき1段階低下が発動する():
    """はるのあらし: 30%の確率で相手のこうげきランクを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ラブトロス(けしん)", move_names=["はるのあらし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == -1


def test_はるのあらし_相手にダメージを与える():
    """はるのあらし: 特殊フェアリー技として相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ラブトロス(けしん)", move_names=["はるのあらし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ハードプラント_まもるで防がれた場合はリチャージ状態にならない():
    """ハードプラント: まもるで防がれた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["ハードプラント"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_ハードプラント_交代するとリチャージ状態が解除される():
    """ハードプラント: リチャージ状態中に交代するとリチャージ揮発状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["ハードプラント"]), Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")
    t.run_switch(battle, 0, 1)
    assert not attacker.has_volatile("リチャージ")


def test_ハードプラント_命中後にリチャージ状態が付与される():
    """ハードプラント: 命中後に使用者にリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["ハードプラント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")


def test_ハードプラント_外れた場合はリチャージ状態にならない():
    """ハードプラント: 外れた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["ハードプラント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_ハードプラント_次ターン行動不能になる():
    """ハードプラント: 次のターンはリチャージ状態により行動不能になる。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["ハードプラント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    battle.step()
    assert attacker.has_volatile("リチャージ")
    defender_hp_after_t1 = defender.hp
    battle.step()
    assert not attacker.has_volatile("リチャージ")
    assert defender.hp == defender_hp_after_t1


def test_ハードプラント_相手をひんしにしてもリチャージ状態が付与される():
    """ハードプラント: 相手をひんしにした場合でもリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["ハードプラント"])],
        team1=[Pokemon("ピッピ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.fix_damage(battle, defender.hp)
    t.run_move(battle, 0)
    assert not defender.alive
    assert attacker.has_volatile("リチャージ")


def test_ハードプレス_ちからのハチマキの補正が乗る():
    """HP満タンの相手に対する基礎威力100にちからのハチマキの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ちからのハチマキ", move_names=["ハードプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 110


def test_ハードプレス_相手HP1のとき威力1():
    """ハードプレス: 相手のHPが1のとき威力は最低1（max(1, floor(100*1/max_hp))）。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["ハードプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = 1
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 1


def test_ハードプレス_相手HP半分のとき威力約49():
    """ハードプレス: 相手のHPが半分のとき威力が約49になる。
    カビゴン max_hp=235, hp=117 → floor(100 * 117 / 235) = 49。
    """
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["ハードプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = defender.max_hp // 2
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 49


def test_ハードプレス_相手HP満タンのとき威力100():
    """ハードプレス: 相手のHPが満タンのとき威力100。
    floor(100 * max_hp / max_hp) = 100。
    """
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["ハードプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    defender.hp = defender.max_hp  # 満タン
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 100


def test_ばかぢから_自分のこうげきとぼうぎょが下がる():
    """ばかぢから: 命中後、自分の『こうげき』『ぼうぎょ』ランクが1段階ずつ下がる（確定効果）。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ばかぢから"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["atk"] == -1
    assert attacker.boosts["def"] == -1


def test_ばくおんぱ_みがわりを貫通して本体にダメージを与える():
    """ばくおんぱ: soundラベルを持つため、みがわり状態の相手の本体にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ばくおんぱ"])],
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


def test_ばくおんぱ_相手にダメージを与える():
    """ばくおんぱ: 追加効果なしの特殊ノーマル技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ばくおんぱ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ばくれつパンチ_こんらんが発動する():
    """ばくれつパンチ: 100%でこんらんを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ばくれつパンチ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    # ダメージロールの上振れでカビゴンが瀕死になるとこんらんの付与判定ができなくなるため、
    # ダメージを安全な値に固定する
    t.fix_damage(battle, 50)
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("こんらん")


def test_バブルこうせん_すばやさ1段階低下が発動しない():
    """バブルこうせん: 追加効果不発時は相手のすばやさランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ジュゴン", move_names=["バブルこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spe"] == 0


def test_バブルこうせん_すばやさ1段階低下が発動する():
    """バブルこうせん: 10%の確率で相手のすばやさランクを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ジュゴン", move_names=["バブルこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spe"] == -1


def test_バブルこうせん_相手にダメージを与える():
    """バブルこうせん: みずタイプの特殊技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ジュゴン", move_names=["バブルこうせん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_バリアーラッシュ_Champions基準の威力とPPを持つ():
    """バリアーラッシュ: Champions基準で威力90・PP12（.internal/champions/move_list.txt参照）。"""
    move_data = MOVES["バリアーラッシュ"]
    assert move_data.power == 90
    assert move_data.pp == 12


def test_バリアーラッシュ_secondary_effectフラグを持つ():
    """バリアーラッシュ: ちからずくとの相互作用のためsecondary_effectフラグを持つこと。"""
    move_data = MOVES["バリアーラッシュ"]
    assert "secondary_effect" in move_data.flags


def test_バリアーラッシュ_相手にダメージを与える():
    """バリアーラッシュ: 直接攻撃のエスパー物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["バリアーラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_バリアーラッシュ_防御1段階上昇が発動する():
    """バリアーラッシュ: 命中時に使用者のBが1段階上昇する（確率100%）。相手のランクは変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["バリアーラッシュ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == 1
    assert defender.boosts["def"] == 0


def test_バレットパンチ_タイプ威力命中PP優先度が仕様通り():
    """バレットパンチ: はがねタイプの物理接触技で、威力40・命中100・PP20・優先度+1を持つ。"""
    move_data = MOVES["バレットパンチ"]
    assert move_data.type == "はがね"
    assert move_data.category == "physical"
    assert move_data.power == 40
    assert move_data.accuracy == 100
    assert move_data.pp == 20
    assert move_data.priority == 1
    assert "contact" in move_data.flags
    assert "punch" in move_data.flags


def test_バレットパンチ_優先度がプラス1のためすばやさが高い相手より先制する():
    """バレットパンチ: 優先度+1のため、すばやさが高い相手より先に行動する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["バレットパンチ"])],
        team1=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
    )
    order = t.get_action_order(battle)
    assert order[0] == battle.actives[0]


def test_バレットパンチ_相手にダメージを与える():
    """バレットパンチ: 優先度+1の先制物理技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["バレットパンチ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_バークアウト_ちからずくで威力上昇しとくこう低下は発動しない():
    """バークアウト: ちからずく使用時は威力が1.3倍になる代わりに、とくこう低下が発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ゾロアーク", ability_name="ちからずく", move_names=["バークアウト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert 5325 == battle.damage_calculator.power_modifier
    assert battle.actives[1].boosts["spa"] == 0


def test_バークアウト_とくこう1段階低下が発動する():
    """バークアウト: 100%の確率で相手のとくこうを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゾロアーク", move_names=["バークアウト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["spa"] == -1


def test_バークアウト_みがわりを貫通して本体にダメージを与える():
    """バークアウト: soundフラグを持つため、みがわり状態の相手の本体にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ゾロアーク", move_names=["バークアウト"])],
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


def test_バーンアクセル_やけどが発動する():
    """バーンアクセル: 30%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["バーンアクセル"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_パラボラチャージ_使用後に攻撃者のHPが回復する():
    """パラボラチャージ: 与えたダメージの半分だけ攻撃者のHPを回復する（heal_ratio=0.5）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["パラボラチャージ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = 1
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp > hp_before


def test_パワフルエッジ_きれあじで威力1_5倍():
    """パワフルエッジ: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="きれあじ", move_names=["パワフルエッジ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_パワフルエッジ_まもる中の相手にダメージが入る():
    """パワフルエッジ: unprotectableフラグを持つため、まもる状態の相手にもダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["パワフルエッジ"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_パワフルエッジ_まもる状態が解除されない():
    """パワフルエッジ: まもる状態を無視してダメージを与えるが、まもる揮発状態は解除しない。

    フェイントはまもる揮発状態を解除するが、パワフルエッジは解除しない。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["パワフルエッジ"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("まもる")


def test_パワーウィップ_相手にダメージを与える():
    """パワーウィップ: 追加効果なしの物理くさ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("フシギバナ", move_names=["パワーウィップ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_パワージェム_相手にダメージを与える():
    """パワージェム: 追加効果なしの特殊いわ技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("イワーク", move_names=["パワージェム"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ひけんちえなみ_きれあじで威力1_5倍():
    """ひけん・ちえなみ: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", ability_name="きれあじ", move_names=["ひけん・ちえなみ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_ひけんちえなみ_ちからずくで威力上昇しまきびしは設置されない():
    """ひけん・ちえなみ: ちからずく使用時は威力が1.3倍になる代わりにまきびしが設置されない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="ちからずく", move_names=["ひけん・ちえなみ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    side = battle.get_side(battle.actives[1])
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 5325
    assert not side.fields["まきびし"].is_active


def test_ひけんちえなみ_まきびし3層のとき設置されず攻撃は成功する():
    """ひけん・ちえなみ: まきびしが3層でも攻撃は成功し、設置数は増えない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ひけん・ちえなみ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        side1={"まきびし": 3},
    )
    defender = battle.actives[1]
    side = battle.get_side(defender)
    hp_before = defender.hp
    t.run_move(battle, 0)
    # 攻撃は成功してダメージを与える
    assert defender.hp < hp_before
    # まきびしは3層のまま
    assert side.fields["まきびし"].count == 3


def test_ひけんちえなみ_命中後まきびしが1層設置される():
    """ひけん・ちえなみ: 命中すると相手陣営にまきびしが1層設置される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ひけん・ちえなみ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    side = battle.get_side(battle.actives[1])
    t.run_move(battle, 0)
    assert side.fields["まきびし"].is_active
    assert side.fields["まきびし"].count == 1


def test_ひっかく_相手にダメージを与える():
    """ひっかく: 通常攻撃技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ひっかく"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ひっかく_追加効果が発生しない():
    """ひっかく: 追加効果なしのため、状態異常や能力ランク変化が発生しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ひっかく"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.ailment.name == ""
    assert defender.boosts == {stat: 0 for stat in defender.boosts}


def test_ひのこ_こおり状態の相手に当てると解凍する():
    """ひのこ: ほのおタイプの攻撃技のため、被弾した相手のこおりを解凍する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ひのこ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    battle.ailment_manager.apply(defender, "こおり")
    t.run_move(battle, 0)
    assert not defender.ailment.is_active


def test_ひのこ_やけどが発動する():
    """ひのこ: 10%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ひのこ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ひゃっきやこう_やけどが発動する():
    """ひゃっきやこう: 30%でやけどを付与する。

    防御側はバンギラス（高耐久）にする。防御側がフーディン等の低耐久だと、まれに発生する
    急所判定でその一撃により瀕死になり、やけどが付与されず flaky になるため。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ひゃっきやこう"])],
        team1=[Pokemon("バンギラス")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ひゃっきやこう_状態異常のとき威力2倍():
    """ひゃっきやこう: 相手が状態異常のとき威力が2倍になる。
    ゴースト技はノーマルに無効のため、エスパータイプのフーディンを使用する。
    """
    battle_normal = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ひゃっきやこう"])],
        team1=[Pokemon("フーディン")],
        accuracy=100,
    )
    battle_ailment = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ひゃっきやこう"])],
        team1=[Pokemon("フーディン")],
        accuracy=100,
    )
    battle_ailment.ailment_manager.apply(battle_ailment.actives[1], "まひ")
    t.run_move(battle_normal, 0)
    t.run_move(battle_ailment, 0)
    assert battle_normal.damage_calculator.final_power == 65
    assert battle_ailment.damage_calculator.final_power == 130


def test_ひやみず_secondary_effectフラグを持つ():
    """ひやみず: ちからずくとの相互作用のためsecondary_effectフラグを持つこと。"""
    move_data = MOVES["ひやみず"]
    assert "secondary_effect" in move_data.flags


def test_ひやみず_こうげき1段階低下が発動する():
    """ひやみず: 100%の確率で相手のこうげきを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("カメックス", move_names=["ひやみず"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["atk"] == -1


def test_ひょうざんおろし_ひるみが発動する():
    """ひょうざんおろし: 30%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["ひょうざんおろし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_ひょうざんおろし_威力は120():
    """ひょうざんおろし: 威力はChampions準拠の120（SVまでは100）。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["ひょうざんおろし"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 120


def test_ヒートスタンプ_ちいさくなる中は体重比の威力が2倍():
    """ヒートスタンプ: 体重比で決まる基礎威力120にちいさくなるの2倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("マリルリ")],
        accuracy=100,
        volatile1={"ちいさくなる": 1},
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 240


def test_ヒートスタンプ_ちからのハチマキの補正が乗る():
    """カビゴン対ピカチュウの基礎威力120にちからのハチマキの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ちからのハチマキ", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 132


def test_ヒートスタンプ_体重比2以上3未満のとき威力60():
    """ヒートスタンプ: 自分/相手の体重比が2以上3未満のとき威力60。
    バクフーン(79.5kg) vs マリルリ(28.5kg) → 比率2.79 → 威力60。
    """
    battle = t.start_battle(
        team0=[Pokemon("バクフーン", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("マリルリ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 60


def test_ヒートスタンプ_体重比2未満のとき威力40():
    """ヒートスタンプ: 自分/相手の体重比が2未満のとき威力40。
    ヤドン(36kg) vs マリルリ(28.5kg) → 比率1.26 → 威力40。
    """
    battle = t.start_battle(
        team0=[Pokemon("ヤドン", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("マリルリ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_ヒートスタンプ_体重比3以上4未満のとき威力80():
    """ヒートスタンプ: 自分/相手の体重比が3以上4未満のとき威力80。
    ゴリランダー(90kg) vs マリルリ(28.5kg) → 比率3.16 → 威力80。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゴリランダー", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("マリルリ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_ヒートスタンプ_体重比4以上5未満のとき威力100():
    """ヒートスタンプ: 自分/相手の体重比が4以上5未満のとき威力100。
    ゴリランダー(90kg) vs コダック(19.6kg) → 比率4.59 → 威力100。
    """
    battle = t.start_battle(
        team0=[Pokemon("ゴリランダー", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("コダック")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 100


def test_ヒートスタンプ_体重比5以上のとき威力120():
    """ヒートスタンプ: 自分/相手の体重比が5以上のとき威力120。
    カビゴン(460kg) vs ピカチュウ(6kg) → 比率76.7 → 威力120。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ヒートスタンプ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 120


def test_びりびりちくちく_ひるみが発動する():
    """びりびりちくちく: 30%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["びりびりちくちく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_ふいうち_後攻時に相手が行動済みで失敗():
    """ふいうち: 相手がすでに行動済み（後攻）の場合は失敗する。

    ゲンガー（素早さ130）がでんこうせっか（優先度+1）を使い、
    ピカチュウ（素早さ110）がふいうち（優先度+1）を使う場合、
    同優先度でゲンガーが先行するため、ゲンガー行動後にふいうちを使うと失敗する。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ふいうち"])],
        team1=[Pokemon("ゲンガー", move_names=["でんこうせっか"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    # ふいうちが失敗するためゲンガーにダメージはない
    assert battle.actives[1].hp == defender_hp_before


def test_ふいうち_相手がねむり状態で攻撃技選択時に成功():
    """ふいうち: 相手がねむり状態でも攻撃技を選択していれば成功する。

    ねむり状態では攻撃技が実行されない場合があるが、
    コマンドが残っていれば攻撃技選択と判定されふいうちは成功する。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ふいうち"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        ailment1=("ねむり", 3),
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    assert battle.actives[1].hp < defender_hp_before


def test_ふいうち_相手が変化技選択時に失敗():
    """ふいうち: 相手が変化技を選択したターンは失敗してダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ふいうち"])],
        team1=[Pokemon("カビゴン", move_names=["なきごえ"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    assert battle.actives[1].hp == defender_hp_before


def test_ふいうち_相手が攻撃技選択時に成功():
    """ふいうち: 相手が攻撃技を選択したターンはダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ふいうち"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender_hp_before = battle.actives[1].hp
    battle.step()
    assert battle.actives[1].hp < defender_hp_before


def test_フェイタルクロー_きれあじで威力1_5倍():
    """フェイタルクロー: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", ability_name="きれあじ", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_フェイタルクロー_乱数によりどくが付与される():
    """フェイタルクロー: 乱数r < 1/3のとき(r=0.1)どくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.fix_random(battle, 0.1)  # 0.1 < 1/3 → どく
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_フェイタルクロー_乱数によりねむりが付与される():
    """フェイタルクロー: 乱数2/3 <= r < 1.0のとき(r=0.7)ねむりを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.fix_random(battle, 0.7)  # 2/3 <= 0.7 < 1.0 → ねむり
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "ねむり"


def test_フェイタルクロー_乱数によりまひが付与される():
    """フェイタルクロー: 乱数1/3 <= r < 2/3のとき(r=0.45)まひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.fix_random(battle, 0.45)  # 1/3 <= 0.45 < 2/3 → まひ
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_フェイタルクロー_基準確率0_3で発動する():
    """フェイタルクロー: チャンピオンズ基準の発動確率は0.3(=境界0.3未満で発動)。secondary_chanceを上書きせず既定値で判定する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.29)  # 0.29 < 0.3 → 発動(0.3*2/3=0.2 <= 0.29 < 0.3 → ねむり)
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "ねむり"


def test_フェイタルクロー_基準確率0_3を超えると発動しない():
    """フェイタルクロー: 乱数r >= 0.3(既定確率)のとき状態異常を付与しない。secondary_chanceを上書きしない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.31)  # 0.31 >= 0.3 → 不発
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_フェイタルクロー_状態異常が発動する():
    """フェイタルクロー: secondary_chance上書き(1.0)でどく/まひ/ねむりのいずれかを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name in ("どく", "まひ", "ねむり")


def test_フェイタルクロー_発動しない場合は状態異常なし():
    """フェイタルクロー: secondary_chanceが0のとき状態異常を付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["フェイタルクロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_フェイント_Champions基準のPPを持つ():
    """フェイント: Champions基準でPP12（.internal/champions/move_list.txt参照。本家Gen5以降のPP10とは異なる）。"""
    move_data = MOVES["フェイント"]
    assert move_data.power == 30
    assert move_data.pp == 12


def test_フェイント_ゴーストタイプには無効化されまもる状態を解除できない():
    """フェイント: タイプ相性で無効化された場合、ダメージを与えられずまもる状態も解除できない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["フェイント"])],
        team1=[Pokemon("ゲンガー")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.has_volatile("まもる")
    assert defender.hp == hp_before


def test_フェイント_ニードルガード状態を解除して攻撃する():
    """フェイント: ニードルガード状態の相手のニードルガード揮発状態を解除し、ダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["フェイント"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"ニードルガード": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert not defender.has_volatile("ニードルガード")
    assert defender.hp < hp_before


def test_フェイント_まもる状態がない場合は通常攻撃する():
    """フェイント: まもる状態がない相手には通常通りダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["フェイント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_フェイント_まもる状態を解除して攻撃する():
    """フェイント: まもる状態の相手のまもる揮発状態を解除し、ダメージを与える。

    フェイントは優先度+2でunprotectable属性を持つため、
    まもる状態中の相手に命中し、まもる揮発状態を解除する。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["フェイント"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert not defender.has_volatile("まもる")
    assert defender.hp < hp_before


@pytest.mark.parametrize("volatile_name", [
    "まもる", "トーチカ", "キングシールド",
    "ニードルガード", "スレッドトラップ", "かえんのまもり", "ファストガード",
])
def test_フェイント_まもる系統の状態を解除して攻撃する(volatile_name):
    """フェイント: まもる系統の揮発状態（ファストガード含む）を解除し、ダメージを与える。

    みきりは「まもる」と同一の揮発状態を付与するため、ここでは対象外とする
    （「まもる」のケースでカバー済み）。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["フェイント"])],
        team1=[Pokemon("カビゴン")],
        volatile1={volatile_name: 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert not defender.has_volatile(volatile_name)
    assert defender.hp < hp_before


def test_フェイント_みがわり状態でもまもる状態を解除する():
    """フェイント: みがわり状態の相手に対しても、まもる状態等を解除する効果がある
    （みがわりへの被弾でも発動する）。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["フェイント"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1, "みがわり": 1},
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert not defender.has_volatile("まもる")
    assert not defender.has_volatile("みがわり")


def test_ふくろだたき_ちからのハチマキの補正が乗る():
    """ガブリアスの基礎こうげきから決まる威力18にちからのハチマキの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("ガブリアス", item_name="ちからのハチマキ", move_names=["ふくろだたき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 20


def test_ふぶき_こおりが発動する():
    """ふぶき: 10%でこおりを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["ふぶき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "こおり"


def test_ふぶき_ゆき中は必中になる():
    """ふぶき: ゆき天候中は命中率70でも通常なら外れる乱数で命中する。

    ふぶきの命中率は70。random.random()=0.85 のとき 100*0.85=85>70 で本来は外れるが、
    ゆき中はON_MODIFY_ACCURACYでNoneが返り必中になるため、命中してHPが減る。
    """
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["ふぶき"])],
        team1=[Pokemon("カビゴン")],
        weather=("ゆき", 5),
    )
    # random.random()=0.85 は命中率70未満ではない（85>70）ので通常は外れる
    battle.random.random = lambda: 0.85
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ふみつけ_ひるみが発動する():
    """ふみつけ: 30%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ふみつけ"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    battle.random.random = lambda: 0.99  # 急所が発生しない乱数（急所で瀕死になりひるみが付与されなくなるのを防ぐ。1.0だとaccuracy=100の命中判定も外れるため使わない）
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_フライングプレス_いわタイプにかくとう2倍ひこう0倍5で等倍():
    """フライングプレス: いわタイプはかくとう2倍×ひこう0.5倍で等倍（1.0倍）になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["フライングプレス"])],
        team1=[Pokemon("イワーク")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.def_type_modifier == 4096


def test_フライングプレス_ゴーストタイプに無効():
    """フライングプレス: ゴーストタイプはかくとうが無効のため技が無効化される。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["フライングプレス"])],
        team1=[Pokemon("ゲンガー")],
        accuracy=100,
    )
    mon1 = battle.actives[1]
    hp_before = mon1.hp
    t.run_move(battle, 0)
    assert mon1.hp == hp_before


def test_フライングプレス_ノーマルタイプにかくとう2倍のみ適用():
    """フライングプレス: ノーマルタイプに対してかくとう2倍×ひこう等倍=2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ルカリオ", move_names=["フライングプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.def_type_modifier == 8192


def test_フリーズドライ_こおり付与効果はChampionsで削除されている():
    """フリーズドライ: SVまではこおり付与の追加効果があったが、Championsでは削除されている。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["フリーズドライ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == ""


def test_フリーズドライ_みずタイプに効果抜群():
    """フリーズドライ: みずタイプに対して効果抜群（2倍）になる。
    通常こおり技はみずに0.5倍だが、フリーズドライは2倍になる。
    """
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["フリーズドライ"])],
        team1=[Pokemon("カメックス")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.def_type_modifier == 8192


def test_フリーズボルト_2ターンで攻撃する():
    """フリーズボルト: 1ターン目はダメージなしで揮発状態を付与し、2ターン目にダメージを与えて揮発状態を解除する。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["フリーズボルト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    hp_before = defender.hp

    # 1ターン目: 揮発状態付与のみ、ダメージなし
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert attacker.has_volatile("フリーズボルト")

    # 2ターン目: ダメージあり、揮発状態解除
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert not attacker.has_volatile("フリーズボルト")


def test_フリーズボルト_まひが発動する():
    """フリーズボルト: 2ターン目の攻撃命中時に30%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("フリーザー", move_names=["フリーズボルト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)  # 1ターン目: 溜め
    t.run_move(battle, 0)  # 2ターン目: 攻撃
    assert battle.actives[1].ailment.name == "まひ"


def test_フルールカノン_とくこう2段階低下が発動する():
    """フルールカノン: 命中後、確定で自分の『とくこう』ランクが2段階下がる。"""
    battle = t.start_battle(
        team0=[Pokemon("マギアナ", move_names=["フルールカノン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["spa"] == -2


def test_フレアソング_特攻1段階上昇が発動する():
    """フレアソング: 命中時に使用者のCが1段階上昇する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("ニャオハ", move_names=["フレアソング"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spa"] == 1


def test_フレアドライブ_こおり状態で使うと解凍されて攻撃できる():
    """フレアドライブ: こおり状態でも使用でき、使うと解凍される。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["フレアドライブ"])],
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


def test_フレアドライブ_やけどが発動する():
    """フレアドライブ: 10%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["フレアドライブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_フレアドライブ_使用後に攻撃者が反動ダメージを受ける():
    """フレアドライブ: 与えたダメージの1/3を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["フレアドライブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_ふんえん_やけどが発動する():
    """ふんえん: 30%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ふんえん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ふんか_HP半分のとき威力が低下する():
    """ふんか: 使用者のHPが半分のとき威力が満タン時より低下する。"""
    battle = t.start_battle(
        team0=[Pokemon("グラードン", move_names=["ふんか"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = attacker.max_hp // 2
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power < 150
    assert battle.damage_calculator.final_power >= 1


def test_ふんか_HP満タンのとき威力150():
    """ふんか: 使用者のHPが満タンのとき威力150（modifier=4096）。"""
    battle = t.start_battle(
        team0=[Pokemon("グラードン", move_names=["ふんか"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    attacker.hp = attacker.max_hp  # 満タン
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 150


def test_ふんか_ものしりメガネの補正が乗る():
    """HP満タン時の基礎威力150にものしりメガネの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ものしりメガネ", move_names=["ふんか"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 165


def test_ぶきみなじゅもん_ちからずくで威力上昇しPP減少は発動しない():
    """ぶきみなじゅもん: ちからずく使用時は威力が1.3倍になる代わりに相手技のPP減少が発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", ability_name="ちからずく", move_names=["ぶきみなじゅもん"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender = battle.actives[1]
    move = defender.moves[0]
    # カビゴンに技を使わせて pp_consumed_move_name を設定する
    t.run_move(battle, 1)
    pp_after_use = move.pp
    # ぶきみなじゅもんを使う（ちからずく所持）
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 5325
    assert move.pp == pp_after_use


def test_ぶきみなじゅもん_ねごと経由ではねごとのPPが減る():
    """ぶきみなじゅもん: 相手がねごとでサブ技を実行した場合、減るのはサブ技ではなく
    最後にPPを消費したねごと自身のPPである（サブ技はPPを消費しないため対象にならない）。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["ぶきみなじゅもん"])],
        team1=[Pokemon("カビゴン", move_names=["ねごと", "たいあたり"])],
        ailment1=("ねむり", 3),
        accuracy=100,
    )
    defender = battle.actives[1]
    negoto = defender.moves[0]
    taiatari = defender.moves[1]

    t.run_move(battle, 1, 0)  # カビゴン: ねごと（候補はたいあたりのみ）
    assert negoto.pp == 11, "ねごと自身のPPは1消費される"
    assert taiatari.pp == 35, "サブ技のPPは消費されない"

    t.run_move(battle, 0)  # フーディン: ぶきみなじゅもん

    assert negoto.pp == 11 - 3, "ぶきみなじゅもんで減るのはねごとのPP"
    assert taiatari.pp == 35, "サブ技のPPは変化しない"


def test_ぶきみなじゅもん_相手が技未使用ならPP変化なし():
    """ぶきみなじゅもん: 相手の pp_consumed_move_name が None の場合はPPを変化させない
    （ダメージは通常どおり与える）。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["ぶきみなじゅもん"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender = battle.actives[1]
    move = defender.moves[0]
    pp_before = move.pp
    hp_before = defender.hp
    # カビゴンはまだPPを消費する行動をしていない（pp_consumed_move_name=None）
    t.run_move(battle, 0)
    assert move.pp == pp_before
    assert defender.hp < hp_before, "PP減少がなくてもダメージは与える"


def test_ぶきみなじゅもん_相手の直前技PPが3減る():
    """ぶきみなじゅもん: 相手が前のターンにPPを消費して使った技のPPが3減る。"""
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["ぶきみなじゅもん"])],
        team1=[Pokemon("カビゴン", move_names=["たいあたり"])],
        accuracy=100,
    )
    defender = battle.actives[1]
    move = defender.moves[0]
    # カビゴンに技を使わせて pp_consumed_move_name を設定する
    t.run_move(battle, 1)
    pp_after_use = move.pp
    # ぶきみなじゅもんを使う
    t.run_move(battle, 0)
    assert move.pp == pp_after_use - 3


def test_ぶちかまし_secondary_effectフラグを持たない():
    """ぶちかまし: 自分の能力ランクダウンは追加効果に分類されないため、ちからずく等と
    相互作用する secondary_effect フラグを持たない。"""
    move_data = MOVES["ぶちかまし"]
    assert "secondary_effect" not in move_data.flags


def test_ぶちかまし_防御と特防が各1段階低下する():
    """ぶちかまし: 命中時に使用者のBとDが各1段階低下する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ぶちかまし"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["def"] == -1
    assert attacker.boosts["spd"] == -1


def test_ブラストバーン_まもるで防がれた場合はリチャージ状態にならない():
    """ブラストバーン: まもるで防がれた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブラストバーン"])],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_ブラストバーン_交代するとリチャージ状態が解除される():
    """ブラストバーン: リチャージ状態中に交代するとリチャージ揮発状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブラストバーン"]), Pokemon("ピカチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")
    t.run_switch(battle, 0, 1)
    assert not attacker.has_volatile("リチャージ")


def test_ブラストバーン_命中後にリチャージ状態が付与される():
    """ブラストバーン: 命中後に使用者にリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブラストバーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")


def test_ブラストバーン_外れた場合はリチャージ状態にならない():
    """ブラストバーン: 外れた場合はリチャージ揮発状態が付与されない。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブラストバーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert not attacker.has_volatile("リチャージ")


def test_ブラストバーン_次ターン行動不能になる():
    """ブラストバーン: 次のターンはリチャージ状態により行動不能になる。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブラストバーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    battle.step()
    assert attacker.has_volatile("リチャージ")
    defender_hp_after_t1 = defender.hp
    battle.step()
    assert not attacker.has_volatile("リチャージ")
    assert defender.hp == defender_hp_after_t1


def test_ブラストバーン_相手をひんしにしてもリチャージ状態が付与される():
    """ブラストバーン: 相手をひんしにした場合でもリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブラストバーン"])],
        team1=[Pokemon("ピッピ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.fix_damage(battle, defender.hp)
    t.run_move(battle, 0)
    assert not defender.alive
    assert attacker.has_volatile("リチャージ")


def test_ブラッドムーン_2ターン後は再び選択可能():
    """ブラッドムーン: 使用から2ターン後は揮発状態が解除されてブラッドムーンを再び選択できる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ブラッドムーン", "たいあたり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    player = battle.players[0]
    attacker = battle.actives[0]
    # ブラッドムーン使用
    t.run_move(battle, 0)
    # ターン終了（count: 2→1）
    t.end_turn(battle)
    assert attacker.has_volatile("ブラッドムーン")
    # もう1ターン終了（count: 1→0 → 揮発解除）
    t.end_turn(battle)
    assert not attacker.has_volatile("ブラッドムーン")
    # ブラッドムーンが再び選択可能
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_names = [attacker.moves[cmd.index].name for cmd in commands if cmd.is_move]
    assert "ブラッドムーン" in move_names


def test_ブラッドムーン_デカハンマー使用後もブラッドムーンは選択可能():
    """ブラッドムーン: デカハンマーの揮発状態とは独立しており、デカハンマー使用後でもブラッドムーンは選択できる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["デカハンマー", "ブラッドムーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    player = battle.players[0]
    attacker = battle.actives[0]
    # デカハンマー使用
    t.run_move(battle, 0)
    assert attacker.has_volatile("デカハンマー")
    # ターン終了（count: 2→1）
    t.end_turn(battle)
    # ブラッドムーンは選択可能
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_names = [attacker.moves[cmd.index].name for cmd in commands if cmd.is_move]
    assert "ブラッドムーン" in move_names
    assert "デカハンマー" not in move_names


def test_ブラッドムーン_まもるで防がれた場合も次のターンは選択不可():
    """ブラッドムーン: まもるで防がれてもPP消費済みなので次のターンは選択不可。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ブラッドムーン", "たいあたり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    player = battle.players[0]
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 相手にまもるを付与した状態でブラッドムーンを使用（防がれる）
    battle.volatile_manager.apply(defender, "まもる", count=1)
    t.run_move(battle, 0)
    # まもるで防がれてもブラッドムーン揮発が付与される
    assert attacker.has_volatile("ブラッドムーン")
    # ターン終了（count: 2→1）
    t.end_turn(battle)
    # 次ターンの選択肢にブラッドムーンが含まれない
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_names = [attacker.moves[cmd.index].name for cmd in commands if cmd.is_move]
    assert "ブラッドムーン" not in move_names


def test_ブラッドムーン_使用後は次のターンに選択不可():
    """ブラッドムーン: 使用したターンの次のターン、コマンド選択肢にブラッドムーンが現れない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ブラッドムーン", "たいあたり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    player = battle.players[0]
    attacker = battle.actives[0]
    # ブラッドムーン使用 → 揮発状態が付与される
    t.run_move(battle, 0)
    assert attacker.has_volatile("ブラッドムーン")
    # ターン終了（count: 2→1）
    t.end_turn(battle)
    assert attacker.has_volatile("ブラッドムーン")
    # 次ターンのコマンドにブラッドムーンが含まれない
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_names = [attacker.moves[cmd.index].name for cmd in commands if cmd.is_move]
    assert "ブラッドムーン" not in move_names


def test_ブラッドムーン_通常使用でダメージを与える():
    """ブラッドムーン: 威力140の特殊ノーマル技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ブラッドムーン"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ブリザードランス_Champions基準のPPを持つ():
    """ブリザードランス: Champions基準でPP8（本家Gen9のPP5から8/12/16/20の4段階に統一）。"""
    move_data = MOVES["ブリザードランス"]
    assert move_data.type == "こおり"
    assert move_data.category == "physical"
    assert move_data.power == 120
    assert move_data.accuracy == 100
    assert move_data.pp == 8
    assert move_data.crit_ratio == 0


def test_ブリザードランス_タイプ分類威力命中が正しく反映されダメージのみ与える():
    """ブリザードランス: こおり・物理・威力120・命中100の追加効果なし攻撃技。"""
    battle = t.start_battle(
        team0=[Pokemon("バドレックス(はくば)", move_names=["ブリザードランス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert all(v == 0 for v in defender.boosts.values())
    assert defender.ailment.name == ""


def test_ブレイククロー_きれあじで威力1_5倍():
    """ブレイククロー: slashフラグを持つため、きれあじ特性のポケモンが使用すると威力が1.5倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", ability_name="きれあじ", move_names=["ブレイククロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 6144


def test_ブレイククロー_ぼうぎょ1段階低下が発動しない():
    """ブレイククロー: 追加効果不発時はぼうぎょランクが変化しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ブレイククロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == 0


def test_ブレイククロー_ぼうぎょ1段階低下が発動する():
    """ブレイククロー: 50%の確率で相手のぼうぎょを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ブレイククロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_ブレイククロー_相手にダメージを与える():
    """ブレイククロー: 物理ノーマル技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ブレイククロー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ブレイズキック_こおり状態の相手に当てると解凍する():
    """ブレイズキック: ほのおタイプの攻撃技のため、被弾した相手のこおりを解凍する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブレイズキック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    defender = battle.actives[1]
    battle.ailment_manager.apply(defender, "こおり")
    t.run_move(battle, 0)
    assert not defender.ailment.is_active


def test_ブレイズキック_やけどが発動する():
    """ブレイズキック: 10%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブレイズキック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ブレイズキック_急所ランクが1():
    """ブレイズキック: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブレイズキック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_ブレイズキック_急所ランクが1_乱数大で急所なし():
    """ブレイズキック: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ブレイズキック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 90）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_ブレイブバード_使用後に攻撃者が反動ダメージを受ける():
    """ブレイブバード: 与えたダメージの1/3を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ブレイブバード"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_ぶんまわす_相手にダメージを与える():
    """ぶんまわす: 追加効果なしの物理あく技で相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ぶんまわす"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_プリズムレーザー_命中後にリチャージ状態が付与される():
    """プリズムレーザー: 命中後に使用者にリチャージ揮発状態が付与される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["プリズムレーザー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("リチャージ")


def test_プリズムレーザー_次ターン行動不能になる():
    """プリズムレーザー: 次のターンはリチャージ状態により行動不能になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["プリズムレーザー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    battle.step()
    assert attacker.has_volatile("リチャージ")
    defender_hp_after_t1 = defender.hp
    battle.step()
    assert not attacker.has_volatile("リチャージ")
    assert defender.hp == defender_hp_after_t1


def test_プレゼント_乱数0_0から0_39は威力40の攻撃になる():
    """プレゼント: 乱数が0.40未満のとき威力40の攻撃になる。"""
    battle = t.start_battle(
        team0=[Pokemon("デリバード", move_names=["プレゼント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_プレゼント_乱数0_4から0_69は威力80の攻撃になる():
    """プレゼント: 乱数が0.40以上0.70未満のとき威力80の攻撃になる。"""
    battle = t.start_battle(
        team0=[Pokemon("デリバード", move_names=["プレゼント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_プレゼント_乱数0_7から0_79は威力120の攻撃になる():
    """プレゼント: 乱数が0.70以上0.80未満のとき威力120の攻撃になる。"""
    battle = t.start_battle(
        team0=[Pokemon("デリバード", move_names=["プレゼント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.75)
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 120


def test_プレゼント_乱数0_8以上は相手のHPを1_4回復させる():
    """プレゼント: 乱数が0.80以上のとき攻撃せず相手のHPを最大HPの1/4回復させる。"""
    battle = t.start_battle(
        team0=[Pokemon("デリバード", move_names=["プレゼント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.modify_hp(defender, v=-(defender.max_hp // 2))
    hp_before = defender.hp
    expected_heal = defender.max_hp // 4

    t.fix_random(battle, 0.9)
    t.run_move(battle, 0)

    assert defender.hp == hp_before + expected_heal


def test_プレゼント_回復効果でも相手のHPが満タンだと失敗する():
    """プレゼント: 回復効果が選ばれても相手のHPが満タンの場合は失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("デリバード", move_names=["プレゼント"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    assert defender.hp == defender.max_hp

    t.fix_random(battle, 0.9)
    t.run_move(battle, 0)

    assert not battle.move_executor.move_applied
    assert defender.hp == defender.max_hp


def test_ヘドロウェーブ_どくが発動する():
    """ヘドロウェーブ: 10%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ヘドロウェーブ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_ヘドロこうげき_どくが発動する():
    """ヘドロこうげき: 30%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ヘドロこうげき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_ヘドロばくだん_Champions基準のPPを持つ():
    """ヘドロばくだん: Champions基準でPP12（.internal/champions/move_list.txt参照。本家Gen9のPP10とは異なる）。"""
    move_data = MOVES["ヘドロばくだん"]
    assert move_data.power == 90
    assert move_data.pp == 12


def test_ヘドロばくだん_どくが発動しない():
    """ヘドロばくだん: secondary_chanceが0のときどくを付与しない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ヘドロばくだん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=0.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_ヘドロばくだん_どくが発動する():
    """ヘドロばくだん: 30%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ヘドロばくだん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_ヘビーボンバー_ちいさくなる中は体重比の威力が2倍():
    """ヘビーボンバー: 体重比で決まる基礎威力120にちいさくなるの2倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ヘビーボンバー"])],
        team1=[Pokemon("マリルリ")],
        accuracy=100,
        volatile1={"ちいさくなる": 1},
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 240


def test_ヘビーボンバー_ちからのハチマキの補正が乗る():
    """カビゴン対ピカチュウの基礎威力120にちからのハチマキの1.1倍補正が乗る。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="ちからのハチマキ", move_names=["ヘビーボンバー"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 132


def test_ヘビーボンバー_体重比2未満のとき威力40():
    """ヘビーボンバー: 自分/相手の体重比が2未満のとき威力40。
    ヤドン(36kg) vs マリルリ(28.5kg) → 比率1.26 → 威力40。
    """
    battle = t.start_battle(
        team0=[Pokemon("ヤドン", move_names=["ヘビーボンバー"])],
        team1=[Pokemon("マリルリ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 40


def test_ヘビーボンバー_体重比5以上のとき威力120():
    """ヘビーボンバー: 自分/相手の体重比が5以上のとき威力120。
    カビゴン(460kg) vs ピカチュウ(6kg) → 比率76.7 → 威力120。
    """
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ヘビーボンバー"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 120


def test_ベノムショック_どく状態のとき威力2倍():
    """ベノムショック: 対象がどく状態のとき威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ベノムショック"])],
        team1=[Pokemon("カビゴン")],
        ailment1=("どく", None),
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 8192


def test_ベノムショック_まひ状態でも威力補正なし():
    """ベノムショック: まひ状態（どく/もうどく以外）では威力補正なし。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ベノムショック"])],
        team1=[Pokemon("カビゴン")],
        ailment1=("まひ", None),
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_ベノムショック_もうどく状態のとき威力2倍():
    """ベノムショック: 対象がもうどく状態のとき威力が2倍になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ベノムショック"])],
        team1=[Pokemon("カビゴン")],
        ailment1=("もうどく", None),
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 8192


def test_ベノムショック_状態異常なしのとき通常威力():
    """ベノムショック: 対象が状態異常でないとき威力補正なし。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ベノムショック"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.power_modifier == 4096


def test_ホイールスピン_ちからずくは無関係で発動する():
    """ホイールスピン: 自分のランクを下げる確定効果はちからずくの対象外のため、
    ちからずく所持時も威力上昇なし・すばやさ低下は通常通り発動する。"""
    battle = t.start_battle(
        team0=[Pokemon("ドータクン", ability_name="ちからずく", move_names=["ホイールスピン"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spe"] == -2
    assert battle.damage_calculator.power_modifier == 4096


def test_ホイールスピン_素早さ2段階低下が発動する():
    """ホイールスピン: 命中時に使用者のSが2段階低下する（確率100%）。"""
    battle = t.start_battle(
        team0=[Pokemon("ドータクン", move_names=["ホイールスピン"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spe"] == -2


def test_ほうでん_でんきタイプにはまひが付与されない():
    """ほうでん: でんきタイプの相手にはまひが付与されない（タイプ耐性）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほうでん"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_ほうでん_まひが発動する():
    """ほうでん: 30%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ほうでん"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_ほうふく_タイプ相性の影響を受けない():
    """ほうふく: 固定ダメージ技のため、あくを半減するフェアリータイプが相手でも
    ダメージは半減されず、通常通り受けたダメージの1.5倍を返す。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほうふく"])],
        team1=[Pokemon("ピクシー", move_names=["ひっかく"])],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 相手の物理技を受ける
    t.run_move(battle, 1)
    last_dmg = attacker.last_damage_received
    assert last_dmg > 0
    hp_before = defender.hp
    # ほうふくで1.5倍返し（フェアリータイプによる半減は適用されない）
    t.run_move(battle, 0)
    assert defender.hp == hp_before - int(last_dmg * 1.5)


def test_ほうふく_ダメージを受けていないとき失敗する():
    """ほうふく: そのターンダメージを受けていない場合は失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほうふく"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_ほうふく_物理ダメージを受けた後に1_5倍を返す():
    """ほうふく: 受けた物理ダメージの1.5倍（切り捨て）を相手に与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほうふく"])],
        team1=[Pokemon("カビゴン", move_names=["ひっかく"])],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 相手の物理技を受ける
    t.run_move(battle, 1)
    last_dmg = attacker.last_damage_received
    assert last_dmg > 0
    hp_before = defender.hp
    # ほうふくで1.5倍返し
    t.run_move(battle, 0)
    assert defender.hp == hp_before - int(last_dmg * 1.5)


def test_ほうふく_特殊ダメージを受けた後も発動する():
    """ほうふく: 特殊ダメージを受けた場合でも発動する（物理・特殊問わず）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほうふく"])],
        team1=[Pokemon("カビゴン", move_names=["みずでっぽう"])],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 相手の特殊技を受ける
    t.run_move(battle, 1)
    last_dmg = attacker.last_damage_received
    assert last_dmg > 0
    hp_before = defender.hp
    # ほうふくで1.5倍返し
    t.run_move(battle, 0)
    assert defender.hp == hp_before - int(last_dmg * 1.5)


def test_ほしがる_タイプ威力命中PPが仕様通り():
    """ほしがる: ノーマルタイプの物理接触技で、威力60・命中100・PP20を持つ。"""
    move_data = MOVES["ほしがる"]
    assert move_data.type == "ノーマル"
    assert move_data.category == "physical"
    assert move_data.power == 60
    assert move_data.accuracy == 100
    assert move_data.pp == 20
    assert "contact" in move_data.flags


def test_ほしがる_攻撃者がアイテムを得て防御者がアイテムを失う():
    """ほしがる: どろぼうと同一の追加効果を持ち、命中するとattackerが相手のアイテムを奪う。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ほしがる"])],
        team1=[Pokemon("カビゴン", item_name="たべのこし")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert attacker.item.name == "たべのこし"
    assert not defender.has_item()


def test_ほしがる_攻撃者がアイテムを持っているとき失敗():
    """ほしがる: 攻撃者がすでにアイテムを持っている場合は奪取しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ほしがる"], item_name="たべのこし")],
        team1=[Pokemon("カビゴン", item_name="オボンのみ")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    t.run_move(battle, 0)

    assert attacker.item.name == "たべのこし"
    assert defender.item.name == "オボンのみ"


def test_ほしがる_防御者がアイテムを持っていないとき失敗():
    """ほしがる: 相手がアイテムを持っていない場合は奪取しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ほしがる"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)

    assert not attacker.has_item()


def test_ほっぺすりすり_タイプと分類と威力と命中率とppが正しい():
    """ほっぺすりすり: でんきタイプ・物理・威力20・命中100・PP20であることを確認する。"""
    move_data = MOVES["ほっぺすりすり"]
    assert move_data.type == "でんき"
    assert move_data.category == "physical"
    assert move_data.power == 20
    assert move_data.accuracy == 100
    assert move_data.pp == 20


def test_ほっぺすりすり_でんきタイプにはまひが付与されない():
    """ほっぺすりすり: でんきタイプの相手にはまひが付与されない（タイプ耐性）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほっぺすりすり"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert not battle.actives[1].ailment.is_active


def test_ほっぺすりすり_必ず相手をまひ状態にする():
    """ほっぺすりすり: 追加効果として100%の確率で相手をまひ状態にする。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ほっぺすりすり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_ほのおのうず_バインド中は相手が交代できない():
    """ほのおのうず: バインド状態の間、ゴーストタイプでない相手は交代できない。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほのおのうず"])],
        team1=[Pokemon("カビゴン"), Pokemon("ヤドン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("バインド")
    assert not t.can_switch(battle, 1)


def test_ほのおのうず_バインド中は相手が毎ターン最大HPの8分の1ダメージを受ける():
    """ほのおのうず: バインド状態のターン終了時に相手が最大HPの1/8ダメージを受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほのおのうず"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    hp_after_attack = defender.hp
    t.end_turn(battle)
    expected_damage = defender.max_hp // 8
    assert defender.hp == hp_after_attack - expected_damage


def test_ほのおのうず_命中後にバインド状態になる():
    """ほのおのうず: 命中時に相手がバインド揮発状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほのおのうず"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")


def test_ほのおのうず_攻撃者が交代するとバインドが解除される():
    """ほのおのうず: 技を使った側が交代するとバインド状態が解除される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["ほのおのうず"]), Pokemon("ヤドン")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.has_volatile("バインド")
    t.run_switch(battle, 0, 1)
    assert not defender.has_volatile("バインド")


def test_ほのおのキバ_ひるみが発動する():
    """ほのおのキバ: 10%でひるみを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのキバ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("ひるみ")


def test_ほのおのキバ_やけどが発動する():
    """ほのおのキバ: 10%でやけどを付与する（ひるみとは独立判定）。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのキバ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ほのおのキバ_やけどとひるみが同時に発動する():
    """ほのおのキバ: 2つの追加効果はそれぞれ独立に判定されるため、同時に発動しうる。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのキバ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    defender = battle.actives[1]
    assert defender.ailment.name == "やけど"
    assert defender.has_volatile("ひるみ")


def test_ほのおのちかい_威力80():
    """ほのおのちかい: 威力は80(第六世代以降)。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのちかい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_power == 80


def test_ほのおのちかい_追加効果なしでダメージのみ():
    """ほのおのちかい: 追加効果を持たず、通常通りダメージのみ与える。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのちかい"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ほのおのパンチ_やけどが発動する():
    """ほのおのパンチ: 10%でやけどを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ほのおのパンチ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "やけど"


def test_ほのおのまい_特攻1段階上昇が発動する():
    """ほのおのまい: 確率50%で使用者のCが1段階上昇する。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのまい"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
        secondary_chance=1.0,
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.boosts["spa"] == 1


def test_ほのおのムチ_ぼうぎょ1段階低下が発動する():
    """ほのおのムチ: 100%の確率で相手のぼうぎょを1段階下げる。"""
    battle = t.start_battle(
        team0=[Pokemon("リザードン", move_names=["ほのおのムチ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].boosts["def"] == -1


def test_ぼうふう_あめ中は必中になる():
    """ぼうふう: あめ天候中は命中率70でも通常なら外れる乱数で命中する。

    ぼうふうの命中率は70。random.random()=0.85 のとき 100*0.85=85>70 で本来は外れるが、
    あめ中はON_MODIFY_ACCURACYでNoneが返り必中になるため、命中してHPが減る。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ぼうふう"])],
        team1=[Pokemon("カビゴン")],
        weather=("あめ", 5),
    )
    # random.random()=0.85 は命中率70未満ではない（85>70）ので通常は外れる
    battle.random.random = lambda: 0.85
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ぼうふう_こんらんが発動する():
    """ぼうふう: 30%でこんらんを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ファイヤー", move_names=["ぼうふう"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].has_volatile("こんらん")


def test_ぼうふう_にほんばれ中は命中率が50になる():
    """ぼうふう: にほんばれ（はれ）天候中は命中率が50になる。

    random.random()=0.6 のとき 100*0.6=60 は通常の命中率70未満だが、
    はれ中は命中率が50になるため60>50で外れる。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ぼうふう"])],
        team1=[Pokemon("カビゴン")],
        weather=("はれ", 5),
    )
    battle.random.random = lambda: 0.6
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_ボディプレス_タイプ分類威力命中率PPが仕様通り():
    """ボディプレス: かくとうタイプ・物理・威力80・命中100・Champions基準PP12
    （.internal/champions/move_list.txt参照。本家基準のPP10とは異なる）。"""
    move_data = MOVES["ボディプレス"]
    assert move_data.type == "かくとう"
    assert move_data.category == "physical"
    assert move_data.power == 80
    assert move_data.accuracy == 100
    assert move_data.pp == 12


def test_ボディプレス_てんねん相手には自分のぼうぎょランクが無視される():
    """ボディプレス: 相手の特性がてんねんの場合、使用者自身の『ぼうぎょ』ランクは無視される。"""
    battle = t.start_battle(
        team0=[Pokemon("ナットレイ", move_names=["ボディプレス"])],
        team1=[Pokemon("カビゴン", ability_name="てんねん")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.modify_stats(attacker, {"def": 2}, source=attacker)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_attack == attacker.stats["def"]


def test_ボディプレス_パワートリック使用後は入れ替え後の実数値を攻撃として計算する():
    """ボディプレス: パワートリックで『こうげき』『ぼうぎょ』実数値が入れ替わっている場合、
    入れ替え後の『ぼうぎょ』実数値（＝元の『こうげき』実数値）を攻撃として計算する。"""
    battle = t.start_battle(
        team0=[Pokemon("ナットレイ", move_names=["パワートリック", "ボディプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    original_atk = attacker.stats["atk"]
    t.run_move(battle, 0, 0)
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0, 1)
    assert battle.damage_calculator.final_attack == original_atk


def test_ボディプレス_防御ランク上昇でダメージ増加する():
    """ボディプレス: ぼうぎょランクが上昇するとダメージが増加する。"""
    battle1 = t.start_battle(
        team0=[Pokemon("ナットレイ", move_names=["ボディプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle1.random.random = lambda: 0.9
    attacker1 = battle1.actives[0]
    battle1.modify_stats(attacker1, {"def": 2}, source=attacker1)
    mon1 = battle1.actives[1]
    hp_before = mon1.hp
    t.run_move(battle1, 0)
    damage_b_plus2 = hp_before - mon1.hp

    battle2 = t.start_battle(
        team0=[Pokemon("ナットレイ", move_names=["ボディプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    battle2.random.random = lambda: 0.9
    mon2 = battle2.actives[1]
    hp_before2 = mon2.hp
    t.run_move(battle2, 0)
    damage_no_rank = hp_before2 - mon2.hp

    assert damage_b_plus2 > damage_no_rank


def test_ボディプレス_防御実数値を攻撃として計算する():
    """ボディプレス: 使用者の防御実数値を攻撃値として計算する。"""
    battle = t.start_battle(
        team0=[Pokemon("ナットレイ", move_names=["ボディプレス"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    battle.random.random = lambda: 0.9
    t.run_move(battle, 0)
    assert battle.damage_calculator.final_attack == attacker.stats["def"]


def test_ボルテッカー_まひが発動する():
    """ボルテッカー: 10%でまひを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルテッカー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "まひ"


def test_ボルテッカー_みがわりへの与ダメージでも反動が発生する():
    """ボルテッカー: みがわりに阻まれた場合、みがわりへの与ダメージを基準に反動を算出する（第五世代以降の仕様）。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルテッカー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    battle.volatile_manager.apply(defender, "みがわり", hp=999)
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, int(100 * 1/3)) = 33
    assert attacker.hp == hp_before - 33
    assert defender.hp == defender.max_hp
    # みがわりに阻まれた場合、追加効果（まひ）は発動しない
    assert defender.ailment.name == ""


def test_ボルテッカー_使用後に攻撃者が反動ダメージを受ける():
    """ボルテッカー: 与えたダメージの1/3を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルテッカー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_ボルテッカー_反動ダメージが与ダメの3分の1になる():
    """ボルテッカー: 反動量は max(1, int(与ダメ * 1/3)) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルテッカー"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, int(100 * 1/3)) = 33
    assert attacker.hp == hp_before - 33


def test_ボルトチェンジ_じめんタイプには無効():
    """ボルトチェンジ: でんきタイプなのでじめんタイプには無効で、ダメージも交代も発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("イシツブテ")],
        accuracy=100,
    )
    player = battle.players[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_ボルトチェンジ_ダメージを与える():
    """ボルトチェンジ: 通常通りダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ボルトチェンジ_ひらいしんに吸収されると交代しない():
    """ボルトチェンジ: 特性ひらいしんに吸収されると技が不発になり、交代も発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン", ability_name="ひらいしん")],
        accuracy=100,
    )
    player = battle.players[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_ボルトチェンジ_まもるで防がれた場合は交代しない():
    """ボルトチェンジ: まもるで防がれた場合、ダメージも交代も発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン")],
        volatile1={"まもる": 1},
        accuracy=100,
    )
    player = battle.players[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_ボルトチェンジ_命中しなかった場合は交代しない():
    """ボルトチェンジ: 命中しなかった場合、交代は発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    player = battle.players[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_ボルトチェンジ_控えがいない場合は交代しない():
    """ボルトチェンジ: 控えに戦えるポケモンがいない場合、ダメージは与えるが交代は発動しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    player = battle.players[0]
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert battle.player_states[player].interrupt == Interrupt.NONE


def test_ボルトチェンジ_攻撃後に交代可能状態になる():
    """ボルトチェンジ: 攻撃後、控えがいれば PIVOT が設定され交代できる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    player = battle.players[0]
    t.run_move(battle, 0)
    assert battle.player_states[player].interrupt == Interrupt.PIVOT

    battle.switch_manager.run_interrupt_switch(Interrupt.PIVOT)
    assert battle.actives[0].name == "ライチュウ"


def test_ボルトチェンジ_相手を倒した場合でも交代する():
    """ボルトチェンジ: 相手を倒した場合でも、使用者は交代可能状態になる。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["ボルトチェンジ"]), Pokemon("ライチュウ")],
        team1=[Pokemon("コイキング")],
        accuracy=100,
    )
    player = battle.players[0]
    battle.actives[1].hp = 1
    t.run_move(battle, 0)
    assert battle.actives[1].fainted
    assert battle.player_states[player].interrupt == Interrupt.PIVOT


def test_ボーンラッシュ_PPと威力はChampions基準():
    """ボーンラッシュ: チャンピオンズでのPPは12・威力は30（.internal/champions/move_list.txt準拠。Gen9本家はPP10・威力25）。"""
    assert MOVES["ボーンラッシュ"].pp == 12
    assert MOVES["ボーンラッシュ"].power == 30


def test_ボーンラッシュ_命中判定は1発目のみ():
    """ボーンラッシュ: 命中率0では1発目から外れ、0回ヒットする。"""
    battle = t.start_battle(
        team0=[Pokemon("カラカラ", move_names=["ボーンラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=0,
    )
    defender = battle.actives[1]
    t.run_move(battle, 0)
    assert defender.hits_taken == 0


def test_ボーンラッシュ_相手にダメージを与える():
    """ボーンラッシュ: ヒットするたびに相手にダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("カラカラ", move_names=["ボーンラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ボーンラッシュ_複数ヒットする():
    """ボーンラッシュ: 2～5回連続でヒットする複数ヒット技である。"""
    battle = t.start_battle(
        team0=[Pokemon("カラカラ", move_names=["ボーンラッシュ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    assert 2 <= hit_count <= 5


def test_ポイズンアクセル_どくが発動する():
    """ポイズンアクセル: 30%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ポイズンアクセル"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_ポイズンテール_どくが発動する():
    """ポイズンテール: 10%でどくを付与する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ポイズンテール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
        secondary_chance=1.0,
    )
    t.run_move(battle, 0)
    assert battle.actives[1].ailment.name == "どく"


def test_ポイズンテール_急所ランクが1():
    """ポイズンテール: 急所ランク+1のため乱数0で急所が発生する。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ポイズンテール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.0)
    t.run_move(battle, 0)
    assert battle.move_executor.critical is True


def test_ポイズンテール_急所ランクが1_乱数大で急所なし():
    """ポイズンテール: 乱数が急所閾値以上のとき急所にならない。"""
    battle = t.start_battle(
        team0=[Pokemon("カイリキー", move_names=["ポイズンテール"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.fix_random(battle, 0.5)  # 命中は通過（50 < 100）、0.5 >= 1/8 なので急所なし
    t.run_move(battle, 0)
    assert battle.move_executor.critical is False


def test_ポルターガイスト_アイテムあり_ダメージを与える():
    """ポルターガイスト: 相手がアイテムを持っているとき通常通りダメージを与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ポルターガイスト"])],
        team1=[Pokemon("ピカチュウ", item_name="たべのこし")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before


def test_ポルターガイスト_アイテムなし_失敗しダメージなし():
    """ポルターガイスト: 相手がアイテムを持っていないとき技が失敗してダメージを与えない。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ポルターガイスト"])],
        team1=[Pokemon("ピカチュウ")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before
    assert battle.move_executor.move_applied is False


def test_ポルターガイスト_ぶきようで無効化されていても成功する():
    """ポルターガイスト: 相手の特性がぶきようでアイテムが無効化されていても、
    持ち物自体は所持しているため成功する。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ポルターガイスト"])],
        team1=[Pokemon("ピカチュウ", ability_name="ぶきよう", item_name="たべのこし")],
        accuracy=100,
    )
    defender = battle.actives[1]
    assert not defender.item.enabled
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert battle.move_executor.move_applied is True


def test_ポルターガイスト_マジックルームで無効化されていても成功する():
    """ポルターガイスト: マジックルームでアイテムが無効化されていても、
    持ち物自体は所持しているため成功する。"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["ポルターガイスト"])],
        team1=[Pokemon("ピカチュウ", item_name="たべのこし")],
        accuracy=100,
    )
    defender = battle.actives[1]
    battle.item_manager.add_disabled_reason(defender, "マジックルーム")
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp < hp_before
    assert battle.move_executor.move_applied is True


def test_ミサイルばり_複数ヒットする():
    """ミサイルばり: 2～5回連続でヒットする複数ヒット技である。"""
    battle = t.start_battle(
        team0=[Pokemon("ビードル", move_names=["ミサイルばり"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    hit_count = battle.move_executor._resolve_hit_count(
        t.build_context(battle, player_idx=0)
    )
    assert 2 <= hit_count <= 5


def test_メタルバースト_Champions基準のPPを持つ():
    """メタルバースト: Champions基準でPP12（.internal/champions/move_list.txt参照。Gen9本家は10）。"""
    move_data = MOVES["メタルバースト"]
    assert move_data.pp == 12


def test_メタルバースト_ダメージを受けていないとき失敗する():
    """メタルバースト: そのターンダメージを受けていない場合は失敗する。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["メタルバースト"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    defender = battle.actives[1]
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_メタルバースト_みがわりに当たったダメージは参照されない():
    """メタルバースト: みがわりが被弾したダメージは反撃対象として記録されない。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["メタルバースト"])],
        team1=[Pokemon("カビゴン", move_names=["ひっかく"])],
        accuracy=100,
        volatile0={"みがわり": 1},
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 相手の物理技をみがわりで受ける
    t.run_move(battle, 1)
    assert attacker.last_damage_received == 0
    hp_before = defender.hp
    # メタルバーストは失敗するはず
    t.run_move(battle, 0)
    assert defender.hp == hp_before


def test_メタルバースト_受けたダメージの1_5倍を返す():
    """メタルバースト: 受けたダメージの1.5倍（切り捨て）を相手に与える。"""
    battle = t.start_battle(
        team0=[Pokemon("ハガネール", move_names=["メタルバースト"])],
        team1=[Pokemon("カビゴン", move_names=["ひっかく"])],
        accuracy=100,
    )
    attacker = battle.actives[0]
    defender = battle.actives[1]
    # 相手の物理技を受ける
    t.run_move(battle, 1)
    last_dmg = attacker.last_damage_received
    assert last_dmg > 0
    hp_before = defender.hp
    # メタルバーストで1.5倍返し
    t.run_move(battle, 0)
    assert defender.hp == hp_before - int(last_dmg * 1.5)


def test_もろはのずつき_使用後に攻撃者が反動ダメージを受ける():
    """もろはのずつき: 与えたダメージの1/2を攻撃者が反動として受ける。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["もろはのずつき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    hp_before = attacker.hp
    t.run_move(battle, 0)
    assert attacker.hp < hp_before


def test_もろはのずつき_反動ダメージが与ダメの2分の1になる():
    """もろはのずつき: 反動量は max(1, int(与ダメ * 1/2)) で計算される。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["もろはのずつき"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    attacker = battle.actives[0]
    t.fix_damage(battle, 100)
    hp_before = attacker.hp
    t.run_move(battle, 0)
    # max(1, int(100 * 1/2)) = 50
    assert attacker.hp == hp_before - 50
