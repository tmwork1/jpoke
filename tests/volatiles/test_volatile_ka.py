"""揮発性状態ハンドラの単体テスト（カ〜コ行）"""
import pytest
from jpoke import Pokemon
from jpoke.enums import Command
from .. import test_utils as t


def test_かいふくふうじ():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ")],
        volatile0={"かいふくふうじ": 1},
    )
    mon = battle.actives[0]
    mon.hp = 1
    battle.modify_hp(mon, +10)
    assert mon.hp == 1


def test_かいふくふうじ_HP吸収技は選択できず攻撃も失敗する():
    """かいふくふうじ: heal フラグを持つHP吸収技（ドレインキッス）は失敗し、ダメージも与えられない。

    第六世代以降の仕様（公式Wiki「技の仕様」節）に基づき、かいふくふうじ状態のポケモンは
    HP吸収技を選択できず、行動前にかいふくふうじ状態にされた場合はダメージも発生せず失敗する。
    """
    battle = t.start_battle(
        team0=[Pokemon("フーディン", move_names=["ドレインキッス"])],
        team1=[Pokemon("カビゴン")],
        volatile0={"かいふくふうじ": 3},
        accuracy=100,
    )
    attacker, defender = battle.actives
    hp_before = defender.hp
    t.run_move(battle, 0)
    assert not battle.move_executor.action_success
    assert defender.hp == hp_before


def test_かいふくふうじ_いたみわけは防がない():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["いたみわけ"])],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"かいふくふうじ": 1},
    )
    attacker, defender = battle.actives
    attacker.hp = 1
    t.run_move(battle, 0)
    assert attacker.hp > 1
    assert defender.hp < defender.max_hp


def test_かいふくふうじ_カウント進行():
    n_turn = 1
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"かいふくふうじ": n_turn},
    )
    mon = battle.actives[0]
    for _ in range(n_turn):
        assert mon.has_volatile("かいふくふうじ")
        t.end_turn(battle)
    assert not mon.has_volatile("かいふくふうじ")


def test_かいふくふうじ_コマンド制限():
    """かいふくふうじ: heal フラグを持つ技（すなあつめ）はコマンド選択の時点で除外される。

    fuzz_log/seed744で発見: ON_MODIFY_COMMAND_OPTIONSが未登録だったため、コマンド候補には
    残ったままON_TRY_ACTIONで毎ターン弾かれ、技名・PP消費ログを伴わない「動けない」ログに
    なっていた。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["すなあつめ", "たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
    )
    player = battle.players[0]
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, "かいふくふうじ", count=3)
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_commands = [cmd for cmd in commands if cmd.is_move]
    assert all(cmd.index != 0 for cmd in move_commands)


def test_かいふくふうじ_コマンド制限で他の技は選択可能():
    """かいふくふうじ: heal フラグを持たない技は引き続き選択可能"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["すなあつめ", "たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
    )
    player = battle.players[0]
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, "かいふくふうじ", count=3)
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_commands = [cmd for cmd in commands if cmd.is_move]
    assert any(cmd.index == 1 for cmd in move_commands)


def test_かいふくふうじ_交代で解除():
    """かいふくふうじ状態で交代すると状態が解除される"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ"), Pokemon("カビゴン")],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"かいふくふうじ": 99},
    )
    mon = battle.actives[0]
    assert mon.has_volatile("かいふくふうじ")
    t.run_switch(battle, 0, 1)
    assert not mon.has_volatile("かいふくふうじ")


def test_かえんのまもり_ぼうごパット持ちの接触技はやけどにならない():
    """かえんのまもり: ぼうごパットを持つ攻撃者は接触判定が無効になりやけどにならない"""
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", item_name="ぼうごパット", move_names=["たいあたり"])],
    )
    battle.volatile_manager.apply(battle.actives[1], "かえんのまもり", count=1)
    t.run_move(battle, 0)
    assert not battle.actives[0].ailment.is_active


def test_かえんのまもり_接触技でやけどを付与():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
    )
    battle.volatile_manager.apply(battle.actives[1], "かえんのまもり", count=1)
    t.run_move(battle, 0)
    assert battle.actives[0].has_ailment("やけど")


def test_かえんのまもり_非接触ではやけどにならない():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["でんきショック"])],
    )
    battle.volatile_manager.apply(battle.actives[1], "かえんのまもり", count=1)
    t.run_move(battle, 0)
    assert not battle.actives[0].ailment.is_active


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_1ターン目に揮発状態が付与される(hidden_move_name):
    """技を使った1ターン目に対応する揮発状態が付与される"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=[hidden_move_name])],
        team1=[Pokemon("カビゴン")],
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile(hidden_move_name)


