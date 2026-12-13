"""状態異常ハンドラの単体テスト"""
import enum

from jpoke.core.event_logger import EventLog
from jpoke.core.handler import Handler, RegisteredHandler
from jpoke.core.replay import RecordedCommand
from jpoke.core.player import Player
from jpoke.enums import Event, Interrupt
from jpoke.model import Pokemon

from . import test_utils as t

# 共有されていても問題ない型（不変オブジェクト・設計上共有する参照）
_ATOMIC_TYPES = (str, int, float, bool, bytes, type(None), frozenset, enum.Enum)

def _is_shared_ok(obj) -> bool:
    """コピー間で同一オブジェクトを共有してよいかを判定する。"""
    if isinstance(obj, _ATOMIC_TYPES):
        return True
    if callable(obj) and not hasattr(obj, "__dict__"):
        # 関数・メソッド・組み込み呼び出し可能オブジェクト
        return True
    cls = type(obj)
    module = getattr(cls, "__module__", "")
    # 図鑑・技・特性・アイテム等の静的データは共有が正
    if module.startswith("jpoke.data"):
        return True
    # Player（およびそのサブクラス）と Handler 定義はコピー間で共有する設計
    # EventLog / RecordedCommand は frozen で、ログの浅い複製により要素を共有する設計
    if isinstance(obj, (Player, Handler, EventLog, RecordedCommand)):
        return True
    if callable(obj):
        return True
    return False

def _find_shared_mutables(old, new, path="battle", seen=None, findings=None):
    """コピー元とコピー先のオブジェクトグラフを並行に歩き、
    可変オブジェクトが共有されているパスを列挙する。"""
    if seen is None:
        seen = set()
    if findings is None:
        findings = []

    pair = (id(old), id(new))
    if pair in seen:
        return findings
    seen.add(pair)

    if old is None and new is None:
        return findings

    if old is new:
        if not isinstance(old, tuple) and not _is_shared_ok(old):
            findings.append(f"{path}: {type(old).__name__} が共有されている")
            return findings
        if not isinstance(old, tuple):
            return findings
        # 不変コンテナ（tuple）は中身を検査する

    if isinstance(old, (list, tuple)):
        if len(old) == len(new):
            for i, (o, n) in enumerate(zip(old, new)):
                _find_shared_mutables(o, n, f"{path}[{i}]", seen, findings)
        else:
            findings.append(f"{path}: 要素数が異なる ({len(old)} != {len(new)})")
        return findings

    if isinstance(old, dict):
        if set(map(id, old)) == set(map(id, new)) or set(old) == set(new):
            for key in old:
                _find_shared_mutables(
                    old[key], new[key], f"{path}[{key!r}]", seen, findings
                )
        return findings

    if isinstance(old, (set, frozenset)) or _is_shared_ok(old):
        return findings

    # 通常のオブジェクト: __dict__ を並行に歩く
    old_vars = getattr(old, "__dict__", None)
    new_vars = getattr(new, "__dict__", None)
    if old_vars and new_vars is not None:
        for key in old_vars:
            if key in new_vars:
                _find_shared_mutables(
                    old_vars[key], new_vars[key], f"{path}.{key}", seen, findings
                )
    return findings

def _start_with_logs():
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("フシギダネ")],
        accuracy=100,
    )
    t.run_move(battle, 0)
    return battle

# ── 技スロットの同一性・技名管理（last_move / pp_consumed_move_name / selected_move_name）──

def _step(battle, cmd0, cmd1):
    """両プレイヤーのコマンドを指定して1ターン進める。"""
    battle.step({battle.players[0]: cmd0, battle.players[1]: cmd1})

def _slot_pp(battle) -> list[list[tuple[str, int]]]:
    """全ポケモンの技スロット(技名, PP)を列挙する。"""
    return [
        [(m.name, m.pp) for m in mon.moves]
        for pl in battle.players
        for mon in battle.player_states[pl].team
    ]

def _run_ab(team0, team1, pre, post):
    """途中で copy した盤面（B）と copy しない盤面（A）を同じコマンド列で進め、技スロットPPを返す。"""
    battle = t.start_battle(team0, team1, damage_roll="min")
    for c0, c1 in pre:
        _step(battle, c0, c1)
    copied = battle.copy()
    for c0, c1 in post:
        _step(battle, c0, c1)
        _step(copied, c0, c1)
    return _slot_pp(battle), _slot_pp(copied)


