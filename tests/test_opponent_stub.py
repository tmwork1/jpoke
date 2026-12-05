"""観測の相手代役（`Player.make_opponent_stub`）まわりの下準備のテスト。"""
import types

from jpoke import Player, Pokemon
from jpoke.enums import Command

from . import test_utils as t

def _start():
    return t.start_battle(
        team0=[Pokemon("ピカチュウ"), Pokemon("カビゴン")],
        team1=[Pokemon("ピカチュウ"), Pokemon("カビゴン")],
    )

# ---- build_observation による相手席の代役差し替え ----

_SKIP_TYPES = (type, types.FunctionType, types.BuiltinFunctionType, types.MethodType, types.ModuleType)

def _find_object(root, target) -> list[str] | None:
    """root から到達できるオブジェクトグラフ上で target と同一のオブジェクトを探す。

    見つかればそこまでのパス(文字列のリスト)を返し、なければ None を返す。
    """
    visited: set[int] = set()
    stack: list[tuple[object, list[str]]] = [(root, ["root"])]
    while stack:
        obj, path = stack.pop()
        if obj is target:
            return path
        if obj is None or isinstance(obj, (str, int, float, bool, bytes, _SKIP_TYPES)):
            continue
        if id(obj) in visited:
            continue
        visited.add(id(obj))
        children: list[tuple[object, str]] = []
        if isinstance(obj, dict):
            for k, v in obj.items():
                children.append((k, f"key({k!r})"))
                children.append((v, f"[{k!r}]"))
        elif isinstance(obj, (list, tuple, set, frozenset)):
            children = [(v, f"[{i}]") for i, v in enumerate(obj)]
        else:
            attrs = dict(getattr(obj, "__dict__", {}))
            for cls in type(obj).__mro__:
                for name in getattr(cls, "__slots__", ()):
                    if hasattr(obj, name):
                        attrs[name] = getattr(obj, name)
            children = [(v, f".{k}") for k, v in attrs.items()]
        for v, label in children:
            stack.append((v, path + [label]))
    return None

def _assert_unreachable(obs, real_foe):
    found = _find_object(obs, real_foe)
    assert found is None, "観測から本物の相手に到達できる: " + "".join(found)


def test_available_commands_from_observationで交代候補が空なら補完される():
    battle = _start()
    ply = battle.players[1]
    battle.phase = "switch"
    # 選出を現在の場のポケモンのみに絞り、控えの交代候補を空にする
    battle.player_states[ply].selected_indexes = [battle.player_states[ply].active_index]
    assert battle.available_commands(ply) == []

    battle.from_observation = True
    assert battle.available_commands(ply) == [Command.get_switch_command(1)]


def test_from_observation_Battle_copyで引き継がれる():
    battle = _start()
    assert battle.from_observation is False
    battle.from_observation = True
    assert battle.copy().from_observation is True
    assert battle.copy(omniscient=True).from_observation is True


def test_make_opponent_stub_既定はusernameを引き継いだ素のPlayerでteamは空():
    stub = Player("self").make_opponent_stub("foe")
    assert type(stub) is Player
    assert stub.username == "foe"
    assert stub.team == []


def test_opponent_stubs_copy間で同じPlayerを共有する():
    battle = _start()
    stub = Player("foe")
    battle._opponent_stubs[0] = stub
    copied = battle.copy()
    assert copied._opponent_stubs is not battle._opponent_stubs
    assert copied._opponent_stubs[0] is stub


def test_観測_from_observationフラグ():
    battle = _start()
    me = battle.players[0]
    obs = battle.build_observation(me)
    assert battle.from_observation is False
    assert obs.from_observation is True
    assert obs.copy().from_observation is True
    assert obs.copy(omniscient=True).from_observation is True
    assert obs.build_observation(me).from_observation is True


def test_観測_omniscientコピーでも本物の相手に到達できない():
    battle = _start()
    me, foe = battle.players
    sim = battle.build_observation(me).copy(omniscient=True)
    _assert_unreachable(sim, foe)
    assert sim.from_observation is True


def test_観測_サイドの場が両側にある局面でも本物の相手に到達できない():
    battle = _start()
    me, foe = battle.players
    for mgr in battle.side_managers:
        mgr.apply("リフレクター", 5)
        mgr.apply("ステルスロック", 1)
    obs = battle.build_observation(me)
    _assert_unreachable(obs, foe)
    stub = obs.opponent(me)
    assert obs.side_managers[1].owners == (stub,)
    assert obs.side_managers[1].fields["リフレクター"].owners == (stub,)


def test_観測_実戦のcopyは本物のプレイヤーのまま():
    battle = _start()
    me, foe = battle.players
    copied = battle.copy()
    assert copied.players == (me, foe)
    assert copied.opponent(me) is foe
    assert _find_object(copied, foe) is not None


def test_観測_本物の相手に到達できない():
    battle = _start()
    me, foe = battle.players
    obs = battle.build_observation(me)
    _assert_unreachable(obs, foe)
    assert _find_object(obs, me) is not None  # 探索自体が機能している確認


def test_観測_相手が勝った局面でjudge_winnerが代役を返す():
    battle = _start()
    me, foe = battle.players
    obs = battle.build_observation(me)
    for mon in obs.player_states[me].team:
        obs.modify_hp(mon, v=-mon.hp)
    assert obs.judge_winner() is obs.opponent(me)


def test_観測_相手が勝った局面でも本物の相手に到達できない():
    battle = _start()
    me, foe = battle.players
    battle.turn_controller.begin_deferred_winner_log()  # 保留中の勝敗ログも付け替え対象にする
    for mon in battle.player_states[me].team:
        battle.modify_hp(mon, v=-mon.hp)
    assert battle.judge_winner() is foe
    assert battle.turn_controller._pending_winner_log is not None
    obs = battle.build_observation(me)
    _assert_unreachable(obs, foe)
    assert obs.winner is obs.opponent(me)


def test_観測_相手は代役でteamが空():
    battle = _start()
    me, foe = battle.players
    obs = battle.build_observation(me)
    stub = obs.opponent(me)
    assert stub is not foe
    assert stub.team == []
    assert stub.username == foe.username
    assert obs.opponent(stub) is me


def test_観測_連続する観測で代役が同一():
    battle = _start()
    me = battle.players[0]
    assert battle.build_observation(me).opponent(me) is battle.build_observation(me).opponent(me)
