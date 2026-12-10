# 計測記録と改善方針: Battle 複製(deepcopy)が木探索の計算コストを支配している

更新日: 2026-12-10
発見元: sibling repo `poke-arena-local` のリーグ実行プロファイル
ステータス: **§5.1〜5.3・§5.4 の一部は実施済み**(v0.8.0 と §9 の追加作業。§1〜8 は当初の計測記録)
関連: [bug04](../bugs/bug04_opponent_nested_search_in_sim_faint_switch.md)(探索 sim 内で相手の瀕死交代が入れ子探索を起動)

行番号は計測時点のもの。参照時は関数名・シンボルで再確認すること。

---

## 1. 結論

`MinimaxPlayer`(depth1)同士の対戦では、**CPU 時間の約 74% が `Battle.__deepcopy__` 以下**
(盤面の複製)に費やされており、ゲーム処理そのもの(`TurnController.step`)は約 20%、
葉評価は 0.3% にすぎない。

複製コストは「1回あたりが重い」と「回数が多い」の両方から来ている。1回あたりについては、
計測で次の**明確な無駄**が見つかった。

1. `Battle.copy(reseed=True)` は乱数生成器 2 個(`random`/`decision_random`)を deepcopy した
   直後に**捨てて作り直している**。この 2 個の deepcopy だけで 1 回の複製の約 18% を占める。
2. 不変な frozen dataclass `Handler` を、ハンドラ登録ごとに毎回 deepcopy している。
3. 対戦開始時から不変の `_team_snapshot`(リプレイ用の辞書のリスト)を毎回再帰コピーしている。

## 2. 計測条件

- poke-arena-local `scripts/run_league.py`、簡易ルール(`--pdb-json pdb/season01_single.json`:
  3匹チーム・技4・持ち物なし・メガ石は各チーム1匹)、100人 × 30戦/日 × 1日(1497戦)、
  `player=depth1`(jpoke `MinimaxPlayer`、max_plies=1)、12 ワーカー(multiprocessing)。
- 実行時間は 282 秒/日。
- `py-spy record --subprocesses --rate 50 --format raw` で全ワーカーを計測した(130,630 サンプル)。
  メインプロセスは 82 サンプルのみで、計算はほぼすべてワーカー側にある。
- 1回の複製の内訳は、3vs3・技4つ・特性ありの `start_battle()` 直後の盤面でマイクロベンチを
  取った(§4)。

## 3. リーグ全体のCPU内訳(py-spy、全ワーカー合計に対する割合)

| 割合 | 処理 | 経路 |
|---|---|---|
| 46% | 探索分岐ごとの盤面複製 | `MinimaxPlayer._score_command`(minimax_player.py:34)→ `Battle.copy(reseed=True, copy_logs=False, omniscient=True)` |
| 約21% | 探索 sim 内での相手の瀕死交代(bug04) | 入れ子探索の 11.4% と、その前に作る観測コピー(`build_observation`)の 9.6% |
| 19% | 探索 sim のターン進行 | `TurnController.step` 以下(本来必要なゲーム処理) |
| 9% | 実盤面で行動を選ぶたびの観測コピー | `CommandManager.resolve_command`(command_manager.py:183)→ `build_observation(ply)`(`copy_logs=True` 既定のまま) |
| 0.3% | 葉評価 | — |

`Battle.__deepcopy__` 以下の合計は 74.1% で、上表の複製系(46% と、観測コピー・入れ子探索の
大半)を合わせたもの。自己時間の上位は Python 標準 `copy.py` の汎用再帰
(`deepcopy` 21.5%、`_deepcopy_tuple` 6.5%、`_keep_alive` 4.3%、`_deepcopy_dict` 3.9%、
`_reconstruct` 2.1%)と、jpoke の `fast_copy` 13.7%・`recursive_copy` 10.8% だった。

`Battle.copy()` 自体は `deepcopy(self)` を呼ぶ薄いラッパーで、自己時間はほぼ 0。
問題は呼び出し先の `Battle.__deepcopy__` / `fast_copy` 系の実装と、その呼び出し回数にある。

