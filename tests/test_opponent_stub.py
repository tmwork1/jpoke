"""観測の相手代役（`Player.make_opponent_stub`）まわりの下準備のテスト。"""
from jpoke import Player, Pokemon
from jpoke.enums import Command

from . import test_utils as t

def _start():
    return t.start_battle(
        team0=[Pokemon("ピカチュウ"), Pokemon("カビゴン")],
        team1=[Pokemon("ピカチュウ"), Pokemon("カビゴン")],
    )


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
