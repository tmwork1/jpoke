# poke-champ-bot からの要望

`../poke-champ-bot` (ポケモンチャンピオンズの対戦ボット) の開発中に出た jpoke への要望。高速化・API・データの追加など。
運用は [README.md](README.md) の運用ルールに従う (`[ ]` 未判断 / `[x]` 対応済みか見送り確定、対応したら末尾に `→ 対応内容 (日付)`)。

## 判断・評価の高速化 (2026-12-20) — 保留

背景: ボットは対戦中の 1 手を jpoke の探索で決めている (打ち切り約 1.5 秒、上限 3 秒、ターン制限は 45 秒)。
構築評価 `party/sim_eval` は 1 戦あたり約 0.09 秒で、候補 181 案の評価が 300 秒の予算に収まらず持ち越しになった。
純 Python なので、対戦メッセージの OCR スレッドと GIL を取り合う。

- [ ] ボトルネックを計測する (探索 1 手・`sim_eval` 1 戦のプロファイル)
- [ ] ダメージ計算を高速化する
- [ ] 状態コピーを高速化する

## メガシンカ形態の名前解決 API (2026-12-20)

背景: ボットは立ち絵から「メガルカリオZ」などのメガ形態を読み、ベース種族とメガストーンに戻す対応表
(`team_preview.mega_base_of` / `mega_forms`) を自前で持ち、`MEGA_STONES` を直接参照している。

- [x] 「メガ形態名 → (ベース種族, メガストーン)」を引く API → `jpoke.get_mega_base(mega_name)` を追加。メガ形態でなければ `None` (2026-12-20)
- [x] 「種族 → 取りうるメガ形態」を引く API → `jpoke.get_mega_forms(name)` を追加。`{メガストーン: メガ形態}` を返し、メガシンカしない種族は `{}` (2026-12-20)
- [x] `docs/quick_reference.md` に記載 → 「メガシンカ形態の名前解決」節を追加 (2026-12-20)
- [x] poke-champ-bot 側で自前の対応表を `get_mega_base` / `get_mega_forms` に置き換える (ボット側の作業) → team_preview.mega_base_of/mega_forms、integrity.can_mega/mark_opp_mega、battle_msg・party/bot_adapter の _base_species を API 委譲に置換、全テスト通過 (日付 2026-12-20)
- [x] フォルム違い種族 (シャリタツ) の扱い: `get_mega_base("メガシャリタツ")` は `シャリタツ(そった)` を返し、`get_mega_forms("シャリタツ")` は `{}` (ボットのスプライト名は `シャリタツ`)。フォルム接尾辞なしの名前でも引ければ便利 (ボット側は接尾辞を落として吸収済み) → `get_mega_forms` が接尾辞なし名 (`シャリタツ`) でも引けるようにした。`get_mega_base` は後方互換のため接尾辞付きのまま返し、docs/quick_reference.md に追記。ニャオニクスのように同一ストーンで複数フォルムが該当する場合は先頭 (オス) を返す (2026-12-21)

## 高速化は fast-jpoke (Rust 移植) で対応・bot に組み込み済み (2026-12-21)

`../fast-jpoke` が探索 (`decision._probe`)・`sim_eval`・メガ API を 50〜200 倍に高速化。bot は既定で fast_jpoke を使う
(`decision.ENGINE`、`POKE_CHAMP_ENGINE=jpoke` で戻せる)。jpoke 本体の高速化チェックリストは据え置き (bot-full/bot-shadow と
offline_eval の DecisionPlayer は jpoke のまま)。jpoke 側に残る要望:

- [x] jpoke の探索 sim で割り込み交代 (とんぼがえり等) 待ちの盤面から step すると、予約済み `SWITCH_i` が技スロット i として解決され、
  i ≥ 技数で IndexError (`resolve_move_at`)。max_depth=3 の約 12% の局面で発生 (fast-jpoke が再現。`interrupt="fallback"` なら出ない)
  → 原因: 再開 step が渡された全コマンドを予約していた (入れ子探索は相手にも switch フェーズの交代候補を渡すため、余った交代が
  割り込み解決後の行動順決定・ふいうち判定・次ターンで技スロットとして解決された)。`Battle.step` の再開時に、割り込み保留中の席は交代だけ、
  保留中でない席は予約が空のとき (観測で隠された相手の未行動枠) だけ予約し他は捨てる (検証もしない)。交代フェーズで順番が過ぎた席の交代を
  割り込み解決後に実行、観測由来の盤面で予約の無い行動枠は飛ばす、ターン末の残り予約は破棄。回帰テスト `tests/test_interrupt_resume.py` (2026-12-21)
