from __future__ import annotations
from typing import TYPE_CHECKING, Protocol
if TYPE_CHECKING:
    from jpoke.core import EventManager, Handler
    from jpoke.model import Pokemon

from jpoke.enums import DomainEvent, Event
from jpoke.types import AbilityDisabledReason, ItemDisabledReason
from jpoke.utils.copy_utils import _ATOMIC_TYPES, _EFFECT_COPIERS, fast_copy


class EffectData(Protocol):
    """効果データのプロトコル。

    各効果データクラス (AbilityData, ItemData, MoveData など) が
    実装すべきインターフェースを定義する。
    """
    name: str
    handlers: dict[Event | DomainEvent, Handler | list[Handler]]


class GameEffect:
    """ゲーム内効果の基底クラス。

    特性、道具、技、状態異常、フィールドなど、ハンドラを持ち
    有効/無効化や公開状態を管理する効果オブジェクトの共通基盤。

    Attributes:
        data: 効果のデータ (名前、ハンドラなど)
    """

    def __init__(self, data: EffectData) -> None:
        """GameEffect を初期化する。

        Args:
            data: 効果データ (AbilityData, ItemData など)
        """
        self.data: EffectData = data
        # 効果は作られた時点では既知の情報として扱う（相手に対して未公開にする処理は
        # バトル専用の状態のため PlayerState._hide_initial_effects() が担う）。
        self.revealed: bool = True
        # 無効化理由は不変の frozenset で持ち、変更時は新しい集合に置き換える
        # （盤面の複製で集合を作り直さずに共有できるようにするため）
        self._disabled_reasons: frozenset[AbilityDisabledReason | ItemDisabledReason] = frozenset()

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        # 盤面複製の高速経路（copy_utils.deepcopy_effects）が型から直接引けるよう登録する
        _EFFECT_COPIERS[cls] = cls.__deepcopy__

    def __deepcopy__(self, memo: dict):
        """効果オブジェクトを複製する（Ability/Item/Move/Field 等の共通実装）。

        盤面の複製で最も数が多いオブジェクト（1回あたり Field 約50・技 約25個）のため、
        通常は属性がすべて不変値（マスタデータ・スカラー・frozenset 等）であることを
        利用し、インスタンス辞書の一括複製だけで済ませる。可変な値を持つ場合は
        汎用の fast_copy に任せる（結果は fast_copy と同じ）。
        """
        cls = self.__class__
        new = cls.__new__(cls)
        memo[id(self)] = new
        state = self.__dict__
        for value in state.values():
            if type(value) not in _ATOMIC_TYPES:
                return fast_copy(self, new)
        new.__dict__ = state.copy()
        return new

    @property
    def base_name(self) -> str:
        """効果の元の名前を取得する。

        効果の有効/無効状態に関わらず、常に元の名前を返す。
        ログ記録やデバッグ時に使用する。

        Returns:
            効果の名前
        """
        return self.data.name

    @property
    def name(self) -> str:
        """効果の名前を取得する。

        効果が無効化されている場合は空文字を返す。
        有効な効果の名前のみが必要な場合に使用する。

        Returns:
            有効な場合は効果名、無効な場合は空文字
        """
        return self.data.name if self.enabled else ""

    @property
    def enabled(self) -> bool:
        """効果が有効かどうかを判定する。

        Returns:
            効果が有効な場合はTrue、無効な場合はFalse
        """
        return not self._disabled_reasons

    def enabled_ignoring(self, reasons: frozenset[str]) -> bool:
        """指定した無効化理由を除いたうえで、効果が有効かどうかを判定する。

        Args:
            reasons: 無視する無効化理由の集合

        Returns:
            指定理由を除いた無効化理由が存在しなければTrue
        """
        return not (self._disabled_reasons - reasons)

    @property
    def consumed(self) -> bool:
        """効果が自己無効化されているかを判定する。

        Returns:
            効果が自己無効化されている場合はTrue、そうでない場合はFalse
        """
        return "consumed" in self._disabled_reasons

    def add_disable_reason(self, reason: AbilityDisabledReason | ItemDisabledReason) -> None:
        """
        効果を無効にする理由を追加する。
        Args:
            reason: 無効化の理由を示すキー
        """
        self._disabled_reasons = self._disabled_reasons | {reason}

    def remove_disable_reason(self, reason: AbilityDisabledReason | ItemDisabledReason) -> None:
        """効果を有効にする理由を削除する。

        Args:
            reason: 有効化の理由を示すキー
        """
        if reason in self._disabled_reasons:
            self._disabled_reasons = self._disabled_reasons - {reason}

    def replace_disabled_reasons(self, reasons: set[AbilityDisabledReason | ItemDisabledReason]) -> None:
        """無効化の理由を置き換える。

        Args:
            reasons: 新しい無効化理由のセット
        """
        self._disabled_reasons = frozenset(reasons)

    def register_handlers(self,
                          events: EventManager,
                          subject: Pokemon | int) -> None:
        """イベントハンドラを登録する。

        効果が無効化されている場合は登録を行わない。

        Args:
            events: イベントマネージャー
            subject: ハンドラの対象となるポケモンまたは席 index
        """
        if not self.enabled:
            return

        for event, handler in self.data.handlers.items():
            if isinstance(handler, list):
                for h in handler:
                    events.on(event, h, subject)
            else:
                events.on(event, handler, subject)

    def unregister_handlers(self,
                            events: EventManager,
                            subject: Pokemon | int) -> None:
        """イベントハンドラを解除する。

        Args:
            events: イベントマネージャー
            subject: ハンドラの対象となるポケモンまたは席 index
        """
        for event, handler in self.data.handlers.items():
            if isinstance(handler, list):
                for h in handler:
                    events.off(event, h, subject)
            else:
                events.off(event, handler, subject)


_EFFECT_COPIERS[GameEffect] = GameEffect.__deepcopy__
