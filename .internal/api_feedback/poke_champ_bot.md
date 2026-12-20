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
