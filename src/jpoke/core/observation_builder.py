from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from jpoke.core import Battle, Player
    from jpoke.model import Pokemon
    from jpoke.types import AbilityName, ItemName, MoveName, Nature, Stat


from jpoke.enums import Command
from jpoke.model.ability import Ability
from jpoke.model.item import Item
from jpoke.model.move import Move


OBSERVED_MOVE_INDEXES: dict[Pokemon, dict[int, int]] = {}  # 技のインデックス変更を記録する辞書. dict[Pokemon, dict[old_index, new_index]]
ESTIMATED_MOVE_INDEXES: dict[Pokemon, list[int]] = {}  # 推定で補った技の（観測後の）インデックス


@dataclass(frozen=True)
class ObservationEstimate:
    """観測で隠す相手ポケモン1体の情報の代わりに入れる推定値（推定型）。

    `Battle.set_observation_estimates()` で観測者ごとに登録すると、
    `build_observation()` が相手の未公開情報を既定値（性格まじめ・努力値0・
    特性/持ち物なし・未公開の技なし）ではなく、この推定値で埋める。
    公開済みの情報（判明した特性・持ち物・技）は上書きしない。

    Attributes:
        nature: 性格。None なら「まじめ」
        evs: Champions形式の努力値（各値0〜32）。`list[int]`（6要素）か、
            指定ステータスのみの `dict[Stat, int]`（未指定は0）。None なら全て0
        item: 未公開の持ち物の推定。None なら持ち物なし扱い
        ability: 未公開の特性の推定。None なら特性なし扱い
        moves: 技の推定。公開済みの技の後ろに、未登録の技を4つまで補う。
            補った技は観測の最上位の相手候補手に技コマンド（MOVE_x のみ。
            メガシンカ・テラスタル付きは含まない）として加わる
            （相手が技を選べる局面のみ）
        selected: True なら、未登場（revealed でない）個体でも観測の相手の選出に
            含める（選出数 `n_selected` まで、公開済みの選出の後ろに足す）。
            公開済みの相手が全員倒れても、未登場の控えが残っている前提で
            探索させたい場合に使う。控えに交代するコマンドも相手の候補手に
            加わる（相手が交代を選べる局面のみ）
    """
    nature: Nature | None = None
    evs: list[int] | dict[Stat, int] | None = None
    item: ItemName | None = None
    ability: AbilityName | None = None
    moves: tuple[MoveName, ...] | list[MoveName] | None = None
    selected: bool = False


def build(battle: Battle, observer: Player, copy_logs: bool = True) -> Battle:
    """Battle インスタンスから Observation インスタンスを構築する。

    Args:
        battle: Battle インスタンス
        observer: 観測対象のプレイヤー
        copy_logs: Falseの場合、event_logger/command_log（対戦開始からの
            全履歴）をdeepcopyせず、複製先に空の新規ログを持たせる
            （複製元のログは変更されない）。全履歴のdeepcopyはターン数に
            比例してコストが増えるため、ログを参照しない用途で使うと
            コピー負荷を削減できる。既定はTrueで、従来通り履歴を
            引き継いだ複製を作る（Battle.copy()のdocstring参照）。

    Returns:
        Observation インスタンス

    Warning:
        本関数はモジュールグローバルな辞書 OBSERVED_MOVE_INDEXES を
        呼び出しのたびに再代入・書き込み・読み出しする実装であり、
        スレッドセーフではない。自己対戦データ収集などで並列化する場合は
        ProcessPoolExecutor 等のプロセス並列を使うこと。
        ThreadPoolExecutor 等で複数スレッドから同時に build() を呼び出すと、
        インデックス対応表が競合して壊れる可能性がある。

    Note:
        複製は Battle._clone() が行い、複製元のログ・乱数を一時的に
        差し替えることはしない（copy_logs=False でも複製元は読み取りのみ）。
    """
    assert not battle.from_observation, "観測から観測は作れない（from_observation の盤面では build を呼ばない）"
    opponent = battle.opponent(observer)

    # 相手席に置く代役を取得する（実戦 Battle 側にキャッシュ。deepcopy 前に登録して
    # コピー側の _opponent_stubs にも同じ代役が入るようにする）
    seat = battle.index_of(observer)
    stub = battle._opponent_stubs.get(seat)
    if stub is None:
        stub = observer.make_opponent_stub()
        # 名前は公開情報なので、観測の表示・ログ用に本物の相手の名前を引き継ぐ
        stub.username = opponent.username
        battle._opponent_stubs[seat] = stub

    # Battle インスタンスをコピーして、相手プレイヤーの情報を隠蔽する。
    # ゲーム進行用の random は複製して独立させる（本体と共有すると、方策が
    # choose_command() 内で sim.random を直接触った場合に、本来は技実行後（ダメージ
    # ロール・命中判定・急所判定等）に消費されるはずの乱数列を行動選択時点で先取り
    # 消費できてしまい、「これから打つ技が急所に当たるか」を打つ前に知った上で行動を
    # 選べるチート的先読みが可能になる。そのため行動選択専用の decision_random だけを
    # 本体と同一のオブジェクト参照で共有する（share_decision_random=True。複製しても
    # 直後に本体の参照へ差し替えるだけなので、複製自体を省く）。
    # 観測用コピーは choose_command()/choose_selection() に渡され、RandomPlayer 等は
    # sim.decision_random（＝battle.decision_random）を消費して選択する。これを
    # 複製のまま独立させると、技を使わず交代のみが選ばれ続けるターンでは本体の
    # battle.decision_random が一切進まず、次のターンも同じ乱数状態から観測用コピーが
    # 作られて同じ選択を繰り返す無限ループに陥る
    # （交代コマンドのみ選ばれ続け技が二度と使われない不具合の原因だった）。
    # copy_logs=False のときは複製先に空のログを持たせる（複製元は変更しない）。
    new = battle._clone(copy_logs=copy_logs, share_decision_random=True)
    new.observer_index = seat
    new._use_command_snapshot = True
    _mask(new, 1 - seat, battle._observation_estimates.get(seat))
    _replace_player(new, opponent, stub)
    new.from_observation = True
    return new


