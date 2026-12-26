# fast-jpoke 追従が必要な jpoke の変更

fast-jpoke (`../fast-jpoke`) は jpoke を Rust へ移植したもの。jpoke の**挙動・データ・公開 API を変えたら**、
この表の先頭に 1 行追記する (新しいものが上)。fast-jpoke 側は `[ ]` の行を拾い、codegen と差分テストを
再実行して反映したら `[x]` にする。

## 運用

- 追記の対象: ダメージ計算/ハンドラ/データ (pokedex・技・特性・持ち物) の変更、`jpoke.*` 公開 API の追加・契約変更。
  docs のみ・テストのみ・性能に無関係な内部リファクタは不要。
- 書式: `- [x] YYYY-MM-DD <ブランチ/commit>: <ファイル・関数>: <変化>`
- jpoke のブランチを main へマージする前に、挙動変更があればこの表へ追記したかを確認する。
- fast-jpoke 側の確認: `git log --since=<最終 [x] の日付> -- src/jpoke/data src/jpoke/handlers src/jpoke/core`
  と、この表の `[ ]` の両方を見る (追記漏れ対策)。

## 変更履歴

- [x] 2026-12-26 fix/stockpile-revert: `Volatile.missed_boosts` を追加し、はきだす・のみこむ (リーサル計算の はきだす も) は たくわえる で実際に変わった分だけランクを戻す (`Volatile.stockpile_revert`) → fast-jpoke 853447d (master 39a547f) で反映済み
- [x] 2026-12-26 feature/times-hit: `Pokemon.times_hit` (switch スコープ。攻撃技を受けた回数) と `Battle.set_times_hit` / `get_times_hit` を追加、ふんどのこぶしの威力をこの回数で決める (ON_CALC_POWER_MODIFIER → ON_MODIFY_BASE_POWER、最大350)、へんしんは回数もコピー。おはかまいりは延べ回数 (`total_fainted_count`) で決める (下限はいまひんしの控えの数、最大100回) → fast-jpoke 9dfc73b (master b336ead) で反映済み
- [x] 2026-12-26 feature/bot-feedback-ability-count: 公開 API `Battle.set_ability_count` / `get_ability_count` / `set_fainted_count` / `get_fainted_count` を追加（スロースタートの経過、そうだいしょうの補正率と延べ回数。イベント・ログなし）、`core/observation_builder.py` `_mask_ability`: 未公開の特性のカウントを引き継ぐ → fast-jpoke 7c04821 で反映済み (固定シナリオ `setup_ability_count_*`、途中盤面のファジング)
- [x] 2026-12-26 fix/perish-count: `handlers/move_status.py` `ほろびのうた_apply` / `handlers/ability.py` `ほろびのボディ_apply_perish_song_on_contact`: 付与の count を 3 → 4 (使ったターンを含め4回目のターン終了でひんし。`set_volatile` の count の意味は不変)
- [x] 2026-12-26 fix/choice-lock-item-lost: `core/item_manager.py` `ItemManager._change_item`: 新しい持ち物がこだわり系（`Item.is_choice`）でなければ揮発状態「こだわり」を外す（ログは持ち物の増減の直後、ハンドラ登録・ON_ITEM_GAINED の前）。`handlers/volatile.py` `こだわり_restrict_commands`: 持ち物が無効の間は制限しない
- [ ] 2026-12-25 fix/copy-mid-move: `core/battle.py` `_clone` / `core/move_executor.py` `finish_suspended_moves` / `core/turn_controller.py` `__deepcopy__`: 技の途中で作った複製・観測では、実行中の技を後始末 (技ハンドラの解除、ON_END_MOVE・ON_TEARDOWN_MOVE、行動済みの記録、run_move の深さ) してから渡し、勝敗ログの抑制区間も閉じる (fast-jpoke は fix/foe-inactive で対応済み。未 merge)
- [x] 2026-12-25 fix/type-chart-fighting: `data/type_chart.py` `TYPE_MODIFIER`: かくとう → どく・むし を 1.0 → 0.5
- [x] 2026-12-25 feature/bot-feedback-state: 公開 API の拡張（既定の挙動は不変）: `set_ailment(elapsed_turns=)`（ねむりは残りを条件つきで抽選、`force` は同名でも値を渡せば入れ直す）、`set_volatile(move_name=, hp=, bind_damage_ratio=)`、`activate_side_field(amount=)`、`set_last_move`。→ fast-jpoke sync/state (2928957) で反映
- [x] 2026-12-25 feature/bot-feedback-types: `まもる系_連続使用失敗チェック` を `まもる系_失敗チェック` に改名し、相手の行動が残っていないとき（`Query.has_pending_action_at`）も失敗にした fast-jpoke b3c3f09（sync/types）で反映
- [x] 2026-12-25 feature/bot-feedback-types: へんげんじざい・リベロ: ソウルビートの HP 不足を `ソウルビート_check_hp`（ON_TRY_MOVE_1 の 30）へ分離、`ポルターガイスト_check_item` を ON_TRY_MOVE_1 の 30 へ、ゴースト以外が使うのろいの対象を使用者自身に変更 fast-jpoke b3c3f09（sync/types）で反映
- [x] 2026-12-24 feature/bot-feedback-types: 公開 API `Battle.set_type_override` / `get_type_override` / `set_ability_activated` / `get_ability_activated` を追加（イベント・ログなし、場の個体のみ。観測で未公開の特性に差し替えるときも使用済みを引き継ぐ） → fast-jpoke sync/types (c710014) で反映
- [x] 2026-12-24 feature/bot-feedback-types: `data/ability.py`・`data/volatile.py`・`data/moves/`: へんげんじざい・リベロを ON_TRY_MOVE_1 の priority=60 へ（溜め技のみ ON_MOVE_CHARGE でも判定する `へんげんじざい_change_type_on_charge` を追加、ねごと等では発動しない）。まもる系・みちづれの連続使用とかえんのまもり_check を ON_TRY_MOVE_1 の 30 へ、しめりけを 30、姿を隠した相手の判定を 90 へ → fast-jpoke sync/types (c710014) で反映
- [x] 2026-12-24 feature/bot-feedback-types: `model/pokemon.py` `Pokemon.clear_type_changes` を追加し、タイプ変化は後から起きたものを有効にした（特性・技・揮発状態・へんしん・`set_form`〈メガシンカを含む〉で、それまでの変化を消す。ぎたいは追加タイプを残す）。みずびたし・まほうのこな・もりののろい・ハロウィンは、上書きされて残った同名の揮発状態を外してから付与する → fast-jpoke sync/types (c710014) で反映
- [x] 2026-12-22 feature/bot-feedback-set-boosts: 公開 API `Battle.set_boosts(target, boosts)` を追加（全能力のランクを絶対値で設定、イベント・ログなし）、`Battle.set_ailment` に `force`、`Battle.set_weather` / `set_terrain` に `overwrite` を追加（既定の挙動は不変） → fast-jpoke b246f73 で反映済み (`Battle.set_boosts`・`force`・`overwrite`、tests/py/test_api.py)
- [x] 2026-12-22 feature/bot-feedback-unsupported: `data/moves/`・`data/volatile.py`: 技スターアサルト・たこがため、揮発状態たこがため、`StatChangeReason` の `たこがため` を追加（`MOVES` の件数・並びが変わるので、ゆびをふるの抽選候補も変わる） → fast-jpoke sync/unsupported で反映済み (固定シナリオ `octolock_*`・`meteor_assault`)
- [x] 2026-12-22 feature/bot-feedback-unsupported: `handlers/ability.py` `ミラーアーマー_reflect_stat_drop`: 発生源の無い（`source=None`）低下と、たこがため状態による低下は跳ね返さずそのまま受ける（`source=None` は従来 AttributeError） → fast-jpoke sync/unsupported で反映済み (固定シナリオ `octolock_*` と PROGRESS の同節)
- [x] 2026-12-21 feature/bot-feedback-search: `core/battle.py` `Battle.step` / `_filter_resume_commands`: 割り込み交代待ちからの再開 step は、保留中の席は交代だけ・保留中でない席は予約が空のときだけ予約し、他は検証せず捨てる (再開時のみ空 commands を許す)
- [x] 2026-12-21 feature/bot-feedback-search: `core/turn_controller.py` `_run_switch_phase` / `_run_move_phase` / `step`: 割り込み解決後に未消費の交代を実行、観測由来の盤面で予約の無い行動枠は飛ばす、ターン末に残り予約を破棄
- [x] 2026-12-21 feature/bot-feedback-search: 公開 API `Battle.set_observation_estimates` / `ObservationEstimate` と `core/observation_builder.py` の推定値埋め (copy で引き継ぎ、`selected=True` で未登場個体を選出に残す)
- [x] 2026-12-21 feature/bot-feedback-misc: `core/battle.py` `Battle.calc_damages`: 攻撃側が場に出ていなければ、技・持ち物によらず ValueError (従来は威力0になる経路、持ち物なしのなげつける・変化技で `[0]` を返していた)
- [x] 2026-12-21 feature/bot-feedback-misc: `data/megaevol.py` `get_mega_forms`: フォルム違い種族を接尾辞なしの名前でも引ける (`シャリタツ` → `{シャリタツナイト: メガシャリタツ}`。既存の戻り値は不変。`get_mega_base` も不変)