- [x] 探索の観測マスクで相手の性格/努力値が まじめ/0 になる (bot の推定型が効かない)。観測に推定型を渡せるようにしたい
  → `battle.set_observation_estimates(observer, {相手team_index: ObservationEstimate(nature=, evs=, item=, ability=, moves=, selected=)})`
  を追加 (`from jpoke import ObservationEstimate`)。観測で隠す部分だけ推定値で埋める (公開済みは上書きしない)。推定の技は最上位の相手候補手に
  `MOVE_x` として加わる。未登録なら従来どおり。docs/quick_reference.md「複製系」に記載 (2026-12-21)
- [x] 公開済みの相手が全員倒れると TOD 勝ち (+inf) と評価される (未登場の選出外が見えない)。bot 側の観測で扱いを決めたい
  → 上の `ObservationEstimate(selected=True)` で、未登場の個体を観測の選出に残せる (選出数 `n_selected` まで、公開済みの後ろに足す)。
  控えへの `SWITCH_x` も相手候補手に加わり、公開済みが全滅しても `judge_winner()` は決着にしない。bot は `_opponent_lineup` の補った個体
  (推定で補った個体) に `selected=True` を付ければよい (2026-12-21)
- [x] 控えのなげつける: 持ち物なしで `calc_damages` が `[0]` を返す (他の技は ValueError)。挙動を揃えたい → `Battle.calc_damages` は攻撃側が場に出ていなければ常に ValueError に統一 (他の技が ValueError だったのは相手特定 `foe` の失敗のため。威力0の早期 `[0]` が先に効く経路だけが例外だった)。テスト追加 (2026-12-21)
- [x] jpoke を更新したら fast-jpoke の codegen と差分テストを再実行する運用 (jpoke 側の変更点を通知する仕組みが欲しい) → `.internal/api_feedback/fast_jpoke_sync.md` に fast-jpoke 追従が必要な変更を 1 行ずつ記録する運用を追加 (README に追記)。fast-jpoke 側は `[ ]` 行を拾って反映後 `[x]` にする (2026-12-21)

## 変化技 (補助技) の評価と探索盤面 (2026-12-21)

背景: bot の行動選択は葉の評価が HP 割合差だけで、ステロ・壁・あくび・積みが常にほぼ 0 点 (設計書 `poke-champ-bot/docs/reports/status-move-eval-design-2026-12-21.md`)。
bot 側で状態ベースの将来価値 Φ を Python 参照実装 (jpoke の Battle を読む) で作り、本番 (fast-jpoke) には移植してもらう方針。
jpoke 本体の葉評価は変えなくてよい (bot が `_ProbePlayer.evaluate` で足す)。