def test_Enumは同一性ハッシュで辞書と集合のキーに使える():
    """イベント・コマンド等の Enum は object.__hash__ を使うが、キーとしての振る舞いは変わらない。"""
    from jpoke.enums import Command, LogCode
    assert {Event.ON_TURN_END: 1}[Event.ON_TURN_END] == 1
    assert Interrupt.NONE in {Interrupt.NONE}
    assert len({Command.get_switch_command(0), Command.get_switch_command(0)}) == 1
    assert hash(LogCode.GAME_STARTED) == object.__hash__(LogCode.GAME_STARTED)
    assert Event.ON_TURN_END != Event.ON_SWITCH_IN


def test_Pokemon_copy後もlast_moveが技スロットと同一オブジェクト():
    from jpoke.enums import Command
    battle = t.start_battle(
        [Pokemon("ピカチュウ", move_names=["でんこうせっか", "10まんボルト"])],
        [Pokemon("カビゴン", move_names=["のしかかり", "ねむる"])],
        damage_roll="min",
    )
    # 追加効果のない でんこうせっか を使う（10まんボルトのまひでカビゴンが
    # 行動不能になると last_move が None のままになり、テストが乱数で落ちる）
    _step(battle, Command.get_move_command(0), Command.get_move_command(0))
    for b in (battle, battle.copy()):
        for mon in b.actives:
            assert mon.last_move is not None
            assert any(mon.last_move is m for m in mon.moves)


def test_Pokemon_copy後もうらみが技スロットのPPを減らす():
    from jpoke.enums import Command
    mv = Command.get_move_command
    # うらみ側はゴーストタイプにする。のしかかりが急所に当たるとピカチュウ等は倒れて
    # 対戦が終わり、うらみが使われずテストが乱数で落ちるため（約5%）。
    # 無効化されても技のPPは消費されるので、期待値は変わらない。
    a, b = _run_ab(
        [Pokemon("ゲンガー", move_names=["うらみ", "でんこうせっか"])],
        [Pokemon("カビゴン", move_names=["のしかかり", "ねむる"])],
        pre=[(mv(1), mv(0))], post=[(mv(0), mv(0))],
    )
    assert a == b
    # のしかかり2回使用(-2) + うらみ(-4)
    from jpoke.model import Move
    assert dict(b[1])["のしかかり"] == Move("のしかかり").data.pp - 6


def test_Pokemon_copy後もさいはいが技スロットのPPを消費する():
    from jpoke.enums import Command
    mv = Command.get_move_command
    a, b = _run_ab(
        [Pokemon("ピカチュウ", move_names=["さいはい", "でんこうせっか"])],
        [Pokemon("カビゴン", move_names=["のしかかり", "ねむる"])],
        pre=[(mv(1), mv(0))], post=[(mv(0), mv(1))],
    )
    assert a == b


def test_Pokemon_copy後もヒメリのみが技スロットのPPを回復する():
    from jpoke.enums import Command
    mv = Command.get_move_command
    kab = Pokemon("カビゴン", item_name="ヒメリのみ", move_names=["のしかかり", "ねむる"])
    kab.moves[0].pp = 5
    a, b = _run_ab(
        [Pokemon("ピカチュウ", move_names=["うらみ", "でんこうせっか"])],
        [kab],
        pre=[(mv(1), mv(0))], post=[(mv(0), mv(0))],
    )
    assert a == b


def test_Pokemon_copy後もへんしん中のlast_moveがpre_transform_movesと同一オブジェクト():
    from jpoke.enums import Command
    battle = t.start_battle(
        [Pokemon("メタモン", move_names=["へんしん"])],
        [Pokemon("カビゴン", move_names=["のしかかり", "ねむる"])],
        damage_roll="min",
    )
    _step(battle, Command.get_move_command(0), Command.get_move_command(0))
    mon = battle.actives[0]
    assert mon.pre_transform_moves is not None
    for b in (battle, battle.copy()):
        mon = b.actives[0]
        assert mon.last_move is mon.pre_transform_moves[0]
        assert mon.find_move(mon.pp_consumed_move_name) is mon.pre_transform_moves[0]


def test_Pokemon_copy後も技リストの別名関係が保たれる():
    """技リストが moves と変身前の技（memory）の両方から参照されている場合、
    複製後も同じリストを指す（複製の高速経路でもコンテナの同一性を memo で保つ）。"""
    from copy import deepcopy
    mon = Pokemon("メタモン", move_names=["へんしん"])
    mon.pre_transform_moves = mon.moves
    copied = deepcopy(mon)
    assert copied.moves is copied.pre_transform_moves
    assert copied.moves is not mon.moves
    assert copied.moves[0] is not mon.moves[0]


