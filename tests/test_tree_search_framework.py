"""jpoke.players の木探索フレームワーク（TreeSearchPlayer/MinimaxPlayer）の単体テスト。

木探索フレームワーク（.internal/plan/archives/tree_search_framework.md）が解消する
CRIT-1（相手の合法手が required_command_type でフィルタされない）と
ISSUE-1（探索中の割り込み交代による再帰呼び出しが copy_depth の決め打ちで
クラッシュする）の回帰確認を兼ねる。

フレームワーク自体（max_nodes・fallback・estimate_opponent・configure_sim等）の
テストは、具体的なスコア計算アルゴリズムを持つ `MinimaxPlayer` を使って行う
（`TreeSearchPlayer` 単体は `_score_command` 未実装のためインスタンス化はできても
探索を実行できない）。
"""
import pytest

from jpoke import Battle, Player, Pokemon
from jpoke.enums import Command
from jpoke.model import Move
from jpoke.players import MinimaxPlayer, TreeSearchPlayer


def test_configure_simが各分岐でsim_step実行前に呼ばれる():
    """FW-U4残: configure_sim に渡した関数が、各分岐の sim.step() 実行前に
    確実に呼ばれること。呼び出し回数が展開されたノード数と一致することで
    「各分岐で1回ずつ」呼ばれていることを確認する。
    """
    class TrackingPlayer(MinimaxPlayer):
        def __init__(self, username: str):
            super().__init__(username=username)
            self.configure_sim_calls: list[int] = []

        def configure_sim(self, sim: Battle) -> None:
            self.configure_sim_calls.append(1)

    player1 = TrackingPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    for move in battle.player_states[player2].team[0].moves:
        move.revealed = True

    battle.step()

    assert player1.configure_sim_calls, "configure_simが一度も呼ばれていない"
    assert len(player1.configure_sim_calls) == player1.nodes_expanded


def test_estimate_opponent_selectionの返り値が公開済み選出とマージされる():
    """TODO1回帰: estimate_opponent_selection が返した相手の推定選出インデックスは、
    フレームワーク（estimate_opponentの既定実装）側で公開済みの selected_indexes と
    マージされ（公開済み分は消えず）、相手の交代コマンドが探索の相手候補として
    拡張されること。
    """
    class SelectionEstimatorPlayer(MinimaxPlayer):
        def __init__(self, username: str):
            super().__init__(username=username)
            self.merged_selected_indexes: list[list[int]] = []

        def estimate_opponent_selection(self, battle: Battle) -> list[int] | None:
            return [1]  # ベンチの未公開個体(カメックス)を選出済みと推定する

        def estimate_opponent(self, battle: Battle) -> None:
            super().estimate_opponent(battle)
            opponent = battle.opponent(self)
            state = battle.player_states[opponent]
            self.merged_selected_indexes.append(list(state.selected_indexes))

    player1 = SelectionEstimatorPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"]),
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"]),
        Pokemon("カメックス", item_name="", move_names=["たいあたり"]),
    ]
    # カメックスは未公開のまま(交代先候補としては観測されない)

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開

    battle.step()

    assert player1.merged_selected_indexes, "estimate_opponentが一度も呼ばれていない"
    merged = player1.merged_selected_indexes[0]
    assert 0 in merged, "公開済みの選出インデックスが消えている"
    assert 1 in merged, "推定した選出インデックスがマージされていない"
    # 自分の合法手3（たいあたり・たいあたりのテラスタル・交代）×
    # 相手候補3（公開技1＋そのテラスタル1＋推定交代1）＝9ノード。
    assert player1.nodes_expanded == 9


