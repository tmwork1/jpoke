# 修正計画: Battle 内部の Player 依存を除去し、観測の相手を代役 Player に差し替える

更新日: 2026-12-06
ステータス: **計画のみ・未着手**
関連:
- [bug04](../bugs/bug04_opponent_nested_search_in_sim_faint_switch.md)(探索 sim 内で相手の瀕死交代が相手の実方策を起動)
- [battle_copy_performance.md](battle_copy_performance.md) §6(回数側の候補として bug04 を挙げている)

行番号は計画作成時点のもの。参照時は関数名・シンボルで再確認すること。

---

## 1. 背景と問題の本質

bug04 は「探索 sim 内で相手が瀕死交代すると、相手の実プレイヤーの `choose_command()` が呼ばれる」
問題として報告されたが、本質は性能ではなく**設計上の情報漏洩(カンニング)と副作用**である。

`Battle` は `Player` を次の2つの役割で同時に使っている。

| 役割 | 本来の性質 | 現状 |
|---|---|---|
| 席の識別子(どちら側か) | 対戦状態の一部。状態と一緒にコピーされるべき | `Player` オブジェクトの同一性をキーにしている |
| 判断主体(方策・記憶・外部I/O) | 対戦状態の外にあるべき。コピーしてはならない | 同じ `Player` を対戦処理の内側から呼び出している |

この同居により、以下がすべて同じ根から生じている。

1. **相手方策のカンニング**: sim 内の割り込み交代で、相手の**本物の方策**が交代先を決める
   (`CommandManager.resolve_command` command_manager.py:183-184 → `ply.choose_command(sim)`)。
   探索側が仮定すべき相手の振る舞いに、相手の実際の読み・癖・内部状態が混入する。
2. **実プレイヤーへの副作用**: 相手 `TreeSearchPlayer` の `nodes_expanded` が sim 内でリセットされる。
   `CLIPlayer` が相手なら探索中に人間への入力待ちが発生しうる(推論、未実行確認)。
   学習エージェントなら内部状態が汚染される。
3. **観測経由の情報漏洩**: 観測コピーの `battle.opponent(self)` が本物の相手 `Player` を返すため、
   `.team`(対戦前の完全な構成: 技・持ち物・特性・努力値)が読める。
   **相手の Player(判断主体)にアクセスできること自体が違反**である。
4. **性能**: 入れ子探索 11.4% + 観測コピー 9.6% ≒ CPU の約21%(bug04 計測)。
5. **場当たり的な対処の蓄積**: `tree_search_player.py` の phase 凍結対策(241-253行のコメント)、
   `_available_commands_with_recovery`(365-400行)の「相手の choose_command が探索内から
   再帰的に呼ばれた場合」向けの復元処理は、いずれもこの構造の副産物。

sim 生成時に相手 `Player` を deepcopy しても、コピーは相手の本物の方策を持つので 1・3 は
解決しない。**相手を「観測者が仮定する相手(代役)」に差し替える**必要がある。

## 2. 目標とする設計

### 2.1 原則

- **Battle の内部状態は席 index(0/1)で管理する。** `Player` オブジェクトの同一性に依存しない。
- **`Battle.players` は「席 → Player」の対応表(binding)としてのみ使う。** 対戦状態ではないので
  deepcopy の対象にしない(現状どおり共有)。Player → 席 index の解決はこの対応表を同一性で引く。
- **外部 API は従来どおり `Player` を受け取る。** `battle.get_team(player)`、
  `battle.opponent(player)`、`battle.player_states[player]`、`battle.winner` 等の型・名前は維持し、
  境界で index と相互変換する。
- **観測を作るとき(`build_observation`)だけ、対応表の相手席を代役の Player に差し替える。**
  sim は観測をコピーして作られるので、観測とその子孫の sim からは本物の相手に到達できない。
  `Battle.copy()` 自体は差し替えない(実戦の複製は審判側の用途で、本物のプレイヤーのまま正当)。
- **代役は観測者自身が作る。** 代役は「観測者が仮定する相手」であり、その方策が sim 内の
  相手の割り込み交代を決める。判断を差し込むための別の仕組み(provider 等)は設けない。
- **観測された相手の情報は対戦状態側(`PlayerState`)に一元化する。** 代役は情報を持たない。

### 2.2 責務の分担