def test_Pokemon_find_move_へんしん中は現在の技を優先し無ければ変身前の技を返す():
    mon = Pokemon("メタモン", move_names=["へんしん"])
    original = mon.moves[0]
    assert mon.find_move("へんしん") is original
    assert mon.find_move(None) is None
    assert mon.find_move("わるあがき") is None
    from jpoke.model import Move
    mon.pre_transform_moves = mon.moves
    mon.moves = [Move("のしかかり")]
    assert mon.find_move("のしかかり") is mon.moves[0]
    assert mon.find_move("へんしん") is original


def test_RegisteredHandler_deepcopy後もhandlerは同一オブジェクト():
    """RegisteredHandler の複製では frozen な Handler を共有し、主体だけ付け替える。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ", item_name="たべのこし")],
        team1=[Pokemon("フシギダネ")],
    )
    new = old.copy()

    old_rh = old.events.handlers[Event.ON_TURN_END][0]
    new_rh = new.events.handlers[Event.ON_TURN_END][0]
    assert isinstance(new_rh, RegisteredHandler)
    assert new_rh is not old_rh
    assert new_rh.handler is old_rh.handler
    assert new_rh.registered_subject is new.actives[0]


def test_build_observation_decision_randomは共有されrandomは独立する():
    """観測の構築では decision_random を本体と共有し、random は独立した複製になる。"""
    battle = _start_with_logs()
    observer = battle.players[0]

    obs = battle.build_observation(observer)

    assert obs.decision_random is battle.decision_random
    assert obs.random is not battle.random
    assert obs.random.getstate() == battle.random.getstate()


def test_build_replay_data_チームのスナップショットは呼び出しごとに独立している():
    """リプレイ用のチームスナップショットは盤面の複製で共有されるが、利用者に渡す
    リストは毎回新しく作られるため、書き換えても盤面側に影響しない。"""
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("フシギダネ")],
    )
    data = battle.build_replay_data()
    data.teams[0][0]["name"] = "改ざん"
    data.teams[0].clear()
    again = battle.copy().build_replay_data()
    assert again.teams[0][0]["name"] == "ピカチュウ"
    assert again.teams[0][0]["moves"] == ["たいあたり"]


def test_copy_logsFalseで複製元のログオブジェクトが差し替わらない():
    """copy(copy_logs=False) は複製元のログを一時的にも差し替えない（同一性・内容とも不変）。"""
    old = _start_with_logs()
    orig_logger, orig_cmds = old.event_logger, old.command_log
    orig_logs = list(orig_logger.logs)

    new = old.copy(copy_logs=False)

    assert old.event_logger is orig_logger
    assert old.command_log is orig_cmds
    assert old.event_logger.logs == orig_logs
    assert new.event_logger.logs == []
    assert new.event_logger._next_seq == 0


def test_copy_logsFalseで複製元のログが変更されずかつ複製先への書き込みが波及しない():
    """copy_logs=False で複製した後、複製元のログ内容が変わらないこと、
    かつ複製先へ書き込んでも複製元へ波及しないことを確認する（r7-8回帰）。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("フシギダネ")],
        accuracy=100,
    )
    t.run_move(old, 0)
    old_logs_before = list(old.event_logger.logs)

    new = old.copy(copy_logs=False)

    # 複製直後、複製元のログは変更されていない
    assert old.event_logger.logs == old_logs_before

    # 複製先へ書き込んでも複製元は汚染されない
    t.run_move(new, 0)
    assert new.event_logger.logs
    assert old.event_logger.logs == old_logs_before


def test_copy_logsFalseで複製先のログが空になる():
    """copy_logs=False の場合、複製先の event_logger/command_log は
    対戦開始からの履歴を引き継がず空で始まることを確認する（r7-8回帰）。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("フシギダネ")],
        accuracy=100,
    )
    t.run_move(old, 0)
    assert old.event_logger.logs

    new = old.copy(copy_logs=False)

    assert new.event_logger.logs == []
    assert new.command_log == []
    # 複製先は複製元と独立した新規のログオブジェクトを持つ（共有参照ではない）
    assert new.event_logger is not old.event_logger
    assert new.command_log is not old.command_log


def test_copy_logsTrueで従来通りログの全履歴が引き継がれる():
    """copy_logs=True（既定）の場合、event_logger/command_log の
    対戦開始からの全履歴が複製先に引き継がれることを確認する（r7-8回帰）。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["たいあたり"])],
        team1=[Pokemon("フシギダネ")],
        accuracy=100,
    )
    t.run_move(old, 0)
    assert old.event_logger.logs

    new = old.copy()

    assert len(new.event_logger.logs) == len(old.event_logger.logs)
    assert new.event_logger is not old.event_logger
    assert new.event_logger.logs == old.event_logger.logs


