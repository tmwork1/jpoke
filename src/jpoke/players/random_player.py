"""合法手からランダムに選ぶだけのプレイヤー。

`Player.choose_command()` の既定実装（常に先頭のコマンドを選ぶ決定的挙動）の
代わりに使う、統計比較・ベースライン対戦向けの標準実装。
"""
from __future__ import annotations

from jpoke import Battle, Player
from jpoke.enums import Command

from .mixins import RandomSelectionMixin


class RandomPlayer(RandomSelectionMixin, Player):
    """比較対象・ベースラインとして使う、合法手からランダムに選ぶだけのプレイヤー。

    `battle.decision_random`（行動選択専用の乱数系列）を使って選ぶため、
    `Battle(seed=...)` による再現性を壊さない。`Player.battle_against()` で
    複数回対戦して統計比較する場合、既定の `Player.choose_command()`（常に
    先頭のコマンドを選ぶ決定的挙動）では展開の分散が潰れてしまうため、
    対戦相手やベースラインとしてこのクラスを使うとよい。選出も
    `Player.choose_selection()`（先頭から順に選出）の代わりに
    `RandomSelectionMixin` によってランダムに選ぶ。
    """

    @property
    def observation_copy_logs(self) -> bool:  # type: ignore[override]
        """観測にログを引き継ぐか（`Player.observation_copy_logs` 参照）。

        既定の `choose_command()` はログを参照しないため、引き継がずに高速化する。
        `choose_command()` を上書きしたサブクラスはログを参照しうるため、従来どおり引き継ぐ。
        """
        return type(self).choose_command is not RandomPlayer.choose_command

    def choose_command(self, battle: Battle) -> Command:
        """利用可能なコマンドから `battle.decision_random` でランダムに1つ選ぶ。"""
        return battle.decision_random.choice(battle.available_commands(self))
