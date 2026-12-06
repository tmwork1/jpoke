# 修正計画: 観測の相手を代役 Player に差し替え、Battle 内部の Player 依存を除去する

更新日: 2026-12-06(レビュー反映済み)
ステータス: **実装済み**(§7 実装結果を参照)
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

- **観測を作るとき(`build_observation`)だけ、相手席を代役の Player に差し替える。**
  sim は観測をコピーして作られるので、観測とその子孫の sim からは本物の相手に到達できない。
  `Battle.copy()` 自体は差し替えない(実戦の複製は審判側の用途で、本物のプレイヤーのまま正当)。
- **代役は観測者自身が作る。** 代役は「観測者が仮定する相手」であり、その方策が sim 内の
  相手の割り込み交代を決める。判断を差し込むための別の仕組み(provider 等)は設けない。
- **観測された相手の情報は対戦状態側(`PlayerState`)に一元化する。** 代役は情報を持たない。
- **外部 API は従来どおり `Player` を受け取る。** `battle.get_team(player)`、
  `battle.opponent(player)`、`battle.player_states[player]`、`battle.winner` 等の型・名前は維持する。
- **最終的に Battle の内部状態は席 index(0/1)で管理する**(フェーズ2)。`Battle.players` は
  「席 → Player」の対応表(binding)としてのみ使い、deepcopy の対象にしない(現状どおり共有)。

### 2.2 責務の分担

