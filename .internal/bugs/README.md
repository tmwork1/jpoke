# バグログ

jpoke 本体の不具合のうち、即時修正せずに記録しておくものを置く。
主に sibling repo `poke-arena-local`(jpoke を editable 依存として使う研究プロジェクト)の
実験中に発見されたもの。

## 運用ルール

- **1バグ = 1ファイル**。`bugNN_<短い英語スラッグ>.md` で作成し、下の索引に1行追加する。
- 各ファイルには 症状 / 再現条件 / 根本原因 / 該当箇所 / 推奨修正方針 / ステータス を書く。
- 行番号は発見時点のもの。参照時は関数名・シンボルで再確認する。
- ステータスは `未修正` / `修正方針提示済み` / `修正済み(コミットSHA)` のいずれかで明記する。
  修正したら回帰テストのパスもファイルに追記する。

## 索引

| # | ファイル | 概要 | ステータス |
|---|---|---|---|
| 1 | [bug01_depth2_faint_switch_indexerror.md](bug01_depth2_faint_switch_indexerror.md) | 深さ2探索で瀕死交代割り込み時に `IndexError`(`_best_command` 内側plyが復元フォールバックを欠く) | 修正済み(`a20b0482e`) |
| 2 | [bug02_estimate_hook_move_reservation_switch_leak.md](bug02_estimate_hook_move_reservation_switch_leak.md) | `estimate_opponent_team` 使用時、相手が「move予約」状態でも交代コマンドが候補に漏れ `InvalidCommandError`(`_resolve_estimated_commands` が `required_command_type == "move"` を未考慮) | 修正済み(`feature/fix-bugs-02-03`) |
| 3 | [bug03_masked_ability_item_placeholder_revealed_true.md](bug03_masked_ability_item_placeholder_revealed_true.md) | マスキング後、特性/持ち物候補が2種以上ある種の未公開プレースホルダが `revealed=True` になる(`GameEffect` 既定値の持ち越し) | 修正済み(`feature/fix-bugs-02-03`) |
| 4 | [bug04_opponent_nested_search_in_sim_faint_switch.md](bug04_opponent_nested_search_in_sim_faint_switch.md) | 探索sim内で相手の瀕死交代が相手のフル探索を入れ子起動(`_searching` が探索主体のみ)。depth1リーグでCPU約21%を消費 | 修正済み(`feature/bug04-opponent-stub`) |
| 5 | [bug05_megaevol_command_duplicated.md](bug05_megaevol_command_duplicated.md) | メガシンカ可能な局面で `available_action_commands` に `MEGAEVOL_k` が2回入る(`command_manager` の `_can_use_megaevol` 分岐とメガストーンのハンドラ `mega_modify_command_options` の二重追加) | 修正済み |
| 6 | [bug06_damage_roll_float_error.md](bug06_damage_roll_float_error.md) | 16段階乱数を `int(max_damage * (0.85+0.01*i))` の float で計算しており、誤差で1小さい段階がある(例: 100×91% が 90、1〜1999 で54通り) | 修正済み(`feature/fix-damage-roll-float`) |
| 7 | [bug07_ejectpack_interrupt_speed_order_every_call.md](bug07_ejectpack_interrupt_speed_order_every_call.md) | `override_ejectpack_interrupt` がだっしゅつパック待ちが無くても毎回 `resolve_speed_order` を呼ぶ(1戦あたり約730回、CPU約11%)。同速時は乱数も消費する | 修正済み(`feature/fix-bug07-ejectpack-speed-order`) |