def _replace_player(battle: Battle, old: Player, new_player: Player) -> None:
    """観測内の本物の相手 Player を代役に差し替える。

    席 index 化により、Battle 内部は Player ではなく席 index で状態を持つため、
    付け替えは席の対応表（`players` と `_player_states_map`）だけでよい。

    Args:
        battle: 付け替え対象の観測コピー
        old: 本物の相手 Player
        new_player: 代役 Player
    """
    battle.players = tuple(new_player if p is old else p for p in battle.players)
    battle._player_states_map = dict(zip(battle.players, battle._player_states))


def _mask(battle: Battle, seat: int, estimates: dict[int, ObservationEstimate] | None = None):
    """PlayerState インスタンスの情報を隠蔽する。

    Args:
        battle: Battle インスタンス
        seat: 隠蔽対象の席 index
        estimates: 隠す情報の代わりに入れる推定値（team の index -> 推定値）。
            `Battle.set_observation_estimates()` で登録したもの
    """
    global OBSERVED_MOVE_INDEXES, ESTIMATED_MOVE_INDEXES
    OBSERVED_MOVE_INDEXES = {}
    ESTIMATED_MOVE_INDEXES = {}
    estimates = estimates or {}

    state = battle.state(seat)

    # 場に出ているポケモンを特定する（交代前など active_index が未設定の局面もあるため
    # battle.actives/get_active は使わない。両者とも未設定なら例外を送出する仕様のため）。
    active_mon = state.team[state.active_index] if state.active_index is not None else None

    # チームのポケモンの情報を隠蔽する
    for i, mon in enumerate(state.team):
        _mask_pokemon(battle, mon, mon is active_mon, estimates.get(i))

    # 選出されているポケモンのインデックスを、公開されているポケモンのみに更新する
    selected = [i for i in state.selected_indexes if state.team[i].revealed]
    # 推定で選出に含める未登場の個体を、選出数まで後ろに足す
    for i, est in sorted(estimates.items()):
        if len(selected) >= battle.n_selected:
            break
        if est.selected and i not in selected and not state.team[i].revealed:
            selected.append(i)
    state.selected_indexes = selected

    if battle.phase == "selection":
        return

    _mask_command(battle, seat)
    return


