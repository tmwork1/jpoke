# bug06: 16段階乱数の計算に float 誤差があり、乱数段階のダメージが1小さくなることがある

## 症状

`DamageCalculator.calc_damages()` の乱数段階が `int(max_damage * (0.85+0.01*i))` で計算されており、
float 誤差により、本来の
`max_damage * (85 + i) // 100` より1小さくなる段階がある。

例: `max_damage = 100`, `i = 6`（91%）→ 本来 `91`、現実装は `90`。`max_damage = 125`, `i = 7`（92%）→ 本来 `115`、現実装は `114`。
`max_damage` 1〜1999 × 16段階のうち 54 通りでずれる（2026-12-09 確認）。

## 再現条件

- 乱数段階 `i` で `0.85 + 0.01*i` が真値より僅かに小さい float になり、かつ
  `max_damage * (85+i)` が100の倍数になる組み合わせ。

## 根本原因

小数での乗算。ゲーム本来の計算は整数の `floor(d * (85+i) / 100)`。

## 該当箇所

- `src/jpoke/core/damage.py` `DamageCalculator.calc_damages()` の16段階ループ先頭

## 推奨修正方針

`d = max_damage * (85 + i) // 100` に置き換える。既存の確定数・致死率テストの期待値が
変わりうるため、挙動変更として単独の PR で修正し、差分の出るテストを個別に確認する。
（`.internal/plan/damage_lethal_performance.md` 1-2 の注記でも指摘済み。2026-12-09 の
高速化 PR `feature/perf-observation-and-rounding` では挙動を変えないためこの行は据え置いた）

## ステータス

修正済み(`feature/fix-damage-roll-float`)。回帰テスト: `tests/test_damage.py::test_乱数段階_float誤差で1小さくならない`