- [x] fast-jpoke: `set_observation_estimates` / `ObservationEstimate` (fast_jpoke_sync.md の 2026-12-21 の行) を移植し、`fj.Battle` で公開する。bot の `integrations/poke_champ_bot/decision.build_battle` から、想定選出の各個体に `selected=True`・性格・努力値を渡す。現状の fast-jpoke では、本番の探索で相手の控えが存在しない (直近 154 ターン中 100 ターンで最善手が偽の +inf) うえ、推定型の努力値も効かない → 対応済み (fast-jpoke b06488b、固定シナリオ `obs_estimates`)
- [x] fast-jpoke: 葉の評価の拡張。`SearchConfig` に Φ の重み (FV_W, FV_HORIZON, FV_BOOST_W, FV_STATUS_W, FV_YAWN_W, FV_YAWN_STAY, FV_HAZARD_W, FV_HAZARD_SWITCHES, FV_SCREEN_W, FV_TAUNT_W, FV_SPEED_VALUE, FV_COUNTER_DISC, FV_ALIVE_W) を足し、根で 1 回だけ前計算する表 (両陣営の選出 3×3 の物理/特殊の最良ダメージ割合・素早さ・吹き飛ばし等の有無) を Rust 側で作る。式は bot の `future_value.py` (T3 で作成予定) に合わせ、固定盤面のパリティテスト (差 < 1e-9) を置く。既定 (FV_W=0) では現行とビット一致にする → 対応済み (fast-jpoke 8c5a69b・7bb5941、`SearchConfig(fv_w, fv_params)`)
- [ ] fast-jpoke: `fj.Battle.team()` の各個体に、揮発状態 (名前・残りターン・みがわりの HP) と状態異常のカウンタ (ねむりの残りターン・もうどくの段階) を含める (bot の単体テスト・パリティ確認用)。`field()` のサイド効果は残りターンつきで出ているので、それと同じ形にする
- [x] fast-jpoke: `fj.Battle.set_volatile(seat, idx, name, count)` (jpoke `Battle.set_volatile` 相当) を公開する。bot が画面から追跡したねむけ・ちょうはつ・みがわりを、探索の盤面に入れるため → 対応済み (fast-jpoke 8c5a69b・351f315、`Battle.set_volatile(seat, idx, name, count, ...)`)
- [ ] fast-jpoke (任意・研究用): 葉の評価を Python のコールバックで差し込めるフック (遅くてよい)。Rust に移植する前に、本番と同じ 2 手読みで式を試すため
- [ ] jpoke: `TreeSearchPlayer` の docstring か早見表に、落とし穴を明記する。観測の選出は公開済みの個体だけに絞られるので、`estimate_opponent_selection` か `ObservationEstimate(selected=True)` を使わないと、相手の控えが探索に存在しない (場の相手を倒すと +inf、相手は交代できない)。性格・努力値も open_sheet に関係なく まじめ/0 に戻る
- [x] fast-jpoke: bot 側アダプタ (pokebot の `src/pokebot/fj/decision.py`。fast-jpoke から移設済み) に、対応済みの bot TUNABLE 名を `SUPPORTED` (tuple) か `DEFAULTS` のキーとして載せる。bot の `decision._route` (T4) は `FV_W`・`OBS_FULL_LINEUP`・`OBS_KEEP_STATS` が 0 以外のとき、名前がそこに無ければ jpoke 経路 (深さ `FV_JPOKE_MAX_DEPTH`) に振り分ける。移植したら名前を足すだけで本番が fast-jpoke に戻る (2026-12-21、T3) → 対応済み (pokebot `src/pokebot/fj/decision.py` の `SUPPORTED`)
- [x] fast-jpoke: Φ の移植では、根の表のダメージ割合を `calc_damages` ではなく bot `future_value.damage_fraction` の簡易式 (Lv50・ランク0・威力×A/D・タイプ一致 1.5 (てきおうりょく 2)・相性・無効化特性・命中率・平均乱数 0.925・連続技は (min+max)/2) で求める。控え同士のダメージも要るため (jpoke の `calc_damages` は場に出ていない攻撃側で ValueError)。パリティはこの式で取る (2026-12-21、T3) → 対応済み (fast-jpoke `crates/fj-search/src/future_value.rs` の `RootTables` が簡易式)
- [ ] jpoke (任意): 場に出ていない個体同士のダメージ見積もり API (例: `calc_damages(..., allow_bench=True)` か、能力値ベースの静的な見積もり)。Φ の根の表を jpoke の計算 (持ち物・特性の補正込み) にそろえたい。今は bot 側の簡易式で代用している (2026-12-21、T3)

## 探索が例外になる件 (2026-12-21)

背景: 実ログと自己対戦で、下の 2 件に当たると探索が例外になり、ボットは従来経路や軽量判断に落ちる。