## 4. 1回の複製の内訳(マイクロベンチ)

`battle.copy(reseed=True, copy_logs=False, omniscient=True)` は **約 1,690 µs/回** だった。
`_deepcopy_keys()` の各属性を**個別に** deepcopy した時間を下表に示す。memo を共有しない
単独計測なので、本番の複製での値とは一致しない。相対的な重さの目安として読むこと。

| 属性 | 型 | µs/回 | 1回の複製に対する比 |
|---|---|---|---|
| `_player_states` | list[PlayerState] | 220 | 13.0% |
| `events` | EventManager(ハンドラ 7 件) | 169 | 10.0% |
| `random` | `random.Random` | 154 | 9.1% |
| `decision_random` | `random.Random` | 145 | 8.6% |
| `side_managers` | list | 120 | 7.1% |
| `weather_manager` / `global_manager` / `terrain_manager` | 各 FieldManager | 34 / 28 / 22 | 合計 5.0% |
| `event_logger` | EventLogger(空) | 33 | 2.0% |
| その他のマネージャー・option 類 | — | 各 ≤ 9 | 合計 3% 程度 |

`PlayerState` 1人分(ポケモン3体)は約 110 µs で、ポケモン1体の内訳は `moves`(Move 4 個)が
19 µs、`ability`/`memory` が各 5 µs、`item`/`ailment` が各 3 µs だった。

cProfile では、1回の複製で `copy.deepcopy` が約 1,730 回、`recursive_copy` が約 1,180 回、
`fast_copy`(= jpoke オブジェクト)が約 124 回呼ばれていた。

## 5. 見つかった無駄(1回あたりのコストを下げる候補)

### 5.1 reseed 時の乱数生成器の deepcopy(効果: 大、リスク: 小)

- `Battle._EXTRA_DEEPCOPY_KEYS`(battle.py:301)に `random` / `decision_random` が入っている。
- `random.Random` は `__deepcopy__` を持たないため、`__reduce__` → `getstate()` が返す
  **625 要素の int タプルを `_deepcopy_tuple` が要素ごとに複製**する(`_reconstruct` 経由)。
  プロファイルでは `_deepcopy_tuple` 16.6% の全量が `fast_copy` → `deepcopy` → `_reconstruct`
  の経路から来ていた。
- `Battle.copy(reseed=True)`(battle.py:441-444)は複製後に `new.random` と
  `new.decision_random` を `Random(new.seed)` で**作り直す**。木探索は常に `reseed=True`
  なので、deepcopy した乱数状態は一度も使われずに捨てられている。
- 修正案:
  - `__deepcopy__` で乱数生成器を汎用 deepcopy の対象から外す。
  - reseed しない場合は `r = Random(); r.setstate(old.getstate())` で複製する。int タプルは
    不変なので、要素ごとのコピーは要らない。
  - reseed する場合は複製自体を省き、新規生成だけにする(`copy()` の引数を
    `__deepcopy__` に伝える経路が必要)。
- 検証: reseed あり/なしそれぞれで、複製前後の乱数列が従来実装と一致することをテストで固定する
  (再現性が前提の機能なので必須)。

### 5.2 不変な `Handler` の deepcopy(効果: 中、リスク: 小〜中)

- `RegisteredHandler.__deepcopy__`(handler.py:85)が `keys_to_deepcopy=["handler"]` として
  `Handler` を毎回 deepcopy している。
- `Handler` は `@dataclass(frozen=True)`(handler.py:30)なので、中に可変な値を持たなければ
  共有してよい。
- 修正前に、`Handler` の全フィールドが不変(関数・文字列・enum・タプル等)であることを確認すること。

### 5.3 不変な `_team_snapshot` の再帰コピー(効果: 小、リスク: 小)

- `Battle._team_snapshot`(battle.py:213)は対戦開始前のリプレイ用スナップショットで、
  `export_replay` 系(battle.py:1007)が読むだけ。
- それでも `fast_copy` が `recursive_copy` で毎回複製している(3vs3 で約 165 要素/回。
  `recursive_copy` の対象要素数としては最大)。
