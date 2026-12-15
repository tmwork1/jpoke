# bug07: `override_ejectpack_interrupt` が、だっしゅつパック待ちが無くても毎回素早さ順を解決する(性能・乱数消費)

- 発見: 2026-12-15、poke-arena-local のゴウカザル1on1同族戦(r004/g003、p017=深さ1探索同士)の模擬対戦をプロファイルしていて発見。
- ステータス: 修正済み(`feature/fix-bug07-ejectpack-speed-order`)。「余力があれば」の項目(メモ化・clone軽量化)は未着手
- 回帰テスト: `tests/items/test_item_ta.py::test_だっしゅつパック_発動待ちが1人以下なら同速でも乱数を消費しない`

## 症状
- 1戦(平均約4ターン、約39ms)あたり、`SwitchManager.override_ejectpack_interrupt` が約730回、`resolve_speed_order` が約840回呼ばれる。
  - cProfile(60戦)では、`override_ejectpack_interrupt` が全体の約11%(0.81s/7.5s)、`resolve_speed_order` が約11% を占めた。
  - `calc_speed_order_key` / `calc_effective_speed` は合計で約14万回呼ばれる。
- 探索(`MinimaxPlayer` の分岐シミュレーション)の中で、毎ターン・毎分岐ごとにこの処理が走るので、探索AIほど重くなる。

## 再現条件
- だっしゅつパックを誰も持っていない対戦で、普通にターンを進めるだけで起きる。
- 同族戦のように実効素早さが同じになりやすい組み合わせでは、乱数も消費する(根本原因を参照)。

## 根本原因
`src/jpoke/core/switch_manager.py` の `override_ejectpack_interrupt`(発見時は402行付近)は、次の処理を無条件に行う。

1. `self.battle.resolve_speed_order()` で場のポケモンを素早さ順に並べる。
2. その順に `state.interrupt == Interrupt.EJECTPACK_REQUESTED` かどうかを調べる。

`EJECTPACK_REQUESTED` の人が1人もいなくても、手順1が毎回走る。呼び出し元は `turn_controller.py` の3か所(285・421・535行付近)と `switch_manager.py` の2か所(208・232行付近)で、ターンの各段階ごとに呼ばれる。

`SpeedCalculator.resolve_speed_order`(`speed_calculator.py` の141行付近)には、次の副作用がある。
- 全員の `calc_speed_order_key` を計算し、そのたびに素早さ補正のイベントを emit する。
- **全員が同速なら `self.battle.random.shuffle(actives)` で乱数を消費する。**

このため、だっしゅつパックと無関係な対戦でも、同速の局面では乱数列が進む。結果の再現性は保たれる(決定的)が、だっしゅつパックの有無と関係なく乱数の消費が変わるのは意図した挙動ではないと思われる。

## 推奨修正方針
- `override_ejectpack_interrupt` の冒頭で、`EJECTPACK_REQUESTED` の状態を持つプレイヤーが2人以上いるときだけ素早さ順を解決する。
  - 0人なら何もしない。
  - 1人ならその人に flag を設定して終える。
- 修正すると同速の局面での乱数消費が変わる。そのため、同じ seed で修正前と勝敗が変わる対戦が出る。修正は版を上げて告知するのがよい。
- 余力があれば次も検討する。
  - 同一ターン内の `calc_effective_speed` のメモ化(場の状態が変わらない間は同じ値になる)。
  - 分岐ごとの clone/restore(`BranchCopier`、cProfile で約19%)の軽量化。

## 影響
- poke-arena-local の player_model ランでは、時間の大半が模擬対戦(1日約2.7万戦)。この処理を省ければ、1戦あたり1〜2割の短縮が見込める(上記の割合からの推定で、実測ではない)。
