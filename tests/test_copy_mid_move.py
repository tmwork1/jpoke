"""技の実行の途中で複製した盤面のテスト。

強制交代技（ドラゴンテール等）で引きずり出されたポケモンのききかいひが入場時ダメージで
発動すると、技の処理が終わる前に方策関数が交代先を求められる。このとき渡される盤面の
複製に実行中の技のハンドラが残り、以後どちらの技が当たっても強制交代が起き、場を離れた
相手にバインドが付いてターン終了時に ValueError になっていた不具合の回帰テスト。
"""
from jpoke import Battle, Player, Pokemon
from jpoke.enums import Command

from . import test_utils as t


class _CapturePlayer(Player):
    """割り込み交代を求められたときの盤面を保存し、合法手の先頭を返す。"""

    def __init__(self, username: str):
        super().__init__(username)
        self.boards: list[Battle] = []

    def choose_command(self, battle: Battle) -> Command:
        if battle.phase == "switch":
            self.boards.append(battle)
        return super().choose_command(battle)


def _board_during_blow(foe_mon: Pokemon) -> tuple[Battle, Battle, Player, Player]:
    """相手の先頭の技 0（強制交代技）で、ききかいひの交代先を求められた盤面を作る。

    Returns:
        (本体, 技の途中で作られた観測, 自分, 観測内の相手)
    """
    me, foe = _CapturePlayer("me"), Player("foe")
    me.team = [
        Pokemon("ドヒドイデ", move_names=["まとわりつく"]),
        Pokemon("グソクムシャ", ability_name="ききかいひ", move_names=["であいがしら"]),
    ]
    foe.team = [foe_mon, Pokemon("カビゴン", move_names=["はねる"])]
    battle = Battle(me, foe, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.activate_side_field(me, "ステルスロック", count=1)
    for mon in battle.get_team(foe):
        mon.revealed = True
        mon.ability.revealed = True
        for move in mon.moves:
            move.revealed = True
    bench = battle.get_team(me)[1]
    bench.hp = bench.max_hp // 2 + 1
    t.fix_damage(battle, 1)
    battle.step({me: Command.MOVE_0, foe: Command.MOVE_0})
    assert len(me.boards) == 1
    board = me.boards[0]
    return battle, board, me, board.opponent(me)


def test_ドラゴンテール_技の途中の複製から進めても強制交代が残らない():
    _, board, me, foe = _board_during_blow(
        Pokemon("ブリジュラス", move_names=["ドラゴンテール", "はねる"]))

    board.step({me: Command.SWITCH_0, foe: Command.MOVE_1})
    for state in board.states:
        state.required_command_type = "any"
    t.fix_damage(board, 1)
    # 修正前は まとわりつく で相手が強制交代し、控えに付いた バインド のターン終了時に ValueError
    board.step({me: Command.MOVE_0, foe: Command.MOVE_1})

    active = board.get_active(foe)
    assert active.name == "ブリジュラス"
    assert active.has_volatile("バインド")


def test_技の途中の複製は技の後始末が済んでいて本体は変わらない():
    battle, board, _, foe = _board_during_blow(
        Pokemon("オノノクス", ability_name="かたやぶり", move_names=["ドラゴンテール", "はねる"]))

    attacker = board.get_active(foe)
    assert not board.move_executor.is_nested_move_execution
    assert attacker.acted_since_switch_in
    assert not [
        rh for rhs in board.events.handlers.values() for rh in rhs
        if rh.handler.source == "move"
    ]
    # 本体の技は最後まで実行され、後始末も 1 回だけ行われる
    assert not battle.move_executor.is_nested_move_execution
    assert not [
        rh for rhs in battle.events.handlers.values() for rh in rhs
        if rh.handler.source == "move"
    ]
