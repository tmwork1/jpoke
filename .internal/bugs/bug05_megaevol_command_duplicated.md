# bug05: メガシンカ可能な局面で `MEGAEVOL_k` コマンドが `available_action_commands` に2回入る

## 症状

メガストーン持ちのポケモンがメガシンカ可能な局面で `battle.available_commands(player)` を呼ぶと、
同じ `MEGAEVOL_k` が**2回**含まれる。1回目は技コマンド(`MOVE_*`)の直後、2回目は交代コマンド
(`SWITCH_*`)の後ろ。

```
['MOVE_0', 'MEGAEVOL_0', 'TERASTAL_0', 'SWITCH_1', 'MEGAEVOL_0']
```

### 影響

- `TreeSearchPlayer` / `MinimaxPlayer` 等は重複した手を二重に評価する(無駄なノード展開)。
  手の集計が dict ベースの場合は後に評価した値に畳まれるため、評価値が確率的に揺れる場合は
  どちらの値が残るかに依存する。
- ランダム方策(合法手から一様に選ぶ)ではメガシンカが選ばれる確率が重複分だけ上がる。
- poke-arena-local 側の `SearchPlayer`(α-β版)は、親クラスと同じ「重複は後の評価値に畳む」規則で
  対応済み(poke-arena-local コミット `2c7bb3b`)。ノード数の比較には、この重複評価を省いた分が
  少し含まれる(α-β以外の削減)。

## 再現条件

- メガストーンを持ち、未メガシンカのポケモンが場にいる。
- `option.mega_evolution=True`(既定)。
- その局面で `battle.available_commands(player)` を見る(`battle.phase_context("action")` 内)。

### 再現確認(2026-12-06、jpoke 作業ツリー)

再現スクリプト(リポジトリ外のスクラッチに置いた):

```python
from collections import Counter
from jpoke import Pokemon
from jpoke.testing import start_battle

battle = start_battle(
    team0=[Pokemon("リザードン", item_name="リザードナイトX"), Pokemon("ピカチュウ")],
    team1=[Pokemon("ピカチュウ")],
)
player = battle.players[0]
with battle.phase_context("action"):
    commands = battle.available_commands(player)
print([c.name for c in commands])
print({c.name: n for c, n in Counter(commands).items() if n > 1})
```

実行結果(確認済み):

```
['MOVE_0', 'MEGAEVOL_0', 'TERASTAL_0', 'SWITCH_1', 'MEGAEVOL_0']
{'MEGAEVOL_0': 2}
```

## 根本原因

メガシンカコマンドの追加が**2か所**で行われている。

1. `CommandManager.available_action_commands_at`(`src/jpoke/core/command_manager.py`)が、
   `_can_use_megaevol(state)` が真のとき技インデックスごとに `Command.get_megaevol_command(i)` を
   追加する(技コマンドの直後)。
2. その後 `Event.ON_MODIFY_COMMAND_OPTIONS` を emit すると、メガストーンのハンドラ
   `mega_modify_command_options`(`src/jpoke/handlers/item.py`、`src/jpoke/data/item.py` の
   `_add_mega_stones` で全メガストーンに登録)が、`is_regular_move` な各コマンドについて再度
   `Command.get_megaevol_command(cmd.index)` を `append` する(交代コマンドの後ろに付く)。

どちらも条件(`option.mega_evolution` と `can_megaevolve()`)が同じなので、常に両方が成立して重複する。

加えて、`mega_modify_command_options` は `for cmd in value:` で**走査中のリスト `value` に
`append` している**。追加するのは `is_regular_move` でない `MEGAEVOL_*` なので現状は無限ループに
ならないが、走査中の変更は脆い書き方である。

## 該当箇所(発見時点の行番号)

- `src/jpoke/core/command_manager.py:113-114` `CommandManager.available_action_commands_at`
  (`_can_use_megaevol` 分岐での `MEGAEVOL_i` 追加)
- `src/jpoke/core/command_manager.py:124-126` 同関数の `ON_MODIFY_COMMAND_OPTIONS` emit
- `src/jpoke/handlers/item.py:90` `mega_modify_command_options`(走査中リストへの `append`)
- `src/jpoke/data/item.py:58-` `_add_mega_stones`(ハンドラ登録)

## 推奨修正方針

- メガシンカコマンドの追加経路を**どちらか一方に統一**する。
  - 案A: `command_manager.py` 側の追加(113-114行)を削除し、ハンドラに一本化する。
    (メガストーン以外のメガシンカ手段が将来入る場合は不利。ただし現状 `_can_use_megaevol` の
    条件は「選出内の全員が未メガシンカ」を含むので、その条件がハンドラ側にも必要になる点に注意。)
  - 案B: ハンドラ側(`mega_modify_command_options` と `_add_mega_stones` のハンドラ登録)を削除し、
    `command_manager.py` 側に一本化する。
- 統一後も防御として、コマンド列の重複排除(順序を保った dedup)を検討してよい。
- ハンドラを残す場合は、走査中のリストへの `append` を解消する(走査対象のコピーを回す、
  または追加分を別リストに溜めて最後に連結する)。
- 回帰テスト: `available_commands` の結果に同一コマンドが2回現れないこと、および
  `tests/test_battle_option.py` の既存メガシンカ関連テストが通ること。

## ステータス

修正済み(2026-12-06)。案B: メガストーンのハンドラ `mega_modify_command_options` を削除し `command_manager` 側に一本化。回帰テスト `tests/test_megaevol.py::test_メガシンカ_コマンドは合法手にちょうど1回だけ含まれる`
