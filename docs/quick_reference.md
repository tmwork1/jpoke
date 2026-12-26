# jpoke 早見表

`pip install jpoke` でインストールしたライブラリ利用者向けに、よく使う公開APIをまとめたもの。
内部実装（`data/`, `handlers/`, 各種 `*_manager.py` など）の詳細は
[CLAUDE.md](https://github.com/tmwork1/jpoke/blob/main/CLAUDE.md) を参照。

外部からの利用（テスト・bot・探索コード）は `Battle` の公開メソッドを入口にする方針
（[CLAUDE.md#開発ルール](https://github.com/tmwork1/jpoke/blob/main/CLAUDE.md)）のため、
本早見表も `battle.<manager>.<method>()` のような内部マネージャーへの直接アクセスや、
`_` 始まりの非公開属性は載せない。

このドキュメントは **よく使う公開APIの見取り図**であり、全メソッド・全引数を網羅する
ものではない。詳細な挙動・戻り値・例外条件は各クラスのdocstring（ソースコード:
`src/jpoke/core/battle.py`, `src/jpoke/core/player.py`, `src/jpoke/model/pokemon.py`）を
直接参照すること。全シグネチャ・全メソッド・全属性を網羅した自動生成リファレンスは
[APIリファレンス](reference/index.md)を参照。

対象範囲・アーキテクチャの全体像は [README.md](https://github.com/tmwork1/jpoke/blob/main/README.md)
を参照。

## 目次

- [Battle](#battle)
- [Player](#player)
- [TreeSearchPlayer](#treesearchplayer)
- [MinimaxPlayer](#minimaxplayer)
- [Pokemon](#pokemon)
- [Command](#command)
- [Move](#move)
- [タイプ相性ユーティリティ](#タイプ相性ユーティリティ)
- [PokeAPIユーティリティ](#pokeapiユーティリティ)
- [盤面テキスト整形（jpoke.text）](#盤面テキスト整形jpoketext)
- [テストユーティリティ（jpoke.testing）](#テストユーティリティjpoketesting)
- [コマンドライン（jpoke CLI）](#コマンドラインjpoke-cli)

## Battle

`src/jpoke/core/battle.py`。バトル全体の状態管理・ターン進行を担う中心クラス。

### コンストラクタ

```python
Battle(
    *players: Player,
    n_selected: int | None = None,
    seed: int | None = None,
    mega_evolution: bool = True,
    terastal: bool = True,
    critical_mode: CriticalMode = "normal",       # "normal" / "always"
    damage_roll: DamageRollMode = "normal",        # "normal" / "average" / "max" / "min"
    accuracy_fix_threshold: int | None = None,
    effect_chance_threshold: float | None = None,
    double_battle: bool = False,
    open_sheet: bool = False,
)
```

- `*players`: 参加プレイヤー（可変長引数、通常2人）。`Battle(player1, player2)` のように
  個別の位置引数で渡す（タプル渡しは不可）
- `n_selected`: 選出可能なポケモンの数。省略時は `min(3, 各プレイヤーの手持ち数)` が自動設定される。
  手持ち数がプレイヤー間で異なる場合も両者に同じ値が適用されるため、片方の手持ちが少ないと
  両者とも選出数が絞られる点に注意
- `seed`: 乱数シード値。省略時はOSの乱数源から高エントロピーな値を生成する
- `mega_evolution` / `terastal`: メガシンカ／テラスタルを許可するか（既定は両方 `True`）
- `critical_mode`: 急所判定モード（既定 `"normal"`）
- `damage_roll`: ダメージ乱数モード（既定 `"normal"`）
- `accuracy_fix_threshold`: この値以上の命中率を100%固定にする（`None` なら無効）
- `effect_chance_threshold`: この値未満の追加効果確率を0%にする（`None` なら無効）。
  `accuracy_fix_threshold` と併用すると、命中判定・追加効果発動の両方を排除した
  完全に決定論的なシナリオを作れる（シナリオ検証・回帰テスト向け）
- `double_battle`: ダブルバトル向けのダメージ計算補正を有効にするか（既定 `False`。
  **対戦進行自体はシングルバトル専用**であることに変わりはない）
- `open_sheet`: open sheet 制にするか（既定 `False`）。`True` なら選出段階から相手チーム全員の
  特性・持ち物・技（全て）・テラスタイプが観測で見える（性格・努力値・選出は隠れたまま）

```python
from jpoke import Battle, Player

player1 = Player("Player 1")
player1.add_pokemon("ピカチュウ", moves=["でんこうせっか"])
player2 = Player("Player 2")
player2.add_pokemon("フシギダネ", moves=["たいあたり"])

battle = Battle(player1, player2, seed=1, damage_roll="max", critical_mode="always")
battle.start()
```

### 対戦進行系

| API | 概要 |
|---|---|
| `players` (attribute) | 参加プレイヤーのタプル（コンストラクタに渡した順）。`start_battle()` のように `Player` を直接受け取れないヘルパーからでも `battle.players` で取得できる |
| `start()` | 選出と初期繰り出しを完了し、以降の `step()` を可能にする |
| `step(commands=None)` | ターンを1つ進める。`commands` を省略すると各 `Player.choose_command()` に従う |
| `play_out(max_turns=100)` | 未開始（`start()` 未呼び出し）なら `start()` を行い、決着がつくかターン上限に達するまで `step()` を自動的に繰り返す。戻り値はなく、結果は呼び出し後に `winner`/`finished` から取得する |
| `can_continue(max_turns)` | `not battle.finished and battle.turn < max_turns` をまとめたもの。`step()` を呼ぶ過程自体を観察したい手動ループ向け |
| `finished` (property) | poke-env互換。対戦が終了しているか |
| `winner` (attribute) | 勝者の `Player`（未決着なら `None`）。`judge_winner()` を一度も呼ばないと未更新のままな点に注意（`finished`/`play_out()` 経由なら自動更新される） |
| `judge_winner()` | 勝者を判定する（未決着なら `None`） |
| `turn` (attribute) | 現在のターン数 |

```python
while battle.can_continue(max_turns=100):
    battle.step()
print(battle.winner.username if battle.winner else "決着つかず")
```

`play_out()` を使うと `start()` を含めて次の1行にまとめられる:

```python
battle.play_out(max_turns=100)
winner = battle.winner
```

### 状態取得系

| API | 概要 |
|---|---|
| `get_active(player)` | 指定プレイヤーの現在場に出ているポケモンを取得（交代中などは `None`） |
| `get_team(player)` | 指定プレイヤーの対戦中のチーム（選出漏れの控えも含む）を取得。`player.team` は開始前のスナップショットで対戦中は更新されないため、HP・ひんし・状態異常などバトル中の実際の状態を見るにはこちらを使う |
| `active_side_fields(source)` | `Player`/`Pokemon` を渡して、現在アクティブなサイドフィールド（`Field`）の一覧を取得。内部の `get_side(source).fields` は全 `SideFieldName` 分の `Field` が非アクティブなものも含め常時インスタンス化された辞書なので、張られている効果名だけを一覧化したい場合は辞書を直接絞り込むのではなく必ずこちらを使う。非アクティブな `Field` は `name` が空文字列を返すため取り違えると空文字列が混ざる |
| `available_commands(player)` | 現在使用可能な `Command` のリストを取得。`battle.phase` が `"action"`/`"switch"` のときしか呼べず、それ以外の局面（例: 対戦開始前）で呼ぶと `InvalidPhaseError` を送出する。通常は `choose_command()`/`choose_selection()` の中（`battle.step()` 実行中）から呼ぶ形になり、明示的に `phase` を確認する必要はない |
| `command_to_move(player, command)` | コマンドから `Move` オブジェクトを取得。`choose_command()` の実装で使う |
| `create_order(player, order, *, terastal=False, megaevol=False)` | poke-env の `create_order()` 互換。`Move`/`Pokemon` オブジェクトから対応する `Command` を組み立てる（`command_to_move()` の逆方向）。`Move` なら技コマンド（`terastal`/`megaevol` 指定でテラスタル/メガシンカを伴う技コマンド）、`Pokemon` なら交代コマンドを返す。poke-envでは `Player.choose_move()` が `create_order(move)` で作った `BattleOrder` を返す仕様である。一方jpokeの `Command` は技・交代等の選択肢を表す単純な `Enum` 値なので、`battle.create_order(self, move)` の戻り値をそのまま `choose_command()` の戻り値として使える |
| `is_struggle_only(player)` | わるあがきしか選べない状態かどうかを判定する。`available_commands(player)[0]` で代用すると、交代コマンドが同時に存在する場合に誤ってそちらを返すことがあるため、判定にはこちらを使う。実際にわるあがきを選ぶ際は `Command.STRUGGLE` をそのまま使えばよい（`SWITCH_i`/`MOVE_i` と異なりインデックス解決が不要なため、取得専用メソッドは無い） |

```python
active = battle.get_active(player1)
team = battle.get_team(player1)  # ひんし・HP変化などを反映した実体
fields = battle.active_side_fields(player1)  # 例: [Field("リフレクター"), ...]
commands = battle.available_commands(player1)
move = battle.command_to_move(player1, commands[0])
command = battle.create_order(player1, move)  # command_to_move()の逆方向

if battle.is_struggle_only(player1):
    command = Command.STRUGGLE
```

`battle.query`（`PokemonQuery`）には他にも判定用メソッドがあるが、そのうち `Pokemon`/`Player`
単体の引数で完結するものは以下の通り `Battle` 直下からも呼べる（`AttackContext`/`EventContext`
を要求する内部専用メソッドは委譲していない）。`resolve_secondary_chance(ctx, chance, ...)` など
`AttackContext`/`EventContext` を引数に取る `Battle` のメソッドは、`handlers/*.py` のハンドラ
関数が受け取った ctx をそのまま渡す用途を想定した内部専用API。両型は
`from jpoke.core import EventContext, AttackContext` でインポートできる。

| API | 概要 |
|---|---|
| `can_switch(player)` | プレイヤーが交代可能かどうかを判定する（場のポケモンがとらわれ状態、または控えが全滅していれば不可） |
| `has_available_bench(player)` | とらわれ状態を無視して、控えにひんしでないポケモンが残っているかを判定する（だっしゅつパック等の強制交代判定用） |
| `is_floating(pokemon)` | 浮いている状態か判定する（ひこうタイプ・特性・技の効果を考慮） |
| `is_trapped(pokemon)` | 逃げられない状態か判定する（ゴーストタイプは逃げられる） |
| `is_nervous(pokemon)` | きんちょうかん状態か判定する |
| `is_hazard_immune(pokemon)` | エントリーハザードへの免疫があるか判定する |
| `can_use_last_resort(pokemon)` | とっておきの発動条件を満たしているか判定する |
| `get_forced_move_name(pokemon)` | 強制行動中のポケモンが実行すべき技名を返す（固定されていなければ`None`） |
| `is_first_actor(player)` / `is_second_actor(player)` | このターンでplayerが先攻/後攻かどうかを判定する（1vs1想定、行動順未確定なら`None`） |
| `calc_move_priority(attacker, move)` | 指定した `Pokemon`/`Move` オブジェクトで技を発動したときの優先度（ON_MODIFY_MOVE_PRIORITYイベントによる補正込み）を計算する。`jpoke.testing.calc_move_priority(battle, player_idx, move_index=0)` はインデックス指定の薄いラッパーで、内部でこちらを呼ぶ |
| `resolve_speed_order()` | 現在の実効素早さでソートしたポケモンのリストを返す（引数なし）。行動順そのものが必要な場合は予約済みコマンドを考慮する `resolve_action_order()` を使う |

```python
active = battle.get_active(player1)
if battle.can_switch(player1):
    ...
print(battle.is_floating(active), battle.can_use_last_resort(active))

# 優先度・素早さ順の確認
priority = battle.calc_move_priority(active, active.moves[0])
speed_order = battle.resolve_speed_order()
```

### ダメージ計算系

| API | 概要 |
|---|---|
| `calc_lethal(attacker, moves, critical=False, move_secondary=False, max_attack=10, resume_from=None)` | 指定した技（列）を最大 `max_attack` 回撃ち込んだ場合の致死率を計算する（確定数が出た時点で打ち切る）。`moves` には技名の文字列・`Move`・`(技, ヒット数)` のタプル、およびそれらのリストを渡せる。リストで複数の技を渡した場合はその順番通りに1ラウンドとして使用し（例: `["でんこうせっか", "かみなり"]` は1発目にでんこうせっか、2発目にかみなり）、`max_attack>1` にするとこのラウンド自体を繰り返す。防御側の状態異常・天候ダメージ（どく・やけど・すなあらし等）はダメージに自動的に合算される。`critical` は急所として計算するかどうか、`move_secondary` は追加効果ハンドラ（やけど付与等、致死率計算に組み込まれている技に限る）を適用するかどうかで、りゅうせいぐんの自傷効果のように攻撃側自身に必ず発生する効果は `move_secondary` の指定に関わらず常に加味される。`resume_from` に直前の `calc_lethal()` 呼び出しの結果（通常は `results[-1]`）を渡すと、フルHPからの新規計算ではなくその状態（起点HP・HP分布・攻撃回数）から再開できる（引き継がれるのは `initial_hp`・`hp_dist`・`attack_count` のみで、ランク補正・状態異常・揮発性状態は引き継がれない既知の制約）。`list[LethalHitResult]` を返す（各要素が1ヒットに対応し、最終的な致死率は `results[-1].lethal_probability`）。なお `jpoke.testing.calc_lethal()` はこの引数を `secondary` という短縮名で受け取るインデックス指定版なので注意 |
| `calc_damages(attacker, defender, move, critical=False)` | 乱数によるダメージ幅を考慮した、可能な全ダメージ値のリスト（通常16通り）を返す |
| `roll_damage(attacker, defender, move, critical=False)` | `calc_damages()` の結果から `option.damage_roll` に従って1つ選んで返す |
| `calc_move_base_power(attacker, defender, move)` | けたぐり・はきだす等の技固有の変動までを解決した基礎威力を返す。特性・持ち物・天候等の威力補正とテラスタル時の威力60底上げは含まない。威力を持たない技は 0、連続技は1撃目の威力。問い合わせは技の使用として記録されない |
| `calc_move_power(attacker, defender, move)` | 現在の状況における技の最終威力を返す。けたぐり・はきだす等の技固有の変動、特性・持ち物・天候等の補正、テラスタル時の威力60底上げまで含めたダメージ式に入る値で、威力を持たない技（変化技・固定ダメージ技）は 0、連続技は1撃目の威力。問い合わせは技の使用として記録されない |

```python
results = battle.calc_lethal(attacker, moves="ドラゴンテール", max_attack=5)
final = results[-1]
print(f"{final.attack_count}回攻撃した時点の致死率: {final.lethal_probability:.2%}")

raw_damages = battle.calc_damages(attacker, defender, "ドラゴンテール")
one_damage = battle.roll_damage(attacker, defender, "ドラゴンテール")
base_power = battle.calc_move_base_power(attacker, defender, "けたぐり")  # カビゴン相手なら120
power = battle.calc_move_power(attacker, defender, "けたぐり")
```

### シナリオ構築系

`Pokemon.hp` への直接代入や `boosts` の直接書き換えは禁止されている。状態を作るときは
必ず以下の `Battle` 経由のメソッドを使う（`Pokemon.hp` への直接代入自体は技術的にエラーには
ならないが、対戦シミュレーション中に使うと `ON_HP_CHANGE` 等のハンドラ発火・ひんし判定が
スキップされ内部状態が不整合になる。対戦を進行させる文脈では必ずこれらのメソッドを通す）。

| API | 概要 |
|---|---|
| `modify_hp(target, v=0, r=0, source=None, reason="")` | HPを変更する。`v`（固定量）と `r`（最大HPに対する割合、-1.0〜1.0）は同時指定不可 |
| `faint(target, source=None, reason="")` | 対象を即座にひんしにする（`modify_hp(v=-target.max_hp)` の薄いラッパー） |
| `modify_stats(target, stats, source=None, reason="")` | 複数の能力ランクを同時に変更する（加算。まけんき・しろいハーブ等が通常どおり発動する） |
| `set_boosts(target, boosts)` | 能力ランクを指定した値そのものにする。イベント・ログなし。全能力をまとめて設定し、`boosts` に無い能力は0になる。`hp`・不明な能力名・-6〜+6の範囲外は `ValueError` |
| `set_type_override(target, types)` | 一時的に変わったタイプを指定した値そのものにする（へんげんじざい・みずびたし・もりののろい等、原因を問わない）。`types` は追加タイプを含む「いまのタイプ」全体で、空ならタイプなし、`None` なら元に戻す。イベント・ログなし。退場・フォルムチェンジ・メガシンカで元に戻る。場に出ていない対象・不正なタイプは `ValueError` |
| `get_type_override(target)` | 一時的に変わっているタイプ（変化していなければ `None`） |
| `set_ability_activated(target, activated=True)` | 1回の登場で1度だけ発動する特性（へんげんじざい・リベロ・おもかげやどし）を使用済みにする。イベント・ログなし。退場するか特性が変わる（メガシンカを含む）と未使用に戻る。場に出ていない対象は `ValueError` |
| `get_ability_activated(target)` | 上の使用済み状態を返す |
| `set_ability_count(target, count)` | 特性が登場後に数えている値を設定する。スロースタートは登場後に過ぎたターン終了の回数（5以上で効果切れ）、そうだいしょうは登場時に倒れていた味方の延べ回数（最大5）。イベント・ログなし。退場するか特性が変わると0から数え直す。場に出ていない・負の値は `ValueError` |
| `get_ability_count(target)` | 上の値を返す |
| `set_fainted_count(player, count)` | その側のポケモンがひんしになった延べ回数を設定する（これから登場するそうだいしょうの威力が決まる）。場に出ている個体の補正は変えない。負の値は `ValueError` |
| `get_fainted_count(player)` | 上の回数を返す |
| `set_times_hit(target, count)` | この登場で攻撃技を受けた回数を設定する（ふんどのこぶしの威力が1回につき+50、最大350）。連続技は当たった回数だけ数え、みがわりが受けた分は数えない。イベント・ログなし。退場すると0に戻る。場に出ていない・負の値は `ValueError` |
| `get_times_hit(target)` | 上の回数を返す |
| `set_last_move(target, name, succeeded=True)` | この登場で最後に行った行動を設定する。まもる系・みちづれの連続使用、アンコール・かなしばり・うらみの対象、であいがしら・ねこだまし等の判定が、実際に使った後と同じになる。`name=None` は技を出していない（`succeeded=True` なら登場後に未行動、`False` なら動けなかっただけ）。イベント・ログ・PPの消費なし。場に出ていない対象・不明な技は `ValueError` |
| `set_ailment(target, name, count=None, source=None, overwrite=True, force=False, elapsed_turns=None)` | 状態異常を直接付与する。既定では既存の状態異常があれば上書きするが、タイプ免疫（ほのおタイプへの「やけど」等）やON_BEFORE_APPLY_AILMENT（不眠等の特性による無効化）の判定は通常の付与と同様に行う（これらで阻まれると戻り値`False`で付与されない）。`overwrite=False` にすると既に状態異常があるだけで付与に失敗する。`force=True` は無効化の判定・イベント・ログなしでそのまま差し替える（`name=""` で解除）。`elapsed_turns` は経過ターン数（もうどく: ダメージを受けた回数、ねむり: 減ったカウント、こおり: 動けなかった回数）。ねむりで `count`（残り）を省くと、その経過でまだ眠っていることを条件に抽選する（3以上は `ValueError`）。`force=True` では `count` か `elapsed_turns` を渡せば同じ状態異常も入れ直す |
| `set_volatile(target, name, count=None, source=None, *, move_name="", hp=0, bind_damage_ratio=1/8)` | 揮発性状態（やどりぎのタネ等）を直接付与する（既に同じ揮発性状態がある場合は失敗）。`move_name` はアンコール・かなしばり等の対象の技、`hp` はみがわりの残りHP、`bind_damage_ratio` はバインドのダメージの割合（しめつけバンドなら 1/6）。バインド等を「かけた側」は常に場の相手で、その相手が場を離れると解除される |
| `set_weather(name, count=5, overwrite=False)` | 天候を直接発動する。`overwrite=True` は同じ天候が既に有効なとき残りターン数を `count` に合わせる |
| `set_terrain(name, count=5, overwrite=False)` | 地形を直接発動する。`overwrite` は `set_weather` と同じ |
| `activate_global_field(name, count)` | グローバルフィールド効果（じゅうりょく・トリックルーム等）を直接発動する |
| `activate_side_field(player, name, count, amount=None)` | 指定プレイヤーのサイドフィールド効果（リフレクター・ステルスロック等）を直接発動する。`amount` はねがいごとの回復量、みらいよち・はめつのねがいのダメージ（HPの実数値。ほかの効果に渡すと `ValueError`）で、このときの `count` は発動までに残っているターン終了の回数 |
| `gain_item(target, name)` | 持ち物を持たないポケモンに新規で持たせる（既に持ち物を持っている場合は失敗） |
| `set_item(target, name, source=None)` | 現在の持ち物に関わらず任意の持ち物に直接差し替える（`name=""` で取り外し） |
| `remove_item(target, source=None, track_loss=True)` | 持ち物を取り外す |
| `take_item(target, ignore_sticky_hold=False)` | `target`（持ち物を奪われる側）の持ち物を、相手（foe）が持ち物を持っていない場合のみ奪う |
| `swap_items(source=None, ignore_sticky_hold=False)` | 場に出ている2体の持ち物を入れ替える。`take_item` と異なり双方が持ち物を持っていても実行できる。`source` に交換の発生源となるポケモンを渡すと、`source` 自身が持つねんちゃくは発動しない（自分から道具を交換するときは防がれない） |
| `consume_item(target, track_loss=True)` | 持ち物を消費する（きのみの場合は食べたフラグを立ててから `remove_item` を呼ぶ） |

```python
battle.modify_hp(defender, r=-0.6, reason="シナリオ構築用")   # 最大HPの60%分ダメージ
battle.modify_stats(defender, {"def": 1})                    # ぼうぎょ+1
battle.set_ailment(defender, "どく")
battle.set_volatile(defender, "やどりぎのタネ")
battle.activate_global_field("トリックルーム", 5)
battle.activate_side_field(player1, "ステルスロック", 1)
battle.faint(defender)

battle.gain_item(defender, "たべのこし")     # 持ち物なし → 新規で持たせる
battle.set_item(defender, "きあいのタスキ")  # 現在の持ち物に関わらず直接差し替える
battle.remove_item(defender)                 # 取り外す
```

#### 既知の盤面を再現する（bot の画面同期など）

画面で確定した値は特性・持ち物の発動が終わった後の値なので、発動を伴わない API で写す。
`battle.start()` で登場時の特性（いかく等）が発動したぶんも、最後に `set_boosts` を呼べば画面の値に揃う。

```python
battle.start()
battle.set_ailment(mon, "まひ", force=True)            # ラムのみ・じゅうなん等を働かせない
battle.set_weather("あめ", 3, overwrite=True)          # あめふらしで既に雨でも残り3ターンにする
battle.set_boosts(mon, {"atk": -1})                    # 場の効果（シード等）を設定した後、最後に呼ぶ
battle.set_type_override(mon, ["こおり"])              # へんげんじざいでこおりタイプに変わっている
battle.set_ability_activated(mon)                      # この登場では、もう発動しない
battle.set_ability_count(foe, 2)                       # スロースタートは残り3ターン / そうだいしょうは威力1.2倍
battle.set_fainted_count(player, 1)                    # 控えのそうだいしょうが登場すると威力1.1倍
battle.set_times_hit(foe, 3)                           # ふんどのこぶしは威力200
battle.set_ailment(foe, "もうどく", force=True, elapsed_turns=2)   # 2回ダメージを受けた後（次は3/16）
battle.set_last_move(mon, "まもる")                    # 前のターンにまもるが成功している
battle.activate_side_field(player, "ねがいごと", 1, amount=90)     # このターンの終了時に90回復する
battle.set_volatile(foe, "バインド", count=3, bind_damage_ratio=1/6)   # しめつけバンド
```

#### `set_*` と `activate_*` の使い分け

上表のメソッド名の動詞が `set_ailment`/`set_volatile`/`set_weather`/`set_terrain` と
`activate_global_field`/`activate_side_field` とで異なるのは意図的な区別であり、リネームの
予定はない。

- **`set_*`（状態異常・揮発性状態・天候・地形）**: 対象（ポケモン、またはバトル全体）に
  「単一の状態を直接セットする」メソッド。天候・地形は排他的（同時に有効なのは常に1つ）で、
  新しい状態を発動すると既存の状態を置き換える。状態異常・揮発性状態も対象ポケモンに紐づく
  個別の状態であり、いずれも「差し替え」のニュアンスが自然
- **`activate_*`（グローバルフィールド効果・サイドフィールド効果）**: 複数の効果が
  同時にスタックしうる（例: まきびし＋どくびし＋ステルスロックが同じサイドに共存）ため、
  「発動」のニュアンスが強い。内部実装でも `StackableFieldManager.activate()` を使っており、
  天候・地形が使う `ExclusiveFieldManager.apply()`（`set_weather`/`set_terrain`の委譲先）とは
  別クラスの別メソッドになっている

`set_weather`/`set_terrain` の `count` に既定値5があるのに対し `activate_global_field`/
`activate_side_field` に既定値が無いのも整備漏れではなく、前述と同じ理由による意図的な差である。

天候・地形は通常の発動元（技・特性）が例外なく5ターンで発動するため、単一の既定値が安全である。
（強天候〔おおひでり・おおあめ・らんきりゅう〕を発動する特性は`count=1`で発動するものの、
ターン経過による自然消滅の仕組み自体を持たず特性保持者が場を離れるまで持続するため、
この既定値の判断には影響しない。詳細は`set_weather`のdocstringを参照）

一方、グローバルフィールド効果はフェアリーロックのみ1ターン（他は5ターン）、サイドフィールド効果は
壁技（5ターン）・設置技（1層ずつ）・遅延効果（発動までのターン数）が同じ引数に混在するため、
単一の既定値を設けるとかえって誤ったシナリオを組んでしまう恐れがある。そのため
`activate_global_field`/`activate_side_field` では `count` を必須のまま維持している
（詳細は各メソッドのdocstringを参照）。

### ログ系

| API | 概要 |
|---|---|
| `print_logs(turn=None)` | 指定ターンのログを整形して出力する。`turn="all"` で1ターン目から現在までの全ログ |
| `get_log_lines(turn=None)` | `print_logs()` と同じ内容を文字列のリストとして返す（出力先を呼び出し側に委ねたい場合） |
| `get_event_logs(turn=None)` | `LogCode` 付きの構造化ログ（`EventLog`）を `Player` をキーとする辞書で返す。特定の種類のイベント（急所発生など）だけをプログラムで抽出したいときに使う |

```python
battle.print_logs()  # 現在ターンのログを表示

from jpoke.enums import LogCode
critical_hits = [
    log.pokemon
    for logs in battle.get_event_logs().values()
    for log in logs
    if log.log is LogCode.CRITICAL_HIT
]
```

### 複製系

| API | 概要 |
|---|---|
| `copy(reseed=False, copy_logs=True)` | `Battle` インスタンスを複製する。`reseed=True` にすると複製側の `random`/`decision_random` を派生シードで再初期化し、木探索で兄弟ノード間の乱数系列が相関するのを避けられる（複製元の乱数系列は消費されない）。`copy_logs=False` にすると `event_logger`/`command_log`（対戦開始からの全履歴）をdeepcopyせず、複製先に空の新規ログを持たせる（複製元のログには影響しない）。木探索の内部シミュレーションのようにログを参照しない用途では、ターン数に比例して増える全履歴コピーのコストを避けられる。観測（`build_observation()` の結果）を複製した場合も視点とスナップショット利用の状態は引き継がれ、複製先で `step()` を呼んで盤面が進んだ後は相手の合法手もライブ計算される（探索の内部シミュレーションはそのまま `copy()` してよい） |
| `branch_copier(reseed=False, copy_logs=True)` | 同じ盤面から多数の分岐を作る木探索向け。返り値の `next()` は `copy(reseed, copy_logs)` と同一の盤面・乱数系列を返すが、2回目以降は1回目に作った作業用盤面を保存状態へその場で書き戻して使い回す（新しいオブジェクトを作らないため速い）。返る盤面は毎回同じオブジェクトで次の `next()` で巻き戻されるため、前の分岐の盤面への参照を保持しないこと。`MinimaxPlayer` の探索はこれを使う |
| `build_observation(observer, copy_logs=True)` | 指定した `observer` 視点で情報を隠蔽した `Battle` の複製を作る（`choose_command()`/`choose_selection()` に渡される盤面）。`command_manager.py`/`turn_controller.py` から毎ターンの行動選択フェーズで呼ばれるホットパス。`copy_logs` の意味は `copy()` と同じで、既定は `True`（ログを引き継ぐ）。方策実装がログを参照する可能性がある汎用の呼び出し経路では既定のまま使うこと。ログを参照しないと分かっている用途（木探索の内部シミュレーション等）でのみ明示的に `copy_logs=False` を指定してコピー負荷を減らせる |
| `set_observation_estimates(observer, estimates)` | `observer` 視点の観測で隠す相手の情報（性格まじめ・努力値0・未公開の特性/持ち物/技・未登場の選出）を、推定値で埋める。`estimates` は相手 team の index → `ObservationEstimate`。公開済みの情報は上書きしない。`None`/空で登録を消す。観測から作った sim の `copy()` にも引き継がれる |

```python
from jpoke import ObservationEstimate

# ObservationEstimate(nature=None, evs=None, item=None, ability=None, moves=None, selected=False)
battle.set_observation_estimates(me, {
    0: ObservationEstimate(nature="いじっぱり", evs={"atk": 32, "spe": 32}, item="こだわりスカーフ"),
    # selected=True: 未登場でも観測の選出に残す（交代候補に入り、公開済みが全滅しても決着しない）
    2: ObservationEstimate(moves=["じしん", "げきりん"], selected=True),
})
```

- `evs` は Champions 形式（0〜32）の `list[int]`（6要素）か `dict[Stat, int]`（未指定は0）
- `moves` は公開済みの技の後ろに4つまで補い、相手が技を選べる局面では最上位の相手候補手に `MOVE_x` として加わる（メガシンカ・テラスタル付きのコマンドは加えない）
- `selected=True` の個体は選出数 `n_selected` まで公開済みの選出の後ろに足し、相手が交代できる局面では `SWITCH_x` が候補手に加わる

割り込み交代待ちの盤面（探索 sim 内でとんぼがえり等の交代先を選ぶ局面の観測）から `step()` すると、
割り込みが保留中の席は交代コマンドだけ、保留中でない席は予約が空のとき（観測で隠された相手の
未行動の枠）だけコマンドを予約し、それ以外は捨てる（検証もしない）。ターン末に残った予約は破棄される。

```python
sim = battle.copy(reseed=True, copy_logs=False)
sim.step({player1: command1, player2: command2})
# sim.get_event_logs() は copy() 以降に発生したログのみを返す
# （複製元 battle の履歴は sim には含まれない）
```

`copy()` は盤面・ポケモンの状態を複製するが、`Player` インスタンス自体（`battle.players`
が参照するオブジェクト）は複製せず元のオブジェクトと共有する。そのため複製後の盤面（`sim`）
に対しても、元の `Battle` で使っていた `player1`/`player2` をそのまま `sim.step({player1: ...})`
のキーに使える（`MinimaxPlayer` の探索、`04_janken_nash_cfr.py` のロールアウト評価などが
この性質を利用している）。

### poke-env互換プロパティ

`observer`（プレイヤー視点）が設定されている前提のプロパティ群。方策実装（`choose_command()`）に
渡される `battle` は観測用コピーで、`battle.observer` が呼び出し元プレイヤー自身に設定されている。

| API | 概要 |
|---|---|
| `active_pokemon` | observer視点の場のポケモン |
| `opponent_active_pokemon` | observerから見た相手側の場のポケモン |
| `available_moves` | observerが選択可能な技（`Move`）のリスト。わるあがきしか選べない場合はわるあがきを表す要素を1件返す（`battle.is_struggle_only(self)` で判定できる） |
| `available_switches` | observerが交代可能なポケモンのリスト |
| `side_conditions` | observer側のサイドフィールド状態の辞書 |
| `team` | observer側のチーム（`list[Pokemon]`。poke-envは`Dict[str, Pokemon]`だが差異あり） |
| `finished` / `won(player)` / `lost(player)` | 対戦終了判定・勝敗判定 |

```python
class MyPlayer(Player):
    def choose_command(self, battle: Battle) -> Command:
        moves = battle.available_moves
        if not moves:
            return battle.available_commands(self)[0]
        # battle.active_pokemon / battle.opponent_active_pokemon なども
        # 自分視点の情報としてそのまま使える
        ...
```

### リプレイ系

| API | 概要 |
|---|---|
| `build_replay_data()` | 対戦を再現するためのリプレイデータ（`BattleReplayData`）を組み立てる。対戦の途中でも呼べる |

`replay_battle(data)`（`jpoke.core.replay` のモジュール関数）は `BattleReplayData`
（チーム＋シード＋選出＋コマンド列）から新しい `Battle` インスタンスを構築し、記録された
選出・コマンドを `ReplayPlayer`（方策判断は一切行わず記録済みの選出・コマンドを発生順に
払い出すだけのプレイヤー）で順に払い出しながら決着まで自動的に進める（手動で `step()` を
呼ぶ必要はない）。内部的には元のリプレイデータと同じ乱数シードを使うため、決着後の対戦は
元の対戦とまったく同じ展開になる。

```python
from jpoke.core.replay import replay_battle

replay_data = battle.build_replay_data()
serialized = replay_data.to_dict()          # json.dumps() 可能な辞書へ
restored = type(replay_data).from_dict(serialized)
replayed_battle = replay_battle(restored)   # 同じ展開の対戦を再生
```

## Player

`src/jpoke/core/player.py`。バトルに参加するプレイヤー（人間・AI方策どちらの土台にもなる）。

```python
Player(username: str = "")
```

### `add_pokemon()`

```python
add_pokemon(
    name: PokemonName,
    gender: Gender = "",
    nature: Nature = "まじめ",
    level: int = 50,
    ability: AbilityName = "",
    item: ItemName = "",
    moves: list[MoveName] | None = None,
    tera_type: Type | None = None,
    evs: dict[Stat, int] | None = None,
    ivs: dict[Stat, int] | None = None,
) -> Pokemon
```

ポケモンを1体作成し `team` に追加する。`from jpoke import Pokemon` を使わずにチームを
組める正規の追加ルート。`evs`/`ivs` 以外の引数はそのまま `Pokemon.__init__` に渡される。
戻り値の `Pokemon` は交代先の参照などに使える。

`evs`/`ivs` はステータス名をキーとする辞書で、指定したステータスのみ生成後に
`set_evs()` / `set_ivs()` に委譲して設定する（未指定のステータスは `Pokemon` の既定値の
まま）。`None`（既定）の場合はどちらも呼ばれない。

```python
from jpoke import Player

player = Player("Player 1")
attacker = player.add_pokemon(
    "ガブリアス", nature="いじっぱり", ability="さめはだ",
    item="こだわりスカーフ", moves=["じしん", "げきりん"],
    evs={"atk": 32, "spe": 32}, ivs={"spa": 0},
)
```

### `team` 属性の注意点

`player.team` は **コンストラクタ〜対戦開始前のスナップショット**であり、`Battle` 開始後の
対戦中はここに反映されるHP・ひんし・状態異常・ランク変化などは更新されない。対戦中の実際の
状態を見たい場合は `battle.get_active(player)`（場に出ているポケモン）や
`battle.get_team(player)`（チーム全体の実体）を使う。

### `choose_command()` のオーバーライド

方策（AI）を実装するには `Player` を継承し `choose_command()` をオーバーライドする。
既定実装は「利用可能な行動コマンドの最初の1つを返す」だけの決定的な実装。

```python
from jpoke import Battle, Player
from jpoke.enums import Command

class StrongestMovePlayer(Player):
    """毎ターン、利用可能な技の中から最も威力の高い技を選ぶプレイヤー。"""

    def choose_command(self, battle: Battle) -> Command:
        commands = battle.available_commands(self)

        def move_power(command: Command) -> int:
            if not command.is_regular_move:
                return -1
            move = battle.command_to_move(self, command)
            # 攻撃技でも base_power が None の技（ちきゅうなげ等の固定ダメージ技）がある
            return move.base_power if move.is_attack and move.base_power is not None else 0

        return max(commands, key=move_power)
```

選出番号を決める `choose_selection(battle)`（既定は先頭から順に選出）も同様の要領で
オーバーライドできる。

`choose_command()`/`choose_selection()` の中で確率的な判断をしたい場合は `battle.decision_random`
（`RandomPlayer` 等の既存プレイヤーが行動選択に使っているのと同じ乱数源）を使う。ダメージ・
命中判定など対戦進行そのものに使われる `battle.random` とは独立な系列なので、`Battle(seed=...)`
で固定した対戦全体の再現性を壊さずに方策側の乱数だけを扱える。

### 観測内の相手（代役）と `make_opponent_stub()`

`choose_command()` が受け取る `battle` は観測（情報隠蔽済みの盤面）で、その
`battle.opponent(self)` は相手本人ではなく、情報を持たない**代役の `Player`**
である。代役の `.team` は空なので、相手の判明済みの情報（種族・公開された技・持ち物など）は
`battle.get_team(battle.opponent(self))` で読むこと。

```python
opponent = battle.opponent(self)
opponent.team                  # 空（代役は情報を持たない）
battle.get_team(opponent)      # 判明済みの情報はこちらで読む
```

`Player.make_opponent_stub()` を上書きすると、探索のシミュレーション内で
相手の割り込み交代（瀕死交代・とんぼがえり等）を決める相手モデルを差し込める。既定は
合法手の先頭を選ぶ素の `Player` を返す。代役の `username` はエンジンが本物の相手の名前で
上書きする。

```python
class MyPlayer(TreeSearchPlayer):
    def make_opponent_stub(self) -> Player:
        return MyOpponentModel()  # 割り込み交代の選び方を自前のモデルにする
```

`TreeSearchPlayer` を使わずに独自の探索を書く場合は注意が必要。シミュレーション内で
自分の割り込み交代が起きると自分の `choose_command()` が再入されるため、再入ガード
（探索中かどうかのフラグを見て、探索せず即決する）を入れること。

### Player の同一性（identity）に関する制約

jpoke のエンジンは `Player` の**同一性（identity）ベース比較**を前提にしている
（`Battle` が内部で `dict[Player, ...]` のキーに `Player` を使い、`players.index(player)`
などが `__eq__` に依存する）。そのため `Battle.__init__` は以下の2点を検証し、違反すると
原因を説明する `TypeError` を送出する。

1. 渡された各 `Player` が hashable であること
2. 渡された `Player` 同士が `==` で等しくならないこと（同一性ベースの `__eq__` を保っていること）

値ベースの `__eq__` を定義した `Player`（たとえ hashable であっても）は使用できない。

**`@dataclass` で `Player` を継承する場合は `@dataclass(eq=False)` を指定すること**。
指定しないと `dataclass` が自動生成する値ベースの `__eq__` により `__hash__` が `None` に
なり、`Battle(...)` の実行時に `TypeError: Player はハッシュ可能である必要があります` が
発生する（外部のプレイヤー実装が実際に踏んだ罠）。

```python
from dataclasses import dataclass

from jpoke import Player

# 良い例: eq=False を指定し、Player 既定の同一性ベース __eq__/__hash__ を維持する
@dataclass(eq=False)
class MyPlayer(Player):
    model_name: str = "gpt"

# 悪い例: eq=False を指定していない
# → dataclass が値ベースの __eq__ を自動生成し __hash__ が None になるため、
#   Battle(player_a, player_b) が
#   TypeError: Player はハッシュ可能である必要があります(...) を送出する
@dataclass
class BrokenPlayer(Player):
    model_name: str = "gpt"
```

### `battle_against()`

poke-env互換: 各対戦相手と `n_battles` 回ずつ対戦し、双方の戦績（`n_finished_battles` /
`n_won_battles` など）を更新する。ネットワークI/Oがないため同期メソッド。`seed` を
指定すると、対戦ごとに `seed` + 対戦通番から自動的に派生させたシードを使うため、
`n_battles` 回すべてが同一の展開になることはない。

```python
player1.battle_against(player2, n_battles=100, seed=1)
print(f"{player1.username} 勝率: {player1.win_rate:.1%}")
```

`on_battle_end` を指定すると、各対戦の `play_out()` 完了直後にその対戦の `Battle` インスタンスを
受け取れる（poke-envにはないjpoke独自の拡張）。自己対戦のリプレイ・観測データ収集（強化学習用
など）に使う。`battle_against()` 自身は各対戦の `Battle` をループ内で使い捨てるため、これを
指定しない限り対戦後の `Battle` にアクセスする手段はない。ターン上限で決着がつかず戦績に
数えられなかった対戦でも呼び出される点に注意する。

```python
replays = []
player1.battle_against(player2, n_battles=100, seed=1, on_battle_end=replays.append)
```

### 対戦成績

`battle_against()` が対戦のたびに自動更新する戦績カウンタ。手動で `Battle.play_out()` を
呼んだ場合は自動更新されないため、必要なら呼び出し側でインクリメントする。

| API | 概要 |
|---|---|
| `n_finished_battles` (int) | 成立した対戦数。ターン上限で未決着だった対戦は含まない |
| `n_won_battles` (int) | 勝利数 |
| `n_lost_battles` (property, int) | poke-env互換。敗北数（`n_finished_battles - n_won_battles - n_tied_battles`） |
| `n_tied_battles` (property, int) | poke-env互換。引き分け数。jpokeに引き分けは存在しないため常に0 |
| `win_rate` (property, float) | poke-env互換。勝率（`n_won_battles / n_finished_battles`）。poke-envと異なり対戦数0のときはゼロ除算を避け0.0を返す |

```python
player1.battle_against(player2, n_battles=100, seed=1)
print(f"{player1.n_won_battles}勝{player1.n_lost_battles}敗/{player1.n_finished_battles}戦")
print(f"勝率: {player1.win_rate:.1%}")
```

### 対戦実行系メソッドの戻り値一覧

対戦を進めるメソッド（`step()` / `play_out()` / `battle_against()`）はいずれも戻り値を持たず、
結果は呼び出し後に対象から取得する統一的な設計にしている。

| メソッド | 対戦結果へのアクセス手段 |
|---|---|
| `Battle.step(commands=None)` | 呼び出し側が保持する `battle` から `battle.winner` / `battle.finished` を見る |
| `Battle.play_out(max_turns=100)` | 同上。ログ等が必要なら `battle.print_logs()` / `battle.get_event_logs()` などをそのまま使う |
| `Player.battle_against(...)` | 戦績カウンタ（`n_won_battles` 等）を自動更新するだけで、各対戦の `Battle` はループ内で使い捨てる。個々の対戦の `Battle` インスタンスにアクセスしたい場合は `on_battle_end` コールバックを使う |

`battle_against()` は対戦ごとに `Battle` を新規生成・破棄するループを内包するため、個々の
`Battle` を（リストとして蓄積するのではなく）`on_battle_end` コールバックで都度受け取る設計に
している。各対戦の `event_logger` の履歴等を保持し続けるリストを返す設計は、
対戦数に比例してメモリ使用量が線形に増えるため採用していない。

## TreeSearchPlayer

`src/jpoke/players/tree_search_player.py`。合法手を総当たりで評価する木探索プレイヤーの
抽象度の高い基底クラス（`Player` のサブクラス）。合法手の列挙・ノード数管理・複数ターン先
までの再帰などの探索インフラのみを提供し、自分の合法手をどう評価するか（`_score_command`）
は具体的なアルゴリズムを実装するサブクラスに委ねる。`TreeSearchPlayer` 単体はインスタンス化
できるが、`choose_command()` 実行時に `_score_command` が呼ばれると `NotImplementedError`
になるため、実際に利用する際は具体的な評価アルゴリズムを持つ [MinimaxPlayer](#minimaxplayer)
などのサブクラスを使う。

利用者は `MinimaxPlayer` 等を継承し、下記のフックメソッドを必要な分だけオーバーライドする
（いずれも既定実装があり、オーバーライド不要ならそのまま使える）。

### コンストラクタ

```python
TreeSearchPlayer(
    username: str,
    max_plies: int = 1,
    max_nodes: int | None = None,
)
```

`MinimaxPlayer` 等のサブクラスもこのコンストラクタをそのまま継承する。

- `max_plies`: 探索する手数（1以上）。2にすると相手の応手まで読むが、1手ごとに
  分岐が「自分の合法手数×相手の合法手数」倍に増えるため、2以上を指定する場合は
  評価関数の呼び出し回数に注意する
- `max_nodes`: 展開してよいノード数（`sim.step()` の呼び出し回数）の上限。`None`
  なら無制限。到達すると以降の展開を打ち切り、その時点で見つかっている最善手を返す
- `nodes_expanded` (attribute): 直近の探索で展開したノード数（診断用）

### オーバーライド可能なフック

| API | 概要 |
|---|---|
| `evaluate(battle)` | 葉ノードの盤面評価。値が大きいほど自分に有利。既定は自分と相手の残りHP割合の差（決着がついている場合は勝敗を最優先し ±inf を返す） |
| `fallback(battle)` | (1) 相手の合法手が未公開で `estimate_opponent` でも推定できない局面（実対戦の初手など）、(2) 探索中に発生した割り込み交代（ひんし交代等）による `choose_command()` の再入時、の2箇所で使われる代替方策。既定は `battle.decision_random.choice()` による完全ランダム選択（`Battle(seed=...)` で固定した対戦全体の再現性を壊さないよう、行動選択専用の乱数系列を使う） |
| `estimate_opponent(battle)` | 探索の最上位（`choose_command`/`evaluate_commands`）のたびに呼ばれる推定フック（相手は `battle.opponent(self)` で取得する。`evaluate`/`fallback` と同じ規約）。既定実装は項目別フック `estimate_opponent_team(battle)` を呼んだ後、`estimate_opponent_selection(battle)` の返り値（`None` でなければ）を公開済みの `selected_indexes` に未包含分だけマージするテンプレートメソッド。項目を横断する推定をしたい場合はこのメソッド自体をオーバーライドしてもよい |
| `estimate_opponent_team(battle)` | 相手ポケモンのモデル（`battle.get_active(battle.opponent(self))` の moves/item 等）に技・特性・アイテムの推定値を書き込むフック。既定は何もしない。書き込んだ推定情報から実際に選べるコマンドの列挙は `CommandManager` に任せられ、利用者は `Move`/`Item` など見慣れたドメインオブジェクトを推定するだけでよく `Command` 自体を組み立てる必要はない |
| `estimate_opponent_selection(battle) -> list[int] \| None` | 相手の選出インデックス（`state.team` 基準、0始まり）の推定を**返り値**で返すフック。`None` なら推定しない（既定）。返したリストは `estimate_opponent` の既定実装が公開済みの選出とマージするため、書き込み先を利用者が直接触る必要はない |
| `configure_sim(sim)` | 分岐用の盤面の用意直後・`sim.step()` 実行前に各分岐で呼ばれるフック（分岐ごとに盤面は保存状態へ巻き戻るため、設定も分岐ごとに行う）。既定は何もしない。オーバーライドして、探索中だけ有効にしたい `BattleOption`（命中率固定・ダメージ平均値化など）を `sim` に設定する。実際の `battle` 本体には影響しない |
| `filter_commands(battle, player, commands)` | 探索候補にする合法手を絞り込むフック。`player is self` なら自分側、そうでなければ相手側（`battle.opponent(self)`）の候補手が渡される。既定は恒等関数（絞り込みなし）で、オーバーライドしない限り探索木は一切変わらない。トップレベル探索と `max_plies>=2` の内側再帰の両方（自分・相手の双方）に適用され、`evaluate_commands()` にも反映される。ただし `fallback()` が割り込み交代の再入時に使う合法手取得には適用されない。フィルタ結果が空リストになった場合は絞り込み前のリストにフォールバックする |

いずれのフックも、観測（`battle`）は毎ターン再構築されるため推定は毎回書き込む・返す
必要があるが、公開済みの情報（revealed な技・選出）を上書きせず未公開分のみ補うこと
（べき等性ガイドライン）。`estimate_opponent` 系フック（3つのいずれか）をオーバーライド
すると、相手の合法手の有無に関わらず探索の最上位のたびに毎回呼ばれ、相手候補は
「観測スナップショット由来のコマンド」と「推定情報を `CommandManager` に列挙させた
コマンド」の和集合になる（公開済み候補が失われることはなく、推定由来の候補だけが
追加される。実対戦の型推定に相当）。

### 候補手の絞り込み（`filter_commands`）

自分の合法手が多く探索コストを抑えたい場合、`filter_commands()` をオーバーライドして
上位k件に枝刈りできる。

```python
from jpoke import Battle, Player
from jpoke.enums import Command
from jpoke.players import MinimaxPlayer

class PrunedMinimax(MinimaxPlayer):
    """自分の候補手だけ、威力上位3件に絞り込む例（相手側はそのまま）。"""

    def filter_commands(self, battle: Battle, player: Player, commands: list[Command]) -> list[Command]:
        if player is not self:
            return commands

        def power(command: Command) -> int:
            if not command.is_regular_move:
                return -1
            move = battle.command_to_move(player, command)
            # 攻撃技でも base_power が None の技（ちきゅうなげ等の固定ダメージ技）がある
            return move.base_power if move.is_attack and move.base_power is not None else 0

        return sorted(commands, key=power, reverse=True)[:3]
```

### デバッグ用メソッド

| API | 概要 |
|---|---|
| `evaluate_commands(battle)` | 現在の盤面での自分の各合法手の評価値一覧（`dict[Command, float]`）を返す（デバッグ・読み筋確認用）。呼び出しても `choose_command()` の内部状態に影響しない、副作用のないメソッド。相手の合法手が未公開で空（`estimate_opponent` で推定してもなお空）の場合は空の辞書を返す。呼び出し中は `max_nodes` によるノード数上限を一時的に無効化し、自分の全合法手×相手の全合法手を `max_plies` の深さまで打ち切りなく評価するため、`choose_command()` の探索とは異なりノード数では打ち切られない点に注意（毎ターンの `choose_command()` 呼び出しごとにこのメソッドも呼ぶデバッグ表示に組み込む場合、探索コストが `max_nodes` で抑えられない） |

```python
table = ai_player.evaluate_commands(battle)
if table:
    print("評価値:", {str(cmd): round(v, 2) for cmd, v in table.items()})
```

## MinimaxPlayer

`src/jpoke/players/minimax_player.py`。[TreeSearchPlayer](#treesearchplayer) を継承し、
自分の各合法手について、相手が最善（自分にとって最悪）の手を選ぶと仮定したミニマックスで
評価する具体的な実装。`TreeSearchPlayer` の全フック（`evaluate`/`fallback`/
`estimate_opponent`/`estimate_opponent_team`/`estimate_opponent_selection`/
`configure_sim`）・コンストラクタ・デバッグ用メソッドをそのまま継承する。
実際に木探索プレイヤーを使う場合は、`TreeSearchPlayer` ではなく本クラス（またはその
サブクラス）をインスタンス化する。

```python
from jpoke.players import MinimaxPlayer

class KOFocusedPlayer(MinimaxPlayer):
    """相手をひんしにできる手を優先する簡易AI（evaluate()の拡張例）。"""

    def evaluate(self, battle: Battle) -> float:
        base = super().evaluate(battle)
        opponent_team = battle.get_team(battle.opponent(self))
        n_fainted = sum(1 for mon in opponent_team if mon.fainted)
        return base + n_fainted

ai_player = KOFocusedPlayer("TreeSearchAI", max_plies=1, max_nodes=50)
```

### その他の標準実装（`jpoke.players`）

木探索系（`TreeSearchPlayer`/`MinimaxPlayer`）以外に、比較対象・ベースラインとして
すぐ使える `Player` 実装が `jpoke.players` に同梱されている。

| クラス | 概要 |
|---|---|
| `RandomPlayer` | 合法手から `battle.decision_random` でランダムに1つ選ぶ。選出も `RandomSelectionMixin`（後述）によりランダム。既定の `Player.choose_command()`（常に先頭のコマンドを選ぶ決定的挙動）では `battle_against()` による統計比較の分散が潰れてしまう問題への対応 |
| `MaxDamagePlayer` | 相手の場のポケモンに与える最低保証ダメージ（乱数下振れ）が最大になる技を選ぶ。技以外のコマンド（交代等）は候補にしない |
| `CLIPlayer` | 標準入出力で人間が対話的に操作する（`src/jpoke/players/cli_player.py`。手動対戦・デバッグ用）。盤面・コマンドの表示には[jpoke.text](#盤面テキスト整形jpoketext)を使っている |

```python
from jpoke.players import RandomPlayer, MaxDamagePlayer

baseline = RandomPlayer("Baseline")
challenger = MaxDamagePlayer("Challenger")
baseline.battle_against(challenger, n_battles=100, seed=1)
```

### `RandomSelectionMixin`

`TreeSearchPlayer`/`MinimaxPlayer` など `choose_selection()` を独自実装しない方策クラスは、
`Player.choose_selection()` の既定実装により「先頭 n 体を決定的に選出」する。ランダムに
選出したい場合は `jpoke.players.RandomSelectionMixin` を混ぜ込む。`RandomPlayer` も内部で
この Mixin を使っている。

```python
from jpoke.players import RandomSelectionMixin, MinimaxPlayer

class MyAI(RandomSelectionMixin, MinimaxPlayer):
    """選出だけランダムにし、行動選択は MinimaxPlayer に委ねるAI。"""

ai_player = MyAI("MyAI", max_plies=1)
```

**継承順（MRO）に注意**: `RandomSelectionMixin` を先に継承すること。逆順
（`class MyAI(MinimaxPlayer, RandomSelectionMixin)`）にすると MRO 上
`Player.choose_selection`（先頭から決定的に選ぶ既定実装）が先に解決され、
本 Mixin の実装が使われない。

## Pokemon

`src/jpoke/model/pokemon.py`。ポケモン1体の全状態（種族値・技・特性・アイテム・状態異常など）を
管理するクラス。

### コンストラクタ

```python
Pokemon(
    name: PokemonName,
    gender: Gender = "",
    nature: Nature = "まじめ",           # 既定はステータス補正なし
    level: int = 50,
    ability_name: AbilityName = "",     # 省略時は特性なし扱い
    item_name: ItemName = "",           # 省略時はアイテムなし
    move_names: list[MoveName] | None = None,  # 省略時は["はねる"]の1技のみ
    tera_type: Type | None = None,      # 省略時はそのポケモンの第1タイプを引き継ぐ
)
```

個体値・努力値はコンストラクタの引数ではなく、初期状態は**個体値31・努力値0固定**で
生成される。変更する場合は生成後に `set_ivs()` / `set_evs()` を呼ぶ。

```python
from jpoke import Pokemon

mon = Pokemon(
    "ガブリアス", nature="いじっぱり", ability_name="さめはだ",
    item_name="こだわりスカーフ", move_names=["じしん", "げきりん"],
)
mon.set_evs([0, 32, 0, 0, 0, 0])   # こうげき努力値をChampions形式（0〜32）で最大まで振る
mon.set_ivs([31, 31, 31, 31, 31, 0])

# dict指定も可能。指定したステータスのみ更新し、未指定分は既存値を維持する
mon.set_evs({"atk": 32, "spe": 32})
mon.set_ivs({"spa": 0})
```

### `set_evs()` / `set_ivs()`

```python
set_evs(evs: list[int] | dict[Stat, int], hp_policy: HpPolicy = "keep_absolute")
set_ivs(ivs: list[int] | dict[Stat, int], hp_policy: HpPolicy = "keep_absolute")
```

- `set_evs()`: 努力値を**Champions形式（各値0〜32）**で設定する。poke-envの努力値
  （各値0〜252）とはスケールが異なるため、poke-env形式の値をそのまま渡さないこと
  （`types/poke_env.py` の `evs_from_poke_env` で変換する）
- `set_ivs()`: 個体値を設定する
- `evs`/`ivs` は `list[int]`（HP・攻撃・防御・特攻・特防・素早さの順、6要素で全体を置き換え）
  と `dict[Stat, int]`（指定したステータスのみ更新し、未指定のステータスは既存値を維持）の
  どちらでも指定できる
- どちらも設定後にステータスを自動再計算する。`hp_policy` は最大HPが変化したときの現在HPの
  追従方法を指定する引数（`Pokemon.set_level` など他のステータス変更系メソッドにも共通）

### `show()`

```python
mon.show()   # 実数値・性格・特性・持ち物・テラスタイプ・技構成をまとめて表示
```

出力先を選びたい場合は `render_info()`（文字列を返すだけで `print` しない）を使う。

### 状態読み取り系

| API | 概要 |
|---|---|
| `status` (property) | poke-env互換。状態異常名（`ailment.name` のエイリアス） |
| `has_ailment(*ailment_names)` | 指定した状態異常のいずれかを持っているか |
| `has_volatile(volatile_name)` | 指定した揮発性状態を持っているか |
| `fainted` (property) | HPが0（ひんし）かどうか |
| `alive` (property) | HPが0より大きいかどうか |
| `hp` / `max_hp` / `hp_fraction` | 現在HP／最大HP／HP割合 |
| `has_item(name=None, consider_enabled=False)` | アイテムを持っているか |
| `has_move(move)` | 指定した技を持っているか |

```python
print(mon.status, mon.has_ailment("どく"), mon.has_volatile("こんらん"))
print(mon.fainted, mon.hp, mon.max_hp)
```

### シナリオ構築系（フォルム変化）

| API | 概要 |
|---|---|
| `set_form(name, hp_policy="keep_absolute", set_default_ability=False)` | フォルムをエイリアス（図鑑上の別名）指定で切り替える。種族値・タイプ・特性候補が変更先のものに差し替わる（ロトムの姿、ザシアン/ザマゼンタの剣王/盾王、ディアルガ等のオリジンフォルムなど）。既に同じフォルムなら何もせず `False` を返す。`hp_policy` は最大HPが変化したときの現在HPの追従方法（`set_evs`/`set_ivs`と共通）。`set_default_ability=True` の場合、特性を変更先の先頭特性にリセットする |

```python
mon = Pokemon("ロトム")           # でんき/ゴースト
mon.set_form("ヒートロトム")       # でんき/ほのお に切り替わる（種族値・タイプ込み）
print(mon.types, mon.stats)
```

`Battle` の「シナリオ構築系」（`modify_hp`/`set_ailment`等、[上記参照](#シナリオ構築系)）と
同じく対戦を進行させずに状態を直接組み立てるためのメソッドだが、`set_form` は `Pokemon`
自身のメソッドである点に注意（`Battle` 側に委譲ラッパーは無く、`mon.set_form(...)` の形で
直接呼ぶ）。

### POKEDEX（図鑑データ）

`jpoke.data.POKEDEX`。バトルを実行せず、ポケモンごとの静的なデータ（持てる特性・
覚えられる技）だけを調べたい場合に使う。

| API | 概要 |
|---|---|
| `POKEDEX[name].abilities` | そのポケモンが持てる特性のリスト（通常特性1・2・隠れ特性の順）。持てる特性が1つや2つしかないポケモンでは、存在しない枠は含まれず短いリストになる |
| `POKEDEX[name].learnset` | そのポケモンが覚えられる技のリスト（`list[MoveName]`、五十音順にソート済み） |
| `POKEDEX[name].regulations` | そのポケモンが使用可能なレギュレーションの集合（`set[Regulation]`） |

```python
from jpoke.data import POKEDEX

print(POKEDEX["ピカチュウ"].abilities)          # 持てる特性（通常特性1・2・隠れ特性の順）
print(len(POKEDEX["ピカチュウ"].learnset))       # 覚えられる技の総数
print(POKEDEX["ピカチュウ"].regulations)         # 使用可能なレギュレーション
```

### レギュレーション別の一覧取得

`jpoke.get_pokemon_by_regulation()` / `jpoke.get_items_by_regulation()`。指定した
レギュレーション（`Regulation`）で使用可能なポケモン名・アイテム名の一覧を、
`POKEDEX` / `ITEMS` 全件から逆引きで取得する。戻り値はいずれも五十音順にソート済みの
`list`。

```python
from jpoke import get_pokemon_by_regulation, get_items_by_regulation

pokemon_list = get_pokemon_by_regulation("M-A")   # -> list[PokemonName]（五十音順）
item_list = get_items_by_regulation("M-A")        # -> list[ItemName]（五十音順）
```

### メガシンカ形態の名前解決

`jpoke.get_mega_base()` / `jpoke.get_mega_forms()`。メガ形態名とメガシンカ前の種族・
メガストーンを相互に引く。対象は jpoke でメガシンカが実装済みの形態のみ。

```python
from jpoke import get_mega_base, get_mega_forms

get_mega_base("メガルカリオZ")   # -> ("ルカリオ", "ルカリオナイトZ")
get_mega_base("ルカリオ")        # -> None（メガ形態でない）
get_mega_forms("リザードン")     # -> {"リザードナイトX": "メガリザードンX", "リザードナイトY": "メガリザードンY"}
get_mega_forms("ピカチュウ")     # -> {}（メガシンカしない）

# フォルム違い種族: get_mega_forms は接尾辞なしの名前でも引ける
get_mega_forms("シャリタツ")           # -> {"シャリタツナイト": "メガシャリタツ"}
get_mega_forms("シャリタツ(そった)")   # -> 同上（完全一致を優先）
get_mega_base("メガシャリタツ")        # -> ("シャリタツ(そった)", "シャリタツナイト")（接尾辞付きのまま。後方互換）
```

- `get_mega_base` の第1要素は pokedex 名（フォルム接尾辞付き）のまま。接尾辞なしが必要なら
  `name.split("(")[0]` で落とす。
- 同じストーンで複数フォルムが該当する種族（`ニャオニクス`）を接尾辞なしで引くと、
  pokedex 上で先に現れるフォルム（オス）の結果を返す。区別したい場合は接尾辞付きで引く。

## Command

`src/jpoke/enums/command.py`。プレイヤーの1回の行動（技使用・交代・テラスタル等）を表す
`Enum`。`Player.choose_command()` の戻り値、`Battle.step(commands=...)` の値として使う。
`from jpoke import Command`（トップレベルパッケージからの再エクスポート）でも
`from jpoke.enums import Command` と同じものが取得できる。

### 定数

命名規則は `{種別}_{インデックス}`（インデックスは0〜9、手持ち・技のスロット番号に対応）。

| 定数 | 概要 |
|---|---|
| `Command.MOVE_0` 〜 `Command.MOVE_9` | 技コマンド（インデックスは `Pokemon.moves` の順） |
| `Command.SWITCH_0` 〜 `Command.SWITCH_9` | 交代コマンド（インデックスは `Player.team` の順） |
| `Command.TERASTAL_0` 〜 `Command.TERASTAL_9` | テラスタル＋技使用コマンド |
| `Command.MEGAEVOL_0` 〜 `Command.MEGAEVOL_9` | メガシンカ＋技使用コマンド |
| `Command.GIGAMAX_0` 〜 `Command.GIGAMAX_9` | ダイマックス＋技使用コマンド（**未実装**、下記注記参照） |
| `Command.ZMOVE_0` 〜 `Command.ZMOVE_9` | Zワザ使用コマンド（**未実装**、下記注記参照） |
| `Command.STRUGGLE` | わるあがき（技のPPが全て0の場合に強制される） |
| `Command.FORCED` | 強制再行動（きゅうしょにあたる等、選択の余地がない行動） |

> **注記**: `GIGAMAX_*` / `ZMOVE_*` はダイマックス・Zワザに対応するための定義だが、本プロジェクトの
> 対象範囲（[README.md 対象範囲](index.md#対象範囲)参照）であるポケモンチャンピオンズの
> シングルバトルにダイマックス・Zワザは存在しないため未実装。`available_commands()` が
> これらのコマンドを選択肢として返すことはなく、`battle.step()` に明示的に渡した場合も常に
> わるあがき扱いになる（`command_manager.py` の `resolve_move_from_command()` を参照）。将来的な
> 拡張やAPIとしての完全性のために `Command` の定義自体は残しているが、現時点では使用しないこと。

```python
from jpoke.enums import Command

battle.step({player1: Command.MOVE_0, player2: Command.SWITCH_1})
```

### クラスメソッド

インデックスから対応するコマンドを組み立てる際に使う。`available_commands()` の結果を
手作業で組み立てたい場合や、決まったインデックスの技・交代先を指定したい場合に使う。

| API | 概要 |
|---|---|
| `Command.get_move_command(index)` | 指定インデックスの技コマンドを取得 |
| `Command.get_switch_command(index)` | 指定インデックスの交代コマンドを取得 |
| `Command.get_terastal_command(index)` | 指定インデックスのテラスタルコマンドを取得 |
| `Command.get_megaevol_command(index)` | 指定インデックスのメガシンカコマンドを取得 |
| `Command.get_gigamax_command(index)` | 指定インデックスのダイマックスコマンドを取得（**未実装**、上記注記参照） |
| `Command.get_zmove_command(index)` | 指定インデックスのZワザコマンドを取得（**未実装**、上記注記参照） |

```python
from jpoke.enums import Command

# battle.get_team(player) 内でのインデックスから交代コマンドを組み立てる
bench_index = battle.get_team(player).index(bench_pokemon)
switch_command = Command.get_switch_command(bench_index)
battle.step({player: switch_command, opponent: Command.MOVE_0})
```

### インスタンスプロパティ・メソッド

`battle.available_commands(player)` で取得した `Command` の種別判定に使う。

| API | 概要 |
|---|---|
| `is_type(command_type)` | 指定した種別（`"any"` / `"move"` / `"switch"`）かどうか。`"move"` は通常技コマンドに加え、テラスタル・メガシンカ・ダイマックス・Zワザを伴う技コマンドも含む（`is_regular_move` は通常技コマンドのみ） |
| `is_regular_move` (property) | 技コマンド（`MOVE_*`）かどうか |
| `is_switch` (property) | 交代コマンド（`SWITCH_*`）かどうか |
| `is_terastal` (property) | テラスタルコマンドかどうか |
| `is_megaevol` (property) | メガシンカコマンドかどうか |
| `is_gigamax` (property) | ダイマックスコマンドかどうか（**未実装**、上記注記参照） |
| `is_zmove` (property) | Zワザコマンドかどうか（**未実装**、上記注記参照） |
| `index` (property) | コマンドのインデックス（特殊コマンドは0） |

```python
def choose_command(self, battle: Battle) -> Command:
    commands = battle.available_commands(self)
    move_commands = [c for c in commands if c.is_regular_move]
    return move_commands[0] if move_commands else commands[0]
```

## Move

`src/jpoke/model/move.py`。技1つ分のデータと現在のPPを保持するクラス。
`Pokemon.moves` の要素、`battle.command_to_move(player, command)` の戻り値、
`battle.available_moves` の要素として得られる。

```python
Move(name: MoveName)
```

通常は `Pokemon` のコンストラクタ（`move_names=[...]`）経由で生成されるため、直接
インスタンス化する機会は少ない。

### 主要属性

| API | 概要 |
|---|---|
| `name` (property) | 技名 |
| `pp` / `current_pp` | 現在のPP（`current_pp` はpoke-env互換のエイリアス） |
| `max_pp` (property) | 最大PP |
| `type` | 技のタイプ（一部の効果で戦闘中に変化しうる） |
| `base_power` | 技の威力。変化技は `None` |
| `category` | `"physical"` / `"special"` / `"status"` |
| `priority` (property) | 技の優先度 |
| `accuracy` (property) | 命中率。`None` の場合は必中 |
| `target` (property) | 技の対象（`"foe"` / `"self"` など） |
| `crit_ratio` (property) | 急所ランク補正値 |

```python
move = battle.command_to_move(player1, Command.MOVE_0)
print(move.name, move.type, move.category, move.base_power, move.pp)
```

### 判定系プロパティ

| API | 概要 |
|---|---|
| `is_attack` (property) | 物理・特殊技（攻撃技）かどうか。変化技は `False` |
| `is_blocked_by_protect` (property) | 「まもる」で防がれる技かどうか |
| `is_reflectable` (property) | マジックコート・マジックミラーで跳ね返される技かどうか |
| `has_flag(flag)` | 指定した技フラグ（`MoveFlag`）を持つか。リストを渡すといずれか1つ持てば `True` |

```python
if move.is_attack:
    print(f"{move.name} の威力: {move.base_power}")
print(move.has_flag("sound"))          # 音技かどうか
print(move.has_flag(["punch", "bite"]))  # パンチ技かかみつき技のどちらか
```

### 連続技系

| API | 概要 |
|---|---|
| `min_hits` (property) | 最小ヒット数（連続技でなければ1） |
| `max_hits` (property) | 最大ヒット数（連続技でなければ1） |
| `expected_hits` (property) | poke-env互換の期待ヒット数（2〜5回技は分布 2:3:4:5=35:35:15:15 に基づく3.1固定） |

```python
print(f"{move.name}: {move.min_hits}〜{move.max_hits}回技、期待ヒット数 {move.expected_hits:.1f}")
```

### PP操作

| API | 概要 |
|---|---|
| `modify_pp(v)` | PPを `v` 分だけ増減する（0〜最大PPの範囲でクリップ） |

```python
move.modify_pp(-1)   # 技を1回使用した分PPを減らす
move.modify_pp(-99)  # PPを0にする（わるあがきを誘発させたい場合など）
```

## タイプ相性ユーティリティ

`src/jpoke/data/type_chart.py`。攻撃技のタイプと防御側の複数タイプから、静的な相性表を
参照して相性倍率を計算する。

```python
get_type_effectiveness(attack_type: Type, defense_types: Iterable[Type]) -> float
```

トップレベルから `from jpoke import get_type_effectiveness, TYPE_MODIFIER` で利用できる。
`defense_types` に含まれる各タイプについて `TYPE_MODIFIER` の相性倍率を掛け合わせた値を
返す（単タイプなら1個、複合タイプなら2個の相性を掛け合わせる）。`attack_type=""`
（タイプなし技）は常に `1.0` を返し、`defense_types` に `""` が含まれる場合もその要素は
`1.0` として扱われる。

> **注意**: 本関数は**静的な相性表（`TYPE_MODIFIER`）の参照のみ**を行う。バトル文脈による
> 特例——じめん技×浮いている相手（無効）、浮いていないひこうタイプへのじめん技（等倍）、
> ステラ技×テラスタル状態（2倍）、特性・アイテム・技ハンドラ（ふゆう・きもったま等）に
> よる補正——は**一切含まない**。バトル文脈込みの実際のダメージが必要な場合は
> [`Battle.calc_damages()`](#ダメージ計算系) を使うこと。

```python
from jpoke import get_type_effectiveness, TYPE_MODIFIER

modifier = get_type_effectiveness("でんき", ["みず", "ひこう"])
print(modifier)  # みず:2倍 × ひこう:2倍 = 4.0（静的表のみを参照した理論値）
```

## PokeAPIユーティリティ

`src/jpoke/utils/pokeapi.py`。ポケモン・アイテム・タイプの和名から
[PokeAPI](https://pokeapi.co/) のエンドポイントURL・画像URLを組み立てる。
ネットワークアクセスは行わず、リポジトリ同梱の対応表（和名→PokeAPI ID）を
参照してURL文字列を返すだけの薄いユーティリティ。

| API | 概要 |
|---|---|
| `get_pokeapi_url(name_ja, category="pokemon")` | ポケモン/アイテムの和名からPokeAPIエンドポイントURL（`https://pokeapi.co/api/v2/{category}/{id}/`）を返す |
| `get_pokemon_image_url(name_ja, image_type="official-artwork")` | ポケモンの和名から画像URLを返す。`image_type` で `front-shiny`/`home`/`showdown-front-default` など20種類の見た目を選べる |
| `get_item_image_url(name_ja)` | アイテムの和名から画像URLを返す |
| `get_type_image_url(type_name)` | タイプの和名（`Type`、19種）から通常タイプバッジ画像URLを返す |
| `get_tera_type_image_url(type_name)` | タイプの和名からテラスタルタイプアイコン画像URLを返す |
| `download_pokemon_image(name_ja, dest, image_type="official-artwork")` | ポケモンの和名から画像を取得し `dest` に保存する（`Path` を返す） |
| `download_item_image(name_ja, dest)` | アイテムの和名から画像を取得し `dest` に保存する（`Path` を返す） |

いずれも和名が解決できない場合（対応表に存在しない、`Type` の `""`＝タイプなしを渡した場合など）
`PokeApiResolveError`（`jpoke.exceptions`）を送出する。`download_*` はこれに加えてネットワーク
アクセスを伴うため、保存先ディレクトリが無ければ自動作成した上でファイルに書き込む。

```python
from jpoke import get_pokemon_image_url, get_item_image_url, get_type_image_url, get_tera_type_image_url

print(get_pokemon_image_url("ピカチュウ", image_type="home-shiny"))
print(get_item_image_url("たべのこし"))
print(get_type_image_url("でんき"))
print(get_tera_type_image_url("でんき"))
```

和名とPokeAPI側ID/名前の対応が取れないポケモン・アイテムが一部存在する
（非公式アイテム名など）。全件の名前解決可否・URL到達性を確認したい場合は
`scripts/pokeapi/validate_urls.py` を手動実行する（PokeAPI/GitHubへの
アクセスが多数発生するため、テストスイートには含めていない）。

## 盤面テキスト整形（jpoke.text）

`src/jpoke/text.py`。盤面・コマンドを人間可読なテキストに整形する公開API。
`CLIPlayer`（[MinimaxPlayer#その他の標準実装](#その他の標準実装jpokeplayers)参照）
もこれを使って表示している。

```python
from jpoke import describe_pokemon, describe_command, render_battle_state

describe_pokemon(mon: Pokemon | None) -> str
describe_command(battle: Battle, player: Player, command: Command) -> str
render_battle_state(battle: Battle, viewer: Player, *, include_logs: bool = True) -> list[str]
```

| API | 概要 |
|---|---|
| `describe_pokemon(mon)` | ポケモン1体のHP・状態異常・ランク補正・テラスタル状況を1行の文字列にする。`mon=None`（場に出ていない）なら `"(場に出ていない)"` を返す |
| `describe_command(battle, player, command)` | コマンド1件（技・交代・わるあがき等）を人間可読な説明文にする |
| `render_battle_state(battle, viewer, *, include_logs=True)` | ターン数・自分/相手のポケモン・天候・フィールド・場の状態をまとめた行リストを返す。`include_logs=True`（既定）で先頭に現在ターン分のログ（`battle.get_log_lines()`）を含める |

`Battle.get_log_lines()` と同じく戻り値が `list[str]` なのは、出力先を呼び出し側に委ねる
ため。`print()` するもよし、`"\n".join()` してLLMへのプロンプトに含めるもよい。

**観測視点の注意**: `choose_command()` に渡される `battle` は観測コピーであり、相手ポケモンは
HP割合を保ったまま最大HPが再計算されている（`core/observation_builder.py` 参照）。そのため
`render_battle_state()`/`describe_pokemon()` が表示する相手の `hp`/`max_hp` の**絶対値は
真値ではなく、割合のみが正しい**。

合法手を番号付きリストにして外部の意思決定器（LLM等）に渡す例:

```python
def choose_command(self, battle: Battle) -> Command:
    commands = battle.available_commands(self)
    lines = render_battle_state(battle, self)
    lines.append("行動を選んでください:")
    for i, command in enumerate(commands):
        lines.append(f"{i}: {describe_command(battle, self, command)}")
    prompt = "\n".join(lines)
    choice = ask_llm(prompt)  # 外部LLM呼び出し（利用者側で実装）
    return commands[choice]
```

## テストユーティリティ（jpoke.testing）

`src/jpoke/testing.py`。上記の `Battle` / `Player` / `Pokemon` を毎回組み立てる代わりに、
状態異常・揮発性状態・天候・場の効果などを指定してバトルを一発でセットアップできる
薄いヘルパー集。`tests/test_utils.py` にあった内部テスト専用ヘルパーが本体パッケージへ
昇格したもので、`pip install jpoke` だけで（`jpoke` リポジトリを clone せずに）
ピンポイントな状態検証・技の実行・行動順の確認などができる。

対戦オブジェクトの内部属性を直接差し替えるモンキーパッチ（ダメージ・乱数固定用の
`fix_damage()` / `fix_random()` など）はAPI安定性の対象外とするため含めていない。
リポジトリ内のテストで使う場合は `tests/test_utils.py` を参照。

```python
from jpoke import Pokemon
from jpoke.testing import start_battle, run_move, calc_lethal

# start_battle() は Battle(...).start() に加えて、状態異常・揮発性状態・天候・
# 場の効果・命中率固定などをまとめて指定できる
battle = start_battle(
    team0=[Pokemon("ピカチュウ", move_names=["でんこうせっか"])],
    team1=[Pokemon("フシギダネ", move_names=["たいあたり"])],
    weather=("はれ", 5),
    accuracy=100,          # 命中率を固定
    secondary_chance=1.0,  # 追加効果を必ず発動
)

# run_move() は指定インデックスのポケモンが指定インデックスの技を使い、ログを出力する
run_move(battle, player_idx=0, move_idx=0)

# calc_lethal() は Battle.calc_lethal() のインデックス指定版
results = calc_lethal(battle, player_idx=0, moves="でんこうせっか", max_attack=3)
print(results[-1].lethal_probability)
```

| API | 概要 |
|---|---|
| `start_battle(team0, team1, ...)` | チーム・状態異常・揮発性状態・天候・地形・場の効果・命中率固定などを指定して `Battle` を初期化し `start()` まで済ませる |
| `run_move(battle, player_idx, move_idx=0)` | 指定インデックスのポケモンに指定インデックスの技を使わせ、ログを出力する |
| `run_switch(battle, player_idx, new_idx)` | 指定インデックスのポケモンに交代させる |
| `can_switch(battle, player_idx)` | 指定プレイヤーが交代可能か判定する |
| `apply_ailment(battle, player_idx, ailment_name, count=1, by_foe=False, overwrite=False)` | 指定インデックスのポケモンに状態異常を直接付与する |
| `change_item(battle, mon, item_name, source=None)` | ポケモンのアイテムを変更する |
| `get_action_order(battle, command0=None, command1=None)` | コマンドを予約し、そのターンの行動順を取得する |
| `reserve_command(battle, command0=None, command1=None)` | `step()` を介さずコマンド予約状態だけを作る（行動順・優先度だけを検証したい場合） |
| `build_context(battle, player_idx, move_idx=0)` | `AttackContext` を組み立てる |
| `calc_lethal(battle, player_idx, moves, critical=False, secondary=False, max_attack=10, resume_from=None)` | `Battle.calc_lethal()` のインデックス指定版 |
| `calc_move_priority(battle, player_idx, move_index=0)` | 指定インデックスの技を使ったときの優先度を返す。`Battle.calc_move_priority(pokemon, move)` のインデックス指定版 |
| `end_turn(battle)` | `Battle.end_turn()` のラッパー |
| `CustomPlayer` | 常に利用可能な最初のコマンドを選択する `Player` 実装。上記ヘルパーの内部で使われる |

## コマンドライン（jpoke CLI）

`src/jpoke/cli.py`。`jpoke` コマンド（または `python -m jpoke`）として、スクリプトを書かずに
公開APIの計算を呼び出せる。全サブコマンドが `--json` に対応する。名前はひらがな⇔カタカナの
表記揺れを吸収し、見つからない場合は近い候補を表示して終了コード2で終わる。

| サブコマンド | 概要 |
|---|---|
| `jpoke damage 攻撃側 防御側 技...` | `Battle.calc_damages()` / `calc_lethal()` によるダメージ幅・割合・確定数（乱数n発の確率） |
| `jpoke info 名前` | ポケモンの種族値・特性・実数値（`--nature`/`--evs`/`--ivs`/`--level`）、または技の性能 |
| `jpoke type 攻撃 防御 [防御2]` / `jpoke type --def 防御 [防御2]` | `get_type_effectiveness()` による静的な相性倍率／弱点・耐性一覧 |

`damage` の主なオプション（`--atk-*` は攻撃側、`--def-*` は防御側）:

| オプション | 概要 |
|---|---|
| `--atk-nature` / `--atk-ability` / `--atk-item` / `--atk-level` | 性格・特性（既定は図鑑の先頭、`なし` で無効）・持ち物・レベル |
| `--atk-evs A32S32` / `--atk-ivs S0` | 努力値（Champions形式0〜32）・個体値。`atk=32,spe=32` 形式も可 |
| `--atk-rank A+2` | ランク（指定した能力は絶対値で上書き） |
| `--atk-tera タイプ` / `--atk-ailment やけど` | テラスタル・状態異常 |
| `--def-hp 50` | 防御側の残りHP割合（%） |
| `--weather` / `--terrain` / `--def-side` / `--global-field` | 天候・フィールド・防御側の場の状態（リフレクター等）・全体の場 |
| `--critical` / `--hits N` / `--max-attack N` / `--rolls` | 急所・連続技のヒット数（既定は最大回数）・確定数を調べる最大回数（既定4）・乱数16通りの表示 |

両者は実際に場に出た状態で計算するため、**いかく・天候を起こす特性などの登場時効果は自動で
反映される**（いかくを無視したい場合は `--atk-rank A+0` で上書きする）。

```bash
jpoke damage ガブリアス ギャラドス げきりん --atk-nature いじっぱり --atk-evs A32 --rolls
jpoke damage ガブリアス カイリュー ドラゴンクロー --def-hp 50 --def-side リフレクター --json
```

## 関連リンク

- [README.md](https://github.com/tmwork1/jpoke/blob/main/README.md) — クイックスタート・
  アーキテクチャ概要・対象範囲の定義
- [examples/](https://github.com/tmwork1/jpoke/blob/main/examples/README.md) — 導入・AI開発・
  ダメージ計算ツール開発・戦術研究のユースケース別サンプルスクリプト
- `tests/CLAUDE.md` — clone前提のテストヘルパー（`start_battle` / `run_move` 等）の使い方
