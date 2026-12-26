"""ポケモンバトルのメインロジックを管理するモジュール。

バトル全体の状態管理、ターン進行、イベント処理、ログ記録などを統括します。
プレイヤー、ポケモン、技、場の状態などを一元管理し、バトルの進行を制御します。
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Literal, cast
if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from .lethal import LethalHitResult, LethalMonitor

from dataclasses import dataclass
from contextlib import contextmanager
import json
import secrets
from random import Random
from copy import deepcopy

from jpoke.types import BattlePhase, Stat, StatChangeReason, GlobalFieldName, \
    HPChangeReason, AbilityDisabledReason, AbilityName, MoveName, CriticalMode, DamageRollMode, \
    AilmentName, WeatherName, TerrainName, VolatileName, SideFieldName, ItemName, ItemDisabledReason, Type
from jpoke.enums import Event, Command, LogCode
from jpoke.exceptions import InvalidCommandError, InvalidPhaseError
from jpoke.utils import fast_copy
from jpoke.data.move import MOVES
from jpoke.data.type_chart import TYPES
from jpoke.utils.constants import STATS, STAT_RANK_MAX, STAT_RANK_MIN

from jpoke.model.pokemon import Pokemon
from jpoke.model.move import Move
from jpoke.model.ability import Ability
from jpoke.model.field import Field

from .player_state import PlayerState
from .branch_copier import BranchCopier
from .event_manager import EventManager
from .context import AttackContext, EventContext
from .player import Player
from .event_logger import EventLogger
from .log_payload import Payload
from .replay import RecordedCommand, BattleReplayData
from .damage import DamageCalculator
from .field_manager import WeatherManager, TerrainManager, GlobalFieldManager, SideFieldManager
from .move_executor import MoveExecutor
from .switch_manager import SwitchManager
from .turn_controller import TurnController
from .speed_calculator import SpeedCalculator
from .item_manager import ItemManager
from .command_manager import CommandManager
from .ability_manager import AbilityManager
from .ailment_manager import AilmentManager
from .volatile_manager import VolatileManager
from .status_manager import StatusManager
from .query import PokemonQuery
from . import lethal, observation_builder


@dataclass
class TestOption:
    """テスト用オプション設定クラス。

    Attributes:
        accuracy: 命中率の固定値（Noneの場合は通常計算）
        trigger_ailment: 状態異常の確率的発動の固定値（Noneの場合は通常の乱数判定）
            例: True = 必ず発動, False = 必ず発動しない
        trigger_volatile: 変動状態の確率的発動の固定値（Noneの場合は通常の乱数判定）
            例: True = 必ず発動, False = 必ず発動しない
        secondary_chance: 追加効果確率の固定値（Noneの場合は通常計算）
            例: 1.0 = 必ず発動, 0.0 = 必ず発動しない
    """
    accuracy: int | None = None
    trigger_ailment: bool | None = None
    trigger_volatile: bool | None = None
    secondary_chance: float | None = None

    def __deepcopy__(self, memo: dict):
        # 全フィールドがスカラー値のため、汎用 deepcopy（__reduce_ex__ 経由の再構築）を
        # 通さずに複製する（盤面の複製のたびに呼ばれるため）
        new = self.__class__.__new__(self.__class__)
        memo[id(self)] = new
        return fast_copy(self, new)


@dataclass
class BattleOption:
    """対戦全体のルールオプション設定クラス。

    Attributes:
        mega_evolution: メガシンカを許可するか
        terastal: テラスタルを許可するか
        critical_mode: 急所判定モード（"normal" / "always"）
        damage_roll: ダメージ乱数モード（"normal" / "average" / "max" / "min"）
        accuracy_fix_threshold: この値以上の命中率を100%固定にする（Noneなら無効）
        effect_chance_threshold: この値未満の追加効果確率を0%（発生しない）にする（Noneなら無効）
        double_battle: ダブルバトル向けのダメージ計算補正
            （複数対象になり得る技のダメージ0.75倍・壁の軽減率2/3倍）を有効にするか
        open_sheet: open sheet 制にするか。Trueなら選出段階から相手チーム全員の
            特性・持ち物・技（全て）・テラスタイプを観測で見えるようにする
            （性格・努力値・選出は従来どおり隠す）
    """
    mega_evolution: bool = True
    terastal: bool = True
    critical_mode: CriticalMode = "normal"
    damage_roll: DamageRollMode = "normal"
    accuracy_fix_threshold: int | None = None
    effect_chance_threshold: float | None = None
    double_battle: bool = False
    open_sheet: bool = False

    def __deepcopy__(self, memo: dict):
        # 全フィールドがスカラー値のため、汎用 deepcopy（__reduce_ex__ 経由の再構築）を
        # 通さずに複製する（盤面の複製のたびに呼ばれるため）
        new = self.__class__.__new__(self.__class__)
        memo[id(self)] = new
        return fast_copy(self, new)


class Battle:
    """ポケモンバトルの状態と処理を管理するメインクラス。

    バトル全体の状態、ターン管理、イベントシステム、ログ記録、
    各種マネージャークラスを統括します。

    API 方針:
        外部からの利用（テスト・bot・探索コード）は Battle の公開メソッドを入口とする。
        マネージャーの直接呼び出し（battle.move_executor.run_move() 等）は
        jpoke 内部実装（core/ handlers/）に限る。
        run_move や modify_stats などの委譲メソッドはこの方針のための公式 API である。

    Attributes:
        players: 参加プレイヤーのタプル（通常2人）
        seed: 乱数シード値
        turn: 現在のターン数
        winner: 勝者のPlayerインスタンス（勝負がついていない場合はNone）
        events: イベント管理システム
        logger: バトルログ記録システム
        random: ゲーム進行用の乱数生成器（ダメージロール・命中判定・急所判定など）
        decision_random: 行動選択（choose_command）専用の乱数生成器。observation_builder.build()
            の観測用コピーはこちらだけを本体と共有するため、方策がこれを消費しても
            ゲーム進行用の乱数系列（random）を先取りすることはない
        damage_calculator: ダメージ計算機
        move_executor: 技実行管理
        switch_manager: 交代管理
        turn_controller: ターン進行制御
        speed_calculator: 素早さ計算機
        weather_manager: 天候管理
        terrain_manager: 地形管理
        global_manager: グローバル場の状態管理
        side_managers: 各プレイヤー側の場の状態管理
        option: 対戦全体のルールオプション設定
        test_option: テスト用オプション設定
    """

    def __init__(self,
                 *players: Player,
                 n_selected: int | None = None,
                 seed: int | None = None,
                 mega_evolution: bool = True,
                 terastal: bool = True,
                 critical_mode: CriticalMode = "normal",
                 damage_roll: DamageRollMode = "normal",
                 accuracy_fix_threshold: int | None = None,
                 effect_chance_threshold: float | None = None,
                 double_battle: bool = False,
                 open_sheet: bool = False) -> None:
        """Battleインスタンスを初期化する。

        Args:
            players: 参加プレイヤー（可変長引数、通常2人）。`Battle(player1, player2)` のように
                個別の位置引数で渡す（`Battle((player1, player2))` のようなタプル渡しは不可）
            n_selected: 選出可能なポケモンの数（Noneの場合は `min(3, 各プレイヤーの手持ち数)`
                を自動設定する。手持ち数がプレイヤー間で異なる場合も両者に同じ値が
                適用されるため、片方の手持ちが少ないと両者とも選出数が絞られる点に注意）
            seed: 乱数シード値（Noneの場合はOSの乱数源から高エントロピーな値を生成する。
                同一プロセス内で短時間に複数の `Battle` を作る場合でも衝突しない）
            mega_evolution: メガシンカを許可するか（デフォルトTrue）
            terastal: テラスタルを許可するか（デフォルトTrue）
            critical_mode: 急所判定モード（"normal" / "always"、デフォルト"normal"）
            damage_roll: ダメージ乱数モード（"normal" / "average" / "max" / "min"、デフォルト"normal"）
            accuracy_fix_threshold: この値以上の命中率を100%固定にする（Noneなら無効）
            effect_chance_threshold: この値未満の追加効果確率を0%にする（Noneなら無効）
            double_battle: ダブルバトル向けのダメージ計算補正
                （複数対象になり得る技のダメージ0.75倍・壁の軽減率2/3倍）を有効にするか（デフォルトFalse）
            open_sheet: open sheet 制にするか（デフォルトFalse）。Trueなら選出段階から
                相手チーム全員の特性・持ち物・技・テラスタイプが観測で見える
                （性格・努力値・選出は隠れたまま）
        """

        self.players: tuple[Player, ...] = players
        self.n_selected: int = (
            n_selected if n_selected is not None
            else min(3, min(len(ply.team) for ply in players))
        )
        self.seed: int = seed if seed is not None else secrets.randbits(32)

        self.random = Random(self.seed)
        # 行動選択（choose_command）専用の乱数生成器。ゲーム進行用の self.random とは
        # 完全に独立させる。observation_builder.build() の観測用コピーはこちらだけを
        # 本体と同一参照で共有するため、方策がこれを消費してもダメージロール・命中判定・
        # 急所判定など未来の乱数を先取りしてしまうことがない。同じ seed なら毎回同じ
        # 初期状態になるよう seed から決定的に派生させる。
        # 文字列を含む hash((seed, "decision")) は str の hash が PYTHONHASHSEED に
        # よりプロセスごとにランダム化されるため使わない（int のみの算術式なら
        # プロセスを跨いで再現する）。self.random の種（seed そのもの）とは値が
        # 一致しないよう、0でない定数を mod 2**32 で加算して派生させる
        # （加算対象の定数が非ゼロである限り mod 2**32 上で不動点を持たない
        # 全単射になるため、あらゆる seed で self.random と衝突しないことが
        # 保証される。定数はハッシュ関数の撹拌によく使われる黄金比由来の値
        # 0x9E3779B9（2^32 / 黄金比の整数近似、Boost hash_combine 等で使われる
        # 定数）を採用した）。
        self.decision_random = Random((self.seed + 0x9E3779B9) & 0xFFFFFFFF)

        self.copy_depth: int = 0
        self._reseed_count: int = 0
        # 観測者の席 index（None は全知）。公開名 `observer` は互換プロパティ。
        self.observer_index: int | None = None
        # 観測由来の盤面（build_observation の結果とその copy の子孫）かどうか。
        # copy() でも引き継がれる。
        self.from_observation: bool = False
        # 相手席の `available_commands` を観測時点のスナップショット
        # （`last_available_commands`）で返すかどうか。観測の構築時に True にし、
        # 盤面が進む `step()` が入力コマンドの検証を終えた時点で False に落とす
        # （盤面が進んだ後のスナップショットは古く、ライブ計算が正しいため）。
        # 視点（`observer_index`）とは独立で、copy() でも通常の属性として引き継がれる。
        self._use_command_snapshot: bool = False
        # 観測者の席 index -> 相手席に置く代役 Player のキャッシュ（実戦 Battle 上でのみ追加する）。
        # fast_copy で dict は浅く複製され、値の Player は共有される。
        self._opponent_stubs: dict[int, Player] = {}
        # 観測者の席 index -> {相手 team の index: 推定値}（`set_observation_estimates` 参照）。
        # fast_copy で dict は複製され、値の ObservationEstimate（不変）は共有される。
        self._observation_estimates: dict[int, dict[int, observation_builder.ObservationEstimate]] = {}

        # 瀕死交代・緊急交代（ききかいひ・だっしゅつパック）など、そのターンの
        # Event.ON_TURN_END が既に発火した後に発生する交代処理の間だけTrueにする
        # フラグ（`late_field_activation_context()` 参照）。この区間中に新規発動した
        # 天候・地形・グローバルフィールド・サイドフィールドは、そのターンの
        # カウントダウン機会を逃しているため、`FieldManager` 側でこのフラグを見て
        # 即座に1回分のカウントダウンを補填する。
        self.late_field_activation: bool = False

        self.turn: int = -1
        self.phase: BattlePhase = ""
        # 勝者の席 index（未決着は None）。公開名 `winner` は互換プロパティ。
        self.winner_index: int | None = None
        self.last_used_move_name: MoveName | Literal[""] = ""
        self.round_used_turn: int | None = None  # りんしょう: 直近に使われたターン番号
        self.echoed_voice_power: int = 40  # エコーボイス: 現在の威力段階
        self.echoed_voice_last_turn: int | None = None  # エコーボイス: 直近に成立したターン番号
        self.fusion_bolt_used_turn: int | None = None  # クロスサンダー: 直近に命中したターン番号（クロスフレイムとの威力2倍判定用）
        self.fusion_flare_used_turn: int | None = None  # クロスフレイム: 直近に命中したターン番号（クロスサンダーとの威力2倍判定用）

        self._player_states: list[PlayerState] = [PlayerState(ply) for ply in players]
        self._validate_players(players)
        self._player_states_map: dict[Player, PlayerState] = dict(zip(players, self._player_states))

        # リプレイ再現用の対戦開始前チームスナップショット（PlayerState 構築直後、
        # 対戦の影響を一切受けていない状態で取得する）
        # 不変な JSON 文字列で持ち、盤面の複製では複製せずに共有する
        # （build_replay_data() が呼ばれるたびに新しい辞書のリストへ戻す）
        self._team_snapshot: tuple[str, ...] = tuple(
            json.dumps([mon.to_dict() for mon in state.team], ensure_ascii=False)
            for state in self._player_states
        )
        self.command_log: list[RecordedCommand] = []

        self.events = EventManager(self)
        self.event_logger = EventLogger()
        self.turn_controller: TurnController = TurnController(self)
        self.speed_calculator: SpeedCalculator = SpeedCalculator(self)
        self.switch_manager: SwitchManager = SwitchManager(self)
        self.move_executor: MoveExecutor = MoveExecutor(self)
        self.damage_calculator: DamageCalculator = DamageCalculator(self)
        self.ailment_manager: AilmentManager = AilmentManager(self)
        self.volatile_manager: VolatileManager = VolatileManager(self)
        self.query: PokemonQuery = PokemonQuery(self)
        self.status_manager: StatusManager = StatusManager(self)
        self.command_manager: CommandManager = CommandManager(self)
        self.ability_manager: AbilityManager = AbilityManager(self)
        self.item_manager: ItemManager = ItemManager(self)
        self.weather_manager: WeatherManager = WeatherManager(self)
        self.terrain_manager: TerrainManager = TerrainManager(self)
        self.global_manager: GlobalFieldManager = GlobalFieldManager(self)
        self.side_managers: list[SideFieldManager] = [
            SideFieldManager(self, i) for i in range(len(self.players))
        ]

        self.option: BattleOption = BattleOption(
            mega_evolution=mega_evolution,
            terastal=terastal,
            critical_mode=critical_mode,
            damage_roll=damage_roll,
            accuracy_fix_threshold=accuracy_fix_threshold,
            effect_chance_threshold=effect_chance_threshold,
            double_battle=double_battle,
            open_sheet=open_sheet,
        )
        self.test_option: TestOption = TestOption()

        if open_sheet:
            for state in self._player_states:
                state.reveal_sheet()

    @staticmethod
    def _validate_players(players: tuple[Player, ...]) -> None:
        """`_player_states_map` を dict のキーとして構築する前に Player の妥当性を検証する。

        jpoke のエンジン全体は Player の同一性（identity）ベース比較を前提にしている
        （`players` 内の検索等が `__eq__` に依存する）。以下の2点を満たさない
        Player を渡すと、Battle 内部の dict がキーとして正しく機能しなくなるため、
        分かりやすいメッセージ付きの TypeError を早期に送出する。

        1. 各 Player が hashable であること。`@dataclass` で Player を継承したサブクラスは
           `eq=False` を指定しない限り `__hash__` が None になり、dict のキーに使えない。
        2. players 同士が `==` で等しくならないこと（同一性ベースの `__eq__` を保つこと）。
           値ベースの `__eq__` を持つ Player は、たとえ hashable であっても等値な2人が
           渡されると `dict(zip(...))` が1エントリに潰れて静かに壊れる。

        Notes:
            衝突チェックに `set(players)` を使わないこと。unhashable な Player が
            含まれる場合に `set()` 自体が TypeError を送出してしまい、検証1の
            分かりやすいメッセージを出す前に落ちてしまう。そのため検証1（hash）を
            先に行い、そのあと総当たりの `==` 比較で検証2を行う。

        Args:
            players: Battle に渡された Player インスタンスのタプル

        Raises:
            TypeError: Player が hashable でない場合、または players 同士が
                値ベースの `__eq__` により等しくなってしまう場合
        """
        for ply in players:
            try:
                hash(ply)
            except TypeError:
                raise TypeError(
                    f"Player はハッシュ可能である必要があります"
                    f"（Battle が内部で dict のキーに使うため）: username={ply.username!r}。"
                    f"@dataclass で Player を継承する場合は @dataclass(eq=False) を"
                    f"指定するか、__hash__ を明示的に定義してください。"
                ) from None

        for i, ply_a in enumerate(players):
            for ply_b in players[i + 1:]:
                if ply_a == ply_b:
                    raise TypeError(
                        "Battle に渡す Player は互いに区別可能（同一性ベースの __eq__）で"
                        "ある必要があります。値ベースの __eq__ を定義した Player は"
                        "使用できません。"
                    )

    # update_reference を持たないが deepcopy が必要な可変状態。
    # マネージャー類は _deepcopy_keys() が自動検出するため、ここに列挙するのは
    # 「マネージャーでない可変オブジェクト」のみ。
    _EXTRA_DEEPCOPY_KEYS: tuple[str, ...] = (
        "_player_states",
        "option",
        "test_option",
    )

    # 汎用 deepcopy を使わず _clone() が個別に複製する属性。
    # random/decision_random は Random の setstate による高速複製（省略も可）、
    # event_logger/command_log は要素が frozen のため浅い複製（copy_logs=False なら空）。
    _CLONE_KEYS: tuple[str, ...] = (
        "random",
        "decision_random",
        "event_logger",
        "command_log",
    )

    def _deepcopy_keys(self) -> list[str]:
        """deepcopy 対象の属性キーを列挙する。

        `update_reference` を持つ属性（マネージャー）とそのリストを自動検出するため、
        新しいマネージャーを追加してもここを更新する必要はない。
        """
        return self._copy_plan()[0]

    # (クラス, 属性名の並び, 属性値の型の並び) -> (deepcopy 対象キー, update_reference 対象キー,
    # list 属性のキー) のキャッシュ。盤面の複製のたびに全属性を hasattr で走査しない
    # ためのもの。属性名と型が完全に一致する場合だけ再利用する。list 属性は中身が
    # 変わりうるので、中身の判定は毎回行う
    _COPY_PLAN_CACHE: dict[tuple, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {}

    def _copy_plan(self) -> tuple[list[str], list[str]]:
        """複製で deepcopy する属性キーと、update_reference を呼ぶ属性キーを返す。"""
        d = self.__dict__
        cache_key = (type(self), tuple(d), tuple(map(type, d.values())))
        plan = Battle._COPY_PLAN_CACHE.get(cache_key)
        if plan is None:
            static_deep = list(self._EXTRA_DEEPCOPY_KEYS)
            static_ref = []
            list_keys = []
            for key, value in d.items():
                if hasattr(value, "update_reference"):
                    static_deep.append(key)
                    static_ref.append(key)
                elif isinstance(value, list):
                    list_keys.append(key)
            plan = (tuple(static_deep), tuple(static_ref), tuple(list_keys))
            Battle._COPY_PLAN_CACHE[cache_key] = plan
        deep = list(plan[0])
        ref = list(plan[1])
        for key in plan[2]:
            value = d[key]
            # マネージャーのリスト（side_managers）かどうかは先頭要素で判定する
            # （command_log のような長い履歴リストを毎回全走査しないため。
            # マネージャーとそれ以外が混在するリストは存在しない）
            if value and hasattr(value[0], "update_reference"):
                if all(hasattr(item, "update_reference") for item in value):
                    deep.append(key)
                ref.append(key)
        return deep, ref

    def __deepcopy__(self, memo: dict) -> Battle:
        """Battleインスタンスのディープコピーを作成する。

        Args:
            memo: コピー済みオブジェクトのメモ辞書

        Returns:
            Battle: コピーされたBattleインスタンス
        """
        return self._clone(memo=memo)

    @staticmethod
    def _clone_random(old: Random) -> Random:
        """乱数生成器を内部状態ごと高速に複製する。

        汎用 deepcopy（__reduce_ex__ 経由）より約10倍速い。
        gauss_next を含む全状態が getstate/setstate で引き継がれる。
        """
        cls = type(old)
        # Random() の生成は OS 乱数等による初期シードを伴い、直後の setstate で
        # 上書きされて無駄になる。Random そのものなら __new__ で生成して初期化を省く
        # （setstate が gauss_next を含む全状態を設定する）。独自 __init__ を持ちうる
        # サブクラスは従来どおりコンストラクタを通す
        new = cls.__new__(cls) if cls is Random else cls()
        new.setstate(old.getstate())
        return new

    def _clone(
        self,
        *,
        memo: dict | None = None,
        copy_logs: bool = True,
        reseed: bool = False,
        share_decision_random: bool = False,
    ) -> Battle:
        """Battleの複製の実体。__deepcopy__ / copy() / 観測の構築が共通で使う。

        スレッド非安全な一時差し替えを使わず、複製元を一切変更せずに
        ログ・乱数の扱いを切り替えるため、オプションは引数で渡す。

        Args:
            memo: deepcopy の memo（deepcopy 経由のときのみ）
            copy_logs: Falseなら複製先のログを空の新規ログにする
            reseed: Trueなら複製側の乱数生成器を派生シードで作り直す
                （複製直後に捨てられる複製元の乱数の複製を省く）
            share_decision_random: Trueなら decision_random を複製せず
                複製元と同一オブジェクトを共有する（観測の構築用）
        """
        cls = self.__class__
        new = cls.__new__(cls)
        if memo is None:
            memo = {}
        memo[id(self)] = new

        # memo は全属性で共有する（PlayerState で複製したポケモンを、EventManager の
        # 複製がハンドラ主体の付け替えに使う）。_player_states は events より先に定義
        # されているため、属性順の走査で先に複製される
        deep_keys, ref_keys = self._copy_plan()
        fast_copy(self, new, keys_to_deepcopy=deep_keys,
                  skip_keys=self._CLONE_KEYS, memo=memo)

        self._init_clone_runtime(new, copy_logs=copy_logs, reseed=reseed,
                                 share_decision_random=share_decision_random)

        # player_states のキャッシュを複製後の PlayerState で再構築する
        new._player_states_map = dict(zip(new.players, new._player_states))

        # ポケモンが持つ他ポケモンへの参照を複製後の個体に付け替える
        mon_map = {
            id(old_mon): new_mon
            for old_state, new_state in zip(self._player_states, new._player_states)
            for old_mon, new_mon in zip(old_state.team, new_state.team)
        }
        for state in new._player_states:
            for mon in state.team:
                for key, val in vars(mon).items():
                    if isinstance(val, Pokemon):
                        setattr(mon, key, mon_map.get(id(val), val))

        # 複製したBattleインスタンスへの参照を各マネージャークラスに更新
        new._update_reference(ref_keys)

        # 深さを更新
        new.copy_depth += 1

        # `late_field_activation` は `_run_end_phase()` の処理区間中だけTrueになる
        # 一時フラグ。区間の途中（`run_interrupt_switch` からの方策呼び出しに伴う
        # `build_observation()`/木探索用の内部シミュレーション等）でコピーが
        # 作られた場合、コピー先がTrueを引き継いだまま自身の `_run_end_phase()` に
        # 到達する前の別フェーズでフィールドを発動すると、コピー元の処理区間の
        # 都合で誤って補填tickされてしまう。コピー先は必ずFalseから開始させ、
        # 実際に自身の `_run_end_phase()` を通過するときに改めて正しく設定させる。
        new.late_field_activation = False

        # 技の途中で作った複製では、その技をここで終わらせる（複製先で続きは実行されない）
        new.move_executor.finish_suspended_moves()

        return new

    def _init_clone_runtime(
        self,
        new: Battle,
        *,
        copy_logs: bool,
        reseed: bool,
        share_decision_random: bool = False,
    ) -> None:
        """複製先のログ・乱数生成器（`_CLONE_KEYS`）とシードを設定する。

        `_clone()` と、作業用盤面を保存状態へ復元して使い回す `BranchCopier` の
        共通処理。複製元のログ・乱数は読み取りのみで、reseed=True のときだけ
        派生回数（`_reseed_count`）を1進める。

        Args:
            new: 設定先の盤面（複製元の他の属性は複製・復元済みであること）
            copy_logs: Falseなら複製先のログを空の新規ログにする
            reseed: Trueなら複製先の乱数生成器を派生シードで作り直す
            share_decision_random: Trueなら decision_random を複製元と共有する
        """
        if copy_logs:
            # EventLog / RecordedCommand は frozen のため要素は共有し、リストだけ複製する
            new.event_logger = deepcopy(self.event_logger)
            new.command_log = list(self.command_log)
        else:
            new.event_logger = EventLogger()
            new.command_log = []

        if reseed:
            # 複製先の派生回数は、複製元が派生回数を進める前の値を引き継ぐ
            new._reseed_count = self._reseed_count
            self._reseed_count += 1
            new.seed = hash((self.seed, self._reseed_count)) & 0xFFFFFFFF
            new.random = Random(new.seed)
            new.decision_random = Random((new.seed + 0x9E3779B9) & 0xFFFFFFFF)
        else:
            new.seed = self.seed
            new._reseed_count = self._reseed_count
            new.random = self._clone_random(self.random)
            new.decision_random = (
                self.decision_random if share_decision_random
                else self._clone_random(self.decision_random)
            )

    def branch_copier(self,
                      reseed: bool = False,
                      copy_logs: bool = True) -> BranchCopier:
        """`copy(reseed, copy_logs)` と同じ盤面を、作業用盤面1つの使い回しで繰り返し得る。

        木探索のように同じ親盤面から多数の分岐を作る用途向け。返り値の
        `BranchCopier.next()` は1回目だけ実際に複製して状態を保存し、2回目以降は
        その作業用盤面を保存状態へその場で書き戻してから乱数・ログを
        `copy()` と同じ規則で設定し直す（新しいオブジェクトを作らない）。
        各回の盤面・乱数系列・複製元の `_reseed_count` の進み方は、毎回
        `copy(reseed, copy_logs)` を呼んだ場合と同一になる。

        Args:
            reseed: `copy()` の同名引数と同じ
            copy_logs: `copy()` の同名引数と同じ

        Returns:
            BranchCopier: 分岐用の盤面を払い出すオブジェクト

        Warning:
            `next()` が返す盤面は毎回同一のオブジェクトで、次の `next()` で
            内容が巻き戻される。前の分岐の盤面（やその中のポケモン等）への
            参照を次の `next()` 以降まで保持してはならない。また、払い出しの
            合間に複製元（この Battle）の状態を変更してはならない
            （保存状態は1回目の複製時点のもののため）。
        """
        return BranchCopier(self, reseed=reseed, copy_logs=copy_logs)

    def _update_reference(self, keys: list[str] | None = None):
        """ディープコピー後のBattleインスタンスへの参照を各マネージャークラスに更新する。

        `update_reference` を持つ属性（マネージャー）とそのリスト要素を自動検出して呼び出す。
        EventManager はハンドラ主体の再解決に旧 Battle への参照を使うため、
        属性定義順（events が先頭）のまま処理される必要がある。

        Args:
            keys: 対象の属性キー（`_copy_plan()` の結果）。None ならここで求める
        """
        if keys is None:
            keys = self._copy_plan()[1]
        d = self.__dict__
        for key in keys:
            value = d[key]
            if isinstance(value, list):
                for item in value:
                    if hasattr(item, "update_reference"):
                        item.update_reference(self)
            else:
                value.update_reference(self)

    def copy(self,
             reseed: bool = False,
             copy_logs: bool = True) -> Battle:
        """Battleの複製を作成する。

        Args:
            reseed: Trueの場合、複製側の乱数生成器を派生シードで初期化する。
                木探索で複数の枝が同一の乱数系列を引いて相関するのを避けたいときに使う。
                派生シードは元のシードと派生回数から決定的に生成されるため、
                元の乱数系列は消費されず再現性も保たれる。
            copy_logs: Falseの場合、event_logger/command_log（対戦開始からの
                全履歴）をdeepcopyせず、複製先に空の新規ログを持たせる
                （複製元のログは変更されない。共有参照ではなく独立した新規の
                空ログなので、複製先が以降 sim.step() 等で書き込んでも複製元を
                汚染しない）。全履歴のdeepcopyはターン数に比例してコストが
                増えるため、木探索の内部シミュレーションのようにログを
                参照しない用途で使うとコピー負荷を削減できる。既定は
                Trueで、従来通り履歴を引き継いだ複製を作る。

        Note:
            観測（`build_observation()` の結果）を複製した場合、視点（`observer_index`）と
            スナップショット利用フラグも引き継がれる。そのため複製先の最初の `step()` の
            検証までは相手の合法手が観測時点のスナップショットで返り、`step()` で盤面が
            進んだ後はライブ計算になる（`step()` のdocstring参照）。

        Note:
            複製元のログ・乱数を一時的に差し替えることはしない（複製元は読み取りのみ）。
            event_logger/command_log は frozen な要素を共有する浅い複製で、
            複製先への追記は複製元に影響しない。reseed=Trueでは複製元の乱数の複製を
            省略する（複製直後に作り直されるため）。
        """
        return self._clone(copy_logs=copy_logs, reseed=reseed)

    @contextmanager
    def phase_context(self, phase: BattlePhase):
        old_phase = self.phase
        self.phase = phase
        try:
            yield
        finally:
            self.phase = old_phase

    @contextmanager
    def late_field_activation_context(self):
        """`late_field_activation` フラグを区間中Trueにするコンテキストマネージャー。

        `TurnController._run_end_phase()` が、そのターンの `Event.ON_TURN_END`
        （天候・地形・グローバルフィールド・サイドフィールドのカウントダウンを含む）
        を発火した後に行う瀕死交代・緊急交代（ききかいひ・だっしゅつパック）の間、
        この区間を張る。区間中に新規発動したフィールド効果は、そのターンの
        カウントダウン機会を逃しているため、`FieldManager`（`core/field_manager.py`）
        側でこのフラグを見て活性化直後に1回分のカウントダウンを補填し、通常の
        交代・技発動で設置された場合と継続ターン数を揃える（fuzz seed=1609, 1607 で
        発見。詳細は `.internal/spec/abilities/ひでり.md`「交代によりこの特性のポケモンを
        繰り出したターンも1ターンに数える」を参照）。
        """
        self.late_field_activation = True
        try:
            yield
        finally:
            self.late_field_activation = False

    def build_observation(self, observer: Player, copy_logs: bool = True) -> Battle:
        """指定したプレイヤー視点で情報を隠蔽した Battle インスタンスのコピーを作成。

        すでに観測状態の場合はそのままコピーを返す。

        Args:
            observer: 観測対象のプレイヤー。Noneの場合は全ての情報をコピー。
            copy_logs: Falseの場合、event_logger/command_log（対戦開始からの
                全履歴）をdeepcopyせず、複製先に空の新規ログを持たせる
                （複製元のログは変更されない）。全履歴のdeepcopyはターン数に
                比例してコストが増えるため、ログを参照しない用途で使うと
                コピー負荷を削減できる。既定はTrueで、従来通り履歴を
                引き継いだ複製を作る（Battle.copy()のdocstring参照）。
                choose_command()/choose_selection() の実装がログを参照する
                可能性がある汎用の呼び出し経路では既定のTrueのまま使うこと。

        Returns:
            Battle インスタンスのコピー

        Warning:
            内部実装（observation_builder.build()）がモジュールグローバルな
            辞書を呼び出しのたびに再代入・書き込み・読み出しするため、
            スレッドセーフではない。自己対戦データ収集などで並列化する場合は
            ProcessPoolExecutor 等のプロセス並列を使うこと。
            ThreadPoolExecutor 等で複数スレッドから同時に build_observation()
            を呼び出すと、内部状態が競合して壊れる可能性がある。
        """
        if self.from_observation:
            return self.copy(copy_logs=copy_logs)
        return observation_builder.build(self, observer, copy_logs=copy_logs)

    def set_observation_estimates(
        self,
        observer: Player,
        estimates: Mapping[int, observation_builder.ObservationEstimate] | None,
    ) -> None:
        """`observer` 視点の観測で、相手の未公開情報の代わりに入れる推定値を登録する。

        `build_observation(observer)` は相手の性格・努力値・未公開の特性/持ち物/技・
        未登場の選出を隠す。登録すると、隠した部分を既定値（まじめ・努力値0・なし）
        ではなく推定値で埋める（公開済みの情報は上書きしない）。推定型を探索の
        相手に反映したいときに使う。観測から作った盤面（探索 sim）の `copy()` にも
        引き継がれる。

        Args:
            observer: 観測するプレイヤー
            estimates: 相手 team の index（`battle.get_team(相手)` の並び、0始まり）->
                `ObservationEstimate`。None または空なら登録を消す（従来の隠し方に戻る）

        Raises:
            ValueError: index が相手 team の範囲外のとき

        Example:
            >>> from jpoke import ObservationEstimate
            >>> battle.set_observation_estimates(me, {
            ...     0: ObservationEstimate(nature="いじっぱり", evs={"atk": 32, "spe": 32}),
            ...     2: ObservationEstimate(item="こだわりスカーフ", selected=True),
            ... })
        """
        seat = self.index_of(observer)
        if not estimates:
            self._observation_estimates.pop(seat, None)
            return
        n_team = len(self.state(1 - seat).team)
        for i in estimates:
            if not 0 <= i < n_team:
                raise ValueError(f"相手 team の範囲外の index です: {i}")
        # 呼び出し側の dict を後から書き換えても影響しないよう複製して持つ
        self._observation_estimates = {**self._observation_estimates, seat: dict(estimates)}

    def is_observation(self) -> bool:
        """Battle インスタンスが観測用かどうかを判定する。

        Returns:
            bool: 観測用の場合は True、通常の Battle インスタンスの場合は False
        """
        return self.observer is not None

    def calc_lethal(self,
                    attacker: Pokemon,
                    moves: MoveName | Move | tuple[MoveName | Move, int]
                        | list[MoveName | Move | tuple[MoveName | Move, int]],
                    critical: bool = False,
                    move_secondary: bool = False,
                    max_attack: int = 10,
                    resume_from: LethalHitResult | None = None,
                    monitor: LethalMonitor | None = None) -> list[LethalHitResult]:
        """指定した技（列）を最大 max_attack 回撃ち込んだ場合の致死率を計算する（LethalCalculatorへの委譲）。

        `moves` には技名の文字列（`MoveName`）・`Move` インスタンス・
        `(技, ヒット数)` のタプル、およびそれらのリストを渡せる。文字列は
        内部で `Move(name)` に正規化される。リストで複数の技を渡した場合は
        その順番通りに1回ずつ使用する（例: `["でんこうせっか", "かみなり"]` は
        1発目にでんこうせっか、2発目にかみなりを撃つ）。

        Args:
            attacker: 攻撃側のポケモン
            moves: 使用する技。単体 / (技, ヒット数) / それらのリスト
            critical: 急所として計算するか
            move_secondary: 追加効果ハンドラ（火傷・怯みなど）を適用するか
            max_attack: 最大攻撃回数（確定数が出た時点で打ち切り）
            resume_from: 指定した場合、フルHPからの新規計算ではなく、この
                `LethalHitResult`（通常は直前の `calc_lethal()` 呼び出しの
                `results[-1]`）が表す状態（起点HP・HP分布・攻撃回数）から
                計算を再開する。引き継がれるのは `initial_hp`・`hp_dist`
                （分岐ごとのアイテム/特性消費フラグを含む）・`attack_count`
                （後続の攻撃回数へのオフセット）のみ。**攻撃側・防御側の
                ランク補正・状態異常・揮発性状態（バインド・しおづけ・
                かいふくふうじ・こんらん・たくわえる等）はいずれも
                引き継がれない**（既知の制約）。`None`（デフォルト）の場合は
                従来通りフルHPから新規に計算する
            monitor: テスト・デバッグ専用。通常の利用では指定しないこと。
                指定すると計算に使う（deepcopyされた）攻撃側・防御側 Pokemon
                への参照を `monitor.attacker` / `monitor.defender` に設定する。
                詳細は `LethalMonitor` のdocstring参照

        Returns:
            list[LethalHitResult]: 各ヒット後の致死率計算結果のリスト。
                リストの1要素が1ヒットに対応し、`hp_dist` はそのヒットを
                適用した後の防御側HP分布を表す。多段技はヒットごとに
                要素が分かれる。最終的な致死率（max_attack回、または
                多段技も含め全ヒット終了時点のもの）は `results[-1].lethal_probability`
                で読み取れる。`resume_from` を指定した場合でも、返るのは
                新規に計算したヒット分のみ（`resume_from` 自体やそれ以前の
                履歴は含まない）
        """
        return lethal.calc_lethal(
            self, attacker, moves, critical=critical,
            move_secondary=move_secondary, max_attack=max_attack,
            resume_from=resume_from, monitor=monitor,
        )

    @property
    def player_states(self) -> dict[Player, PlayerState]:
        """プレイヤーごとの状態を管理する辞書を返す。"""
        return self._player_states_map

    @property
    def actives(self) -> list[Pokemon]:
        """現在場に出ているポケモンのリストを取得。

        Returns:
            list[Pokemon]: 各プレイヤーの場のポケモン
        """
        return [state.active for state in self._player_states if state.active is not None]

    def get_active(self, player: Player) -> Pokemon | None:
        """指定したプレイヤーの現在場に出ているポケモンを取得。

        Args:
            player: プレイヤー

        Returns:
            Pokemon | None: 指定したプレイヤーの場のポケモン。
                交代中などで場が空いている場合は None
        """
        return self.state(self.index_of(player)).active

    def get_team(self, player: Player) -> list[Pokemon]:
        """指定したプレイヤーの対戦中のチームを取得。

        `player.team` はコンストラクタ時点のスナップショットで対戦中は更新されないため、
        瀕死・HP変化などバトル開始後の状態を見るには本メソッドを使う。

        Args:
            player: プレイヤー

        Returns:
            list[Pokemon]: 対戦中のポケモンのリスト（選出漏れの控えも含む）
        """
        return self.state(self.index_of(player)).team

    def is_active(self, mon: Pokemon) -> bool:
        """指定したポケモンが現在場に出ているか確認。"""
        return mon in self.actives

    @property
    def raw_weather(self) -> Field:
        """現在セットされている天候を取得。"""
        return self.weather_manager.current

    @property
    def weather(self) -> Field:
        """有効な天候オブジェクトを返す。判定ロジックは WeatherManager に委譲する。"""
        return self.weather_manager.active

    def weather_for(self, mon: Pokemon) -> Field:
        """指定したポケモンに対して有効な天候を返す。

        ON_CHECK_WEATHER_IMMUNE ハンドラ（ばんのうがさ等）が True を返した場合は
        「なし」天候を返す。エアロック・ノーてんきで天候が無効の場合も「なし」天候を返す。

        Args:
            mon: 対象のポケモン

        Returns:
            Field: 対象ポケモンに有効な天候
        """
        if self.events.emit(Event.ON_CHECK_WEATHER_IMMUNE, EventContext(source=mon), False):
            return self.weather_manager.inactive
        return self.weather

    @property
    def terrain(self) -> Field:
        """現在のフィールド状態を取得。

        Returns:
            Field: 現在のフィールド
        """
        return self.terrain_manager.current

    def get_global_field(self, name: GlobalFieldName) -> Field:
        """グローバルフィールド効果を取得。"""
        return self.global_manager.fields[name]

    def get_side(self, source: Player | Pokemon) -> SideFieldManager:
        """プレイヤーまたはポケモンからサイドフィールドマネージャーを取得。

        Args:
            source: Player または Pokemon インスタンス

        Returns:
            SideFieldManager: 対応するサイドフィールドマネージャー
        """
        index = self.index_of_source(source)
        return self.side_managers[index]

    def active_side_fields(self, source: Player | Pokemon) -> list[Field]:
        """プレイヤーまたはポケモンの、現在アクティブなサイドフィールドの一覧を取得。

        `get_side(source).fields` は全 `SideFieldName` 分の `Field` が常時
        インスタンス化された辞書（`core/field_manager.py` 参照）であり、非アクティブな
        ものも含まれる。本メソッドはその中から `is_active` な `Field` のみを絞り込んで返す。

        戻り値の順序は `SideFieldName`（`types/`）の宣言順で決定的。非アクティブな
        `Field` は `name` が空文字列を返す（`model/field.py` 参照）ため、名前を集める
        用途（例: 張られているサイドフィールド名の一覧化）では、辞書を直接 `is_active`
        で絞り込むのではなく必ず本メソッドを使うこと。

        Args:
            source: Player または Pokemon インスタンス

        Returns:
            list[Field]: 現在アクティブなサイドフィールドのリスト
        """
        return [f for f in self.get_side(source).fields.values() if f.is_active]

    def get_player(self, mon: Pokemon) -> Player:
        """ポケモンが所属するプレイヤーを検索する。

        Args:
            mon: 検索対象のポケモン

        Returns:
            Player: ポケモンを所有するプレイヤー

        Raises:
            Exception: ポケモンが見つからない場合
        """
        index = self.index_of_mon(mon)
        return self.players[index]

    def index_of(self, player: Player) -> int:
        """Player の席 index (0 or 1) を取得する（内部用）。

        `self.players` から同一性（`is`）で検索する。

        Raises:
            ValueError: player がこの Battle の席に存在しない場合
        """
        for i, ply in enumerate(self.players):
            if ply is player:
                return i
        raise ValueError(f"Player {player} not found in battle.")

    def index_of_mon(self, mon: Pokemon) -> int:
        """ポケモンが所属する席 index (0 or 1) を取得する（内部用）。

        Raises:
            ValueError: ポケモンがどちらのチームにもいない場合
        """
        for i, state in enumerate(self._player_states):
            if mon in state.team:
                return i
        raise ValueError(f"Source {mon} not found in battle.")

    def index_of_source(self, source: Player | Pokemon) -> int:
        """Player またはポケモンから席 index (0 or 1) を取得する（内部用）。"""
        if isinstance(source, Player):
            return self.index_of(source)
        return self.index_of_mon(source)

    def state(self, index: int) -> PlayerState:
        """席 index から PlayerState を取得する（内部用）。"""
        return self._player_states[index]

    @property
    def states(self) -> list[PlayerState]:
        """席 index 順の PlayerState のリストを返す（内部用）。

        `player_states.values()` と同じ順序・同じ要素だが、Player をキーにした
        互換ビューを経由しない。
        """
        return self._player_states

    @property
    def winner(self) -> Player | None:
        """勝者の Player（未決着は None）。内部では `winner_index` で保持する。"""
        if self.winner_index is None:
            return None
        return self.players[self.winner_index]

    @winner.setter
    def winner(self, player: Player | None) -> None:
        self.winner_index = None if player is None else self.index_of(player)

    @property
    def observer(self) -> Player | None:
        """観測者の Player（全知は None）。内部では `observer_index` で保持する。"""
        if self.observer_index is None:
            return None
        return self.players[self.observer_index]

    @observer.setter
    def observer(self, player: Player | None) -> None:
        self.observer_index = None if player is None else self.index_of(player)

    def opponent(self, player: Player) -> Player:
        """相手のプレイヤーを取得する。

        Args:
            player: プレイヤー

        Returns:
            Player: 対戦相手のプレイヤー
        """
        return self.players[1 - self.index_of(player)]

    def foe(self, active: Pokemon) -> Pokemon:
        """相手の場のポケモンを取得する。

        Args:
            active: 場に出ているポケモン

        Returns:
            Pokemon: 対戦相手のポケモン

        Raises:
            ValueError: 引数のポケモンが場に出ていない場合
        """
        actives = self.actives
        if active not in actives:
            raise ValueError(f"{active.name} は場に出ていないため、相手のポケモンを特定できません。")
        return actives[1 - actives.index(active)]

    def available_commands(self, player: Player) -> list[Command]:
        """指定したプレイヤーが現在使用可能なコマンドのリストを取得する。

        Args:
            player: プレイヤー

        Returns:
            list[Command]: 使用可能なコマンドのリスト
        """
        # 相手の観測状態でコマンドを取得する場合は、最後に利用可能だったコマンドを返す
        index = self.index_of(player)
        if self._use_command_snapshot and self.observer_index == 1 - index:
            return self.state(index).last_available_commands

        match self.phase:
            case "action":
                return self.command_manager.available_action_commands_at(index)
            case "switch":
                commands = self.command_manager.available_switch_commands_at(index)
                if commands or not self.from_observation:
                    return commands
                # 観測由来の盤面では相手の選出が公開済みの控えのみにマスクされるため、
                # 割り込み交代が発火したのに候補が空になることがある。
                # state.team から生存している非アクティブ個体で補完する
                # （選出外の個体を含みうるが、観測由来の盤面は探索用の使い捨て）。
                state = self.state(index)
                return [
                    Command.get_switch_command(i)
                    for i, mon in enumerate(state.team)
                    if mon is not state.active and mon.alive
                ]

        raise InvalidPhaseError(f"Invalid phase: {self.phase}")

    def is_struggle_only(self, player: Player) -> bool:
        """指定プレイヤーが現在、わるあがきしか選べない状態かどうかを判定する。

        通常技のPPが尽きている等で技コマンドが1つも無い場合、
        `available_commands()` には `Command.STRUGGLE` が追加される。ただし
        交代可能な場合は交代コマンドも同時に含まれるため、
        `available_commands(player)[0]` のようにインデックスでわるあがきを
        代用しようとすると、交代コマンドを誤って取得することがある。わるあがきが
        選択可能かどうかは本メソッドで判定し、実際に選択する際は `Command.STRUGGLE`
        をそのまま使う（`SWITCH_i`/`MOVE_i` と異なりインデックス解決が不要な
        固定コマンドのため、取得専用のメソッドは用意していない）。

        Args:
            player: 判定するプレイヤー

        Returns:
            bool: わるあがきコマンドが選択可能ならTrue
        """
        return Command.STRUGGLE in self.available_commands(player)

    def can_switch(self, player: Player) -> bool:
        """指定したプレイヤーが交代可能かどうかを判定する（PokemonQueryへの委譲）。

        場のポケモンがとらわれ状態にある場合、または控えが全滅している場合はFalse。

        Args:
            player: 判定するプレイヤー

        Returns:
            bool: 交代可能な場合True
        """
        return self.query.can_switch(player)

    def has_available_bench(self, player: Player) -> bool:
        """プレイヤーの控えに瀕死でないポケモンが残っているかを判定する（PokemonQueryへの委譲）。

        だっしゅつパックなど、とらわれ状態（にげられない・バインド・ねをはる・
        フェアリーロックや特性かげふみ・ありじごく・じりょくなど）を無視して
        強制的に交代させる効果の判定に使う。

        Args:
            player: 判定するプレイヤー

        Returns:
            bool: 交代先が残っている場合True
        """
        return self.query.has_available_bench(player)

    def is_floating(self, pokemon: Pokemon) -> bool:
        """浮いている状態か判定する（PokemonQueryへの委譲）。

        タイプ（ひこう）や特性、技の効果を考慮して判定する。

        Args:
            pokemon: 対象のポケモン

        Returns:
            bool: 浮いていればTrue
        """
        return self.query.is_floating(pokemon)

    def is_trapped(self, pokemon: Pokemon) -> bool:
        """逃げられない状態か判定する（PokemonQueryへの委譲）。

        ゴーストタイプは逃げられる。

        Args:
            pokemon: 対象のポケモン

        Returns:
            bool: 逃げられない場合True
        """
        return self.query.is_trapped(pokemon)

    def is_nervous(self, pokemon: Pokemon) -> bool:
        """きんちょうかん状態か判定する（PokemonQueryへの委譲）。

        Args:
            pokemon: 対象のポケモン

        Returns:
            bool: きんちょうかん状態の場合True
        """
        return self.query.is_nervous(pokemon)

    def is_hazard_immune(self, pokemon: Pokemon) -> bool:
        """エントリーハザードへの免疫があるか判定する（PokemonQueryへの委譲）。

        Args:
            pokemon: 対象のポケモン

        Returns:
            bool: 免疫がある場合True
        """
        return self.query.is_hazard_immune(pokemon)

    def can_use_last_resort(self, pokemon: Pokemon) -> bool:
        """とっておきの発動条件を満たしているか判定する（PokemonQueryへの委譲）。

        自身がとっておきを覚えており、かつとっておき以外に覚えている技を
        すべて場に出てから1回以上PP消費して使用していれば True を返す。
        Champions では条件を満たしていない場合、とっておき自体を選択できない。

        Args:
            pokemon: 対象のポケモン

        Returns:
            bool: 発動条件を満たす場合True
        """
        return self.query.can_use_last_resort(pokemon)

    def get_forced_move_name(self, pokemon: Pokemon) -> str | None:
        """強制行動中のポケモンが実行すべき技名を返す（PokemonQueryへの委譲）。

        いかりのつぼみ・かなしばり等、揮発性状態によって技が固定されている
        場合にその技名を返す。

        Args:
            pokemon: 対象のポケモン

        Returns:
            str | None: 固定されている技名（固定されていない場合None）
        """
        return self.query.get_forced_move_name(pokemon)

    def is_first_actor(self, player: Player) -> bool | None:
        """このターンで player が先攻かどうかを判定する（PokemonQueryへの委譲）。

        1vs1想定。行動順が未確定の場合はNoneを返す。

        Args:
            player: 判定するプレイヤー

        Returns:
            bool | None: 先攻の場合True、後攻の場合False、未確定の場合None
        """
        return self.query.is_first_actor(player)

    def is_second_actor(self, player: Player) -> bool | None:
        """このターンで player が後攻かどうかを判定する（PokemonQueryへの委譲）。

        1vs1想定。行動順が未確定の場合はNoneを返す。

        Args:
            player: 判定するプレイヤー

        Returns:
            bool | None: 後攻の場合True、先攻の場合False、未確定の場合None
        """
        return self.query.is_second_actor(player)

    def resolve_speed_order(self) -> list[Pokemon]:
        """素早さ順序を解決（SpeedCalculatorへの委譲）。

        Returns:
            素早さの速い順にソートされたポケモンのリスト
        """
        return self.speed_calculator.resolve_speed_order()

    def resolve_action_order(self) -> list[Pokemon]:
        """技の行動順序を解決する（SpeedCalculatorへの委譲）。

        優先度と実効素早さを考慮した行動順を返す。各プレイヤーに予約済みコマンド
        （`player_states[player].reserved_commands`）が必要（`step()` 内部や
        シナリオ検証で `phase_context` 経由でコマンドを予約した後に呼ぶ）。

        Returns:
            list[Pokemon]: 行動順にソートされたポケモンのリスト
        """
        return self.speed_calculator.resolve_action_order()

    def calc_move_priority(self, attacker: Pokemon, move: Move) -> int:
        """技を発動したときの優先度を計算する（SpeedCalculatorへの委譲）。

        技本来の優先度に加え、ON_MODIFY_MOVE_PRIORITYイベント（さきどり等）による
        補正後の優先度を返す。

        Args:
            attacker: 技を使用するポケモン
            move: 使用する技

        Returns:
            int: 補正後の優先度
        """
        return self.speed_calculator.calc_move_priority(attacker, move)

    def judge_winner(self) -> Player | None:
        """勝者を判定（TurnControllerへの委譲）。

        Returns:
            勝者のPlayerインスタンス、勝負がついていない場合はNone
        """
        return self.turn_controller.judge_winner()

    def flush_winner_log(self) -> None:
        """保留中のGAME_WON/GAME_LOSTログを記録する（TurnControllerへの委譲）。

        `begin_deferred_winner_log()` で開始した抑制区間の内側では何もしない
        （区間の外、または `end_deferred_winner_log()` で区間が閉じられた
        時点で記録される）。
        """
        self.turn_controller.flush_winner_log()

    def begin_deferred_winner_log(self) -> None:
        """勝敗ログの自動フラッシュを抑制する区間を開始する（TurnControllerへの委譲）。

        技の1ヒット処理のように、HP変化とそれに付随する後続イベント（ON_HIT・
        ON_DAMAGE_HIT・ON_MOVE_KO 等）をひとまとまりとして扱いたい場合に、その
        処理の先頭で呼ぶ。区間の内側で発生した `modify_hp` 呼び出し（撃破に
        付随するさめはだ等の反撃ダメージ・状態異常付与など）による自動フラッシュ
        は抑制され、対応する `end_deferred_winner_log()` が呼ばれるまで
        GAME_WON/GAME_LOST ログの記録が遅延する。ネスト可能（カウンタ管理）。
        """
        self.turn_controller.begin_deferred_winner_log()

    def end_deferred_winner_log(self) -> None:
        """`begin_deferred_winner_log()` に対応する抑制区間を終了する（TurnControllerへの委譲）。

        区間の深さが0に戻った時点で、保留中のGAME_WON/GAME_LOSTログがあれば記録する。
        """
        self.turn_controller.end_deferred_winner_log()

    def resolve_command(self, phase: BattlePhase, player: Player | None = None) -> dict[Player, Command]:
        """コマンドを解決する（CommandManagerへの委譲）。"""
        return self.command_manager.resolve_command(phase, player)

    def build_replay_data(self) -> BattleReplayData:
        """対戦を再現するためのリプレイデータを組み立てる。

        対戦の途中でも呼べる（選出とコマンド列はその時点までのものになる）。
        """
        from dataclasses import asdict
        return BattleReplayData(
            seed=self.seed,
            n_selected=self.n_selected,
            battle_option=asdict(self.option),
            teams=(json.loads(self._team_snapshot[0]), json.loads(self._team_snapshot[1])),
            selections=(
                self.state(0).selected_indexes,
                self.state(1).selected_indexes,
            ),
            commands=list(self.command_log),
        )

    def start(self):
        """バトル開始処理を実行する（TurnControllerへの委譲）。

        選出と初期繰り出しを完了し、以降の `step` を可能にする。
        """
        self.turn_controller.start_battle()

    def step(self, commands: dict[Player, Command] | None = None):
        """ターンを1つ進める（TurnControllerへの委譲）。

        Args:
            commands: 各プレイヤーのコマンド辞書。Noneの場合はプレイヤーの方策関数に従う。

        Note:
            観測由来の盤面では、コマンドの検証が終わった時点（ターン処理の前）で
            相手の合法手のスナップショット利用を止め、以降はライブ計算に切り替える。
        """
        if self.is_new_turn() and commands is None:
            # is_new_turn()だけで判定すると、行動コマンド選択時の木探索でresolve_action_commands()が再帰的に呼ばれてしまうため、command is Noneのガードが必要。
            commands = self.resolve_command("action")
        else:
            if commands is None:
                raise InvalidCommandError("No commands provided for step().")
            if not commands:
                raise InvalidCommandError("No commands provided for step().")
            if not self.is_new_turn():
                # 割り込み交代待ちの盤面からの再開（探索 sim の入れ子探索）
                commands = self._filter_resume_commands(commands)
            for index, player in enumerate(self.players):
                command = commands.get(player)
                if not self.command_manager.validate_command_at(index, command):
                    raise InvalidCommandError(f"Invalid command type for {player.username}: {command}.")

        if not commands and self.is_new_turn():
            raise InvalidCommandError("No commands provided for step().")

        # 入力コマンドの検証が済み、これから盤面が進むので、観測時点のスナップショットは
        # 以降の相手の合法手として使えない。ここでライブ計算へ切り替える。
        self._use_command_snapshot = False

        # リプレイ再現用に行動コマンドを記録する。外部から commands を直接渡す経路と
        # resolve_command() に解決させる経路の両方をここで一元的に捕捉する。
        # turn は _begin_turn() でインクリメントされる前なので +1 補正が必要。
        record_turn = self.turn + (1 if self.is_new_turn() else 0)
        for player, command in commands.items():
            self.command_log.append(RecordedCommand(
                turn=record_turn,
                player_index=self.index_of(player),
                phase="action",
                command=command,
            ))

        self.turn_controller.step(commands)

    def _filter_resume_commands(self, commands: dict[Player, Command]) -> dict[Player, Command]:
        """割り込み交代待ちの盤面から再開する step() のコマンドを絞り込む。

        探索 sim（観測由来の盤面）では、ターン途中の割り込み交代（とんぼがえり・
        瀕死交代等）を待つ盤面のコピーから `step()` が呼ばれることがある
        （割り込み交代の交代先を木探索で決める入れ子探索）。この再開 step で
        意味を持つのは、割り込み交代が保留中の席の交代コマンドだけである。

        - 割り込みが保留中の席: 交代コマンドだけを予約する（割り込みの解決で消費
          される）。交代以外は解決に使われないので捨てる（方策関数に委ねられる）。
        - 保留中でない席: その席の予約が空のときだけ予約する。観測は相手の予約
          コマンドを隠す（`observation_builder._mask_command`）ため、行動枠がまだ
          残っている相手の行動はここで渡されたコマンドで補う。予約が残っている
          （本来のコマンドが行動枠を待っている）なら渡されたコマンドは捨てる。
          交代コマンドは交代フェーズ中（行動順が未決定）かつ未交代のときだけ
          予約する（行動順の決定後は交代できない）。

        捨てたコマンドは検証もしない。従来は全て予約していたため、余った交代
        コマンドが割り込み解決後の行動順決定・ふいうち判定・次ターンで技スロットと
        して解決され、IndexError（`resolve_move_at`）や誤った技の実行になっていた。
        行動枠が既に終わった席に予約した技はターン末に破棄される
        （`TurnController.step` 末尾）。
        """
        filtered: dict[Player, Command] = {}
        for player, command in commands.items():
            state = self.state(self.index_of(player))
            if state.has_interrupt():
                keep = command.is_switch
            elif state.command_reserved():
                keep = False
            elif command.is_switch:
                # 行動順の決定済み = 交代以外で行動枠に入った席がある
                order_decided = any(
                    not self.state(i).has_switched for i in self.turn_controller.action_order
                )
                keep = not state.has_switched and not order_decided
            else:
                keep = True
            if keep:
                filtered[player] = command
        return filtered

    def play_out(self, max_turns: int = 100) -> None:
        """未開始なら `start()` を行い、決着がつくかターン上限に達するまで自動的に進める。

        01/03/05等の examples で繰り返されていた `battle.start()` に続けて
        `while not battle.finished and battle.turn < N: battle.step()` という
        定型パターンを1メソッドにまとめたもの。既に `start()` 済みの `Battle` に対して
        呼んでもよい（二重に開始しようとはしない）。手動で `start()`/`step()` を呼ぶ
        過程自体を観察したい場合はこのメソッドを使わず、従来通り個別に呼べばよい。

        `step()` / `battle_against()` と同様に戻り値は持たない。結果は
        呼び出し後に `battle.winner`（またはターン上限で未決着なら `None`）や
        `battle.finished` から取得する。

        Args:
            max_turns: 最大ターン数
        """
        if self.turn < 0:
            self.start()
        while not self.finished and self.turn < max_turns:
            self.step()

    def can_continue(self, max_turns: int) -> bool:
        """決着がついておらず、かつターン上限にも達していないかどうか。

        `not battle.finished and battle.turn < max_turns` を1つにまとめたもの。
        `step()` を呼ぶ過程自体を観察したい手動ループ（`while battle.can_continue(
        max_turns=100): battle.step()`）向け。ループ自体を自動化したいだけなら
        `play_out(max_turns)` を使う。

        Args:
            max_turns: 最大ターン数

        Returns:
            bool: ループを継続してよいかどうか
        """
        return not self.finished and self.turn < max_turns

    def run_move(self, attacker: Pokemon, move: Move):
        """技を実行（MoveExecutorへの委譲）。

        Args:
            attacker: 攻撃側のポケモン
            move: 使用する技
        """
        self.move_executor.run_move(attacker, move)

    def change_ability(self, mon: Pokemon, ability: AbilityName) -> None:
        """ポケモンの特性を更新する（AbilityManagerへの委譲）。"""
        self.ability_manager.change_ability(mon, ability)

    def command_to_move(self, player: Player, command: Command) -> Move:
        """コマンドから技オブジェクトを取得。

        方策実装（`choose_command`）でコマンドから技を引きたいときに使う。

        Args:
            player: プレイヤー
            command: 実行するコマンド

        Returns:
            技オブジェクト
        """
        return self.command_manager.resolve_move_at(self.index_of(player), command)

    def create_order(self,
                      player: Player,
                      order: Move | Pokemon,
                      *,
                      terastal: bool = False,
                      megaevol: bool = False) -> Command:
        """poke-env の `create_order()` 互換: `Move`/`Pokemon` オブジェクトから
        コマンドを組み立てる。`command_to_move()` の逆方向。

        `Move` を渡すと対応する技コマンドを返す（`get_active(player).moves` 内での
        位置から解決する）。`terastal`/`megaevol` を指定すると、その技を使いながら
        テラスタル/メガシンカするコマンドを返す。`Pokemon` を渡すと、そのポケモンに
        交代するコマンドを返す（`get_team(player)` 内での位置から解決する）。

        Args:
            player: コマンドを組み立てる対象のプレイヤー
            order: 使用する技（`Move`）、または交代先のポケモン（`Pokemon`）
            terastal: True の場合、技コマンドをテラスタルコマンドにする（`order`が`Move`のときのみ意味を持つ）
            megaevol: True の場合、技コマンドをメガシンカコマンドにする（`order`が`Move`のときのみ意味を持つ）

        Returns:
            Command: 組み立てたコマンド
        """
        if isinstance(order, Move):
            active = self.get_active(player)
            assert active is not None, "create_order()にMoveを渡す場合、対象プレイヤーの場にポケモンが必要"
            index = active.moves.index(order)
            if terastal:
                return Command.get_terastal_command(index)
            if megaevol:
                return Command.get_megaevol_command(index)
            return Command.get_move_command(index)
        return Command.get_switch_command(self.get_team(player).index(order))

    def modify_hp(self,
                  target: Pokemon,
                  v: int = 0,
                  r: float = 0,
                  source: Pokemon | None = None,
                  reason: HPChangeReason = "") -> int:
        """ポケモンのHPを変更する（StatusManagerへの委譲）。

        Args:
            target: 対象のポケモン
            v: 変更する固定HP量
            r: 最大HPに対する割合（-1.0～1.0）。v との同時指定は不可
            source: ダメージ源のポケモン
            reason: 変更の理由

        Returns:
            実際に変化したHP量（正=回復、負=ダメージ）

        Raises:
            ValueError: v と r を同時に指定した場合、または r が範囲外の場合

        Note:
            瀕死判定時のGAME_WON/GAME_LOSTログ記録のタイミングは
            `begin_deferred_winner_log()` / `end_deferred_winner_log()` の
            抑制区間で制御する。詳細は StatusManager.modify_hp を参照。
        """
        if v and r:
            raise ValueError("modify_hp では v と r を同時に指定できません。")
        if r and not -1.0 <= r <= 1.0:
            raise ValueError(f"modify_hp の r は -1.0～1.0 で指定してください: {r}")
        if r:
            raw = int(target.max_hp * r)
            if r > 0:
                v = max(1, raw)
            else:
                v = min(-1, raw)
        return self.status_manager.modify_hp(
            target, v=v, reason=reason, source=source,
        )

    def faint(self,
              target: Pokemon,
              source: Pokemon | None = None,
              reason: HPChangeReason = "") -> None:
        """ポケモンをひんしにする（HPを0にする）。"""
        self.modify_hp(target, v=-target.max_hp, source=source, reason=reason)

    def modify_stats(self,
                     target: Pokemon,
                     stats: dict[Stat, int],
                     source: Pokemon | None = None,
                     reason: StatChangeReason = "") -> dict[Stat, int]:
        """ポケモンの複数の能力ランクを同時に変更する（StatusManagerへの委譲）。

        しろいハーブなどのアイテムが正しく動作するよう、複数の能力変化を
        一度に処理してから ON_MODIFY_RANK を1回発火する。

        Args:
            target: 対象のポケモン
            stats: 能力とランク変化量の辞書（例: {"def": -1, "spd": -1}）
            source: 変更の原因となったポケモン
            reason: 変更の理由（ログ記録用）

        Returns:
            実際に変化した能力とランク量の辞書
        """
        return self.status_manager.modify_stats(target, stats, source=source, reason=reason)

    def set_boosts(self, target: Pokemon, boosts: Mapping[Stat, int]) -> None:
        """能力ランクを指定した値そのものにする（既知の盤面の再現用）。

        `modify_stats` は変化量を加算し、まけんき・あまのじゃく・しろいきり・クリアボディ・
        びんじょう・しろいハーブ等を通常どおり発動させる。画面などで確定済みのランクを
        盤面に写すときは、それらの発動は既に終わっているため本メソッドを使う。
        イベントの発火・ログの記録・「このターンにランクが変わった」フラグの更新は行わない。

        全能力（命中率・回避率を含む）をまとめて設定する。`boosts` に無い能力は 0 になる。

        Args:
            target: 対象のポケモン
            boosts: 能力とランク（-6〜+6）の辞書（例: {"atk": 2, "evasion": -1}）

        Raises:
            ValueError: 能力名が不正（"hp" を含む）、またはランクが -6〜+6 の範囲外の場合。
                このとき対象のランクは変更されない。
        """
        new_boosts: dict[Stat, int] = {stat: 0 for stat in STATS}
        for stat, value in boosts.items():
            if stat == "hp" or stat not in new_boosts:
                raise ValueError(f"能力ランクを設定できない能力名です: {stat!r}")
            if not STAT_RANK_MIN <= value <= STAT_RANK_MAX:
                raise ValueError(
                    f"能力ランクは{STAT_RANK_MIN}から+{STAT_RANK_MAX}の範囲で"
                    f"指定してください: {stat}={value}"
                )
            new_boosts[stat] = value
        target.boosts = new_boosts

    def set_type_override(self, target: Pokemon, types: Sequence[Type] | None) -> None:
        """一時的に変わったタイプを、指定した値そのものにする（既知の盤面の再現用）。

        へんげんじざい・へんしょく・みずびたし・もりののろい等、原因を問わず「いまのタイプ」を
        まとめて渡す。それまでの上書き・追加・除去は消える。イベントの発火・ログの記録は行わず、
        揮発性状態（みずびたし等）や「特性をこの登場で使用済み」（`set_ability_activated`）も
        変えない。通常のタイプ変化と同じく、退場・フォルムチェンジ・メガシンカで元に戻り、
        その後に起きたタイプ変化で上書きされる。

        テラスタル中は `Pokemon.types` に影響せず、`Pokemon.types_before_tera`
        （タイプ一致の判定に使う元のタイプ）が変わる。

        Args:
            target: 場に出ているポケモン
            types: いまのタイプ（追加タイプを含む全体。例: ["こおり"]、["みず", "あく", "くさ"]）。
                空ならタイプなし、None なら変化を消して元のタイプに戻す

        Raises:
            ValueError: `target` が場に出ていない、またはタイプが不正（不明・ステラ・重複・
                5つ以上）の場合。このとき対象のタイプは変更されない。
        """
        self._require_active(target, "タイプ")
        if types is None:
            target.clear_type_changes()
            return
        new_types = list(types)
        if (
            len(new_types) > 4
            or len(set(new_types)) != len(new_types)
            or any(type_ in ("", "ステラ") or type_ not in TYPES for type_ in new_types)
        ):
            raise ValueError(f"タイプの指定が不正です: {new_types}")
        target.clear_type_changes()
        target.move_override_types = new_types

    def get_type_override(self, target: Pokemon) -> list[Type] | None:
        """一時的に変わっているタイプを返す（`set_type_override` と同じ形）。

        Args:
            target: 対象のポケモン

        Returns:
            list[Type] | None: 変化後のタイプ全体（追加タイプを含む）。変化していなければ None。
                へんしん/かわりものでコピーしたタイプだけの場合も None
        """
        if (
            target.move_override_types is None
            and target.ability_override_type is None
            and target.volatile_override_type is None
            and not target.added_types
            and not target.removed_types
        ):
            return None
        return list(target.types_before_tera)

    def set_ability_activated(self, target: Pokemon, activated: bool = True) -> None:
        """「特性をこの登場で使用済み」かを設定する（既知の盤面の再現用）。

        1回の登場で1度だけ発動する特性（へんげんじざい・リベロ・おもかげやどし）が対象。
        使用済みにすると、退場するか特性が別のもの（メガシンカを含む）に変わるまで発動しない。
        イベントの発火・ログの記録は行わず、特性の公開状態も変えない。
        特性を変える操作の後に呼ぶこと。

        Args:
            target: 場に出ているポケモン
            activated: 使用済みなら True

        Raises:
            ValueError: `target` が場に出ていない場合
        """
        self._require_active(target, "特性の使用済み状態")
        target.ability.activated_since_switch_in = activated

    def get_ability_activated(self, target: Pokemon) -> bool:
        """「特性をこの登場で使用済み」かを返す（`set_ability_activated` 参照）。"""
        return target.ability.activated_since_switch_in

    def set_ability_count(self, target: Pokemon, count: int) -> None:
        """特性が登場後に数えている値を設定する（既知の盤面の再現用）。

        対象は、登場してからの経過や登場時に決まった量を持つ特性。ほかの特性では何も変わらない。

        - スロースタート: 登場してから過ぎたターン終了の回数（5以上なら効果は切れている）
        - そうだいしょう: 登場した時点で、倒れていた味方の延べ回数（威力が1回につき+10%、最大5）。
          これから登場するポケモンの分は `set_fainted_count` で決まる

        退場するか特性が変わると0から数え直す。イベントの発火・ログの記録は行わず、特性の公開状態も
        変えない。特性を変える操作の後に呼ぶこと。

        Args:
            target: 場に出ているポケモン
            count: 設定する値（0以上）

        Raises:
            ValueError: `target` が場に出ていない、または `count` が負の場合
        """
        self._require_active(target, "特性のカウント")
        if count < 0:
            raise ValueError(f"特性のカウントは0以上で指定してください: {count}")
        target.ability.count = min(count, 5) if target.ability.base_name == "そうだいしょう" else count

    def get_ability_count(self, target: Pokemon) -> int:
        """特性が登場後に数えている値を返す（`set_ability_count` 参照）。"""
        return target.ability.count

    def set_fainted_count(self, player: Player, count: int) -> None:
        """この戦闘で `player` 側のポケモンがひんしになった延べ回数を設定する（既知の盤面の再現用）。

        これから登場するそうだいしょうの威力が決まる。HPを直接0にして盤面を作ると、この回数は
        増えないため別に渡す。すでに場に出ているポケモンの補正（`set_ability_count`）は変えない。
        イベントの発火・ログの記録は行わない。

        Args:
            player: 対象のプレイヤー
            count: 延べ回数（0以上。復活したポケモンが再びひんしになった分も数える）

        Raises:
            ValueError: `count` が負の場合
        """
        if count < 0:
            raise ValueError(f"ひんしの回数は0以上で指定してください: {count}")
        self.state(self.index_of(player)).total_fainted_count = count

    def get_fainted_count(self, player: Player) -> int:
        """この戦闘で `player` 側のポケモンがひんしになった延べ回数を返す。"""
        return self.state(self.index_of(player)).total_fainted_count

    def set_times_hit(self, target: Pokemon, count: int) -> None:
        """この登場で攻撃技を受けた回数を設定する（既知の盤面の再現用）。

        ふんどのこぶしの威力（1回につき+50、最大350）が決まる。数え方は `Pokemon.times_hit` を参照。
        退場すると0に戻る。イベントの発火・ログの記録は行わない。

        Args:
            target: 場に出ているポケモン
            count: 回数（0以上）

        Raises:
            ValueError: `target` が場に出ていない、または `count` が負の場合
        """
        self._require_active(target, "攻撃を受けた回数")
        if count < 0:
            raise ValueError(f"攻撃を受けた回数は0以上で指定してください: {count}")
        target.times_hit = count

    def get_times_hit(self, target: Pokemon) -> int:
        """この登場で攻撃技を受けた回数を返す（`set_times_hit` 参照）。"""
        return target.times_hit

    def set_last_move(self, target: Pokemon, name: MoveName | None, succeeded: bool = True) -> None:
        """この登場で最後に行った行動を設定する（既知の盤面の再現用）。

        直前の行動を見る効果（まもる系・みちづれの連続使用、れんぞくぎり、アンコール、かなしばり、
        うらみ、いちゃもん、テクスチャー２、やけっぱち・じだんだ、であいがしら・ねこだまし等）が、
        実際にその技を使った後と同じになる。イベントの発火・ログの記録・PPの消費は行わない。
        技を固定する状態（こだわり・あばれる等）、技の公開状態、まねっこが見る「対戦全体で最後に使われた技」は
        変えない。

        `target` が覚えていない技（ねごと・ゆびをふる等で出た技）は、PPを消費した技・選んだ技としては
        記録しない。

        Args:
            target: 場に出ているポケモン
            name: 最後に使った技。None なら技を出していない（`succeeded=True` なら登場してから
                未行動、False なら ねむり・ひるみ等で動けなかっただけ）
            succeeded: 最後の行動が成功したか（失敗・外れ・無効・行動不能なら False）

        Raises:
            ValueError: `target` が場に出ていない、または技名が不正な場合
        """
        self._require_active(target, "最後の技")
        if name is not None and name not in MOVES:
            raise ValueError(f"技名が不正です: {name}")
        known = target.get_move(name) if name is not None else None
        known_name = name if known is not None else None
        target.last_move = known if known is not None or name is None else Move(name)
        target.selected_move_name = known_name
        target.pp_consumed_move_name = known_name
        if known_name is not None:
            target.pp_consumed_moves.add(known_name)
        target.failed_or_immobile_last_turn = not succeeded
        target.acted_since_switch_in = name is not None or not succeeded

    def _require_active(self, target: Pokemon, what: str) -> None:
        """登場時にリセットされる状態を控えに設定する誤りを防ぐ。"""
        if not any(state.active_index is not None and state.active is target for state in self.states):
            raise ValueError(f"{target.name}は場に出ていないため、{what}を設定できません。")

    def transform(self, source: Pokemon, target: Pokemon) -> None:
        """source を target の姿にコピーする（へんしん・かわりもの共有API）。

        コピーするもの: 見た目・タイプ・特性・技（PPは一律5。元の技の最大PPが1の場合のみ1）・
        実数値ステータス（HPを除く）・能力ランク補正・性別・体重・攻撃を受けた回数。
        種族（source.data）自体・HP・レベル・性格・個体値・アイテム・状態異常は変更しない。

        Note:
            成功条件・失敗条件（対象がみがわり状態・へんしん状態等）の判定は呼び出し元
            （へんしん・かわりもののcan_apply系ハンドラ）が行う。本メソッドはコピー処理のみを担う。

            「へんしん」揮発状態を付与し、対象が場を離れる（交代・瀕死）と
            `Pokemon.reset_on_switch_out()` が変身前の技・性別・タイプ/体重上書きを復元する。
            特性・実数値ステータス・能力ランクは同メソッドの既存リセット処理
            （交代時に必ず素の特性・種族値ベースの実数値・ランク0へ戻す処理）がそのまま兼ねる。

            特性が実際に変化する場合のみ ON_ABILITY_DISABLED/ON_ABILITY_ENABLED を発火する
            （`AbilityManager.change_ability` の「特性名が変わらないなら何もしない」という
            既存の規約と揃える）。この省略は、変身先の特性がかわりものであった場合に
            source側でもかわりものが即座に発動して再度 transform() を呼び出し、その内部の
            ON_ABILITY_ENABLED が再びかわりものを呼ぶ…という無限再帰（スタックオーバーフロー）
            を防ぐためにも必須。
        """
        new_ability_name = cast(AbilityName, target.ability.name)
        ability_changed = source.ability.base_name != new_ability_name
        is_active = self.is_active(source)
        if ability_changed and is_active:
            self.events.emit(Event.ON_ABILITY_DISABLED, EventContext(source=source))
            source.ability.unregister_handlers(self.events, source)
        if ability_changed:
            source.ability = Ability(new_ability_name)
        if ability_changed and is_active:
            source.ability.register_handlers(self.events, source)
            self.events.emit(Event.ON_ABILITY_ENABLED, EventContext(source=source))

        source.pre_transform_moves = source.moves
        source.pre_transform_gender = source.gender
        source.moves = [Move(mv.name) for mv in target.moves]
        for mv in source.moves:
            mv.pp = 1 if mv.data.pp == 1 else 5

        copied_types = list(target.types)
        source.clear_type_changes()
        source.transform_types = copied_types
        source.transform_weight = target.weight
        source.gender = target.gender

        for idx in range(1, 6):
            source.set_raw_stat(idx, target.get_raw_stat(idx))
        source.boosts = dict(target.boosts)
        source.times_hit = target.times_hit

        self.volatile_manager.apply(source, "へんしん")

    def set_ailment(self,
                    target: Pokemon,
                    name: AilmentName,
                    count: int | None = None,
                    source: Pokemon | None = None,
                    overwrite: bool = True,
                    force: bool = False,
                    elapsed_turns: int | None = None) -> bool:
        """状態異常を直接付与する（シナリオ構築・ダメージ計算検証用）。

        `set_*` 系（本メソッド・`set_volatile`/`set_weather`/`set_terrain`）は、対象に
        「単一の状態を直接セットする」ことを表す。天候・地形は排他的（同時に1つだけ）、
        状態異常・揮発性状態は対象ポケモンに紐づく個別の状態であり、いずれも「差し替え」の
        ニュアンスが自然なため `set_` を使う。一方、`activate_global_field`/`activate_side_field`
        （フィールド効果）は複数の効果が同時にスタックしうる（例: まきびし＋ステルスロック）ため
        「発動」のニュアンスが強く `activate_` を使う。詳細は `docs/quick_reference.md`
        「シナリオ構築系」節を参照。

        既定では既存の状態異常があれば上書きするが、タイプ免疫（例: ほのおタイプへの「やけど」）や
        ON_BEFORE_APPLY_AILMENT（不眠等の特性による無効化）の判定は通常付与と同様に行う。
        これらの判定によって付与が阻まれた場合は戻り値がFalseになり、状態異常は付与されない。

        Args:
            target: 対象のポケモン
            name: 状態異常名
            count: 継続ターン数（ねむりは省略時にChampions仕様で自動決定）
            source: 状態異常の原因となったポケモン（シンクロ等、原因ポケモンを
                参照するハンドラの検証に使う）
            overwrite: False の場合、既に状態異常があれば付与に失敗する
                （デフォルトTrueで既存の状態異常を上書き）
            force: True の場合、画面などで確定済みの状態異常をそのまま写す（既知の盤面の再現用）。
                タイプ・特性による無効化の判定、イベントの発火（ラムのみ・シンクロ等の発動）、
                ログの記録を行わず、既存の状態異常は常に上書きする。`name=""` で状態異常なしにする。
                `source`・`overwrite` は無視する
            elapsed_turns: 既に経過しているターン数（省略時は0）。もうどくはダメージを受けた回数
                （次のダメージは最大HPの (elapsed_turns+1)/16）、こおりは行動できなかった回数、
                ねむりは減ったカウントの数（通常は眠っていて行動できなかった回数）。ねむりで `count` を
                省略すると、その経過でまだ眠っていることを条件に残りを抽選する。
                `force=True` で同じ状態異常を指定したときは、`count` か本引数を渡せば値を入れ直す

        Returns:
            bool: 付与に成功した場合True（`force=True` では状態異常が変わった場合True。
                瀕死の対象、`count`・`elapsed_turns` を省略した同じ状態異常の指定では常にFalse）

        Raises:
            ValueError: `elapsed_turns` が負、または `count` を省略したねむりで3以上の場合
                （ねむりは最長でカウント3。このとき盤面は変わらない）
        """
        if elapsed_turns is not None and (
            elapsed_turns < 0
            or (name == "ねむり" and count is None and elapsed_turns >= 3)
        ):
            raise ValueError(f"経過ターン数の指定が不正です: {name} {elapsed_turns}")
        if force:
            return self.ailment_manager.force(target, name, count=count, elapsed_turns=elapsed_turns)
        return self.ailment_manager.apply(
            target, name, count=count, source=source, overwrite=overwrite,
            elapsed_turns=elapsed_turns or 0,
        )

    def set_volatile(self,
                     target: Pokemon,
                     name: VolatileName,
                     count: int | None = None,
                     source: Pokemon | None = None,
                     *,
                     move_name: MoveName | Literal[""] = "",
                     hp: int = 0,
                     bind_damage_ratio: float = 1/8) -> bool:
        """揮発性状態を直接付与する（シナリオ構築・ダメージ計算検証用）。

        `set_*`/`activate_*` の動詞の使い分けは `set_ailment` のdocstringを参照。

        Args:
            target: 対象のポケモン
            name: 揮発性状態名
            count: 継続ターン数
            source: 揮発性状態の原因となったポケモン（ログと、付与を防ぐ効果の判定に使う）。
                バインド・にげられない等を「かけた側」は常に場の相手とみなすため、指定に関わらず、
                付与した時点の相手が場を離れると解除される
            move_name: 状態に紐づく技（アンコール・かなしばり・こだわり・溜め技等）
            hp: みがわりの残りHP
            bind_damage_ratio: バインドのターン終了時ダメージの、最大HPに対する割合
                （しめつけバンドを持つ相手にかけられた場合は 1/6）

        Returns:
            bool: 付与に成功した場合True（既に同じ揮発性状態がある場合は失敗）
        """
        return self.volatile_manager.apply(
            target, name, count=count, source=source,
            move_name=move_name, hp=hp, bind_damage_ratio=bind_damage_ratio,
        )

    def set_weather(self, name: WeatherName, count: int = 5, overwrite: bool = False) -> bool:
        """天候を直接発動する（シナリオ構築・ダメージ計算検証用）。

        `set_*`/`activate_*` の動詞の使い分けは `set_ailment` のdocstringを参照。
        `count` の既定値5は、通常天候を発動する全ての技・特性ハンドラ（`handlers/move_status.py`・
        `handlers/ability.py`）が例外なく5ターンで発動している実装上の事実に基づく。強天候
        （おおひでり・おおあめ・らんきりゅう）を発動する特性ハンドラ（`おわりのだいち`等）は
        `count=1`で発動するが、強天候の`FieldData`には`ON_TURN_END`のターンカウントダウン
        ハンドラ自体が登録されておらず（`data/field/weather.py`参照）、特性保持者が場を離れる
        まで`count`の値に関係なく持続する。そのため`count=1`は実質的に無視される値であり、
        この既定値5の判断には影響しない。

        Args:
            name: 天候名
            count: 持続ターン数
            overwrite: True の場合、同じ天候が既に有効なら残りターン数を `count` に合わせる
                （既知の盤面の再現用。イベント・ログなし。強天候の優先度は通常どおり）

        Returns:
            bool: 発動に成功した場合True（残りターン数を合わせた場合を含む）
        """
        if overwrite and self.weather_manager.refresh(name, count):
            return True
        return self.weather_manager.apply(name, count)

    def set_terrain(self, name: TerrainName, count: int = 5, overwrite: bool = False) -> bool:
        """地形を直接発動する（シナリオ構築・ダメージ計算検証用）。

        `set_*`/`activate_*` の動詞の使い分けは `set_ailment` のdocstringを参照。
        `count` の既定値5は、地形を発動する全ての技ハンドラ（`handlers/move_status.py`）が
        例外なく5ターンで発動している実装上の事実に基づく。

        Args:
            name: 地形名
            count: 持続ターン数
            overwrite: True の場合、同じ地形が既に有効なら残りターン数を `count` に合わせる
                （既知の盤面の再現用。イベント・ログなし）

        Returns:
            bool: 発動に成功した場合True（残りターン数を合わせた場合を含む）
        """
        if overwrite and self.terrain_manager.refresh(name, count):
            return True
        return self.terrain_manager.apply(name, count)

    def activate_global_field(self, name: GlobalFieldName, count: int) -> bool:
        """グローバルフィールド効果を直接発動する（シナリオ構築・ダメージ計算検証用）。

        `set_*`/`activate_*` の動詞の使い分けは `set_ailment` のdocstringを参照。
        天候・地形と異なり `count` に既定値を設けていないのは意図的：
        グローバルフィールド効果は `count` の実際の意味が効果ごとに異なり（例:
        じゅうりょく/トリックルーム/マジックルーム/ワンダールームは5ターンだが、
        フェアリーロックは1ターンで発動する。`handlers/move_status.py` の各
        `*_activate_global_field` を参照）、単一の既定値を設けると誤った持続ターン数で
        シナリオを構築してしまう恐れがあるため、呼び出し側に明示を求めている。

        Args:
            name: グローバルフィールド効果名
            count: 持続ターン数

        Returns:
            bool: 発動に成功した場合True
        """
        return self.global_manager.activate(name, count)

    def activate_side_field(self,
                            player: Player,
                            name: SideFieldName,
                            count: int,
                            amount: int | None = None) -> bool:
        """指定プレイヤーのサイドフィールド効果を直接発動する（シナリオ構築・ダメージ計算検証用）。

        `set_*`/`activate_*` の動詞の使い分けは `set_ailment` のdocstringを参照。
        天候・地形と異なり `count` に既定値を設けていないのは意図的：サイドフィールド効果は
        壁技（リフレクター等、5ターン）・設置技（まきびし等、1層ずつ増加）・遅延効果
        （みらいよち等、発動までのターン数）が同じ `SideFieldName` に混在しており、`count` の
        意味が効果ごとに大きく異なる（`data/field/side_field.py` を参照）。単一の既定値を
        設けると誤った値でシナリオを構築してしまう恐れがあるため、呼び出し側に明示を求めている。

        既知の制約: 内部では `SideFieldManager.activate()`（`core/field_manager.py`
        `StackableFieldManager.activate()`）を使う。まきびし・どくびし等の重ね掛け
        （既にアクティブでも `max_count` 未満なら `count` を+1する挙動）に対応するため
        意図的にこちらを使っており、`SideFieldManager.apply()` （`Event.ON_MODIFY_DURATION`
        を発火し「ひかりのねんど」等による壁技の持続ターン延長を反映できるが、既にアクティブ
        な場合は無条件で失敗し重ね掛けに対応しない）は使っていない。そのため、リフレクター・
        ひかりのかべ・オーロラベールを「ひかりのねんど」持ちが張った状態を再現したい場合、
        `activate_side_field()` だけでは延長後のターン数を反映できない。実戦の壁技ハンドラ
        （`handlers/move_status.py` の `オーロラベール_set_side_field` 等）は `apply()` を
        使っており、この延長を反映する。延長後の挙動を検証したい場合は、延長後のターン数を
        呼び出し側で計算して `count` に渡すか、`run_move` 等で実際に技を使わせてシナリオを
        構築すること。

        Args:
            player: 発動対象のサイドを持つプレイヤー
            name: サイドフィールド効果名
            count: 層数・持続ターン数（効果による）。ねがいごと・みらいよち・はめつのねがいは、
                発動するまでに残っているターン終了の回数（使ったターンの終了前なら順に 2・3・3）
            amount: ねがいごとの回復量、みらいよち・はめつのねがいのダメージ（HPの実数値）。
                省略すると0。既に有効で発動に失敗したときは変えない

        Returns:
            bool: 発動に成功した場合True

        Raises:
            ValueError: 量を持たない効果に `amount` を渡した、または負の場合（盤面は変わらない）
        """
        if amount is not None and (amount < 0 or name not in ("ねがいごと", "みらいよち", "はめつのねがい")):
            raise ValueError(f"amount の指定が不正です: {name} {amount}")
        side = self.get_side(player)
        if not side.activate(name, count):
            return False
        if amount is not None:
            field = side.get(name)
            if name == "ねがいごと":
                field.heal = amount
            else:
                field.damage = amount
        return True

    def set_item(self, target: Pokemon, name: ItemName, source: Pokemon | None = None) -> bool:
        """ポケモンの持ち物を直接設定する（シナリオ構築・ダメージ計算検証用）。

        Args:
            target: 持ち物を設定するポケモン
            name: 設定後の持ち物名（空文字列の場合は持ち物を外す）
            source: 変更の原因となったポケモン（例: 交換元のポケモン、技の使用者など）

        Returns:
            bool: 設定に成功した場合True
        """
        return self.item_manager.set_item(target, name, source=source)

    def roll_damage(self,
                    attacker: Pokemon,
                    defender: Pokemon,
                    move: Move | MoveName,
                    critical: bool = False) -> int:
        """ダメージを計算してランダムに1つ選択する。

        外部問い合わせ用。技実行と同じ前処理（技ハンドラ登録・タイプ/分類解決・
        かたやぶり適用）を施す。

        Args:
            attacker: 攻撃側のポケモン
            defender: 防御側のポケモン
            move: 使用する技（MoveオブジェクトまたはID文字列）
            critical: 急所に当たるかどうか

        Returns:
            int: 計算されたダメージ値
        """
        if isinstance(move, str):
            move = Move(move)
        with self._prepare_move_for_query(attacker, defender, move):
            return self.damage_calculator.roll_damage(
                attacker, defender, move, critical=critical
            )

    def calc_damages(self,
                     attacker: Pokemon,
                     defender: Pokemon,
                     move: Move | MoveName,
                     critical: bool = False) -> list[int]:
        """可能なダメージ値のリストを計算する。

        外部問い合わせ用。技実行と同じ前処理（技ハンドラ登録・タイプ/分類解決・
        かたやぶり適用）を施す。

        乱数によるダメージ幅を考慮した全ての可能なダメージ値を返します。

        Args:
            attacker: 攻撃側のポケモン
            defender: 防御側のポケモン
            move: 使用する技（MoveオブジェクトまたはID文字列）
            critical: 急所に当たるかどうか

        Returns:
            list[int]: 可能なダメージ値のリスト

        Raises:
            ValueError: attacker が場に出ていない場合。技・持ち物によらず常に
                同じ契約とするため、威力0になる経路（持ち物なしのなげつける等）より
                先に判定する。
        """
        if attacker not in self.actives:
            raise ValueError(f"{attacker.name} は場に出ていないため、ダメージを計算できません。")
        if isinstance(move, str):
            move = Move(move)
        with self._prepare_move_for_query(attacker, defender, move):
            return self.damage_calculator.calc_damages(
                attacker, defender, move, critical=critical
            )

    def calc_move_base_power(self,
                             attacker: Pokemon,
                             defender: Pokemon,
                             move: Move | MoveName) -> int:
        """現在の状況における技固有の基礎威力を計算する。

        外部問い合わせ用。技実行と同じ前処理（技ハンドラ登録・タイプ/分類/
        基礎威力の解決・かたやぶり適用）を施し、けたぐり・はきだす・アクロバット・
        アシストパワー・ウェザーボール等、技固有の状況で基礎威力自体が変わる
        技の変動までを含む基礎威力を返す。特性・持ち物・天候等の
        ON_CALC_POWER_MODIFIER による補正とテラスタル時の威力60底上げは
        含まない。それらを含む値は :meth:`calc_move_power` を使用する。

        Args:
            attacker: 攻撃側のポケモン
            defender: 防御側のポケモン
            move: 使用する技（MoveオブジェクトまたはID文字列）

        Returns:
            int: 技固有の変動を解決後の基礎威力。威力を持たない技は 0。
                連続技は1撃目の威力

        Note:
            プレゼントのように乱数で威力が決まる技はデータ上の威力のまま返す。
        """
        if isinstance(move, str):
            move = Move(move)
        with self._prepare_move_for_query(attacker, defender, move):
            return move.base_power or 0

    def calc_move_power(self,
                        attacker: Pokemon,
                        defender: Pokemon,
                        move: Move | MoveName) -> int:
        """現在の状況における技の最終威力を計算する。

        外部問い合わせ用。技実行と同じ前処理（技ハンドラ登録・タイプ/分類/基礎威力の
        解決・かたやぶり適用）を施したうえで、けたぐり・アクロバット等の技固有の
        基礎威力変動、特性・持ち物・天候等の威力補正（ON_CALC_POWER_MODIFIER）、
        テラスタル時の威力60底上げまで含めた、ダメージ式に入る威力を返す。
        技固有の基礎威力変動のみ（特性・持ち物補正を含まない値）は
        :meth:`calc_move_base_power` を使用する。

        Args:
            attacker: 攻撃側のポケモン
            defender: 防御側のポケモン
            move: 使用する技（MoveオブジェクトまたはID文字列）

        Returns:
            int: 最終威力。威力を持たない技（変化技・固定ダメージ技等）は 0。
                連続技は1撃目の威力

        Note:
            プレゼントのように乱数で威力が決まる技はデータ上の威力のまま返す。
        """
        if isinstance(move, str):
            move = Move(move)
        with self._prepare_move_for_query(attacker, defender, move):
            return self.damage_calculator.calc_final_power(attacker, defender, move)

    @contextmanager
    def _prepare_move_for_query(self,
                                attacker: Pokemon,
                                defender: Pokemon,
                                move: Move):
        """外部問い合わせ用に技実行と同じ前処理を施し、終了時に元へ戻す。"""
        relevant_events = (
            Event.ON_MODIFY_MOVE_TYPE,
            Event.ON_MODIFY_MOVE_CATEGORY,
            Event.ON_MODIFY_BASE_POWER,
            Event.ON_SETUP_MOVE,
        )
        if (
            not move.data.handlers
            and not any(event in self.events.handlers for event in relevant_events)
        ):
            yield
            return

        original_type, original_category = move.type, move.category
        original_base_power = move.base_power
        ctx = AttackContext(attacker=attacker, defender=defender, move=move)
        move.register_handlers(self.events, attacker)
        try:
            try:
                # メガソーラー等、技のタイプ・分類解決に影響する実行環境を先に適用する。
                self.events.emit(Event.ON_SETUP_MOVE, ctx)
                # MoveExecutor と同じ基準値を使う。タイプは data.type、分類は現在値で
                # 解決する非対称な仕様も、技実行時の挙動をそのまま踏襲する。
                move.type = self.events.emit(
                    Event.ON_MODIFY_MOVE_TYPE, ctx, value=move.data.type
                )
                move.category = self.events.emit(
                    Event.ON_MODIFY_MOVE_CATEGORY, ctx, value=move.category
                )
                # はきだす・なげつける等、技固有の状況で決まる基礎威力を解決する。
                move.base_power = self.move_executor.resolve_base_power(ctx)
                yield
            finally:
                self.events.emit(Event.ON_TEARDOWN_MOVE, ctx)
        finally:
            move.unregister_handlers(self.events, attacker)
            move.type, move.category = original_type, original_category
            move.base_power = original_base_power

    def has_interrupt(self) -> bool:
        """割り込みフラグが設定されているか確認。

        Returns:
            いずれかのプレイヤーに割り込みフラグがある場合True
        """
        return any(state.has_interrupt() for state in self._player_states)

    def is_new_turn(self) -> bool:
        """新しいターンの開始かどうかを判定する。

        Returns:
            現在のターンが開始されたばかりで、まだ行動が実行されていない場合True
        """
        return not self.has_interrupt()

    def run_switch(self, player: Player, new: Pokemon, emit: bool = True):
        """ポケモンを交代（SwitchManagerへの委譲）。

        Args:
            player: 交代を行うプレイヤー
            new: 場に出す新しいポケモン
            emit: ON_SWITCH_INイベントを発火する場合True
        """
        self.switch_manager.run_switch_at(self.index_of(player), new, emit)

    def end_turn(self) -> None:
        """ターン終了処理（ON_TURN_ENDイベント）のみを発火する（シナリオ構築・検証用）。

        通常のターン進行は `step()` が内部でこのイベントも含めて実行するため、
        対戦を進めながら使う分にはこのメソッドは不要。技を使わず状態異常・天候・
        揮発性状態などのターン終了時効果（毒ダメージ・やけど回復阻害・天候ダメージ等）
        だけを単体で検証したい場合に使う。
        """
        self.events.emit(Event.ON_TURN_END)

    def add_event_log(self,
                      source: Player | Pokemon | int,
                      log: LogCode,
                      payload: Payload | None = None):
        """イベントログを追加。

        Args:
            source: Player または Pokemon インスタンス、またはプレイヤーインデックス
            log: イベントの内容を表すLogCode列挙値
            payload: イベントの詳細情報（必要に応じて）
        """
        if isinstance(source, int):
            idx = source
            pokemon = None
        else:
            idx = self.index_of_source(source)
            pokemon = source.name if isinstance(source, Pokemon) else None
        self.event_logger.add(self.turn, idx, log, payload, pokemon)

    def get_event_logs(self, turn: int | None = None) -> dict[Player, list]:
        """指定したターンの全プレイヤーのイベントログを取得。

        Args:
            turn: ターン番号（Noneの場合は現在のターン）

        Returns:
            Playerをキーとしたイベントログ(EventLog)のリストの辞書
        """
        if turn is None:
            turn = self.turn
        return {player: self.event_logger.get(turn, i)
                for i, player in enumerate(self.players)}

    def add_ability_disabled_reason(self, mon: Pokemon, reason: AbilityDisabledReason) -> bool:
        """特性の無効化理由を追加する（AbilityManagerへの委譲）。"""
        return self.ability_manager.add_disabled_reason(mon, reason)

    def remove_ability_disabled_reason(self, mon: Pokemon, reason: AbilityDisabledReason) -> bool:
        """特性の無効化理由を削除する（AbilityManagerへの委譲）。"""
        return self.ability_manager.remove_disabled_reason(mon, reason)

    def add_item_disabled_reason(self, mon: Pokemon, reason: ItemDisabledReason) -> bool:
        """道具の無効化理由を追加する（ItemManagerへの委譲）。"""
        return self.item_manager.add_disabled_reason(mon, reason)

    def remove_item_disabled_reason(self, mon: Pokemon, reason: ItemDisabledReason) -> bool:
        """道具の無効化理由を削除する（ItemManagerへの委譲）。"""
        return self.item_manager.remove_disabled_reason(mon, reason)

    def gain_item(self, target: Pokemon, name: ItemName) -> bool:
        """対象のポケモンにアイテムを得させる（ItemManagerへの委譲）。

        Args:
            target: アイテムを得るポケモン
            name: 得るアイテムの名前

        Returns:
            bool: アイテムを得ることに成功した場合True（既にアイテムを
                持っている場合はFalse）
        """
        return self.item_manager.gain_item(target, name)

    def remove_item(self,
                    target: Pokemon,
                    source: Pokemon | None = None,
                    *,
                    track_loss: bool = True) -> bool:
        """対象のアイテムを失わせる（ItemManagerへの委譲）。

        Args:
            target: アイテムを失うポケモン
            source: 変更の発生源となるポケモン
            track_loss: True の場合、last_lost_item_name を更新し
                リサイクル・しゅうかく・ものひろい等の復元/拾得対象にする。
                はたきおとす・やきつくす・ふしょくガス等、場に存在したまま
                消滅する扱いの効果では False を指定する

        Returns:
            bool: 取り外しに成功した場合True
        """
        return self.item_manager.remove_item(target, source=source, track_loss=track_loss)

    def swap_items(self,
                  *,
                  source: Pokemon | None = None,
                  ignore_sticky_hold: bool = False) -> bool:
        """場に出ている2体のアイテムを入れ替える（ItemManagerへの委譲）。

        Args:
            source: 交換の発生源となるポケモン（トリック・すりかえ・どろぼう等の
                使用者）。ねんちゃくを持つポケモン自身がこの交換を起こした場合
                （= source が対象自身と同一の場合）は、ねんちゃくの効果は
                発動しない（自分から道具を交換するときは防がれない）
            ignore_sticky_hold: True の場合、ねんちゃくによる奪取阻止のみを
                無視する（むしくい・ついばむが対象をひんしにさせた場合の
                第五世代以降の仕様）

        Returns:
            bool: 入れ替えに成功した場合True
        """
        return self.item_manager.swap_items(source=source, ignore_sticky_hold=ignore_sticky_hold)

    def take_item(self, target: Pokemon, *, ignore_sticky_hold: bool = False) -> bool:
        """対象のアイテムを奪う（ItemManagerへの委譲）。

        Args:
            target: アイテムを奪われるポケモン
            ignore_sticky_hold: True の場合、ねんちゃくによる奪取阻止のみを
                無視する（むしくい・ついばむが対象をひんしにさせた場合の
                第五世代以降の仕様）

        Returns:
            bool: 奪取に成功した場合True
        """
        return self.item_manager.take_item(target, ignore_sticky_hold=ignore_sticky_hold)

    def consume_item(self, target: Pokemon, *, track_loss: bool = True) -> bool:
        """ポケモンの道具を消費する（ItemManagerへの委譲）。

        きのみを消費する場合は食べたフラグを立ててから remove_item を呼ぶ。

        Args:
            target: アイテムを消費するポケモン
            track_loss: True の場合、last_lost_item_name を更新し
                リサイクル・しゅうかく・ものひろい等の復元/拾得対象にする。
                割れたふうせん等、対象外にすべき場合は False を指定する

        Returns:
            bool: 消費に成功した場合True
        """
        return self.item_manager.consume_item(target, track_loss=track_loss)

    def resolve_secondary_chance(
        self,
        ctx: EventContext | AttackContext,
        chance: float,
        *,
        target: Literal["attacker", "defender"] = "defender",
    ) -> float:
        """追加効果補正後の実効確率を返す。

        主に `handlers/*.py`（追加効果の実装）から、ハンドラ関数の引数として
        受け取った ctx をそのまま渡して呼び出す想定の API。ctx の型
        （`EventContext` / `AttackContext`）はいずれも `jpoke.core` から
        `from jpoke.core import EventContext, AttackContext` でインポートできる
        （`jpoke.core.__init__` で再エクスポート済み）。自作のハンドラ関数に
        型注釈を付けたい場合はこの経路を使う。

        Args:
            ctx: コンテキスト（攻撃フローの場合は通常 AttackContext）
            chance: 補正前の追加効果発動確率
            target: 追加効果の対象ロール。"defender"（既定）は相手（防御側）に対する
                追加効果、"attacker" は自分自身に対する追加効果（例: コメットパンチの
                自分のこうげき上昇）を表す。りんぷん・おんみつマントは target="attacker"
                のときは反応しない（一次情報どおり、使用者自身の能力変化はりんぷん・
                おんみつマントで防げないため）。ちからずく・てんのめぐみはこの値に
                関わらず常に反応する。ctx が AttackContext でない場合（例: テストで
                option.effect_chance_threshold のみを検証する呼び出し）は target を
                反映できないため無視する。
        """
        if self.test_option.secondary_chance is not None:
            return self.test_option.secondary_chance
        if hasattr(ctx, "secondary_effect_target"):
            ctx = ctx.derive(secondary_effect_target=target)
        chance = self.events.emit(Event.ON_MODIFY_SECONDARY_CHANCE, ctx, chance)
        threshold = self.option.effect_chance_threshold
        if threshold is not None and chance < threshold:
            return 0.0
        return chance

    def get_log_lines(self, turn: int | None | Literal["all"] = None) -> list[str]:
        """指定したターンのログを整形した文字列のリストとして返す。

        出力先（print / logging / GUI 等）を呼び出し側に委ねるための API。
        `print_logs` はこのメソッドの結果を print するだけの薄いラッパー。

        Args:
            turn: ターン番号。Noneの場合は現在のターンのみ、`"all"` の場合は
                1ターン目から現在のターンまでの全ログを返す

        Returns:
            list[str]: 整形済みログ行のリスト
        """
        if turn == "all":
            target_turns = None
        else:
            target_turns = self.turn if turn is None else turn

        lines = []
        for log in self.event_logger.logs:
            if target_turns is not None and log.turn != target_turns:
                continue
            player = self.players[log.idx]
            lines.append(f"Turn {log.turn} : {player.username} : {log.pokemon or ''} : {log.render()}")
        return lines

    def print_logs(self, turn: int | None | Literal["all"] = None):
        """指定したターンのログを整形して出力する（`get_log_lines` の互換ラッパー）。

        Args:
            turn: ターン番号。Noneの場合は現在のターンのみ、`"all"` の場合は
                1ターン目から現在のターンまでの全ログを出力する
        """
        for line in self.get_log_lines(turn):
            print(line)

    def remove_all_volatiles(self, mon: Pokemon):
        """対象のポケモンからすべての揮発性状態を解除する（VolatileManagerへの委譲）。"""
        self.volatile_manager.remove_all(mon)

    # ── poke-env 互換 ───────────────────────────────────────────

    @property
    def finished(self) -> bool:
        """poke-env 互換: 対戦が終了しているかどうか。

        `self.winner` は `judge_winner()` を呼んだ時点で初めて遅延判定・
        キャッシュされるため、`judge_winner()` を一度も呼ばずに `self.winner`
        だけを参照すると、TODスコアで実際には決着している対戦でも
        `None` のままになる。そのため単純な `self.winner is not None` ではなく、
        `judge_winner()` を経由して判定する。
        """
        return self.judge_winner() is not None

    def won(self, player: Player) -> bool:
        """poke-env 互換: 指定したプレイヤーが勝利したかどうか。

        poke-env の `won` は引数なしのプロパティで、未終了時は None を返す
        （`bool | None`）。jpoke は完全情報でプレイヤー視点が固定されないため、
        Player を引数に取るメソッドとして提供する（意図的な差異）。
        未終了時に False を返す点も poke-env（None）と異なる。

        Args:
            player: 判定対象のプレイヤー
        """
        return self.winner is player

    def lost(self, player: Player) -> bool:
        """poke-env 互換: 指定したプレイヤーが敗北したかどうか。

        `won` と同様、poke-env とはシグネチャ・未終了時の戻り値が異なる（意図的な差異）。

        Args:
            player: 判定対象のプレイヤー
        """
        return self.winner is not None and self.winner is not player

    @property
    def active_pokemon(self) -> Pokemon | None:
        """poke-env 互換: observer 視点の場のポケモン。

        observer が設定されていない場合は先頭のポケモン（`actives[0]`）を返す。
        """
        if self.observer_index is not None:
            return self.state(self.observer_index).active
        return self.actives[0] if self.actives else None

    @property
    def opponent_active_pokemon(self) -> Pokemon | None:
        """poke-env 互換: observer から見た相手側の場のポケモン。

        observer が設定されていない場合は2番目のポケモン（`actives[1]`）を返す。
        """
        if self.observer_index is not None:
            return self.state(1 - self.observer_index).active
        return self.actives[1] if len(self.actives) > 1 else None

    @property
    def side_conditions(self) -> dict:
        """poke-env 互換: observer 側のサイドフィールド状態（`side_managers[i].fields` のエイリアス）。"""
        if self.observer_index is not None:
            idx = self.observer_index
            return self.side_managers[idx].fields
        return {}

    @property
    def team(self) -> list[Pokemon]:
        """poke-env 互換: observer 側のチーム。

        poke-env は `Dict[str, Pokemon]` を返すが、jpoke は list のまま返す（ユーザー判断）。
        """
        if self.observer_index is not None:
            return self.state(self.observer_index).team
        return []

    @property
    def available_moves(self) -> list[Move]:
        """poke-env 互換: observer が選択可能な技のリスト。

        `available_commands` の通常技コマンド（MOVE_i）を `command_to_move` で
        Move に変換する。テラスタル・メガシンカ等、同じ技のバリアントコマンドは
        重複を避けるため含めない。技コマンドが1つもない場合（わるあがきのみ）は
        わるあがきを1件返す。
        """
        if self.observer_index is None:
            return []
        observer = self.players[self.observer_index]
        commands = self.available_commands(observer)
        moves = [
            self.command_to_move(observer, cmd)
            for cmd in commands
            if cmd.is_regular_move
        ]
        if not moves and Command.STRUGGLE in commands:
            moves = [self.command_to_move(observer, Command.STRUGGLE)]
        return moves

    @property
    def available_switches(self) -> list[Pokemon]:
        """poke-env 互換: observer が交代可能なポケモンのリスト。

        `available_commands` の交代コマンド（SWITCH_i）からチームの該当ポケモンを抽出する。
        """
        if self.observer_index is None:
            return []
        commands = self.available_commands(self.players[self.observer_index])
        team = self.state(self.observer_index).team
        return [team[cmd.index] for cmd in commands if cmd.is_switch]