@pytest.mark.parametrize("hidden_move_name,defender_name", [
    ("あなをほる", "カビゴン"),
    ("そらをとぶ", "カビゴン"),
    ("ダイビング", "カビゴン"),
    ("シャドーダイブ", "ドガース"),  # ノーマルタイプはゴースト無効なのでどくタイプを使用
])
def test_かくれる_2ターン目に技が発動して揮発状態が解除される(hidden_move_name, defender_name):
    """2ターン目に技が発動し、揮発状態が解除される"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=[hidden_move_name])],
        team1=[Pokemon(defender_name)],
        accuracy=100,
    )
    attacker = battle.actives[0]
    # 1ターン目: 揮発状態が付与される
    t.run_move(battle, 0)
    assert attacker.has_volatile(hidden_move_name)
    # 2ターン目: 技が発動して揮発状態が解除される
    t.run_move(battle, 0)
    assert not attacker.has_volatile(hidden_move_name)
    assert battle.move_executor.move_success


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_強制行動ターンはPPを消費しない(hidden_move_name):
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=[hidden_move_name])],
    )
    attacker = battle.actives[0]
    battle.volatile_manager.apply(attacker, hidden_move_name, count=1)
    initial_pp = attacker.moves[0].pp
    battle.step()
    assert attacker.moves[0].pp == initial_pp


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_潜伏中はコマンドが固定される(hidden_move_name):
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=[hidden_move_name, "なきごえ"])],
    )
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, hidden_move_name, count=1)
    with battle.phase_context("action"):
        commands = battle.available_commands(battle.players[0])
    assert commands == [Command.FORCED]


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_潜伏中は交代できない(hidden_move_name):
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=[hidden_move_name]), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
    )
    battle.volatile_manager.apply(battle.actives[0], hidden_move_name, count=1)
    assert not battle.query.can_switch(battle.players[0])


@pytest.mark.parametrize("hidden_move_name,hit_move_name", [
    ("あなをほる", "じしん"),
    ("そらをとぶ", "かみなり"),
    ("ダイビング", "なみのり"),
])
def test_かくれる_特定技は命中する(hidden_move_name, hit_move_name):
    """潜伏中でも特定技には命中する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=[hit_move_name])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, hidden_move_name, count=1)
    t.run_move(battle, 0)
    assert battle.move_executor.move_success


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_相手が潜伏中でものろい呪いは外れる(hidden_move_name):
    """のろい(ゴーストタイプ＝呪い)は相手を対象にする必中技だが、相手が潜伏中だと
    引き続き外れる（.internal/spec/moves/のろい.md「必中技だが、相手が姿を隠している
    ときは外れる」の既存仕様の回帰防止。使用者のHPも消費されない）"""
    battle = t.start_battle(
        team0=[Pokemon("ゲンガー", move_names=["のろい"])],
        team1=[Pokemon("カビゴン")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, hidden_move_name, count=1)
    max_hp = attacker.max_hp
    t.run_move(battle, 0)
    assert not battle.move_executor.move_success
    assert not defender.has_volatile("のろい")
    assert attacker.hp == max_hp


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_相手が潜伏中でものろい鈍いは成功する(hidden_move_name):
    """のろい(ゴーストタイプ以外＝鈍い)は自分のランク変化のみで相手に直接効果を
    及ぼさないため、相手が潜伏中でも回避判定を受けず成功する
    （fuzz_log seed=2859で発見: MoveData.targetがps-champ-jaデータにより常に"foe"に
    縮約されるため、can_hit_hidden_targetの回避判定に巻き込まれ、無条件で
    「技が外れた」になっていたバグの回帰）"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["のろい"])],
        team1=[Pokemon("カビゴン")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, hidden_move_name, count=1)
    t.run_move(battle, 0)
    assert battle.move_executor.move_success
    assert attacker.boosts["atk"] == 1
    assert attacker.boosts["def"] == 1
    assert attacker.boosts["spe"] == -1


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_相手が潜伏中でも自分を対象とする技は回避判定を受けない(hidden_move_name):
    """相手が潜伏中でも、target="self"の技（こらえる）は相手を狙っていないため
    can_hit_hidden_targetの回避判定の対象外で正常に成功する
    （fuzz_log seed=226で確認されたバグの回帰: AttackContext.defenderが技のtargetに
    関わらず常にfoeを指すため、自己対象技まで誤って回避判定に捕捉されていた）"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["こらえる"])],
        team1=[Pokemon("カビゴン")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, hidden_move_name, count=1)
    t.run_move(battle, 0)
    assert battle.move_executor.move_success
    assert attacker.has_volatile("こらえる")


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_相手が潜伏中でも自陣の場を対象とする技は回避判定を受けない(hidden_move_name):
    """相手が潜伏中でも、target="own_side"の技（リフレクター）は相手を狙っていないため
    can_hit_hidden_targetの回避判定の対象外で正常に成功する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["リフレクター"])],
        team1=[Pokemon("カビゴン")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, hidden_move_name, count=1)
    t.run_move(battle, 0)

    side = battle.get_side(attacker)
    assert side.fields["リフレクター"].is_active


@pytest.mark.parametrize("hidden_move_name", ["あなをほる", "そらをとぶ", "ダイビング", "シャドーダイブ"])
def test_かくれる_通常技は回避する(hidden_move_name):
    """潜伏中は通常技を回避する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(defender, hidden_move_name, count=1)
    t.run_move(battle, 0)
    assert not battle.move_executor.move_success


def test_かなしばり_コマンド制限():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり", "なきごえ"])],
    )
    player = battle.players[0]
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, "かなしばり", move_name="たいあたり")
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    assert all(cmd.index != 0 for cmd in commands)


