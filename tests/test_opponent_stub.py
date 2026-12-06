"""観測の相手代役（`Player.make_opponent_stub`）まわりの下準備のテスト。"""
import types

from jpoke import Battle, Player, Pokemon
from jpoke.enums import Command
from jpoke.players import CLIPlayer, MinimaxPlayer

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

# ---- 探索 sim 内の相手の割り込み交代 ----

def _make_duel(me: Player, foe: Player, foe_names=("ピカチュウ", "カビゴン", "ゼニガメ"),
               reveal_bench: bool = True, foe_move: str = "はねる") -> Battle:
    """相手の先頭を HP=1 にした対戦を作る。me の先頭の技で相手が確実に瀕死になる。

    相手の技は全て公開済みにし、reveal_bench=True なら相手の控えも公開済み
    (観測で選出マスクされず交代候補に残る)にする。
    """
    me.team = [
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"]),
        Pokemon("フシギダネ", item_name="", move_names=["たいあたり"]),
    ][:len(foe_names)]
    foe.team = [Pokemon(name, item_name="", move_names=[foe_move]) for name in foe_names]
    battle = Battle(me, foe, n_selected=len(foe_names), seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    foe_team = battle.get_team(foe)
    foe_team[0].hp = 1
    for i, mon in enumerate(foe_team):
        for move in mon.moves:
            move.revealed = True
        if reveal_bench and i > 0:
            mon.revealed = True
    return battle

def _observe(battle: Battle, me: Player) -> Battle:
    """実戦の行動選択(`CommandManager.resolve_command`)と同じ準備をして観測を作る。"""
    with battle.phase_context("action"):
        for ply in battle.players:
            state = battle.player_states[ply]
            state.last_available_commands = battle.available_commands(ply)
            state.required_command_type = "any"
        return battle.build_observation(me)

def _faint_foe_in_sim(battle: Battle, me: Player):
    """観測から作った sim で相手の先頭を倒し、割り込み交代まで進めた sim を返す。"""
    sim = _observe(battle, me).copy()
    stub = sim.opponent(me)
    t.fix_damage(sim, 999)
    sim.step({me: Command.MOVE_0, stub: Command.MOVE_0})
    return sim, stub

class _StubSpy(Player):
    """呼び出し時の盤面を記録し、`pick` で選び方を変えられる代役。"""

    def __init__(self, pick=lambda commands: commands[0], mutate=None):
        super().__init__()
        self.pick = pick
        self.mutate = mutate
        self.calls: list[Battle] = []

    def choose_command(self, battle: Battle) -> Command:
        self.calls.append(battle)
        if self.mutate is not None:
            self.mutate(battle)
        return self.pick(battle.available_commands(self))

class _StubInjectingPlayer(Player):
    """`make_opponent_stub` を上書きして `_StubSpy` を返す探索側 Player。"""

    def __init__(self, username: str, **stub_kwargs):
        super().__init__(username)
        self.stub_kwargs = stub_kwargs
        self.stubs: list[_StubSpy] = []

    def make_opponent_stub(self) -> Player:
        stub = _StubSpy(**self.stub_kwargs)
        self.stubs.append(stub)
        return stub

class _ForbiddenWhileSearchingFoe(Player):
    """探索中(searcher._searching)に choose_command が呼ばれたら記録するスパイ。

    実戦の手番では普通に先頭の合法手を返す。
    """

    def __init__(self, username: str):
        super().__init__(username)
        self.searcher: MinimaxPlayer | None = None
        self.violations: list[Battle] = []
        self.real_calls = 0

    def choose_command(self, battle: Battle) -> Command:
        if self.searcher is not None and self.searcher._searching:
            self.violations.append(battle)
        else:
            self.real_calls += 1
        return super().choose_command(battle)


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
    assert battle.copy().from_observation is True


def test_make_opponent_stub_既定は素のPlayerでteamは空():
    stub = Player("self").make_opponent_stub()
    assert type(stub) is Player
    assert stub.team == []


def test_make_opponent_stub上書きの代役が相手の交代先を決める():
    me = _StubInjectingPlayer("me", pick=lambda commands: commands[-1])
    foe = Player("foe")
    battle = _make_duel(me, foe)  # 控え: カビゴン(1)、ゼニガメ(2)

    sim, stub = _faint_foe_in_sim(battle, me)

    assert sim.get_active(stub).name == "ゼニガメ"

    # 先頭を選ぶ代役なら別の個体になる(代役の方策が結果に反映されている確認)
    me2 = _StubInjectingPlayer("me2", pick=lambda commands: commands[0])
    battle2 = _make_duel(me2, Player("foe"))
    sim2, stub2 = _faint_foe_in_sim(battle2, me2)
    assert sim2.get_active(stub2).name == "カビゴン"


def test_opponent_stubs_copy間で同じPlayerを共有する():
    battle = _start()
    stub = Player("foe")
    battle._opponent_stubs[0] = stub
    copied = battle.copy()
    assert copied._opponent_stubs is not battle._opponent_stubs
    assert copied._opponent_stubs[0] is stub


def test_代役が受け取った盤面を書き換えても進行中のsimに影響しない():
    def mutate(battle: Battle):
        battle.turn = 999
        for mon in battle.get_team(battle.players[0]):
            mon.hp = 1

    me = _StubInjectingPlayer("me", mutate=mutate)
    foe = Player("foe")
    battle = _make_duel(me, foe)

    sim = _observe(battle, me).copy()
    stub = sim.opponent(me)
    t.fix_damage(sim, 0)  # 自分側の HP を変えるのは代役の書き換えだけにする
    sim.get_active(stub).hp = 1
    sim.step({me: Command.MOVE_0, stub: Command.MOVE_0})  # ダメージ0なので相手は倒れない
    # 相手を倒して割り込み交代を発生させる
    sim2, stub2 = _faint_foe_in_sim(battle, me)
    received = me.stubs[-1].calls[0]

    assert received is not sim2
    assert sim2.turn != 999
    assert all(mon.hp > 1 for mon in sim2.get_team(me))


def test_代役を各公開APIとsim_stepに渡せる():
    me = Player("me")
    foe = Player("foe")
    battle = _make_duel(me, foe)
    obs = _observe(battle, me)
    stub = obs.opponent(me)

    assert obs.opponent(stub) is me
    assert len(obs.get_team(stub)) == 3
    assert obs.get_active(stub) is obs.player_states[stub].active
    assert obs.get_active(stub) in obs.actives
    assert obs.player_states[stub].team is obs.get_team(stub)
    assert obs.available_commands(stub)
    assert obs.available_commands(me)

    sim = obs.copy()
    sim.step({me: Command.MOVE_0, stub: Command.MOVE_0})
    assert sim.turn == obs.turn + 1


def test_探索sim内で相手が瀕死になっても本物の相手のchoose_commandは呼ばれない():
    me = MinimaxPlayer("me", max_plies=1)
    foe = _ForbiddenWhileSearchingFoe("foe")
    foe.searcher = me
    battle = _make_duel(me, foe)

    battle.step()

    assert foe.real_calls > 0  # 実戦の手番では普通に呼ばれている
    assert foe.violations == [], "探索中に本物の相手の choose_command が呼ばれた"
    assert me.nodes_expanded > 0  # 探索が実際に走っている確認


def test_探索sim内で相手が瀕死になると代役のchoose_commandが呼ばれる():
    me = _StubInjectingPlayer("me")
    foe = Player("foe")
    battle = _make_duel(me, foe)

    sim, stub = _faint_foe_in_sim(battle, me)

    assert stub is me.stubs[0]
    assert len(stub.calls) == 1
    assert sim.get_active(stub).name != "ピカチュウ"  # 代役の選択で交代が成立している


def test_相手がCLIPlayerでも探索中に入力を要求しない(monkeypatch):
    inputs: list[str] = []

    def fake_input(prompt: str = "") -> str:
        inputs.append(prompt)
        return "0 1 2"  # 選出入力のみ想定(コマンド入力が要求されたら "0 1 2" は不正なので検出される)

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr("builtins.print", lambda *args, **kwargs: None)

    me = MinimaxPlayer("me", max_plies=1)
    foe = CLIPlayer("foe")
    battle = _make_duel(me, foe)  # start() の選出で入力が使われる
    n_before = len(inputs)

    _faint_foe_in_sim(battle, me)
    me.choose_command(_observe(battle, me))

    assert len(inputs) == n_before, "探索中に CLIPlayer が入力を要求した"


def test_相手がMinimaxPlayerでも自分の探索でnodes_expandedは変化しない():
    me = MinimaxPlayer("me", max_plies=1)
    foe = MinimaxPlayer("foe", max_plies=1)
    battle = _make_duel(me, foe)
    foe.nodes_expanded = 12345

    sim, _ = _faint_foe_in_sim(battle, me)  # sim 内の割り込み交代
    assert foe.nodes_expanded == 12345

    me.choose_command(_observe(battle, me))  # 自分の探索全体
    assert foe.nodes_expanded == 12345
    assert me.nodes_expanded > 0


def test_観測_copyでも本物の相手に到達できない():
    battle = _start()
    me, foe = battle.players
    sim = battle.build_observation(me).copy()
    _assert_unreachable(sim, foe)
    assert sim.from_observation is True


def test_観測_from_observationフラグ():
    battle = _start()
    me = battle.players[0]
    obs = battle.build_observation(me)
    assert battle.from_observation is False
    assert obs.from_observation is True
    assert obs.copy().from_observation is True
    assert obs.copy().from_observation is True
    assert obs.build_observation(me).from_observation is True


def test_観測_サイドの場が両側にある局面でも本物の相手に到達できない():
    battle = _start()
    me, foe = battle.players
    for mgr in battle.side_managers:
        mgr.apply("リフレクター", 5)
        mgr.apply("ステルスロック", 1)
    obs = battle.build_observation(me)
    _assert_unreachable(obs, foe)
    assert obs.side_managers[1].owners == (1,)
    assert obs.side_managers[1].fields["リフレクター"].owners == (1,)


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


def test_観測で相手の判明済み情報が読めて未判明の技は含まれない():
    me = Player("me")
    foe = Player("foe")
    me.team = [Pokemon("リザードン", item_name="", move_names=["たいあたり"])]
    foe.team = [
        Pokemon("ピカチュウ", item_name="きあいのタスキ",
                move_names=["10まんボルト", "でんこうせっか", "かみなり", "はねる"]),
        Pokemon("カビゴン", item_name="たべのこし", move_names=["のしかかり"]),
    ]
    battle = Battle(me, foe, n_selected=1, seed=1)
    battle.start()
    foe_active = battle.get_active(foe)
    foe_active.moves[0].revealed = True
    foe_active.moves[1].revealed = True
    foe_active.item.revealed = True

    obs = battle.build_observation(me)
    stub = obs.opponent(me)
    team = obs.get_team(stub)
    active = obs.get_active(stub)

    assert active.name == "ピカチュウ"
    assert [m.name for m in active.moves] == ["10まんボルト", "でんこうせっか"]
    assert active.item.name == "きあいのタスキ"
    assert team[1].name == "カビゴン"  # 未選出の控えも種族は読める
    assert team[1].moves == []
    assert not team[1].item.name  # 未判明の持ち物は空


def test_観測のcopyでも視点が残る():
    me, foe = Player("me"), Player("foe")
    battle = _make_duel(me, foe)
    sim = _observe(battle, me).copy()
    assert sim.observer is me
    assert sim.active_pokemon is sim.get_active(me)
    assert sim.opponent_active_pokemon is sim.get_active(sim.opponent(me))


def test_観測のcopyで相手が瀕死交代してもstepが通り相手が交代する():
    me, foe = Player("me"), Player("foe")
    battle = _make_duel(me, foe)
    sim = _observe(battle, me).copy()
    stub = sim.opponent(me)
    first = sim.get_active(stub)
    t.fix_damage(sim, 999)
    sim.step({me: Command.MOVE_0, stub: Command.MOVE_0})
    assert sim.get_active(stub) is not first
    assert sim.get_active(stub).alive


def test_観測の最初のstepでスナップショットの相手コマンドが検証を通る():
    me, foe = Player("me"), Player("foe")
    battle = _make_duel(me, foe)
    obs = _observe(battle, me)
    stub = obs.opponent(me)
    cmds = obs.available_commands(stub)
    assert cmds
    assert obs._use_command_snapshot is True
    obs.step({me: Command.MOVE_0, stub: cmds[0]})
    assert obs._use_command_snapshot is False


def test_観測の相手の合法手はスナップショットでstep後はライブ計算になる():
    me, foe = Player("me"), Player("foe")
    battle = _make_duel(me, foe)
    obs = _observe(battle, me)
    stub = obs.opponent(me)
    snapshot = obs.state(1 - obs.index_of(me)).last_available_commands
    assert obs.available_commands(stub) is snapshot
    t.fix_damage(obs, 999)
    obs.step({me: Command.MOVE_0, stub: Command.MOVE_0})
    assert obs.available_commands(stub) is not snapshot
    assert obs._use_command_snapshot is False


def test_観測由来の盤面で相手の公開済み控えがなくても代役の交代はIndexErrorにならない():
    """fuzz seed=4698 相当: 相手の控えが未公開のまま、割り込み交代の候補が空になる盤面。

    観測の選出マスクで相手の交代候補が空になっても、エンジン側の補完により
    代役(素の Player)の `commands[0]` が IndexError にならない。
    """
    me = Player("me")
    foe = Player("foe")
    battle = _make_duel(me, foe, foe_names=("ピカチュウ", "カビゴン"), reveal_bench=False)

    sim = _observe(battle, me).copy()
    stub = sim.opponent(me)
    assert sim.player_states[stub].selected_indexes == [0]  # 控えは未公開のまま
    # 実際の割り込み交代は step() の途中（盤面が進んだ後）で起きるため、
    # スナップショット利用は既に止まっている状態を再現する。
    sim._use_command_snapshot = False

    with sim.phase_context("switch"):
        assert sim.command_manager.available_switch_commands(stub) == []  # マスクで候補が消えている
        assert sim.available_commands(stub) == [Command.get_switch_command(1)]
        assert stub.choose_command(sim) == Command.get_switch_command(1)


def test_観測由来の盤面の割り込み交代でobservation_builder_buildは呼ばれない(monkeypatch):
    from jpoke.core import observation_builder

    me = Player("me")
    foe = Player("foe")
    battle = _make_duel(me, foe)
    sim = _observe(battle, me).copy()
    stub = sim.opponent(me)
    t.fix_damage(sim, 999)

    calls: list[bool] = []
    original = observation_builder.build

    def counting_build(battle_arg, *args, **kwargs):
        calls.append(battle_arg.from_observation)
        return original(battle_arg, *args, **kwargs)

    monkeypatch.setattr(observation_builder, "build", counting_build)

    sim.step({me: Command.MOVE_0, stub: Command.MOVE_0})
    assert sim.get_active(stub).name != "ピカチュウ"  # 割り込み交代は発生している
    assert calls == []

    # 計測の妥当性確認: 実戦の盤面からの build は数えられる
    battle.build_observation(me)
    assert calls == [False]