def test_copy_reseedで派生シードによる乱数系列になり元の乱数は消費されない():
    """reseed=True は元のシードと派生回数から決まる系列を使い、元の乱数状態を進めない。"""
    from random import Random

    old = _start_with_logs()
    state_before = old.random.getstate()
    decision_before = old.decision_random.getstate()
    count = old._reseed_count

    new = old.copy(reseed=True)

    expected_seed = hash((old.seed, count + 1)) & 0xFFFFFFFF
    assert old._reseed_count == count + 1
    assert new.seed == expected_seed
    assert new.random.random() == Random(expected_seed).random()
    assert (
        new.decision_random.random()
        == Random((expected_seed + 0x9E3779B9) & 0xFFFFFFFF).random()
    )
    assert old.random.getstate() == state_before
    assert old.decision_random.getstate() == decision_before


def test_copy_ハンドラ主体の付け替えが複製元に影響しない():
    """盤面の複製でハンドラ主体を memo で付け替えても、複製元のハンドラは元の個体を指す。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ", item_name="たべのこし")],
        team1=[Pokemon("フシギダネ", item_name="たべのこし")],
    )
    new = old.copy()
    for event, handlers in old.events.handlers.items():
        for old_rh, new_rh in zip(handlers, new.events.handlers[event]):
            if isinstance(old_rh.registered_subject, int):
                assert new_rh.registered_subject == old_rh.registered_subject
                continue
            seat = old.index_of_mon(old_rh.registered_subject)
            assert old_rh.registered_subject in old.state(seat).team
            assert new_rh.registered_subject in new.state(seat).team
    assert "_subjects_remapped" not in vars(new.events)


def test_copy_ログ追記が複製元に影響しない():
    """copy() 後に複製先へログを追記しても複製元のログ・採番は変わらない。"""
    old = _start_with_logs()
    n_logs = len(old.event_logger.logs)
    n_cmds = len(old.command_log)
    next_seq = old.event_logger._next_seq

    new = old.copy()
    assert new.event_logger.logs is not old.event_logger.logs
    assert new.command_log is not old.command_log
    assert new.event_logger._next_seq == next_seq

    t.run_move(new, 0)

    assert len(new.event_logger.logs) > n_logs
    assert len(old.event_logger.logs) == n_logs
    assert old.event_logger._next_seq == next_seq
    assert len(old.command_log) == n_cmds
    # 複製元への追記も複製先に影響しない
    t.run_move(old, 0)
    assert len(old.event_logger.logs) > n_logs
    assert len(new.event_logger.logs) > n_logs


def test_copy_乱数が元と同じ系列を返しかつ独立している():
    """copy() 後の random/decision_random は複製時点の状態から元と同じ系列を返し、
    片方を進めても他方に影響しない。"""
    old = _start_with_logs()
    old.random.random()
    old.random.gauss(0, 1)  # gauss_next を残した状態でも引き継がれる
    old.decision_random.random()

    new = old.copy()

    assert new.random is not old.random
    assert new.decision_random is not old.decision_random
    assert new.random.getstate() == old.random.getstate()
    assert new.decision_random.getstate() == old.decision_random.getstate()

    seq_old = [old.random.random() for _ in range(5)]
    # 元だけ進めても複製先は複製時点のまま
    seq_new = [new.random.random() for _ in range(5)]
    assert seq_new == seq_old
    dseq_old = [old.decision_random.random() for _ in range(3)]
    dseq_new = [new.decision_random.random() for _ in range(3)]
    assert dseq_new == dseq_old


def test_mon():
    """pokemonのコピーが正しく行われることを確認する。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ", item_name="たべのこし"), Pokemon("ヒトカゲ")],
        team1=[Pokemon("フシギダネ")],
    )
    new = old.copy()

    assert new is not old
    assert new.actives[0] is not old.actives[0]
    assert new.actives[0].item.name == "たべのこし"
    assert new.actives[0].item is not old.actives[0].item
    assert new._player_states[0].team[0] is not old._player_states[0].team[0]

    old_handler = old.events.handlers[Event.ON_TURN_END][0]
    new_handler = new.events.handlers[Event.ON_TURN_END][0]
    assert old_handler is not new_handler
    assert new_handler.registered_subject is new.actives[0]

    # コピー後のEventContextでハンドラが正しく除去されることを確認する
    t.run_switch(new, 0, 1)
    assert new.actives[0].name == "ヒトカゲ"
    assert new.events.handlers == {}