- 複製先では共有する(参照をそのまま渡す)か、タプル化して不変にする。

### 5.4 その他の再帰コピー(要調査)

- `Pokemon._ivs` / `_evs` / `_stats` / `boosts` も `recursive_copy` の対象。`_ivs`/`_evs` は
  対戦中に変化しないなら共有できる。`_stats` はへんしん等で変わりうるので要確認。
- 汎用の `copy.deepcopy` は、ディスパッチと memo 管理(`id()`・`dict.get`・`_keep_alive`)の
  オーバーヘッドが大きい。1回の複製で約 1,730 回呼ばれている。主要クラス(`Pokemon`/`Move`/
  `PlayerState`/`Field`)に、memo を使わない明示的なコピー(`__new__` + 属性代入)を実装すると、
  さらに短くできる見込みがある。ただし参照の付け替え(`update_reference`、`mon_map`)との
  整合に注意が必要。

## 6. 回数側の候補

- **bug04 の修正**:探索 sim 内の相手の瀕死交代を `fallback` で即決し、観測コピーも省く。
  全体の約 21% が対象。
- **探索 sim 内の `resolve_command` で観測コピーを作らない**:探索 sim は全知
  (`omniscient=True`)なので、情報隠蔽のための完全 deepcopy は不要。
- **実盤面の観測コピーを `copy_logs=False` にする**:全体の約 9% が対象。
  `CommandManager.resolve_command` が既定の `copy_logs=True` で `build_observation` を呼ぶため、
  対戦が進むほど履歴のコピーが重くなる。ただし、`choose_command()` 実装がログを参照する可能性が
  あるので、既定値の変更ではなくオプトインにするのが安全。
- **分岐数を減らす**:depth1 は 1回の行動選択で(自分の合法手 × 相手の合法手)回複製する。
  候補手の枝刈りは利用者側(例: poke-arena-local の `pruning.py`)でもできるが、探索結果が
  変わるため、jpoke の性能改善とは別に扱う。

## 7. 推奨順

1. §5.1(乱数生成器)。単純で効果が大きく、再現性テストで安全性を担保できる。
2. bug04 と、探索 sim 内の観測コピーの省略(§6)。
3. §5.2・§5.3(不変データの共有)。
4. §5.4(主要クラスの明示的なコピー実装)。効果は最大級だが、変更範囲が広い。

各段階で、poke-arena-local の同条件(簡易ルール・depth1・100人×30戦×1日、master_seed=0)を
再計測し、**対戦結果(勝敗・Elo)が変わらない**ことと所要時間を記録すること。§5.1〜5.3 は
挙動を変えない最適化なので、同一シードで結果が一致するはず。

## 8. 再現手順

```bash
# poke-arena-local で実行(py-spy は uvx で一時取得)
uvx py-spy record --subprocesses --rate 50 --format raw -o prof.txt -- \
  .venv/Scripts/python.exe scripts/run_league.py --db-path <一時パス>/simple.db \
  --pdb-json pdb/season01_single.json --n-days 1
```

```python
# 1回の複製の属性別マイクロベンチ(要旨)
import timeit
from copy import deepcopy
from jpoke import Pokemon
from jpoke.testing import start_battle

mk = lambda n, a, ms: Pokemon(n, ability_name=a, move_names=ms)
battle = start_battle(
    [mk("ガブリアス", "さめはだ", ["じしん", "げきりん", "ストーンエッジ", "つるぎのまい"]),
     mk("サーフゴー", "おうごんのからだ", ["ゴールドラッシュ", "シャドーボール", "わるだくみ", "じこさいせい"]),
     mk("カイリュー", "マルチスケイル", ["しんそく", "じしん", "りゅうのまい", "はねやすめ"])],
    [mk("ハバタクカミ", "こだいかっせい", ["ムーンフォース", "シャドーボール", "マジカルフレイム", "めいそう"]),
     mk("キョジオーン", "きよめのしお", ["しおづけ", "じこさいせい", "てっぺき", "のろい"]),
     mk("ウーラオス(れんげき)", "ふかしのこぶし", ["すいりゅうれんだ", "インファイト", "アクアジェット", "とんぼがえり"])],
)
N = 2000
print(timeit.timeit(lambda: battle.copy(reseed=True, copy_logs=False, omniscient=True), number=N) / N)
for key in battle._deepcopy_keys():
    v = getattr(battle, key)
    print(key, timeit.timeit(lambda: deepcopy(v), number=N) / N)
```