def test_estimate_opponent_teamのみのオーバーライドで推定が機能する():
    """TODO1回帰: estimate_opponent（umbrella）ではなく estimate_opponent_team のみを
    オーバーライドしても、フレームワークのテンプレートメソッドが委譲するため、
    相手の合法手が未公開で空の盤面から探索が継続されること。
    """
    class TeamOnlyEstimatorPlayer(MinimaxPlayer):
        def __init__(self, username: str):
            super().__init__(username=username)
            self.evaluate_calls: list[int] = []

        def evaluate(self, battle: Battle) -> float:
            self.evaluate_calls.append(1)
            return super().evaluate(battle)

        def estimate_opponent_team(self, battle: Battle) -> None:
            opponent = battle.opponent(self)
            active = battle.get_active(opponent)
            active.moves = [Move("たいあたり"), Move("みずでっぽう")]

    player1 = TeamOnlyEstimatorPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]
    # 相手の技は一切 revealed にしない -> estimator がなければ空リストになる盤面

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()

    battle.step()

    assert player1.evaluate_calls, "estimate_opponent_teamのみの指定でもevaluateが呼ばれ探索が行われるはず"


def test_estimate_opponentが部分公開でも毎ターン呼ばれ相手候補が拡張される():
    """TODO2回帰: 相手の技が一部だけ公開されている盤面（探索の相手候補が非空）でも、
    estimate_opponent_team がオーバーライドされていれば毎回呼ばれ、未公開スロットの
    推定によって相手候補（探索の分岐）が拡張されること（実対戦の型推定に相当）。
    従来は相手候補が非空だと estimate_opponent は一切呼ばれなかった。
    """
    class TeamEstimatorPlayer(MinimaxPlayer):
        def __init__(self, username: str):
            super().__init__(username=username)
            self.estimate_calls: list[int] = []

        def estimate_opponent_team(self, battle: Battle) -> None:
            self.estimate_calls.append(1)
            opponent = battle.opponent(self)
            active = battle.get_active(opponent)
            # 公開済みの技（たいあたり）は上書きせず、未公開分のみ補う。
            if len(active.moves) < 2:
                active.moves = list(active.moves) + [Move("みずでっぽう")]

    player1 = TeamEstimatorPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # たいあたりのみ公開

    battle.step()

    assert player1.estimate_calls, "相手候補が非空でもestimate_opponent_teamが呼ばれるはず"
    # 自分の合法手4（たいあたり・10まんボルトの通常/テラスタル各2）×
    # 相手候補4（公開1＋推定1の通常/テラスタル各2）＝16ノード。
    assert player1.nodes_expanded == 16

    # 比較用: 推定なしのプレイヤーでは相手候補が公開済みの1技のみになり展開が半分になる。
    baseline_player1 = MinimaxPlayer(username="SearchPlayer")
    baseline_player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]
    baseline_player2 = Player(username="RandomPlayer")
    baseline_player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]
    baseline_battle = Battle(baseline_player1, baseline_player2, n_selected=1, seed=1)
    baseline_battle.test_option.accuracy = 100
    baseline_battle.start()
    baseline_battle.player_states[baseline_player2].team[0].moves[0].revealed = True

    baseline_battle.step()

    assert player1.nodes_expanded > baseline_player1.nodes_expanded


def test_estimate_opponentを指定すると推定情報から探索が継続される():
    """FW-U1: 相手の合法手が未公開で空でも、estimate_opponent が相手ポケモンの
    moves に推定した技を書き込めば、実際のコマンド列挙は CommandManager が
    代行し、evaluate が実際に呼ばれ探索が継続されること（fallbackへ即座に
    委譲されるのではなく、シミュレーションが実行されること）。利用者は
    Command を直接組み立てる必要がない。
    """
    class EstimatorPlayer(MinimaxPlayer):
        def __init__(self, username: str):
            super().__init__(username=username)
            self.evaluate_calls: list[int] = []

        def evaluate(self, battle: Battle) -> float:
            self.evaluate_calls.append(1)
            return super().evaluate(battle)

        def estimate_opponent(self, battle: Battle) -> None:
            # Command を組み立てず、推定した技（Move）を書き込むだけでよい。
            opponent = battle.opponent(self)
            active = battle.player_states[opponent].active
            active.moves = [Move("たいあたり"), Move("みずでっぽう")]

    player1 = EstimatorPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]
    # 相手の技は一切 revealed にしない -> estimator がなければ空リストになる盤面

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()

    battle.step()

    assert player1.evaluate_calls, "estimate_opponent指定時はevaluateが呼ばれ探索が行われるはず"