| 要素 | 持つ場所 | sim での扱い |
|---|---|---|
| 観測された相手情報・探索側の推定値 | 対戦状態 `PlayerState`(席 index で管理) | 状態と一緒にコピーされる |
| 相手席の識別と名前(公開情報) | 代役の `Player`(対応表) | 共有 |
| 相手の方策(観測者の仮定) | 代役の `Player.choose_command` | 代役が判断する |
| 自分の方策 | 本物の自分(対応表) | 再入ガードで即決(`TreeSearchPlayer` は `fallback`) |

観測された相手情報は、既に `observation_builder._mask`(observation_builder.py:80-219)が
`PlayerState.team` 上に作っている(種族は全員分、技・持ち物は判明分のみ、特性は判明 or
一意に決まる場合のみ、性格・努力値・テラスタイプは隠蔽、選出は公開済みのみ)。
`estimate_opponent_*` の推定値も同じ `PlayerState` に書き込まれ、sim に自然に引き継がれる。
代役に情報の複製を持たせてはならない(sim 内で新たに判明した情報と二重管理になり食い違う)。

### 2.3 代役の生成: `Player.make_opponent_stub`

```python
class Player:
    def make_opponent_stub(self, username: str) -> Player:
        """観測内で相手席に置く代役(= 自分が仮定する相手)を返す。

        既定はランダムに行動を選ぶ代役。`team` は空で、相手の情報は
        `battle.get_team(battle.opponent(self))` で対戦状態から読む。
        """
```

- `build_observation(observer)` がこのフックを呼ぶ。`username` は本物の相手の名前(公開情報)。
- 代役は**元の実戦 `Battle` と観測者の組ごとに1回だけ作り、キャッシュして使い回す**。
  - 探索側が親盤面で取得した `opponent`(= 代役)をそのまま `sim.step({self: ..., opponent: ...})`
    のキーに使えるので、Player → 席の対応がずれない。
  - 対戦をまたいで状態を持てるので、観測した相手の行動を記憶する等の相手モデルの拡張口になる。
- 既定の代役はランダム選択(`battle.decision_random` を使い再現性を保つ)。自分側の `fallback`
  (ランダム)と対称。代役は `team` が空で、`Player.team` が「対戦前のスナップショットであり
  対戦中の状態は `battle.get_team` で読む」という既存 docstring の方針と一致する。
- 代役は渡された盤面を読むだけで、対戦状態を書き換えてはならない(docstring に明記)。
- 当初案の「Player ではない値オブジェクト `Side`」は公開 API の型変更が必要な割に目的への
  上積みがなく、「判断の供給元 `DecisionProvider` / `interrupt_resolver`」は代役自体が相手の方策を
  担えるため不要として、いずれも不採用。

### 2.4 観測由来の盤面では観測コピーを作らない

- `build_observation` が作るコピーに「観測由来」フラグを立てる。フラグは通常の属性として
  `Battle.copy()` で sim に引き継がれる。
- `CommandManager.resolve_command` は、観測由来の盤面では `build_observation` を呼ばず、
  その盤面をそのまま `choose_command` に渡す(既に相手は代役で、情報も隠蔽・推定済みのため)。
- 効果: bug04 の観測コピー分(9.6%)が消える。`tree_search_player.py` の phase 凍結問題
  (観測コピーに `phase="switch"` が凍結され sim に引き継がれる)も発生源から消える。

### 2.5 自分側の扱い

sim 内の自分の割り込み交代では、対応表の本物の自分の `choose_command` が呼ばれ、
`TreeSearchPlayer` は `_searching` 再入ガードで `fallback` を即決する(現状どおり)。
自分自身なのでカンニングではない。`TreeSearchPlayer` を使わず独自探索を書く利用者は、
同様の再入ガードが必要になる旨を `make_opponent_stub` / `build_observation` の docstring に明記する。

## 3. 現状の Player 依存箇所(棚卸し)

`src/jpoke` 内で `get_player(` / `player_states[` / `.opponent(` / `get_team(` / `get_active(` /
`.players` / `observer` / `winner` の出現は 26 ファイル・333 箇所。主要な「状態として Player を
保持している箇所」は以下。

