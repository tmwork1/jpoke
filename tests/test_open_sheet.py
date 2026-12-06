"""open sheet 制（BattleOption.open_sheet）のテスト。

open sheet 制では、選出段階から相手チーム全員の特性・持ち物・技・テラスタイプが
観測で見える。一方、性格・努力値・選出は従来どおり隠れる。
"""
from jpoke.core import Battle, Player
from jpoke.core.replay import BattleReplayData, replay_battle
from jpoke.enums import Command
from jpoke.model import Pokemon

from . import test_utils as t

def _build_team() -> list[Pokemon]:
    """非公開情報を多く持つ相手チーム（2匹）を構築する。"""
    mons = [
        Pokemon(
            "ピカチュウ",
            nature="ようき",
            ability_name="せいでんき",
            item_name="たべのこし",
            move_names=["でんこうせっか", "10まんボルト", "かみなり", "ボルテッカー"],
            tera_type="ほのお",
        ),
        Pokemon(
            "フシギダネ",
            nature="ずぶとい",
            ability_name="しんりょく",
            item_name="オボンのみ",
            move_names=["たいあたり", "つるのムチ", "やどりぎのタネ", "はっぱカッター"],
            tera_type="みず",
        ),
    ]
    mons[0].set_evs_at(0, 10)
    return mons

class _SpyPlayer(Player):
    """選出・行動選択時に渡された観測盤面を記録するプレイヤー。"""

    def __init__(self, username: str):
        super().__init__(username)
        self.selection_obs: Battle | None = None
        self.command_obs: Battle | None = None

    def choose_selection(self, battle: Battle) -> list[int]:
        self.selection_obs = battle
        return list(range(len(self.team)))

    def choose_command(self, battle: Battle) -> Command:
        self.command_obs = battle
        return battle.available_commands(self)[0]

def _start_spy_battle(open_sheet: bool) -> tuple[Battle, _SpyPlayer, _SpyPlayer]:
    """スパイプレイヤー同士で対戦を開始し、1ターン進める。"""
    spy0 = _SpyPlayer("Player 1")
    spy1 = _SpyPlayer("Player 2")
    spy0.team = [Pokemon("カビゴン", move_names=["のしかかり"])]
    spy1.team = _build_team()
    battle = Battle(spy0, spy1, n_selected=2, seed=0, damage_roll="min",
                    accuracy_fix_threshold=1, open_sheet=open_sheet)
    battle.start()
    battle.step()
    return battle, spy0, spy1

def _opp_team(obs: Battle, observer: Player) -> list[Pokemon]:
    return obs.player_states[obs.opponent(observer)].team

def _assert_sheet_visible(obs: Battle, observer: Player, real_team: list[Pokemon]):
    """観測側の相手チームの特性・持ち物・技・テラスタイプが本物と一致する。"""
    seen_team = _opp_team(obs, observer)
    assert len(seen_team) == len(real_team)
    for seen, real in zip(seen_team, real_team):
        assert seen.ability.name == real.ability.name
        assert seen.item.name == real.item.name
        assert [m.name for m in seen.moves] == [m.name for m in real.moves]
        assert len(seen.moves) == 4
        assert seen.tera_type == real.tera_type


def test_open_sheet_startbattleで指定できる():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン")],
        team1=_build_team(),
        open_sheet=True,
    )
    observer, _ = battle.players
    obs = battle.build_observation(observer)

    assert battle.option.open_sheet is True
    _assert_sheet_visible(obs, observer, battle.player_states[battle.players[1]].team)


def test_open_sheet_キー無しの古いリプレイデータからも復元できる():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["のしかかり"])],
        team1=[Pokemon("コラッタ", level=1, move_names=["たいあたり"])],
    )
    player0, player1 = battle.players
    battle.step({player0: Command.MOVE_0, player1: Command.MOVE_0})

    data = battle.build_replay_data()
    del data.battle_option["open_sheet"]  # open_sheet 導入前のデータを模す
    replayed = replay_battle(data)

    assert replayed.option.open_sheet is False
    assert replayed.judge_winner() is not None


def test_open_sheet_でも性格と努力値は隠れる():
    battle, spy0, _ = _start_spy_battle(open_sheet=True)

    for obs in (spy0.selection_obs, spy0.command_obs):
        for seen in _opp_team(obs, spy0):
            assert seen._nature == "まじめ"
            assert seen._evs == [0] * 6


def test_open_sheet_でも未登場の選出は隠れる():
    battle, spy0, spy1 = _start_spy_battle(open_sheet=True)

    obs = spy0.command_obs
    state = obs.player_states[obs.opponent(spy0)]
    # 本物は2匹とも選出済みだが、観測では場に出た1匹だけが見える
    assert battle.player_states[spy1].selected_indexes == [0, 1]
    assert state.selected_indexes == [0]
    assert not state.team[1].revealed


def test_open_sheet_で相手の場のポケモンの技コマンドが全て合法手に含まれる():
    battle, spy0, spy1 = _start_spy_battle(open_sheet=True)

    obs = spy0.command_obs
    opponent = obs.opponent(spy0)
    commands = obs.available_commands(opponent)
    all_moves = {Command.MOVE_0, Command.MOVE_1, Command.MOVE_2, Command.MOVE_3}

    assert all_moves <= set(commands)


def test_open_sheet_リプレイデータで保持される():
    battle = t.start_battle(
        team0=[Pokemon("カビゴン", move_names=["のしかかり"])],
        team1=[Pokemon("コラッタ", level=1, move_names=["たいあたり"])],
        open_sheet=True,
    )
    player0, player1 = battle.players
    battle.step({player0: Command.MOVE_0, player1: Command.MOVE_0})

    data = battle.build_replay_data()
    assert data.battle_option["open_sheet"] is True

    restored = BattleReplayData.from_dict(data.to_dict())
    assert restored.battle_option["open_sheet"] is True
    replayed = replay_battle(restored)
    assert replayed.option.open_sheet is True


def test_open_sheet_無効の既定では相手の情報が隠れる():
    battle, spy0, _ = _start_spy_battle(open_sheet=False)

    assert battle.option.open_sheet is False
    for obs in (spy0.selection_obs, spy0.command_obs):
        for seen in _opp_team(obs, spy0):
            assert not seen.ability.revealed
            assert not seen.item.revealed
            assert not any(m.revealed for m in seen.moves)
            assert seen.tera_type == seen.base_types[0]
    # 行動フェーズでは未公開の技が見えない
    assert all(len(seen.moves) == 0 for seen in _opp_team(spy0.command_obs, spy0))


def test_open_sheet_行動フェーズの観測で未登場の相手も含め全員の情報が見える():
    battle, spy0, spy1 = _start_spy_battle(open_sheet=True)
    real_team = battle.player_states[spy1].team

    assert spy0.command_obs is not None
    assert spy0.command_obs.phase == "action"
    _assert_sheet_visible(spy0.command_obs, spy0, real_team)
    # 控え（未登場）のフシギダネも見えている
    assert not real_team[1].revealed


def test_open_sheet_選出フェーズの観測で相手全員の情報が見える():
    battle, spy0, spy1 = _start_spy_battle(open_sheet=True)
    real_team = battle.player_states[spy1].team

    assert spy0.selection_obs is not None
    assert spy0.selection_obs.phase == "selection"
    _assert_sheet_visible(spy0.selection_obs, spy0, real_team)