def test_かなしばり_コマンド制限で他の技は選択可能():
    """かなしばり: 封じた技以外の技は引き続き選択可能"""
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり", "なきごえ"])],
    )
    player = battle.players[0]
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, "かなしばり", move_name="たいあたり")
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    move_commands = [cmd for cmd in commands if cmd.is_move]
    assert any(cmd.index == 1 for cmd in move_commands)


def test_かなしばり_ターン経過で解除():
    n_turn = 1
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ")],
        volatile0={"かなしばり": n_turn}
    )
    mon = battle.actives[0]
    mon.volatiles["かなしばり"].move_name = "たいあたり"
    for _ in range(n_turn):
        assert mon.has_volatile("かなしばり")
        t.end_turn(battle)
    assert not mon.has_volatile("かなしばり")


def test_かなしばり_交代で解除():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"かなしばり": 99},
    )
    mon = battle.actives[0]
    mon.volatiles["かなしばり"].move_name = "たいあたり"
    t.run_switch(battle, 0, 1)
    assert not battle.actives[0].has_volatile("かなしばり")
    t.run_switch(battle, 0, 1)
    assert not battle.actives[0].has_volatile("かなしばり")


def test_かなしばり_実行ブロック():
    """かなしばり: 封じた技の実行をブロックする"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("ピカチュウ")],
    )
    attacker, defender = battle.actives
    battle.volatile_manager.apply(attacker, "かなしばり", move_name="たいあたり")
    t.run_move(battle, 0)
    assert not battle.move_executor.action_success


def test_きゅうしょアップ_交代で解除():
    """きゅうしょアップ: 交代するとリセットされる（揮発状態の共通仕様）"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ"), Pokemon("カビゴン")],
        team1=[Pokemon("ヤドラン")],
        volatile0={"きゅうしょアップ": 2}
    )
    attacker = battle.actives[0]
    assert attacker.has_volatile("きゅうしょアップ")
    t.run_switch(battle, 0, 1)
    # 交代前のポケモンが引っ込んだあとは揮発状態が消えている
    assert not attacker.has_volatile("きゅうしょアップ")