def test_evaluate_commandsがmax_nodesを無視して全合法手を評価する():
    """r6-9回帰: evaluate_commands() は呼び出し中 max_nodes を一時的に無効化し、
    自分の全合法手 × 相手の全合法手を打ち切りなく評価すること。

    max_nodes を1という極端に小さい値に設定した状態で呼び出しても、
    choose_command()（_best_command 経由）のようにノード数上限で打ち切られず
    （途中で打ち切られると評価未了のコマンドが float("inf") のままになる）、
    全てのコマンドの評価値が有限値になることを確認する。呼び出し後は
    max_nodes・nodes_expanded とも呼び出し前の値に復元されることも合わせて
    確認する。
    """
    player1 = MinimaxPlayer(username="SearchPlayer", max_nodes=1)
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    for move in battle.player_states[player2].team[0].moves:
        move.revealed = True

    before_max_nodes, before_nodes = player1.max_nodes, player1.nodes_expanded

    with battle.phase_context("action"):
        result = player1.evaluate_commands(battle)

    assert len(result) >= 2, "自分の合法手（技2種）が両方とも評価対象になっていない"
    for command, value in result.items():
        assert value not in (float("inf"), float("-inf")), (
            f"{command} の評価値がノード数上限で打ち切られ未評価のままになっている: {value}"
        )
    # 呼び出し前の max_nodes・nodes_expanded が復元されていること
    assert player1.max_nodes == before_max_nodes == 1
    assert player1.nodes_expanded == before_nodes


def test_evaluate_commandsが非破壊的に評価値一覧を返す():
    """FW-U6: evaluate_commands(battle) が探索本体（choose_command）の状態
    （_searching・nodes_expanded）を変更せず、各合法手の評価値一覧を辞書で
    返すこと。
    """
    player1 = MinimaxPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True

    before_searching = player1._searching
    before_nodes = player1.nodes_expanded

    with battle.phase_context("action"):
        result = player1.evaluate_commands(battle)
        expected_commands = set(battle.available_commands(player1))

    assert isinstance(result, dict)
    assert set(result.keys()) == expected_commands
    assert player1._searching == before_searching
    assert player1.nodes_expanded == before_nodes


def test_evaluateの既定実装がget_team経由で対戦中の実データを反映する():
    """r6-8回帰: evaluate() の既定実装（残りHP割合差）は battle.get_team() を
    使って対戦中のチームを取得すること。コンストラクタ時点の player.team
    スナップショットではなく、対戦開始後のHP変化・瀕死状態が正しく
    反映されることを、evaluate() の戻り値を手計算した期待値と突き合わせて
    確認する。
    """
    player1 = MinimaxPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"]),
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"]),
        Pokemon("カメックス", item_name="", move_names=["たいあたり"]),
    ]

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()

    # 対戦開始後にアクティブのHPを変化させ、evaluateが最新状態を反映することを確認する
    battle.modify_hp(battle.actives[0], r=-0.5)
    # ベンチのリザードンを瀕死にし、合計HP割合の計算から除外されることを確認する
    battle.modify_hp(battle.get_team(player1)[1], r=-1.0)

    value = player1.evaluate(battle)

    expected = (
        sum(mon.hp / mon.max_hp for mon in battle.get_team(player1) if not mon.fainted)
        - sum(mon.hp / mon.max_hp for mon in battle.get_team(player2) if not mon.fainted)
    )
    assert value == pytest.approx(expected)
    # 生存中の自分のポケモンは1体（ヒトカゲ、HP半分）のみのはず
    assert value == pytest.approx(0.5 - 2.0)