def _mask_pokemon(battle: Battle,
                  mon: Pokemon,
                  is_active: bool,
                  estimate: ObservationEstimate | None = None) -> Pokemon:
    """Pokemon インスタンスの情報を隠蔽する。

    Args:
        battle: Battle インスタンス（特性・アイテムのハンドラ登録の同期に使う）
        mon: Pokemon インスタンス
        is_active: mon が現在場に出ているかどうか
        estimate: 隠す情報の代わりに入れる推定値。None なら既定値で隠す
    """
    # ステータス情報を隠蔽する
    # 相手に見えるのはHP割合（HPバー）であって絶対量ではないため、
    # マスキングによる最大HP変化でHP割合が歪まないよう keep_ratio で揃える。
    # 性格（無補正）と努力値をまとめて設定し、能力値の再計算は set_evs の1回で済ませる
    # （性格は HP に影響しないため、set_nature で個別に再計算した場合と結果は同じ）
    mon._nature = "まじめ"
    if estimate is not None and estimate.nature:
        mon._nature = estimate.nature
    evs = estimate.evs if estimate is not None else None
    if isinstance(evs, list):
        mon.set_evs(list(evs), hp_policy="keep_ratio")
    else:
        mon.set_evs([0] * 6, hp_policy="keep_ratio")
        if evs:
            # dict 指定は未指定のステータスを0のまま、指定分だけ上書きする
            mon.set_evs(dict(evs), hp_policy="keep_ratio")

    # テラスタイプをベースタイプに上書きして隠蔽する（open sheet 制では公開情報）
    if not mon.is_terastallized and not battle.option.open_sheet:
        mon.tera_type = mon.base_types[0]

    # 特性の情報を隠蔽する
    _mask_ability(battle, mon, is_active, estimate.ability if estimate else None)

    # アイテムの情報を隠蔽する
    _mask_item(battle, mon, is_active, estimate.item if estimate else None)

    # 技の情報を隠蔽する
    _mask_move(mon, estimate.moves if estimate else None)

    return mon


def _mask_ability(battle: Battle, mon: Pokemon, is_active: bool,
                  estimated: AbilityName | None = None):
    """特性情報を隠蔽する。

    Args:
        battle: Battle インスタンス（特性ハンドラ登録の同期に使う）
        mon: Pokemon インスタンス
        is_active: mon が現在場に出ているかどうか
        estimated: 未公開の特性の代わりに入れる推定の特性名（None なら特性なし）

    Note:
        mon が場に出ている場合、既に mon.ability の特性ハンドラが
        EventManager に登録されている。ここで mon.ability を新しい
        （無特性の）インスタンスに差し替えるだけだと、EventManager 側の
        登録は古い特性のハンドラを参照したまま残ってしまい、後で交代処理が
        mon.ability.unregister_handlers() を呼んでも（差し替え後の無特性
        インスタンスにはハンドラが無いため）何も解除されず、退場済みの
        ポケモンの特性ハンドラが発火し続けるバグになる
        （例: ものひろいのターン終了時ハンドラが交代後も残り続け、
        battle.foe() が「場に出ていない」で例外を送出する）。
        差し替え前に登録済みハンドラを解除し、差し替え後の（無特性の
        ＝ハンドラを持たない）インスタンスで登録し直すことで、
        EventManager の登録内容と mon.ability を一致させる。
    """
    if len(mon.data.abilities) <= 1:
        return

    # 本来の特性（交代で戻る特性）も隠蔽する。現在の特性が本来の特性のまま公開済みの
    # 場合だけ公開情報とみなす。特性が書き換わっている場合は本来の特性の公開状況を
    # 追跡できないため、安全側に倒して隠蔽する。ここを隠さないと、観測側の
    # シミュレーションで退場させたときに reset_on_switch_out() が本来の特性を復元してしまう。
    if not (
        mon.ability.base_name == mon.base_ability
        and mon.ability.revealed
    ):
        mon.base_ability = estimated or ""

    if not mon.ability.revealed:
        if is_active:
            mon.ability.unregister_handlers(battle.events, mon)
        activated, count = mon.ability.activated_since_switch_in, mon.ability.count
        mon.ability = Ability(estimated) if estimated else Ability()
        # 発動すれば公開されるため、未公開で使用済み・カウントありなのは set_ability_activated /
        # set_ability_count で設定した場合だけ。隠す情報ではないので引き継ぐ
        mon.ability.activated_since_switch_in = activated
        mon.ability.count = count
        # 推定値・空プレースホルダとも「未公開」を表す（GameEffect の既定は revealed=True）
        mon.ability.revealed = False
        if is_active:
            mon.ability.register_handlers(battle.events, mon)


def _mask_item(battle: Battle, mon: Pokemon, is_active: bool,
               estimated: ItemName | None = None):
    """アイテム情報を隠蔽する。

    Args:
        battle: Battle インスタンス（アイテムハンドラ登録の同期に使う）
        mon: Pokemon インスタンス
        is_active: mon が現在場に出ているかどうか
        estimated: 未公開の持ち物の代わりに入れる推定の持ち物名（None なら持ち物なし）

    Note:
        _mask_ability と同様の理由で、mon が場に出ている場合は
        差し替え前後で EventManager の登録を同期させる必要がある。
    """
    if not mon.item.revealed:
        if is_active:
            mon.item.unregister_handlers(battle.events, mon)
        mon.item = Item(estimated) if estimated else Item()
        # 推定値・空プレースホルダとも「未公開」を表す（GameEffect の既定は revealed=True）
        mon.item.revealed = False
        if is_active:
            mon.item.register_handlers(battle.events, mon)