def test_terrain():
    """地形のコピーが正しく行われることを確認する。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("フシギダネ")],
        terrain=("グラスフィールド", 2),
    )
    old.actives[0].hp = 1
    assert Event.ON_TURN_END in old.events.handlers

    new = old.copy()
    assert new.terrain is not old.terrain

    t.end_turn(new)
    assert new.terrain.count == 1
    assert old.terrain.count == 2
    assert old.actives[0].hp == 1
    assert new.actives[0].hp > 1


def test_weather():
    """天候のコピーが正しく行われることを確認する。"""
    old = t.start_battle(
        team0=[Pokemon("ピカチュウ")],
        team1=[Pokemon("フシギダネ")],
        weather=("すなあらし", 2),
    )
    new = old.copy()
    assert new.weather is not old.weather

    # newの天候が正しく機能することを確認する
    t.end_turn(new)
    assert new.weather.count == 1
    assert old.weather.count == 2
    assert new.actives[0].hp < new.actives[0].max_hp
    assert old.actives[0].hp == old.actives[0].max_hp


def test_コピー後に可変状態が共有されない():
    """Battle.copy() 後、元と複製の間で可変オブジェクトが共有されないことを
    オブジェクトグラフ走査で機械的に検証する（新規属性の追加にも自動追従する）。"""
    old = t.start_battle(
        team0=[
            Pokemon("ピカチュウ", item_name="たべのこし", move_names=["たいあたり"]),
            Pokemon("ヒトカゲ"),
        ],
        team1=[Pokemon("フシギダネ", move_names=["やどりぎのタネ"])],
        weather=("すなあらし", 3),
        terrain=("グラスフィールド", 3),
        accuracy=100,
    )
    t.run_move(old, 0)

    new = old.copy()

    findings = _find_shared_mutables(old, new)
    assert not findings, (
        "コピー間で共有されている可変オブジェクト:\n" + "\n".join(findings)
    )


def test_木探索用の観測でswitchフェーズ中の相手コマンドがrequired_command_typeでフィルタされる():
    """相手のベンチが公開済みでも、switch フェーズ中に required_command_type が
    "move" の間は観測される相手の合法手に SWITCH コマンドが混入しないことを確認する。

    修正前は公開状況（revealed）のみでフィルタしており、木探索が
    battle.available_commands(opponent) をそのまま itertools.product() 等に
    渡すと sim.step() の validate_command() に弾かれて ValueError になっていた
    （.internal/review/code/tree_search.md CRIT-1）。
    """
    battle = t.start_battle(
        team0=[Pokemon("ピカチュウ", move_names=["とんぼがえり"]), Pokemon("ライチュウ")],
        team1=[Pokemon("ゼニガメ", move_names=["たいあたり"]), Pokemon("カメックス")],
        accuracy=100,
    )
    player0, player1 = battle.players
    # player1のベンチ（カメックス）と技（たいあたり）が既に公開済みという想定
    battle.player_states[player1].team[1].revealed = True
    battle.actives[1].moves[0].revealed = True
    # player0が先攻でこのターンの行動順が確定している想定
    battle.turn_controller.action_order = [0, 1]
    # 通常のターン開始時にresolve_command("action")が記録するスナップショットを再現する
    # （ベンチが生存しているためSWITCH_xも含む）
    battle.player_states[player1].last_available_commands = (
        battle.command_manager.available_action_commands(player1)
    )

    t.run_move(battle, 0)
    assert battle.player_states[player0].interrupt == Interrupt.PIVOT

    captured = {}
    original_choose = player0.choose_command

    def spy_choose(b):
        if b.phase == "switch":
            opponent = b.opponent(player0)
            captured["commands"] = b.available_commands(opponent)
            captured["required_command_type"] = b.player_states[opponent].required_command_type
        return original_choose(b)

    player0.choose_command = spy_choose

    battle.switch_manager.run_interrupt_switch(Interrupt.PIVOT)

    assert captured["required_command_type"] == "move"
    assert captured["commands"]
    assert all(cmd.is_move for cmd in captured["commands"])