def test_きゅうしょアップ_急所ランク加算():
    """きゅうしょアップ: count値ぶん急所ランクが上昇する"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["でんきショック"])],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"きゅうしょアップ": 2}
    )
    t.run_move(battle, 0)
    assert battle.move_executor.critical_rank == 2


def test_キングシールド_変化技は防がない():
    """キングシールドは変化技（攻撃技でない）を無効化しない"""
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["キノコのほうし"])],
    )
    battle.volatile_manager.apply(battle.actives[1], "キングシールド", count=1)
    t.run_move(battle, 0)
    assert battle.move_executor.move_success


def test_キングシールド_接触技で攻撃を下げる():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
    )
    battle.volatile_manager.apply(battle.actives[1], "キングシールド", count=1)
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["atk"] == -1


def test_キングシールド_非接触では攻撃が下がらない():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["でんきショック"])],
    )
    battle.volatile_manager.apply(battle.actives[1], "キングシールド", count=1)
    t.run_move(battle, 0)
    assert battle.actives[0].boosts["atk"] == 0


def test_こだわり():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    player = battle.players[0]
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, "こだわり", move_name="なきごえ")
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    assert all(cmd.index == 1 for cmd in commands)


def test_こだわり_交代で解除():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ"), Pokemon("ライチュウ")],
        team1=[Pokemon("ピカチュウ")],
        volatile0={"こだわり": 1},
    )
    mon = battle.actives[0]
    mon.volatiles["こだわり"].move_name = "たいあたり"
    t.run_switch(battle, 0, 1)
    assert not battle.actives[0].has_volatile("こだわり")
    t.run_switch(battle, 0, 1)
    assert not battle.actives[0].has_volatile("こだわり")


def test_こだわり_固定技がかなしばりで使えないとわるあがきになる():
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり", "なきごえ"])],
    )
    mon = battle.actives[0]
    battle.volatile_manager.apply(mon, "こだわり", move_name="たいあたり")
    battle.volatile_manager.apply(mon, "かなしばり", move_name="たいあたり")
    with battle.phase_context("action"):
        commands = battle.available_commands(battle.players[0])
    assert commands == [Command.STRUGGLE]


def test_こだわり_固定技のPPが0だとわるあがきになる():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("ピカチュウ")],
    )
    mon = battle.actives[0]
    mon.moves[0].pp = 0
    battle.volatile_manager.apply(mon, "こだわり", move_name="たいあたり")
    with battle.phase_context("action"):
        commands = battle.available_commands(battle.players[0])
    assert commands == [Command.STRUGGLE]


def _選べる技(battle, player_idx=0):
    """選択できる技コマンドの index 一覧。"""
    with battle.phase_context("action"):
        return [c.index for c in battle.available_commands(battle.players[player_idx]) if c.is_regular_move]


@pytest.mark.parametrize("foe_item, foe_move", [
    ("", "はたきおとす"),
    ("", "どろぼう"),
    ("", "ふしょくガス"),
    ("たべのこし", "トリック"),
])
def test_こだわり_持ち物がこだわり系でなくなると解除(foe_item, foe_move):
    """こだわり: 失い方を問わず、持ち物がこだわり系でなくなると全技を選べる"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="こだわりスカーフ", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("カビゴン", item_name=foe_item, move_names=[foe_move])],
        accuracy=100,
    )
    mon = battle.actives[0]
    t.run_move(battle, 0)
    assert _選べる技(battle) == [0]
    t.run_move(battle, 1)
    assert mon.item.name == foe_item
    assert not mon.has_volatile("こだわり")
    assert _選べる技(battle) == [0, 1]


def test_こだわり_なげつけるで持ち物を投げると残らない():
    """こだわり: なげつけるで自分のこだわり系を失った場合も固定されない"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="こだわりスカーフ", move_names=["なげつける", "なきごえ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    assert not battle.actives[0].has_item()
    assert not battle.actives[0].has_volatile("こだわり")


def test_こだわり_別のこだわり系に替わると固定が残る():
    """こだわり: 相手のトリックで別のこだわり系に替わっても、固定された技は変わらない"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="こだわりスカーフ", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("カビゴン", item_name="こだわりメガネ", move_names=["トリック"])],
        accuracy=100,
    )
    t.run_move(battle, 0)
    t.run_move(battle, 1)
    assert battle.actives[0].item.name == "こだわりメガネ"
    assert battle.actives[0].volatiles["こだわり"].move_name == "たいあたり"
    assert _選べる技(battle) == [0]


def test_こだわり_行動前に持ち物を失ったターンの技では固定されない():
    """こだわり: 先にはたきおとすを受けると、同じターンに後から出した技で固定し直されない"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="こだわりハチマキ", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("マニューラ", move_names=["はたきおとす"])],
        volatile0={"こだわり": 1},
        accuracy=100,
    )
    mon = battle.actives[0]
    mon.volatiles["こだわり"].move_name = "たいあたり"
    battle.step()
    assert mon.moves[0].pp < mon.moves[0].data.pp  # 予約した技は出ている
    assert not mon.has_volatile("こだわり")
    assert _選べる技(battle) == [0, 1]


@pytest.mark.parametrize("reason", ["マジックルーム", "ぶきよう"])
def test_こだわり_持ち物が無効の間は働かず有効に戻ると働く(reason):
    """こだわり: 持ち物が無効の間は固定が残ったまま全技を選べ、有効に戻ると再び固定される"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="こだわりスカーフ", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("カビゴン")],
        accuracy=100,
    )
    mon = battle.actives[0]
    t.run_move(battle, 0)
    battle.add_item_disabled_reason(mon, reason)
    assert mon.has_volatile("こだわり")
    assert _選べる技(battle) == [0, 1]
    battle.remove_item_disabled_reason(mon, reason)
    assert _選べる技(battle) == [0]


