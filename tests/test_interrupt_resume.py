"""割り込み交代待ちの盤面から再開する `Battle.step()` のテスト。

探索 sim 内でとんぼがえり等の割り込み交代が起き、その交代先を木探索で決める
（入れ子探索）と、ターン途中の盤面のコピーから `step()` が呼ばれる。この再開 step で
渡したコマンドが余って次の行動順決定や次ターンで技スロットとして解決され、
IndexError（`resolve_move_at`）や誤った行動になっていた不具合の回帰テスト。
"""
from jpoke import Battle, Player, Pokemon
from jpoke.enums import Command

from . import test_utils as t

class _CapturePlayer(Player):
    """割り込み交代を求められたときの盤面のコピーを保存し、合法手の先頭を返す。"""

    def __init__(self, username: str):
        super().__init__(username)
        self.boards: list[Battle] = []

    def choose_command(self, battle: Battle) -> Command:
        if battle.phase == "switch":
            self.boards.append(battle.copy())
        return super().choose_command(battle)

def _start(me: Player, foe: Player) -> Battle:
    """自分の先頭が相手より速いとんぼがえり使い、相手の技と控えは公開済みの対戦。"""
    me.team = [
        Pokemon("ピカチュウ", move_names=["とんぼがえり"]),
        Pokemon("カビゴン", move_names=["たいあたり"]),
    ]
    foe.team = [
        Pokemon("カビゴン", move_names=["はねる", "たいあたり"]),
        Pokemon("ピカチュウ", move_names=["たいあたり"]),
    ]
    battle = Battle(me, foe, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    for mon in battle.get_team(foe):
        mon.revealed = True
        for move in mon.moves:
            move.revealed = True
    return battle

def _observe(battle: Battle, me: Player) -> Battle:
    """実戦の行動選択と同じ準備をして観測を作る。"""
    with battle.phase_context("action"):
        for ply in battle.players:
            state = battle.player_states[ply]
            state.last_available_commands = battle.available_commands(ply)
            state.required_command_type = "any"
        return battle.build_observation(me)

def _pivot_board_in_sim(damage: int) -> tuple[Battle, Player, Player]:
    """探索 sim 内で自分がとんぼがえりを使い、交代先を求められた盤面を返す。

    sim は観測のコピーなので、まだ行動していない相手の予約コマンドが残っている。
    """
    me, foe = _CapturePlayer("me"), Player("foe")
    battle = _start(me, foe)
    sim = _observe(battle, me).copy()
    stub = sim.opponent(me)
    t.fix_damage(sim, damage)
    sim.step({me: Command.MOVE_0, stub: Command.MOVE_1})
    board = me.boards[-1]
    return board, me, board.opponent(me)

def _reserved(board: Battle) -> list[list[Command]]:
    return [list(state.reserved_commands) for state in board.states]


def test_とんぼがえり_再開stepで予約済みの相手に渡したコマンドは捨てられる():
    board, me, foe = _pivot_board_in_sim(damage=1)
    assert _reserved(board)[1] == [Command.MOVE_1]

    # 相手は本来のコマンド（たいあたり）を予約済みなので、渡した交代は使われない
    board.step({me: Command.SWITCH_1, foe: Command.SWITCH_1})

    assert board.get_active(me).name == "カビゴン"
    assert board.get_active(foe).name == "カビゴン"
    assert board.get_active(foe).moves[1].pp == board.get_active(foe).moves[1].data.pp - 1
    assert _reserved(board) == [[], []]


def test_とんぼがえり_再開stepで余ったコマンドが次ターンにIndexErrorにならない():
    board, me, foe = _pivot_board_in_sim(damage=1)

    # 範囲外の技スロット。修正前は予約に残り、次ターンの行動順決定で IndexError だった
    board.step({me: Command.SWITCH_1, foe: Command.MOVE_3})
    # 次ターン（探索の内側 ply と同じく action の合法手を指定する）
    for state in board.states:
        state.required_command_type = "any"
    board.step({me: Command.MOVE_0, foe: Command.MOVE_0})

    assert board.get_active(foe).name == "カビゴン"
    assert _reserved(board) == [[], []]


def test_とんぼがえり_再開stepで割り込みの無い席の型違いコマンドは検証されない():
    board, me, foe = _pivot_board_in_sim(damage=1)
    board.player_states[foe].required_command_type = "move"

    # 修正前は InvalidCommandError（入れ子探索が相手に交代コマンドを渡していた）
    board.step({me: Command.SWITCH_1, foe: Command.SWITCH_1})

    assert board.get_active(me).name == "カビゴン"


def test_とんぼがえり_観測から再開すると倒した相手の行動枠は飛ばされる():
    me, foe = _CapturePlayer("me"), Player("foe")
    battle = _start(me, foe)
    t.fix_damage(battle, 999)
    battle.step({me: Command.MOVE_0, foe: Command.MOVE_0})
    board = me.boards[0]
    stub = board.opponent(me)

    # 相手の交代は行動順の決定後なので捨てられ、予約が空の相手の行動枠は飛ばす
    # （修正前は渡した交代コマンドを pop して瀕死判定で飛ばしていた）
    board.step({me: Command.SWITCH_1, stub: Command.SWITCH_1})

    assert board.get_active(me).name == "カビゴン"
    assert board.get_active(stub).name == "ピカチュウ"  # 瀕死交代（代役が先頭を選ぶ）
    assert _reserved(board) == [[], []]


def test_とんぼがえり_観測から再開すると隠された相手の行動を渡したコマンドで補う():
    me, foe = _CapturePlayer("me"), Player("foe")
    battle = _start(me, foe)
    t.fix_damage(battle, 1)
    battle.step({me: Command.MOVE_0, foe: Command.MOVE_0})
    board = me.boards[0]  # 実戦の観測（相手の予約コマンドは隠されている）
    stub = board.opponent(me)
    assert _reserved(board)[1] == []

    board.step({me: Command.SWITCH_1, stub: Command.MOVE_1})

    assert board.get_active(stub).moves[1].pp == board.get_active(stub).moves[1].data.pp - 1
    assert _reserved(board) == [[], []]