## 9. 追加作業(2026-12-10、v0.8.0 以降)

### 9.1 計測方法

- `scripts/perf/bench_tree_search.py`: MinimaxPlayer 同士(3匹・`--team6` で6匹から3匹選出)の
  ms/step と複製 µs/回。`--profile` で cProfile 上位。
- `scripts/perf/compare_logs.py`: RandomPlayer 230 シード + 木探索 30 シードのログハッシュを
  保存・比較(挙動不変の確認用)。
- 計測時は他セッションの fuzz 等で CPU が混んでおり、ゲーム単位の ms/step は同条件でも
  25〜70 ms/step とぶれた。比較は main と作業ツリーを交互に、複製単体の CPU 時間の最小値
  (`timeit.repeat(..., timer=time.process_time)`)で行った。

v0.8.0 時点の内訳(3vs3、混雑の少ない時点): 約 25 ms/step、複製 約 540 µs/回で全体の約 51%。
残りの大半は sim のターン進行。

### 9.2 実施したもの(バトルログは main と完全一致)

| 変更 | 効果 |
|---|---|
| memo を盤面全体で共有し、`EventManager` の複製でハンドラ主体を memo から付け替え | `RegisteredHandler.update_reference` の線形探索を廃止 |
| `Battle._copy_plan()`: 複製対象・参照更新対象キーを(属性名, 型)でキャッシュ | 毎回の hasattr 全走査を廃止。list 属性は先頭要素で判定(command_log を全走査しない) |
| `Pokemon.__deepcopy__` / `BaseFieldManager.__deepcopy__` の専用化、`copy_utils.deepcopy_effects` | 効果オブジェクトを汎用ディスパッチなしで複製 |
| `_team_snapshot` を JSON 文字列のタプル化 | 複製で共有(約165要素の再帰コピーを廃止) |
| Enum を `IdentityHashEnum`(`object.__hash__`)に | 辞書検索 約2倍速 |

結果: 複製 1回 約 560〜690 µs → 約 470〜500 µs(約15%)、複製内の関数呼び出し 約 2,700 → 約 1,970 回/回(-27%)。

### 9.3 検討して見送ったもの

- **選出外ポケモンの共有**: 観測由来の盤面では相手の未公開の控えが選出外扱いになり、
  `available_commands` の補完で交代に出られる(battle.py の switch フェーズ補完)。共有すると
  兄弟 sim 間で状態が漏れるため不可。観測マスクも選出外を含む全員を書き換える。
- **`_ivs` / `_evs` の共有**: `set_ivs` / `set_evs` 等がリストをその場で書き換えるため不可。
- **Field の copy-on-write**: `handlers/ability.py` 等が `wm.fields[...]` を直接書き換え、
  `_run_end_phase` の Field 走査中に方策呼び出し→複製が起きうるため危険。
- **`TreeSearchPlayer.observation_copy_logs = False`**: ログの浅い複製は既に安価で効果が小さく、
  利用者が上書きするフック(evaluate / estimate_opponent 等)がログを読む可能性がある。
- **`_sort_handlers` の事前整列**: 素早さ依存で動的。全体の 2% 未満。

### 9.4 未実施の候補(挙動が変わるため要判断)

- **`SwitchManager.override_ejectpack_interrupt` の早期 return**: 毎回
  `resolve_speed_order()` を呼ぶが、だっしゅつパック待ちの席がない(ほぼ常に)なら不要。
  `resolve_speed_order` は sim 時間の約 10% を占め、その大半がこの経路。ただし同速時は
  `battle.random.shuffle` で乱数を消費するため、省くと同一シードの乱数列(=過去のリプレイ・
  ログの再現)が変わる。