| 箇所 | 内容 | 移行先 |
|---|---|---|
| battle.py:161 `players` | Player のタプル | 対応表(binding)として残す。状態ではない |
| battle.py:207-209 `_player_states` / `_player_states_map` | list と dict[Player, PlayerState] | list を正とし、dict は境界の互換ビューに |
| battle.py:187 `observer` | 観測者 Player | `observer_index: int | None` + 互換プロパティ |
| battle.py:199 `winner` | 勝者 Player | `winner_index: int | None` + 互換プロパティ |
| battle.py:251-295 `_validate_players` | hashable・同一性 `__eq__` の制約 | 制約の大半が不要になる |
| battle.py:690-731 `get_player` / `opponent` | Pokemon→Player、Player→相手 | 内部用 `index_of_mon(mon)` / `1 - index` を追加 |
| core/handler.py:83-118 `RegisteredHandler.registered_subject` | `Pokemon | Player`(サイドの場は Player) | `Pokemon | int`(席 index)。`update_reference` の Player 特別扱いが消える |
| core/field_manager.py:32-41, 144, 263, 384 / model/field.py:26-36 `owners` | `tuple[Player, ...]` | `tuple[int, ...]` |
| core/turn_controller.py:33 `_pending_winner_log`、68 `judge_winner`、162 `step(commands: dict[Player, Command])` | Player で勝者・コマンドを扱う | 内部は index。`step` の公開引数は Player キーのまま境界で変換 |
| core/command_manager.py:158-194 `resolve_command` | 毎回 `build_observation` してから `choose_command` | 観測由来の盤面では観測コピーを省略(§2.4) |
| core/observation_builder.py:74-76 | `observer` に本物の Player を設定、相手は本物のまま | `observer_index` 設定、対応表の相手を代役に差し替え、観測由来フラグを立てる |
| core/query.py, switch_manager.py, status_manager.py, move_executor.py, handlers/*.py | Player を引数・ローカルで受け渡し | 内部 API を index 化 |

`PlayerState` 自体は Player を保持していない(player_state.py:17 はコンストラクタで
`player.team` を deepcopy するだけ)。`EventLogger` / `RecordedCommand` は既に `player_index`
で記録している。

テスト側は `battle.players[0]` 等で 48 ファイル・345 箇所。`players` は対応表として公開を
維持するため、テストの大半は変更不要の見込み。

## 4. 実施フェーズ(PR 単位)

各フェーズで全テスト(`--run-slow` 含む)を通し、main へ反映する。

代役への差し替えは、内部の Player 参照がすべて index に移った後でないと安全にできない
(差し替え漏れがあると同一性判定がずれて壊れる)。そのため index 化を先に行い、bug04 は
フェーズ2で塞ぐ。

### フェーズ1: 内部状態の席 index 化(挙動不変)

1. `Battle` 内部に席 index の API を追加: `index_of(player)`(対応表から `is` で検索)、
   `index_of_mon(mon)`(既存 `_get_player_index` を内部 API として整理)、`state(index)` 等。
2. `winner` → `winner_index` + 互換プロパティ、`observer` → `observer_index` + 互換プロパティ。
3. `RegisteredHandler.registered_subject` と `Field.owners` を席 index に。
   `update_reference` / `get_subject` の Player 分岐を整理。
4. `turn_controller` / `switch_manager` / `command_manager` / `query` / `status_manager` /
   `move_executor` / `handlers/*` の内部受け渡しを index に移行。量が多いので、
   core → handlers の順でサブPRに分けてよい。
5. 公開メソッド(`get_team(player)` 等)は境界で `index_of(player)` して内部 API に委譲。
6. `_validate_players` の制約を見直す(hashable / 同一性 `__eq__` の要求は不要になる見込み)。
7. `tests/test_code_conventions.py` に、`src/jpoke/core`・`handlers` で Player から席を解決する
   旧来の書き方(`battle.players.index(` 等)を禁止する規約チェックを追加し、Player 依存の
   逆流を防ぐ(具体的な検出規則は実装時に決める)。

テスト: 挙動を変えないリファクタリングなので、**全テストが無変更で通ること**と、
fuzz / replay_fuzz のシード固定結果が一致することで担保する。

### フェーズ2: 観測の相手を代役に差し替える(bug04 の修正)

1. `Player.make_opponent_stub(username)` を追加(§2.3)。既定はランダム選択の代役。
2. `observation_builder.build` で、対応表の相手席を代役に差し替え、観測由来フラグを立てる。
   代役は実戦 `Battle` 側に観測者の席ごとにキャッシュする(実戦の属性として持ち、
   deepcopy 対象にしない)。
3. `CommandManager.resolve_command` で、観測由来の盤面では観測コピーを作らず盤面をそのまま渡す(§2.4)。
4. `TreeSearchPlayer` の docstring に、sim 内の相手の割り込み交代は代役(`make_opponent_stub`)が
   決めること、上書きで相手モデルを差し込めることを追記。

テスト:
- 観測の `battle.opponent(self)` が本物の相手ではなく、`team` が空であること。
- 観測の `battle.players` に本物の相手が含まれないこと。観測から本物の相手に到達する経路が
  ないこと(`opponent`・`players`・`winner`・`judge_winner`・`get_player(相手のポケモン)` を網羅)。
- `battle.get_team(battle.opponent(self))` で、判明済みの技・持ち物・種族が読めること。
- 代役を各公開 API と `sim.step({self: ..., opponent: ...})` に渡せること。
- 連続する観測で `battle.opponent(self)` が同一オブジェクトであること。
- 観測内で相手が勝った局面で `judge_winner() is battle.opponent(self)` となること。
- 探索 sim 内で相手が瀕死になっても、本物の相手の `choose_command` が呼ばれないこと
  (呼ばれたら失敗するスパイ Player を相手にする)。代わりに代役が呼ばれること。
- `make_opponent_stub` を上書きすると、その代役が sim 内の相手の交代を決めること。
- 観測由来の盤面の割り込み交代で `build_observation` が呼ばれないこと。
- 相手 `TreeSearchPlayer` の `nodes_expanded` が自分の探索で変化しないこと。
- `CLIPlayer` 相手でも探索中に入力を要求しないこと(入力関数をモックし未呼び出しを確認)。
- 実戦の `Battle.copy()` では本物のプレイヤーのままであること。

性能確認: battle_copy_performance.md §2 の条件(poke-arena-local 簡易ルール・depth1)で再計測し、
所要時間を記録する。**相手の交代の決め方が変わるため、対戦結果は一致しない**
(リーグの Elo 変化も記録する)。

### フェーズ3: 後片付け

- `tree_search_player.py` の phase 凍結対策コメント(241-253行)と
  `_available_commands_with_recovery` の docstring を現状に合わせて更新。復元処理自体は
  観測由来の sim では選出が隠蔽されているため引き続き必要な可能性が高い(要確認)。
- `docs/quick_reference.md` / `docs/getting_started.md` に、観測の `opponent` が情報を持たない
  代役であること、相手情報は `battle.get_team(opponent)` で読むこと、`make_opponent_stub` で
  相手モデルを差し込めることを追記。
- bug04 をクローズ。

## 5. リスク

- **フェーズ2は探索結果を変える**: これまで偶然入っていた「相手の深い読み」による交代先が
  ランダムになる。強さが変わりうるので、リーグで比較して記録する。
- **フェーズ1の変更量**: 内部 333 箇所規模。挙動不変のリファクタリングなので、テスト・fuzz の
  一致で担保できるが、サブPRに分割して差分を小さく保つ。並行して `.loop` 系フローが
  `handlers/*` を更新するため、着手前に main を最新化し、長期ブランチにしない。
- **外部利用者への影響**: `players` / `player_states` / `winner` / `opponent` の公開 API と型は
  維持する。ただし観測内の `battle.opponent(self)` は代役になり、`.team` が空になる
  (フェーズ2)。これまで読めていた相手の構成が読めなくなる挙動変更なので、CHANGELOG 相当に明記する。
- **独自探索を書く利用者**: 観測由来の sim 内で自分の割り込み交代が起きると、自分の
  `choose_command` が sim を受け取って呼ばれる(以前は観測コピーを受け取っていた)。
  再入ガードが必要な点を docstring で案内する。
- **poke-arena-local など下流**: 観測の相手 Player の同一性や `.team` に依存していないか確認する。

## 6. 決定事項(2026-12-06)

1. **観測から相手の Player(判断主体)には到達できないようにする。** 相手席には観測者が作る
   代役の Player を置く(§2.3)。値オブジェクト `Side` 案は不採用。
2. **sim 内の相手の割り込み交代は代役が決める。既定はランダム。** `make_opponent_stub` の
   上書きで相手モデルを差し込める。評価値で最悪手を選ぶ既定は、ターン途中で控えごとに sim を
   コピーする必要がありコストとリスクが高いため見送る。判断の供給元(`DecisionProvider` /
   `interrupt_resolver`)は設けない。
3. **公開 API で席番号(`int`)は受け付けない(今回の範囲外)。** 内部の index API は内部用に
   留める。同一インスタンス同士の自己対戦 `Battle(p, p)` は今後の課題。
4. **実戦の `Battle.copy()` は本物のプレイヤーのまま。** 差し替えは `build_observation` でのみ行う。