def _mask_move(mon: Pokemon, estimated: tuple[MoveName, ...] | list[MoveName] | None = None):
    """技情報を隠蔽する。

    Args:
        mon: Pokemon インスタンス
        estimated: 公開済みの技の後ろに補う推定の技名（4つまで。重複は無視）

    Note:
        技のリストを作り直すため、そのままだとインデックス情報が壊れてコマンドとの対応関係が壊れてしまう。
        そこで NEW_MOVE_IDNEXES に新旧インデックスを記録しておき、コマンドを隠蔽する際に利用する。
    """
    global OBSERVED_MOVE_INDEXES
    OBSERVED_MOVE_INDEXES[mon] = {}

    new_moves = []
    for i, move in enumerate(mon.moves):
        if move.revealed:
            new_moves.append(move)
            new_index = len(new_moves) - 1
            OBSERVED_MOVE_INDEXES[mon][i] = new_index

    # 推定の技を補う（未公開扱い）。インデックスは _mask_command が候補手に使う
    ESTIMATED_MOVE_INDEXES[mon] = []
    names = {move.name for move in new_moves}
    for name in estimated or ():
        if len(new_moves) >= 4:
            break
        if name in names:
            continue
        move = Move(name)
        move.revealed = False
        new_moves.append(move)
        names.add(name)
        ESTIMATED_MOVE_INDEXES[mon].append(len(new_moves) - 1)

    mon.moves = new_moves

    # へんしん中は変身前の技リストが別に保持され、退場時に復元される。
    # こちらにも未公開の技が残らないよう、公開済みの技だけに絞る。
    if mon.pre_transform_moves is not None:
        mon.pre_transform_moves = [
            move for move in mon.pre_transform_moves if move.revealed
        ]


def _mask_command(battle: Battle, seat: int):
    state = battle.state(seat)
    active = state.active

    # 予約済みコマンドをクリアする
    state.clear_reserved_commands()

    # 予約が必要なコマンドの種類を記録する
    state.required_command_type = None
    if battle.phase == "action":
        state.required_command_type = "any"
    elif battle.phase == "switch":
        # 後攻でかつ生存している場合は技コマンドの予約が必要
        if (
            battle.query.is_second_actor_at(seat)
            and active.alive
        ):
            state.required_command_type = "move"

    observed_move_indexes = OBSERVED_MOVE_INDEXES[active]

    # last_available_commandsを隠蔽する。これは観測盤面における合法手として扱われる。
    commands = []
    for cmd in state.last_available_commands:
        idx = cmd.index
        # 交代コマンドは、控えのポケモンが公開されている場合のみ利用可能とする
        if cmd.is_switch:
            mon = state.team[idx]
            if mon.revealed:
                commands.append(cmd)
            continue

        # 技コマンドは、技が公開されている場合のみ利用可能とする
        if not active.moves:
            continue

        if idx in observed_move_indexes:
            observed_index = observed_move_indexes[idx]
            new_cmd = cmd.change_index(observed_index)
            commands.append(new_cmd)

    # 推定で補った技・選出の候補手を加える。本来の合法手に通常の技コマンドが
    # あるとき（技を選べる局面）だけ技を、交代コマンドがあるとき（交代できる
    # 局面）だけ推定選出の控えへの交代を加える
    original = state.last_available_commands
    if any(cmd.is_regular_move for cmd in original):
        for k in ESTIMATED_MOVE_INDEXES.get(active, ()):
            cmd = Command.MOVE_0.change_index(k)
            if cmd not in commands:
                commands.append(cmd)
    if any(cmd.is_switch for cmd in original):
        for i in state.selected_indexes:
            mon = state.team[i]
            if mon is active or mon.revealed or not mon.alive:
                continue
            cmd = Command.get_switch_command(i)
            if cmd not in commands:
                commands.append(cmd)

    # 公開状況だけでなく required_command_type でも絞り込む。ここを飛ばすと、
    # 木探索が相手の合法手を総当たりした際に「相手がまだ提出していないはずの
    # コマンド種別」が混入し、sim.step() の validate_command() に弾かれて
    # ValueError になる（例: switch フェーズで後攻の相手に対して SWITCH_x を渡してしまう）。
    required = state.required_command_type
    if required not in (None, "any"):
        commands = [cmd for cmd in commands if cmd.is_type(required)]

    state.last_available_commands = commands