def test_evaluate関数が例外を投げてもsearchingフラグは解除される():
    """探索中に評価関数が例外を投げても _searching が True のまま残らないこと。

    残ってしまうと、以降ずっとフォールバック方策しか使われなくなる。
    """
    class BrokenEvaluatePlayer(MinimaxPlayer):
        def evaluate(self, battle: Battle) -> float:
            raise RuntimeError("評価関数が壊れている")

    player1 = BrokenEvaluatePlayer(username="SearchPlayer")
    player1.team = [Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"])]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開し合法手が空にならないようにする

    with pytest.raises(RuntimeError):
        battle.step()

    assert player1._searching is False


def test_fallbackに独自関数を指定するとそれが使われる():
    """`fallback` に渡した独自関数が、探索中の割り込み交代（再入）で実際に
    使われること。"""
    class CustomFallbackPlayer(MinimaxPlayer):
        def __init__(self, username: str, max_plies: int = 1):
            super().__init__(username=username, max_plies=max_plies)
            self.fallback_calls: list[int] = []

        def fallback(self, battle: Battle) -> Command:
            self.fallback_calls.append(1)
            return battle.available_commands(self)[0]

    player1 = CustomFallbackPlayer(username="SearchPlayer", max_plies=2)
    player1.team = [
        Pokemon("ヒトカゲ", item_name="いのちのたま", move_names=["たいあたり"]),
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"]),
        Pokemon("カメックス", item_name="", move_names=["たいあたり"]),
    ]
    # 先頭同士のHPを1にして、探索中の同時瀕死交代を誘発する
    player1.team[0].hp = 1
    player2.team[0].hp = 1

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開し合法手が空にならないようにする

    battle.step()

    assert player1.fallback_calls, "独自fallbackが一度も呼ばれていない"
    assert player1._searching is False


def test_max_nodesでノード数上限が機能する():
    """FW-U3: max_nodes を小さい値に設定すると、実際にノード数がその値付近で
    頭打ちになり、探索が例外にならず何らかのコマンドを返して完了すること。
    """
    player1 = MinimaxPlayer(username="SearchPlayer", max_plies=2, max_nodes=3)
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト", "でんこうせっか"]),
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう", "たいあたり"]),
        Pokemon("カメックス", item_name="", move_names=["たいあたり"]),
    ]

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    for move in battle.player_states[player2].team[0].moves:
        move.revealed = True

    battle.step()  # 例外にならないこと

    assert player1.nodes_expanded >= player1.max_nodes
    # 上限付近で頭打ちになっている（相手コマンド数超過分だけの余裕を許容する）
    assert player1.nodes_expanded <= player1.max_nodes + len(player2.team[0].moves)


def test_max_plies2でネストしたsimでも全階層のseedが重複しない():
    """r7-7回帰: `MinimaxPlayer._score_command`（旧 `_worst_case_over_opponent`）が
    `battle.copy(reseed=True)` に変更されたことで、max_plies=2 でネストして
    `_score_command` が再帰的に呼ばれる場合も、各階層の sim = battle.copy(reseed=True) は
    複製元 sim の `_reseed_count` を基準に派生シードを生成するため、
    トップレベルの兄弟ノードだけでなく、そこからさらに再帰した2手目の
    各分岐まで含めて全ての sim が一意な seed を持つこと（Battle.copy() の
    docstring 参照）。
    """
    class SeedTrackingPlayer(MinimaxPlayer):
        def __init__(self, username: str, max_plies: int = 1):
            super().__init__(username=username, max_plies=max_plies)
            self.observed_seeds: list[int] = []

        def configure_sim(self, sim: Battle) -> None:
            self.observed_seeds.append(sim.seed)

    player1 = SeedTrackingPlayer(username="SearchPlayer", max_plies=2)
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    for move in battle.player_states[player2].team[0].moves:
        move.revealed = True

    battle.step()

    # トップレベル（1手目）の分岐に加え、そこから再帰した2手目の分岐も
    # configure_sim で観測されるため、単純な my_commands×opponent_commands の
    # 1階層分（本テストの盤面では4×4=16件）よりずっと多くのsimが記録される
    assert len(player1.observed_seeds) == player1.nodes_expanded
    assert len(player1.observed_seeds) > 16, (
        "2手目以降の再帰分岐がconfigure_simに現れていない（テスト設計を要確認）"
    )
    assert len(set(player1.observed_seeds)) == len(player1.observed_seeds), (
        "階層をまたいでsimのseedが重複している"
        "（親simのreseed_countを基準にした派生シード生成が効いていない）"
    )