def test_こだわり_持ち物が無効の間に失っても解除():
    """こだわり: ぶきよう等で無効の持ち物を失った場合も、固定は残らない"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", item_name="こだわりスカーフ", move_names=["たいあたり"])],
        team1=[Pokemon("カビゴン", move_names=["はたきおとす"])],
        accuracy=100,
    )
    mon = battle.actives[0]
    t.run_move(battle, 0)
    battle.add_item_disabled_reason(mon, "ぶきよう")
    t.run_move(battle, 1)
    assert not mon.has_item()
    assert not mon.has_volatile("こだわり")


def test_こだわり_持ち物なしで直接付与しても残り後から持ち物に合わせる():
    """こだわり: 盤面の再現で持ち物が未確定のまま付与でき、こだわり系を設定すれば残り、別の持ち物なら解除"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("カビゴン")],
    )
    mon = battle.actives[0]
    assert battle.set_volatile(mon, "こだわり", move_name="なきごえ")
    battle.set_item(mon, "")
    assert _選べる技(battle) == [1]
    battle.set_item(mon, "こだわりスカーフ")
    assert _選べる技(battle) == [1]
    battle.set_item(mon, "たべのこし")
    assert not mon.has_volatile("こだわり")


def test_こだわり_解除してもごりむちゅうの固定は残る():
    """こだわり: 持ち物を失っても、特性ごりむちゅうによる固定は続く"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", ability_name="ごりむちゅう", item_name="こだわりハチマキ",
                       move_names=["たいあたり", "なきごえ"])],
        team1=[Pokemon("カビゴン", move_names=["はたきおとす"])],
        accuracy=100,
    )
    t.run_move(battle, 0)
    t.run_move(battle, 1)
    assert not battle.actives[0].has_volatile("こだわり")
    assert _選べる技(battle) == [0]


def test_こらえる_ターン終了後にvolatileが解除される():
    """こらえる: ターン終了後にこらえる揮発状態が解除される"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["こらえる"])],
        team1=[Pokemon("カビゴン")],
    )
    attacker = battle.actives[0]
    t.run_move(battle, 0)
    assert attacker.has_volatile("こらえる")

    t.end_turn(battle)

    assert not attacker.has_volatile("こらえる")


def test_こんらん_カウント満了ターンは自傷判定を行わない():
    """こんらん: カウントが0になり解除された最終ターンは、自傷抽選に当たっても自傷しない。

    tick() で解除された直後に自傷判定へ進むと、解除済みのこんらんに対して誤って
    自傷ダメージ・「動けない[こんらん]」ログが発生してしまう不具合の回帰テスト。
    trigger_volatile=True（自傷を強制する設定）にもかかわらず、カウントが1から0に
    なって解除されるターンでは通常通り行動が成功することを確認する。
    """
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ")],
        volatile0={"こんらん": 1}
    )
    attacker, defender = battle.actives
    # 自傷を強制（本来なら自傷するはずの設定）
    battle.test_option.trigger_volatile = True
    t.run_move(battle, 0)
    assert not attacker.has_volatile("こんらん")
    assert battle.move_executor.action_success
    assert attacker.hp == attacker.max_hp


def test_こんらん_カウント満了で解除():
    """こんらん: カウントが0になったときに揮発状態が解除される"""
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ")],
        volatile0={"こんらん": 1}
    )
    attacker, defender = battle.actives
    assert attacker.has_volatile("こんらん")
    t.run_move(battle, 0)
    assert not attacker.has_volatile("こんらん")


def test_こんらん_自傷ダメージ():
    """こんらん: 自傷ダメージ"""
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ")],
        volatile0={"こんらん": 2}
    )
    attacker, defender = battle.actives
    # 自傷を強制
    battle.test_option.trigger_volatile = True
    t.run_move(battle, 0)
    assert not battle.move_executor.action_success
    assert attacker.hp < attacker.max_hp
    assert defender.hp == defender.max_hp


def test_こんらん_通常行動():
    """こんらん: 通常行動可能"""
    battle = t.start_battle(
        team1=[Pokemon("ピカチュウ")],
        team0=[Pokemon("ピカチュウ")],
        volatile0={"こんらん": 2}
    )
    attacker, defender = battle.actives
    # 行動を許可
    battle.test_option.trigger_volatile = False
    t.run_move(battle, 0)
    assert battle.move_executor.action_success
    assert attacker.hp == attacker.max_hp


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