| 要素 | 持つ場所 | sim での扱い |
|---|---|---|
| 観測された相手情報・探索側の推定値 | 対戦状態 `PlayerState` | 状態と一緒にコピーされる |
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

        既定は素の `Player(username)`(合法手の先頭を選ぶ決定的な方策)。`team` は空で、
        相手の情報は `battle.get_team(battle.opponent(self))` で対戦状態から読む。
        """
        return Player(username)
```

- `build_observation(observer)` がこのフックを呼ぶ。`username` は本物の相手の名前(公開情報)。
- **代役の既定は素の `Player`**(決定 1)。`choose_command` は `available_commands(self)[0]`、
  `choose_selection` は先頭から選出。ランダム化はしない(`RandomPlayer` は `jpoke.players` 側に
  あり core から import すると循環するため、という理由もある)。
- **代役の寿命は実戦 `Battle` ごと**(決定 3)。実戦 `Battle` の属性
  `_opponent_stubs: dict[int, Player]`(キーは観測者の席 index)にキャッシュし、同じ対戦の観測では
  同じ代役を使い回す。
  - 探索側が親盤面で取得した `opponent`(= 代役)をそのまま `sim.step({self: ..., opponent: ...})`
    のキーに使えるので、Player → 席の対応がずれない。
  - `_opponent_stubs` は `_EXTRA_DEEPCOPY_KEYS` に入れない。`fast_copy` は dict を浅く複製する
    (値の代役オブジェクトは共有)ため、観測・sim・審判用コピーから同じ代役を参照できる。
    キャッシュへの追加は実戦 `Battle` 上でのみ行う(観測から観測は作らないため)。
  - 対戦をまたぐ記憶が欲しい利用者は、`make_opponent_stub` の上書きで自分の属性を代役に
    渡せばよい(docstring に例示)。
- 代役は `team` が空で、`Player.team` が「対戦前のスナップショットであり対戦中の状態は
  `battle.get_team` で読む」という既存 docstring の方針と一致する。
- 当初案の「Player ではない値オブジェクト `Side`」は公開 API の型変更が必要な割に目的への
  上積みがなく、「判断の供給元 `DecisionProvider` / `interrupt_resolver`」は代役自体が相手の方策を
  担えるため不要として、いずれも不採用。

### 2.4 観測由来の盤面: 観測コピーの代わりに素のコピーを渡す

- `build_observation` が作るコピーに「観測由来」フラグ `from_observation = True` を立てる。
  フラグは通常の属性として `Battle.copy()` で sim に引き継がれる(`copy()` の `omniscient` 引数は
  削除済みで、視点 `observer_index` も常に引き継がれる)。
- 既存の `is_observation()`(`observer is not None`)は意味を変えない。`build_observation` の
  早期 return 条件を `self.is_observation()` から `self.from_observation` に変える。これにより
  観測由来の盤面(探索 sim を含む)では `observation_builder.build` を通らず
  `self.copy()` だけが返る。
- 結果として `CommandManager.resolve_command` は変更不要で、観測由来の盤面の割り込み交代では
  **代役・自分側の両方に素のコピーを渡す**(決定 2)。方策が受け取った盤面を書き換えても
  進行中の sim は壊れないので、代役を `TreeSearchPlayer` 系に上書きして `estimate_opponent` が
  `PlayerState` に書き込んでも安全。
- フラグがないと sim 内で `build` が走り、代役の `make_opponent_stub` が呼ばれて観測者自身まで
  代役に置き換わる。`build` の冒頭で `from_observation` でないことを assert する。
- 効果: bug04 の観測コピー分(9.6%)のうちマスク処理分だけが減る(deepcopy 自体は残る)。
  入れ子探索分(11.4%)は相手が `Player` 既定の代役になるため消える。

### 2.5 観測由来の盤面で交代先候補が空になる場合(エンジン側で補完)

sim では相手の選出がマスク(公開済みの控えのみ)されているため、割り込み交代が発火したのに
`available_switch_commands` が空を返すことがある(fuzz seed=4698)。現状は
`TreeSearchPlayer._available_commands_with_recovery` が自分用に復元しているが、代役(素の
`Player`)は `commands[0]` で IndexError になる。

- **エンジン側で補完する**(決定 4)。`from_observation` の盤面で
  `available_switch_commands(player)` が空になった場合、`state.team` から生存している
  非アクティブ個体の交代コマンドを返す(`_available_commands_with_recovery` と同じ規則)。
- 選出されていない個体を含めうるが、観測由来の盤面は探索用の使い捨てなので実戦には影響しない。
- これにより `TreeSearchPlayer._available_commands_with_recovery` は不要になり、フェーズ3で削除する。

### 2.6 自分側の扱い

sim 内の自分の割り込み交代では、対応表の本物の自分の `choose_command` が(コピーを受け取って)
呼ばれ、`TreeSearchPlayer` は `_searching` 再入ガードで `fallback` を即決する(現状どおり)。
自分自身なのでカンニングではない。`TreeSearchPlayer` を使わず独自探索を書く利用者は、
同様の再入ガードが必要になる旨を `make_opponent_stub` / `build_observation` の docstring に明記する。

## 3. 現状の Player 依存箇所(棚卸し)

`src/jpoke` 内で `get_player(` / `player_states[` / `.opponent(` / `get_team(` / `get_active(` /
`.players` / `observer` / `winner` の出現は 26 ファイル・333 箇所。主要な「状態として Player を
保持している箇所」は以下。フェーズ1ではこれらを付け替え、フェーズ2で index に移す。

| 箇所 | 内容 | フェーズ1(付け替え) | フェーズ2(index 化) |
|---|---|---|---|
| battle.py:161 `players` | Player のタプル | 相手席を代役にした新タプル | 対応表として残す |
| battle.py:207-209 `_player_states` / `_player_states_map` | list と dict[Player, PlayerState] | dict を新 `players` で再構築 | list を正とし、dict は互換ビュー |
| battle.py:187 `observer` | 観測者 Player | 変更不要(本物の自分) | `observer_index` + 互換プロパティ |
| battle.py:199 `winner` | 勝者 Player | 本物の相手なら代役へ | `winner_index` + 互換プロパティ |
| core/handler.py:83-118 `RegisteredHandler.registered_subject` | `Pokemon | Player`(サイドの場は Player) | 本物の相手なら代役へ | `Pokemon | int` |
| core/field_manager.py:32-41, 144, 263, 384 / model/field.py:26-36 `owners` | `tuple[Player, ...]` | 本物の相手を代役へ | `tuple[int, ...]` |
| core/turn_controller.py:33 `_pending_winner_log` | Player で勝者を保持 | 本物の相手なら代役へ | index |
| battle.py:251-295 `_validate_players` | hashable・同一性 `__eq__` の制約 | 変更なし | 変更なし(§4 フェーズ2-6) |
| core/command_manager.py:158-194 `resolve_command` | 毎回 `build_observation` してから `choose_command` | 変更不要(§2.4 で早期 return 側が変わる) | — |
| core/observation_builder.py:74-76 | `observer` に本物の Player、相手は本物のまま | 代役への差し替え・付け替え・フラグ | 付け替え処理を削除 |
| core/query.py, switch_manager.py, status_manager.py, move_executor.py, handlers/*.py | Player を引数・ローカルで受け渡し | 変更不要(盤面上の参照を引く) | 内部 API を index 化 |

`PlayerState` 自体は Player を保持していない(player_state.py:17 はコンストラクタで
`player.team` を deepcopy するだけ)。`EventLogger` / `RecordedCommand` は既に `player_index`
で記録している。上表以外に Player を属性・クロージャで保持している箇所がないかは、
フェーズ1の到達不能テスト(後述)で網羅的に検出する。

テスト側は `battle.players[0]` 等で 48 ファイル・345 箇所。`players` は対応表として公開を
維持するため、テストの大半は変更不要の見込み。

## 4. 実施フェーズ(PR 単位)

各フェーズで全テスト(`--run-slow` 含む)を通し、main へ反映する。

**bug04 を先に塞ぐ**(決定 5)。index 化を待たず、観測生成時に Player 参照を付け替える方式で
代役に差し替え、付け替え漏れは「観測のオブジェクトグラフから本物の相手に到達できない」ことを
テストで担保する。index 化はその後の設計整理として行い、完了時に付け替え処理を削除する。

### フェーズ1: 観測の相手を代役に差し替える(bug04 の修正)

1. `Player.make_opponent_stub(username)` を追加(§2.3)。既定は `Player(username)`。
2. 実戦 `Battle` に `_opponent_stubs: dict[int, Player]` と `from_observation: bool = False` を追加。
3. `observation_builder.build` で、deepcopy 後に次を行う。
   - 代役を取得(なければ `observer.make_opponent_stub(opponent.username)` で作り、実戦側にキャッシュ)。
   - `player_map = {本物の相手: 代役}` で、§3 表の「フェーズ1」列の参照を付け替える
     (`players`、`_player_states_map` の再構築、`winner`、`_pending_winner_log`、
     各 `FieldManager` の `owners`、`EventManager` に登録済みの `registered_subject`)。
   - `from_observation = True` を立てる。冒頭で `from_observation` でないことを assert する。
4. `build_observation` の早期 return 条件を `self.from_observation` に変える(§2.4)。
5. `from_observation` の盤面で `available_switch_commands` が空なら `state.team` から補完する(§2.5)。
6. `TreeSearchPlayer` の docstring に、sim 内の相手の割り込み交代は代役(`make_opponent_stub`)が
   決めること、上書きで相手モデルを差し込めることを追記。

テスト:
- **到達不能テスト**: 観測のオブジェクトグラフを再帰的にたどり(`vars()`・list・tuple・dict・set、
  訪問済み集合で循環を回避)、本物の相手 `Player` の同一オブジェクトが見つからないこと。
  探索 sim(観測の `copy()`)と、相手が勝った局面・サイドの場が両側にある局面でも確認する。
- 観測の `battle.opponent(self)` が本物の相手ではなく、`team` が空であること。
- `battle.get_team(battle.opponent(self))` で、判明済みの技・持ち物・種族が読めること。
- 代役を各公開 API と `sim.step({self: ..., opponent: ...})` に渡せること。
- 同じ対戦の連続する観測で `battle.opponent(self)` が同一オブジェクトであること。
- 観測内で相手が勝った局面で `judge_winner() is battle.opponent(self)` となること。
- 探索 sim 内で相手が瀕死になっても、本物の相手の `choose_command` が呼ばれないこと
  (呼ばれたら失敗するスパイ Player を相手にする)。代わりに代役が呼ばれること。
- `make_opponent_stub` を上書きすると、その代役が sim 内の相手の交代を決めること。
- 代役の `choose_command` が受け取った盤面を書き換えても、進行中の sim に影響しないこと。
- 観測由来の盤面の割り込み交代で `observation_builder.build` が呼ばれないこと。
- 観測由来の盤面で相手の公開済み控えがなくても、代役の交代が IndexError にならないこと
  (fuzz seed=4698 相当)。
- 相手 `TreeSearchPlayer` の `nodes_expanded` が自分の探索で変化しないこと。
- `CLIPlayer` 相手でも探索中に入力を要求しないこと(入力関数をモックし未呼び出しを確認)。
- 実戦の `Battle.copy()` では本物のプレイヤーのままであること。
- 既存 [test_tree_search_framework.py:707](../../tests/test_tree_search_framework.py)
  (探索中の瀕死交代)の期待値を、相手が代役になる前提で見直す。

性能確認: battle_copy_performance.md §2 の条件(poke-arena-local 簡易ルール・depth1)で再計測し、
所要時間を記録する。**相手の交代の決め方が変わるため、対戦結果は一致しない**
(リーグの Elo 変化も記録する)。

### フェーズ2: 内部状態の席 index 化(挙動不変)

1. `Battle` 内部に席 index の API を追加: `index_of(player)`(対応表から `is` で検索)、
   `index_of_mon(mon)`(既存 `_get_player_index` を内部 API として整理)、`state(index)` 等。
2. `winner` → `winner_index` + 互換プロパティ、`observer` → `observer_index` + 互換プロパティ。
3. `RegisteredHandler.registered_subject` と `Field.owners` を席 index に。
   `update_reference` / `get_subject` の Player 分岐を整理。
4. `turn_controller` / `switch_manager` / `command_manager` / `query` / `status_manager` /
   `move_executor` / `handlers/*` の内部受け渡しを index に移行。量が多いので、
   core → handlers の順でサブPRに分けてよい。
5. 公開メソッド(`get_team(player)` 等)は境界で `index_of(player)` して内部 API に委譲。
6. `_validate_players` の制約(hashable・同一性 `__eq__`)は**維持する**。互換ビュー
   `player_states: dict[Player, PlayerState]` と、`step(commands: dict[Player, Command])` が
   Player をキーにする限り必要。外せるのは互換ビューを廃止する場合のみ(今回の範囲外)。
7. index 化が完了した参照から、フェーズ1の付け替え処理を削除する。最終的に `build` は
   `players` の差し替えと `_player_states_map` の再構築だけになる。
8. `tests/test_code_conventions.py` に、`src/jpoke/core`・`handlers` で Player から席を解決する
   旧来の書き方(`battle.players.index(` 等)を禁止する規約チェックを追加し、Player 依存の
   逆流を防ぐ(具体的な検出規則は実装時に決める)。

テスト: 挙動を変えないリファクタリングなので、**全テストが無変更で通ること**(フェーズ1の
到達不能テストを含む)と、fuzz / replay_fuzz のシード固定結果が一致することで担保する。

### フェーズ3: 後片付け

- `TreeSearchPlayer._available_commands_with_recovery` を削除し、呼び出し元を
  `battle.available_commands` に戻す(§2.5 でエンジン側が補完するため)。
- `tree_search_player.py` の phase 凍結対策コメント(241-253行)を現状に合わせて更新する
  (割り込み交代で渡すコピーは引き続き `phase="switch"` を持つため、対策コード自体は残す)。
- `docs/quick_reference.md` / `docs/getting_started.md` に、観測の `opponent` が情報を持たない
  代役であること、相手情報は `battle.get_team(opponent)` で読むこと、`make_opponent_stub` で
  相手モデルを差し込めることを追記。
- bug04 をクローズ。

## 5. リスク

- **フェーズ1は探索結果を変える**: これまで偶然入っていた「相手の深い読み」による交代先が
  代役(合法手の先頭)になる。強さが変わりうるので、リーグで比較して記録する。
- **フェーズ1の付け替え漏れ**: Player を保持する箇所を見落とすと、観測から本物の相手に
  到達できてしまう。到達不能テストで検出する。フェーズ2で付け替えが不要になるまでの
  暫定措置なので、新たに Player を保持する属性を足す変更は避ける。
- **フェーズ2の変更量**: 内部 333 箇所規模。挙動不変のリファクタリングなので、テスト・fuzz の
  一致で担保できるが、サブPRに分割して差分を小さく保つ。並行して `.loop` 系フローが
  `handlers/*` を更新するため、着手前に main を最新化し、長期ブランチにしない。
- **外部利用者への影響**: `players` / `player_states` / `winner` / `opponent` の公開 API と型は
  維持する。ただし観測内の `battle.opponent(self)` は代役になり、`.team` が空になる
  (フェーズ1)。これまで読めていた相手の構成が読めなくなる挙動変更なので、リリースノートに明記する。
- **独自探索を書く利用者**: 観測由来の sim 内で自分の割り込み交代が起きると、自分の
  `choose_command` が sim のコピーを受け取って呼ばれる(以前は観測コピーを受け取っていた)。
  再入ガードが必要な点を docstring で案内する。
- **poke-arena-local など下流**: 観測の相手 Player の同一性や `.team` に依存していないか確認する。

## 6. 決定事項(2026-12-06)

1. **観測から相手の Player(判断主体)には到達できないようにする。** 相手席には観測者が作る
   代役の Player を置く(§2.3)。値オブジェクト `Side` 案は不採用。
   **代役の既定は素の `Player`**(合法手の先頭を選ぶ)。`make_opponent_stub` の上書きで相手モデルを
   差し込める。評価値で最悪手を選ぶ既定は、ターン途中で控えごとに sim をコピーする必要があり
   コストとリスクが高いため見送る。判断の供給元(`DecisionProvider` / `interrupt_resolver`)は設けない。
2. **観測由来の盤面の割り込み交代では、代役・自分側の両方に素のコピーを渡す**(§2.4)。
   方策による盤面の書き換えから sim を守ることを、観測コピー削減の効果より優先する。
3. **代役の寿命は実戦 `Battle` ごと。** 実戦 `Battle` の `_opponent_stubs` にキャッシュする。
4. **観測由来の盤面で交代先候補が空になる場合は、エンジン側で `state.team` から補完する**(§2.5)。
5. **bug04 の修正を先に行い、席 index 化は後に回す**(§4)。付け替え漏れは到達不能テストで担保する。
6. **公開 API で席番号(`int`)は受け付けない(今回の範囲外)。** 内部の index API は内部用に
   留める。同一インスタンス同士の自己対戦 `Battle(p, p)` は今後の課題。
7. **実戦の `Battle.copy()` は本物のプレイヤーのまま。** 差し替えは `build_observation` でのみ行う。

## 7. 実装結果

ブランチ `feature/bug04-opponent-stub`。bug04 はクローズ済み。

### フェーズごとのコミット

- フェーズ1(観測の相手を代役に差し替え)
  - `4d9850d35` feat(core): 代役フック make_opponent_stub と観測由来フラグを追加
  - `8ccfbdfd9` fix(observation): 観測の相手席を代役に差し替え本物の相手への到達を断つ
  - `69c15663a` test(observation): 代役差し替えの挙動テストと TreeSearchPlayer の docstring を追加
- フェーズ2(内部状態の席 index 化)
  - `9c0feb25d` refactor(core): 席 index API を追加し winner/observer/保留勝敗ログを index 化
  - `8c07dc649` refactor(core): ハンドラ主体と場の owners を席 index 化
  - `c7d4eda20` refactor(core): core 内部の受け渡しを席 index 化
  - `d53f14d65` refactor(handlers): handlers の席の識別を index 化し旧来の書き方を規約で禁止
- フェーズ3(後片付け): `TreeSearchPlayer._available_commands_with_recovery` の削除
  (呼び出し元を `battle.available_commands` に戻した。`scripts/fuzz/fuzz_battle.py` の
  fallback も同様)、phase 凍結対策コメントの更新、`docs/` への追記、bug04 のクローズ。

### 計画からの差分

- `Field.owners` は §3 の棚卸し表に載っていなかったが、同様に席 index 化した。
- fuzz seed=4698 相当のテストは、sim を進めて相手を交代させる形では書けなかった(観測の選出マスクで
  相手の控えが空だと、とんぼがえりの割り込みも瀕死時の交代処理も発火しない)。代わりにマスク済み盤面を
  `phase="switch"` にし、`available_switch_commands` が空・`available_commands` が補完・素の
  `Player.choose_command` が IndexError にならないことを確認する形にした。
- 計画に無かった `*_at` 系の内部 API(`get_forced_switch_commands_at` 等)を導入し、
  Player を介さず席 index で内部の受け渡しを行えるようにした。

### 未対応・既知の問題

- (解消済み)観測を `copy()` した sim で相手の瀕死交代を `step` に渡すと、`available_commands` が
  相手側に古いスナップショットを返し `InvalidCommandError` になる問題があった。視点
  (`observer_index`)と「相手の合法手をスナップショットで返すか」(`Battle._use_command_snapshot`、
  観測の構築時に True)を分離し、`Battle.step()` が入力コマンドの検証を終えた後・ターン処理の前に
  フラグを False に落とすことで解消した。あわせて `copy(omniscient=...)` を削除した
  (探索 sim も視点を保持し、互換プロパティが正しく働く)。
- 性能再計測(battle_copy_performance.md §2 の条件、poke-arena-local)とリーグ Elo 比較は未実施。
