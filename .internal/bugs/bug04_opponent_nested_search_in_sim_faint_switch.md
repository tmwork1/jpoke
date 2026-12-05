# bug04: 探索シミュレーション内で相手の瀕死交代が相手側のフル探索を入れ子で起動する

## 症状

`TreeSearchPlayer`(`MinimaxPlayer`)同士の対戦で、探索中の分岐 `sim.step()` の終了処理で
**相手側**のポケモンが瀕死になると、相手プレイヤーの `choose_command()` がフル探索
(`_best_command` → `_score_commands` → `MinimaxPlayer._score_command`)を実行する。
自分側の瀕死交代は `_searching` フラグにより `fallback()` で即決されるのに対し、相手側は
即決されないという非対称がある。

性能への影響(poke-arena-local 簡易ルール・depth1・100人×30戦の1day、py-spy 50Hz、
2026-12-05計測): 全CPUサンプルのうち

- 入れ子探索(depth=2の `_score_command` 以下): 約11.4%
- その直前に作られる観測コピー(`build_observation`、sim内の瀕死交代経由): 約9.6%

で、合計 **約21%** がこの経路に費やされていた。

## 再現条件

- 両プレイヤーが `TreeSearchPlayer` 派生(別インスタンス)。
- 探索分岐の `sim.step()` 内で相手側が瀕死になり、相手に控えが残っている。

## 根本原因

`TreeSearchPlayer.choose_command()` の再入ガード `self._searching` はインスタンス単位の
フラグで、探索中なのは自分(探索主体)だけ。sim 内の
`SwitchManager.run_interrupt_switch()` → `Battle.resolve_command("switch", ...)` →
`CommandManager.resolve_command()` は sim の `players` に入っている**実プレイヤー
オブジェクト**の `choose_command()` を呼ぶため、相手インスタンスでは `_searching=False`
のまま通常の探索が走る。加えて `resolve_command` は `choose_command` の前に毎回
`battle.build_observation(ply)`(`copy_logs=True` の完全 deepcopy)を作る。

副作用として、相手インスタンスの `nodes_expanded` が sim 内で 0 にリセットされる。

## 該当箇所(発見時点の行番号)

- `src/jpoke/players/tree_search_player.py:209-220` `TreeSearchPlayer.choose_command`(`_searching` ガード)
- `src/jpoke/core/command_manager.py:183-184` `CommandManager.resolve_command`(`build_observation` → `choose_command`)
- `src/jpoke/core/switch_manager.py:253` `SwitchManager.run_interrupt_switch`
- `src/jpoke/core/switch_manager.py:338` `SwitchManager.run_faint_switch`

## 推奨修正方針

- 探索中であることを sim(Battle)側に持たせる(例: `Battle.copy(omniscient=True)` で作った
  探索用 sim にフラグを立てる)か、探索主体が `configure_sim()` 相当で sim 内の全プレイヤーの
  割り込み交代を `fallback` 方策へ差し替える。どちらでも自分・相手の扱いが対称になる。
- 合わせて、探索用 sim 内の `resolve_command` では観測コピーを省略する(全知 sim なので
  情報隠蔽は不要)か、少なくとも `copy_logs=False` にする。
- 相手の入れ子探索を「意図的な仕様」とする場合は、自分側も同じ扱いにして非対称を解消し、
  docstring に明記する。

## 再検討(2026-12-06)

本件の本質は性能ではなく、探索 sim が相手の**実プレイヤーの方策**を呼ぶことによる
情報漏洩(カンニング)と実プレイヤーへの副作用である。根本原因は `Battle` が `Player` を
「席の識別子」と「判断主体」の両方に使っていること。上記「推奨修正方針」は対症療法として
扱い、修正は [seat_index_and_opponent_stub.md](../plan/seat_index_and_opponent_stub.md)
の計画に従う(フェーズ2で本件の経路を塞ぐ)。

## 修正内容

ブランチ `feature/bug04-opponent-stub`。観測の相手席を、観測者が作る代役の `Player`
(`Player.make_opponent_stub`、既定は合法手の先頭を選ぶ素の `Player`)に差し替え、
観測・探索 sim から本物の相手の方策に到達できないようにした。sim 内の相手の割り込み交代は
代役が決めるため、相手のフル探索の入れ子起動・実プレイヤーへの副作用(`nodes_expanded` の
リセット等)・相手方策のカンニングが解消する。

主要コミット:

- `4d9850d35` 代役フック `make_opponent_stub` と観測由来フラグを追加
- `8ccfbdfd9` 観測の相手席を代役に差し替え本物の相手への到達を断つ
- `69c15663a` 代役差し替えの挙動テストと `TreeSearchPlayer` の docstring を追加
- `9c0feb25d` / `8c07dc649` / `c7d4eda20` / `d53f14d65` Battle 内部を席 index 化(挙動不変)
- フェーズ3の後片付け(`_available_commands_with_recovery` 削除、docs 追記)

詳細は [seat_index_and_opponent_stub.md](../plan/seat_index_and_opponent_stub.md)。
回帰テストは `tests/test_opponent_stub.py`(到達不能テスト、探索中に本物の相手の `choose_command` が呼ばれないこと等)と `tests/test_tree_search_framework.py` の `test_探索中に割り込み交代が発生してもフォールバックで完了する`。
性能の再計測(battle_copy_performance.md §2 の条件)とリーグ Elo 比較は未実施。

## ステータス

修正済み(`feature/bug04-opponent-stub`)