- [x] (PR #415 で対応) jpoke / fast-jpoke: 使用率データに出る技が未収録。`スターアサルト` (ネギガナイト、使用率 72.8%)、`たこがため` (オトスパス、9.2%)。推定型に入ると fast-jpoke は `UnknownNameError: 不明な技名` になる。技を収録してほしい (ボット側は c-fv05-w8 の抽選でだけ未収録技を除いている)
- [x] (PR #415 で対応) fast-jpoke: 特性ミラーアーマーの個体を含む盤面を作ると `EngineError: ミラーアーマー: source が無い (seed=0, turn=0)` で止まることがある。盤面の再構築 (能力ランクの同期) で、発生源の無いランク低下を渡したときと思われる (未確認)。自己対戦 6400 戦中 2 戦・25 判断で発生。発生源が無ければ反射せず、そのまま適用してほしい。jpoke 側で同じ盤面が例外になるかは未確認

## 盤面の再構築でタイプ変化が戻る (2026-12-24)

背景: 観測から盤面を作り直す使い方だと、へんげんじざい・リベロで変わったタイプと「この登場で使用済み」が消え、毎ターンもう一度変化できる扱いになる。実戦 72 戦で自分側 61 ターン・相手側 6 ターンに影響。

- [x] fast-jpoke (jpoke に相当 API が無ければ両方): 場の個体に「一時的に変わったタイプ」と「特性をこの登場で使用済み」を設定する汎用 API。交代すると元に戻ること。着手は bot の長い自己対戦が終わってから (実行中の wheel を入れ替えられないため) → 対応済み (jpoke feature/bot-feedback-types・fast-jpoke sync/types: `Battle.set_type_override`・`set_ability_activated` と各 get。あわせて発動条件の誤りも修正)

## こだわりの固定で残った違い (2026-12-26)

背景: 持ち物を失ったときの固定の解除は PR #421 で対応。下の 3 つは起きる場面がごく限られるので後回し。

- [ ] jpoke / fast-jpoke: トリック等で別のこだわり系に替わったとき、Pokemon Showdown は固定を外すが、jpoke は残す。
- [ ] jpoke / fast-jpoke: 観測盤面で未公開の持ち物を隠すと無効の印も消え、マジックルーム中でも固定が働く。
- [ ] jpoke / fast-jpoke: 技を選んだ後、行動の前に持ち物が有効に戻ったとき、固定外の技を失敗させる判定がない。

## 変身中の盤面の再構築 (2026-12-26)

背景: 観測から盤面を作り直す使い方では、へんしん・かわりもの の後の姿を設定できない。利用側は能力ポイントと個体値を合わせて近似している。急がない。

- [ ] jpoke / fast-jpoke: 場の個体に「変身中」の状態 (種族・実数値・技・特性・タイプ・体重) を設定する汎用 API。交代すると元の姿に戻ること。
- [ ] fast-jpoke (jpoke は未確認): 相手側の観測を作る処理 (`mask_pokemon` の `set_evs`) が、変身で写した実数値を元の種族の値に戻す。

## そのほか見つけた挙動 (2026-12-25、いずれも未検証か、起きる場面がごく限られる)

- [ ] jpoke / fast-jpoke: かたやぶり の攻撃で レッドカード が働いたときの処理。
- [ ] jpoke / fast-jpoke: でんきにかえる の挙動。
- [ ] jpoke / fast-jpoke: 先読みを入れ子にしたときの、割り込み交代の再開。
- [ ] jpoke / fast-jpoke: メガシンカしたターンの行動順が、メガシンカ前の素早さで決まる疑い (今の仕様はメガシンカ後の素早さ)。

## 技の仕様の点検で残ったもの (2026-12-26)

- [ ] みらいよち・はめつのねがい が みがわり に当たらず本体の HP を減らす (`handlers/field.py` `みらいよち_damage` が `modify_hp` を直接呼ぶ)。仕様 (`.internal/wiki/moves/みらいよち.html`) では みがわり が受け、きあいのタスキ・ばけのかわ 等も働く (後半は未検証)
- [ ] ハードプレス の端数: 実装は `floor(100×HP÷最大HP)`。Showdown・damage-calc の式は割合によって威力が 1 低い。ゲーム本体でどちらかは未確認
- [ ] みらいよち・はめつのねがい が当たった分を「攻撃を受けた回数」(`Pokemon.times_hit`、ふんどのこぶし) に数えるか: 実装は数えない、Showdown は数える。ポケモンWiki に記載がなく未確認
