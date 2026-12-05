# #1 深さ2探索で瀕死交代割り込み時に `IndexError`

> 発見元: sibling repo `poke-arena-local`(jpoke を editable 依存として使う研究プロジェクト)。
> 文中の `poke_arena.*` / `scripts/*` / `docs/ai_improvement_plan/*` は poke-arena-local 側のパスを指す。

- **発見**: 2026-07-31(ゲート実験の予備計測 `max_plies=2` スモーク中)。
- **ステータス**: **jpoke修正済み**(2026-07-31、jpoke `main` コミット `a20b0482e`、
  PR #359 `54ca1fb3f` でマージ)。回帰テストも同梱
  (`tests/test_fuzz_regressions.py` / `tests/test_tree_search_framework.py`)。
  poke-arena-local は editable 依存のため working copy が当該コミットに乗った時点で反映済み。
- **症状**: `TreeSearchPlayer` を `max_plies=2` で探索させると `list index out of range`
  でクラッシュ(`my_commands[0]` 付近)。深さ1では発生しない。
- **再現条件**: 2手目の再帰探索(`_best_command(sim, plies-1)`)に入った局面で、瀕死による
  交代割り込み(switch phase)が絡み、`battle.available_commands()` が情報隠蔽により
  空リストを返すとき。`HeuristicSelectionHeuristicEvalPlayer` の自己対戦・`max_plies=2` で
  再現。
- **根本原因**: `_best_command()` の**内側plyブランチ**(`plies != max_plies` 側)が
  `battle.available_commands()` を直接呼んでおり、トップレベルブランチ
  (`_toplevel_commands` / `_available_commands_with_recovery`)が持つ復元フォールバック
  (switch phase で空が返ったとき `state.team` から交代コマンドを復元する処理)を
  欠いていた。トップレベルだけが復元経路を持ち、内側plyは持たない**非対称**が原因。
- **該当**: `src/jpoke/players/tree_search_player.py` `_best_command()` 内側plyブランチ
  (発見時 190-201行付近)。復元ヘルパ `_available_commands_with_recovery()` は同ファイル
  294行付近に定義、トップレベルは89行付近で使用。
- **推奨修正方針**: 内側plyブランチでも `_available_commands_with_recovery(battle, self)` /
  `(battle, opponent)` を使い、トップレベルと同じ復元経路に揃える。復元しても両手が空になる
  稀な局面は、それ以上探索せず葉として `self.evaluate(battle)` を返す空ガードを入れる
  (このブランチの返り値コマンドは `_evaluate_node` がスコアのみ使い破棄するため、
  コマンドは破棄前提のプレースホルダでよい)。
- **回帰テスト案(jpoke側)**: `max_plies=2` で瀕死交代が2手目に絡む局面を固定シードで
  再現し、クラッシュせず着手を返すことを assert する。
- **性能メモ**: 修正後、深さ2は完走するが約12倍遅い(スモーク実測 深さ1≈0.91秒/戦 →
  深さ2≈10.8秒/戦。`TopKPruningMixin` の枝刈りは ply-1 のみに効き2手目には効かないため。
  `max_nodes=4000` の上限でもほぼ改善せず 10.6秒/戦)。ゲート実験のN設計時にこのコストを織り込む。