def test_max_plies2で相手の未公開技が2手目の分岐にも現れない():
    """FW-U5: max_plies=2 の探索で、1手目は情報隠蔽済みの観測（last_available_
    commands）を尊重し、2手目以降は CommandManager から合法手を直接再計算する
    「全知」寄りの経路になる。しかし盤面そのものは1手目の観測構築時に相手の
    未公開技が物理的に削除されたコピーのままのため、2手目の分岐でも相手の
    未公開技は決して出現しないことを確認する（configure_sim フックで各分岐の
    sim を覗き見る）。
    """
    class InspectSimPlayer(MinimaxPlayer):
        def __init__(self, username: str, max_plies: int = 1):
            super().__init__(username=username, max_plies=max_plies)
            self.observed_move_names: list[set[str]] = []

        def configure_sim(self, sim: Battle) -> None:
            opponent_state = sim.player_states[sim.players[1]]
            self.observed_move_names.append({m.name for m in opponent_state.active.moves})

    player1 = InspectSimPlayer(username="SearchPlayer", max_plies=2)
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # みずでっぽうは未公開のまま

    battle.step()

    assert player1.observed_move_names, "configure_simが一度も呼ばれていない"
    for move_names in player1.observed_move_names:
        assert "みずでっぽう" not in move_names, (
            "未公開技が探索対象の盤面に現れている（マスクが1手目より後で漏れている）"
        )


def test_reseedTrueにより兄弟ノード間でsimの乱数系列が独立する():
    """r7-7回帰: `MinimaxPlayer._score_command`（旧 `_worst_case_over_opponent`）内の
    `sim = battle.copy()` が
    `sim = battle.copy(reseed=True)` に変更される前は、同じ my_cmd に対する
    各 opp_cmd 分岐・各 my_cmd 分岐が複製元 battle の random/decision_random の
    状態をそのまま共有し、探索木の兄弟ノード間で乱数系列が相関していた
    （configure_sim で命中判定等の確率的要素を固定しない場合に評価値が歪む
    原因）。configure_sim で確率的要素を一切固定しない状態
    （battle.test_option.accuracy 未設定）で、各分岐の sim.random /
    sim.decision_random の内部状態（getstate()）がすべて異なることを確認する。
    """
    class RandomStateTrackingPlayer(MinimaxPlayer):
        def __init__(self, username: str, max_plies: int = 1):
            super().__init__(username=username, max_plies=max_plies)
            self.observed_states: list[tuple] = []

        def configure_sim(self, sim: Battle) -> None:
            self.observed_states.append(
                (sim.random.getstate(), sim.decision_random.getstate())
            )

    player1 = RandomStateTrackingPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.start()
    for move in battle.player_states[player2].team[0].moves:
        move.revealed = True

    battle.step()

    assert len(player1.observed_states) == player1.nodes_expanded >= 4
    assert len(set(player1.observed_states)) == len(player1.observed_states), (
        "分岐間でsimの乱数系列（random/decision_random）の初期状態が重複している"
        "（reseed=Trueによる兄弟ノード独立化が効いていない）"
    )


def test_resolve_estimated_commands_required_moveのとき交代コマンドを除外する():
    """BUG02回帰: 相手の required_command_type が "move"（switchフェーズで後攻かつ
    生存）のとき、推定コマンド列挙に交代コマンドが混入しないこと。混入すると
    sim.step() の validate_command() で InvalidCommandError になる。
    """
    class EstimatorPlayer(MinimaxPlayer):
        def estimate_opponent_team(self, battle: Battle) -> None:
            pass

    player1 = EstimatorPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"]),
        Pokemon("ピカチュウ", item_name="", move_names=["たいあたり"]),
    ]
    player2 = Player(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり", "みずでっぽう"]),
        Pokemon("フシギダネ", item_name="", move_names=["たいあたり"]),
    ]

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.start()
    assert player1._has_estimate_opponent()

    state = battle.player_states[player2]
    state.required_command_type = "any"
    assert any(c.is_switch for c in player1._resolve_estimated_commands(battle, player2))

    state.required_command_type = "move"
    commands = player1._resolve_estimated_commands(battle, player2)
    assert commands
    assert not any(c.is_switch for c in commands)

    state.required_command_type = "switch"
    commands = player1._resolve_estimated_commands(battle, player2)
    assert commands and all(c.is_switch for c in commands)


