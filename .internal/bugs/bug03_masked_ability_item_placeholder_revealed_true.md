# #3 マスキング後の未公開特性/持ち物プレースホルダが`revealed=True`になり、hook実装が「未公開」を検知できない

> 発見元: sibling repo `poke-arena-local`(jpoke を editable 依存として使う研究プロジェクト)。
> 文中の `poke_arena.*` / `scripts/*` / `docs/ai_improvement_plan/*` は poke-arena-local 側のパスを指す。

- **発見**: 2026-08-02(不完全情報化テーマの実装、`docs/ai_improvement_plan/
  imperfect_information_2026-08.md`のestimator腕`UsageEstimatorMixin`/
  oracle腕`OracleOpponentEstimationMixin`の`estimate_opponent_team()`実装・
  単体検証時)。
- **ステータス**: 修正済み(2026-12-05、ブランチ `feature/fix-bugs-02-03`)。`_mask_ability()`/`_mask_item()` で
  空プレースホルダ生成直後に `revealed = False` を設定。回帰テスト: `tests/test_observation.py`
  (未公開プレースホルダが `revealed=False`、公開済みは `revealed=True` のままであることを確認)。
- **症状**: `TreeSearchPlayer.choose_command()`が受け取る観測用`Battle`
  (`build_observation()`によりマスキング済み)上で、相手の特性が2種以上ある種
  かつ実対戦中まだ公開されていないポケモンについて、`mon.ability.revealed`を
  読むと**`True`**が返る(名前は`""`=空で未公開のままなのに、`revealed`フラグは
  「公開済み」を示してしまう)。持ち物(`mon.item`)についても同様の現象が起きる
  (`mon.item.revealed`が常に`True`になる)。技(`mon.moves`)には同種の問題は
  無い(未公開技はリストから除去されるだけで、置き換え後のプレースホルダに
  `revealed`を誤って立てる経路が存在しない)。
- **再現条件**:
  ```python
  from jpoke import Battle, Player, Pokemon
  p0 = Player(username="P0")
  p1 = Player(username="P1")
  p0.team = [Pokemon("フシギダネ", item_name="", move_names=["はっぱカッター"])]
  p1.team = [Pokemon(
      "ゼニガメ", item_name="いのちのたま",
      move_names=["みずでっぽう", "たいあたり", "でんこうせっか", "みがわり"],
      ability_name="げきりゅう",  # ゼニガメは特性候補が2種以上(げきりゅう/隠れ特性)
  )]
  battle = Battle(p0, p1, n_selected=1, seed=1, mega_evolution=False, terastal=False)
  battle.start()
  masked = battle.build_observation(observer=p0)
  mon = masked.get_team(p1)[0]
  print(mon.ability.revealed, repr(mon.ability.name))  # True '' が出力される
  print(mon.item.revealed, repr(mon.item.name))         # True '' が出力される
  ```
  特性/持ち物の候補が1種類しか無い種(`len(mon.data.abilities) <= 1`)では、
  この現象は再現しない(後述の根本原因の分岐条件により、そもそもプレースホルダへの
  置き換えが起きないため)。
- **根本原因**: `src/jpoke/core/observation_builder.py`の`_mask_ability()`
  (発見時142-172行)・`_mask_item()`(発見時175-193行)が、未公開かつ複数候補が
  ある場合に`mon.ability`/`mon.item`を**新規の空インスタンス**
  (`Ability()`/`Item()`、引数省略=名前`""`)へ置き換える設計になっている:

  ```python
  def _mask_ability(battle, mon, is_active):
      if (not mon.ability.revealed and len(mon.data.abilities) > 1):
          ...
          mon.ability = Ability()
          ...
  ```

  一方、置き換え先の`Ability()`/`Item()`はどちらも`GameEffect`
  (`src/jpoke/model/effect.py`)を継承しており、`GameEffect.__init__()`
  (発見時40行)が

  ```python
  self.revealed: bool = True
  ```

  と**無条件に**`revealed=True`で初期化する(同ファイルのコメント「効果は
  作られた時点では既知の情報として扱う」の通り、`GameEffect`単体は「新規に
  作られたインスタンスは既知」という前提で設計されており、対戦専用の「相手に
  対して未公開」という状態は`PlayerState._hide_initial_effects()`が別途
  `revealed = False`を明示的に立てて表現する方式になっている)。

  `_mask_ability()`/`_mask_item()`は、隠蔽のために生成した空プレースホルダの
  `revealed`を`False`に明示的に再設定していないため、プレースホルダ自身の
  `GameEffect`既定値(`True`)がそのまま残ってしまう。結果として「名前は空
  (未公開の見た目)なのに`revealed`フラグは公開済みを主張する」という矛盾した
  状態になる。
- **該当**: `src/jpoke/core/observation_builder.py`の`_mask_ability()`
  (発見時164-172行、特に170行目`mon.ability = Ability()`)・`_mask_item()`
  (発見時175-193行、特に190行目`mon.item = Item()`)。
- **推奨修正方針(未検証)**: `mon.ability = Ability()`/`mon.item = Item()`の
  直後に`mon.ability.revealed = False`/`mon.item.revealed = False`を明示的に
  設定する(1行追加で足りるはず)。これにより「プレースホルダの名前が空」と
  「`revealed`フラグ」の意味が一致し、`estimate_opponent_team()`実装側が
  `if not mon.ability.revealed:`という素直な条件で「本当に未公開か」を判定
  できるようになる。
- **影響**: `TreeSearchPlayer.estimate_opponent_team()`をオーバーライドする
  hook実装(jpoke公式サンプル`examples/02_tree_search/03_estimate_opponent.ipynb`
  は技の推定のみを扱っており、特性/持ち物の推定例は無い)が「`.ability.revealed`/
  `.item.revealed`が`False`のときだけ埋める」という直感的な実装をすると、
  **特性/持ち物の候補が2種以上ある種については常にスキップされ、決して
  埋められない**(候補が1種類しか無い種のみ正しく埋まる、という種依存の
  非対称な欠落になる)。技(`move`)の推定には影響しない。
- **poke_arena側の対応(2026-08-02、独立検証を受けて修正)**: 当初は事前登録
  (`docs/ai_improvement_plan/imperfect_information_2026-08.md`§2.2)の文言に
  忠実に`.revealed`をチェックする実装にしていたが、独立検証によりこの制約が
  想定以上に深刻(estimator/oracle両腕とも特性・持ち物の推定/注入が事実上
  デッドコード化)であることが判明したため、`poke_arena.players`の
  `UsageEstimatorMixin._fill_ability()`/`_fill_item()`・
  `OracleOpponentEstimationMixin.estimate_opponent_team()`を`.revealed`では
  なく`.name == ""`ベースの判定に修正済み(jpoke非改変、poke_arena側の自衛策
  として完結。bug02の`EstimatedSwitchLeakGuardMixin`と同型のアプローチ)。
  本jpokeバグ自体は未修正のまま。
