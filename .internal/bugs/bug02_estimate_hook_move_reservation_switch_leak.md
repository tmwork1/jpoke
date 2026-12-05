# #2 `estimate_opponent_team` 使用時、相手が「move予約」状態でも交代コマンドが候補に漏れ `InvalidCommandError`

> 発見元: sibling repo `poke-arena-local`(jpoke を editable 依存として使う研究プロジェクト)。
> 文中の `poke_arena.*` / `scripts/*` / `docs/ai_improvement_plan/*` は poke-arena-local 側のパスを指す。

- **発見**: 2026-08-02(不完全情報化テーマの実装可能性スパイク、
  `scripts/spike_opponent_estimation.py` でoracle型推定フックをN=20戦に適用中)。
- **ステータス**: 修正済み(2026-12-05、ブランチ `feature/fix-bugs-02-03`)。`_resolve_estimated_commands()` で
  `required` が `None`/`"any"` 以外のとき `cmd.is_type(required)` で絞り込み、`"move"` 時は交代を除外
  (`_mask_command()` 末尾の絞り込みと同じ扱い)。回帰テスト: `tests/test_tree_search_framework.py`
  `test_resolve_estimated_commands_required_moveのとき交代コマンドを除外する`。
- **症状**: `TreeSearchPlayer.estimate_opponent_team()`(または`estimate_opponent`/
  `estimate_opponent_selection`)をオーバーライドしたプレイヤー同士を対戦させると、
  数戦に1回の頻度で`jpoke.exceptions.InvalidCommandError: Invalid command type for
  <username>: SWITCH_N.`が発生し対戦が異常終了する。`max_plies=1`でも発生する
  (深さに依存しない)。
- **再現条件**: `poke_arena.battle_runner.run_one_battle(master_seed=20260802,
  battle_index=1, regulation=load_regulation(), player_factory=OracleDepth1Player)`
  で確実に再現(`OracleDepth1Player`は本バグ調査用に`scripts/spike_opponent_estimation.py`
  に定義した一時クラス、`RandomSelectionMixin + estimate_opponent_teamで相手の真の
  技/特性/持ち物を書き込むMixin + ConfiguredSearchPlayer`)。N=20戦中7戦(35%)で
  同じ例外が発生し、決して稀なケースではない。
  片方の瀕死交代(`switch`フェーズ)割り込み解決中、**もう一方のプレイヤー**
  (交代とは無関係で「次の行動としてmoveを1つ予約するだけ」の状態
  `state.required_command_type == "move"`)に対し、ネストした木探索が
  `SWITCH_N`コマンドを候補として選び、`sim.step({self: SWITCH_x, opponent: SWITCH_y})`
  相当の呼び出しでvalidate_commandに弾かれる。
- **根本原因(推定)**: `tree_search_player.py`の`_resolve_estimated_commands()`
  (`estimate_opponent_team`等がオーバーライドされている場合に、推定情報から
  `CommandManager`へ実際に選べるコマンドを列挙させるヘルパ)が

  ```python
  required = battle.player_states[opponent].required_command_type
  if required == "switch":
      return battle.command_manager.available_switch_commands(opponent)
  return battle.command_manager.available_action_commands(opponent)
  ```

  という2分岐しか持たない。`required_command_type`は`"switch"`/`"any"`/`"move"`/`None`
  の4通りがあり得るが(`observation_builder._mask_command()`の
  `state.required_command_type = "move"`分岐、「後攻でかつ生存している場合は
  技コマンドの予約が必要」)、`"move"`(相手の瀕死交代解決中、自分は交代ではなく
  moveだけを予約提出すればよい状態)のケースが`if required == "switch"`に
  該当せず`else`(`available_action_commands`、交代コマンドも含む全action候補)へ
  フォールスルーしてしまう。推定フックが無効な既定実装では
  `_toplevel_commands()`が`estimate_opponent`自体を呼ばないため(`_has_estimate_opponent()`
  がFalse)この経路には到達せず、`estimate_opponent_team`等をオーバーライドして
  初めて顕在化するバグと考えられる。
- **該当**: `src/jpoke/players/tree_search_player.py`
  `_resolve_estimated_commands()`(発見時428-442行付近)。
- **推奨修正方針(未検証)**: `required_command_type == "move"`のケースを追加し、
  `available_action_commands(opponent)`の戻り値から交代系コマンド(`cmd.is_switch`)を
  除外する、あるいは`command_manager`に「move予約状態向けの列挙」専用ヘルパを
  用意する。`required`が`None`のケース(まだ何も要求されていない/対応不要な局面)の
  扱いも要確認。
- **回避策の検討**: poke_arena側で`estimate_opponent_selection`/`estimate_opponent_team`を
  使う限りjpoke側修正が前提になる。`filter_commands()`フック(既存の公開API)で
  「相手が`required_command_type == "move"`のときは交代コマンドを除外する」自衛的な
  フィルタを`poke_arena`側に実装する回避策は理論上可能だが、根本原因はjpoke側の
  情報である`required_command_type`とコマンド列挙のズレなので対症療法に留まる。
  今回のスパイクではこの回避策の実装・検証まではしていない(時間予算の都合)。
- **影響**: 不完全情報化テーマ(estimator腕/oracle腕)の本番実験は、このバグが
  jpoke側で修正されるかpoke_arena側で確実な回避策が実装・検証されるまで
  安全に実行できない(N=20で35%クラッシュは看過できない頻度)。