def test_score_command未実装のTreeSearchPlayerはNotImplementedErrorになる():
    """TreeSearchPlayer はスコア計算アルゴリズムを持たない抽象度の高い探索
    フレームワーク基底のため、_score_command をオーバーライドしないまま
    choose_command() を呼ぶと NotImplementedError になること
    （MinimaxPlayer 等の具体的なサブクラスが必須であることの確認）。
    """
    player1 = TreeSearchPlayer(username="SearchPlayer")
    player1.team = [Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"])]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開し合法手が空にならないようにする

    with pytest.raises(NotImplementedError):
        battle.step()


def test_とんぼがえり使用時に相手のベンチが公開済みでもValueErrorにならない():
    """CRIT-1回帰: 相手のベンチが公開済みの状態でとんぼがえりを使い、
    switch フェーズに入っても sim.step() が例外にならず探索が完了すること。
    """
    player1 = MinimaxPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["とんぼがえり"]),
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"]),
        Pokemon("カメックス", item_name="", move_names=["たいあたり"]),
    ]
    player2.team[1].revealed = True  # ベンチのカメックスを公開済みにする

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True

    battle.step()  # ここで ValueError が起きないことを確認する

    assert player1._searching is False


def test_内側plyへ引き継がれたswitch_phaseでも合法手が空にならずIndexErrorにならない():
    """tsfuzz seed=25 等 (IndexError@tree_search_player.py:_best_command) の回帰テスト。

    瀕死交代の解決は command_manager.resolve_command("switch", ...) が
    `with battle.phase_context("switch")` の内側で `battle.build_observation()`
    を呼ぶため、そこで作られる観測コピーには phase="switch" が凍結される。
    `phase_context` の finally は元の battle 側の phase しか復元しないため、
    この凍結された phase="switch" は以降 sim.copy() → sim.step() を何段
    重ねても引き継がれ続ける。木探索の内側ply（`_best_command` の
    `plies != max_plies` ブランチ）にこの凍結された phase="switch" が
    伝播すると、修正前は継承した phase のまま available_commands() を
    呼んでいたため、両プレイヤーのアクティブが生存しているにもかかわらず
    available_switch_commands が呼ばれ、双方に交代可能な控えがいない
    （本テストでは選出数1で控えなし）局面では両者とも空リストになり、
    `my_commands[0]`/`opp_commands[0]` で IndexError になっていた。

    修正後は `_best_command` が phase_context("action") で明示的に action
    フェーズを宣言してから合法手を取得するため、継承した phase に関わらず
    action フェーズの合法手（わるあがき等）が正しく取得でき、クラッシュ
    しないことを確認する。
    """
    player1 = MinimaxPlayer(username="SearchPlayer", max_plies=2)
    player1.team = [Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり"])]  # 控えなし

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"])]  # 控えなし

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開し合法手が空にならないようにする

    # 内側ply相当のsim（sim.step()完了直後、両アクティブ生存）を用意する。
    sim = battle.copy(reseed=True, copy_logs=False, omniscient=True)
    sim.step({player1: Command.MOVE_0, player2: Command.MOVE_0})
    assert sim.judge_winner() is None
    assert sim.get_active(player1).alive and sim.get_active(player2).alive

    # 瀕死交代解決中のbuild_observationでphase="switch"が凍結され、
    # それがsim.copy()を経て内側plyまで引き継がれた状況を再現するため、
    # 意図的にphaseを"switch"のまま残す（本来この時点では両者action可能）。
    sim.phase = "switch"

    # _best_command は内部実装のprivateメソッドだが、本テストの主眼が
    # 「内側plyに継承されたphaseの値そのもの」であり、choose_command()経由
    # では乱数依存でこの経路を安定して再現できないため、直接呼び出す。
    # 修正前はここでIndexErrorになっていた（控えがいないためavailable_
    # switch_commandsが両者とも空を返す）。
    command, score = player1._best_command(sim, plies=1)

    assert command is not None
    assert score == score  # NaNでない（プレースホルダ即決ではなく実際に評価された）


def test_探索中に割り込み交代が発生してもフォールバックで完了する():
    """ISSUE-1回帰: 探索対象の各分岐で瀕死交代が発生しても、フォールバック
    方策により choose_command() が例外にならず正常にコマンドを返すこと。
    また、sim 内の相手の瀕死交代は観測内の代役が決めるため、本物の相手
    （player2）の choose_command は探索中に呼ばれないこと。
    """
    player1 = MinimaxPlayer(username="SearchPlayer", max_plies=2)
    player1.team = [
        Pokemon("ヒトカゲ", item_name="いのちのたま", move_names=["たいあたり"]),
        Pokemon("リザードン", item_name="", move_names=["たいあたり"]),
    ]

    class _SearchSpyPlayer(Player):
        def choose_command(self, battle: Battle) -> Command:
            if player1._searching:
                calls_during_search.append(battle)
            return super().choose_command(battle)

    calls_during_search: list[Battle] = []
    player2 = _SearchSpyPlayer(username="RandomPlayer")
    player2.team = [
        Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"]),
        Pokemon("カメックス", item_name="", move_names=["たいあたり"]),
    ]
    # 先頭同士のHPを1にして、同時瀕死交代が起きやすくする
    player1.team[0].hp = 1
    player2.team[0].hp = 1

    battle = Battle(player1, player2, n_selected=2, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開し合法手が空にならないようにする

    battle.step()  # 探索中の瀕死交代でも例外にならないことを確認する

    assert player1._searching is False
    assert calls_during_search == []


def test_有利な技を選択する():
    """max_plies=1 で、明確に有利な技（相手を倒せる）を選ぶこと。"""
    player1 = MinimaxPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"])]

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()
    battle.player_states[player2].team[0].moves[0].revealed = True  # 相手の技を公開し合法手が空にならないようにする
    # ダメージを固定し、たいあたりでは倒せず10まんボルトなら確実に倒せるようにする
    battle.actives[1].hp = 50
    battle.roll_damage = lambda attacker, defender, move, critical=False: (
        200 if move.name == "10まんボルト" else 1
    )

    battle.step()

    assert battle.actives[0].last_move.name == "10まんボルト"


def test_相手の合法手が未公開の場合fallbackに委譲される():
    """FW-U1: 相手の技・控えが1つも revealed でない盤面（実対戦の初手相当）では、
    相手の合法手が空になり探索は行われず、明示的に fallback 方策へ委譲されること。
    無言で先頭コマンドへ退化するのではなく fallback が実際に呼ばれることを確認する。
    """
    class TrackingFallbackPlayer(MinimaxPlayer):
        def __init__(self, username: str):
            super().__init__(username=username)
            self.fallback_calls: list[int] = []

        def fallback(self, battle: Battle) -> Command:
            # fallback呼び出し時点で相手の合法手が空であることも併せて確認する
            opponent = battle.opponent(self)
            assert battle.available_commands(opponent) == []
            self.fallback_calls.append(1)
            return battle.available_commands(self)[0]

    player1 = TrackingFallbackPlayer(username="SearchPlayer")
    player1.team = [
        Pokemon("ヒトカゲ", item_name="", move_names=["たいあたり", "10まんボルト"]),
    ]

    player2 = Player(username="RandomPlayer")
    player2.team = [Pokemon("ゼニガメ", item_name="", move_names=["たいあたり"])]
    # 相手の技を一切 revealed にしない -> 合法手が空になる

    battle = Battle(player1, player2, n_selected=1, seed=1)
    battle.test_option.accuracy = 100
    battle.start()

    battle.step()  # 例外にならないこと

    assert player1.fallback_calls == [1]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
