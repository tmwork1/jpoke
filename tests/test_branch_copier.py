"""盤面の保存・復元（`Battle.branch_copier()` / `BattleSnapshot`）の単体テスト。

`branch_copier().next()` が返す盤面が、毎回 `copy()` した盤面と状態・乱数系列・
派生回数の進み方まで一致することを、盤面全体の構造比較で確認する。
"""
import enum
import types

import pytest

from jpoke import Battle, Player
from jpoke.core import BattleSnapshot, SnapshotError
from jpoke.enums import Command
from jpoke.model import Pokemon
from jpoke.players import MinimaxPlayer

from . import test_utils as t

def _fingerprint(battle: Battle, skip_keys: tuple[str, ...] = ()):
    """盤面全体の状態を、参照関係（同一性）も含めて比較可能な値に変換する。

    盤面が所有するオブジェクトは初出順の番号で参照関係を表し、複製間で共有される
    オブジェクト（関数・マスタデータ・Player 等）は id で表す。乱数生成器は内部状態で比較する。
    skip_keys に指定した盤面自体の属性は比較対象から外す。
    """
    ids: dict[int, int] = {}

    def walk(x):
        tx = type(x)
        if tx in (int, bool, str, bytes, type(None)):
            return x
        if tx is float:
            return ("float", repr(x))
        if isinstance(x, enum.Enum):
            return ("enum", repr(x))
        if isinstance(x, (types.FunctionType, types.MethodType, types.BuiltinFunctionType,
                          type, Player)):
            return ("shared", id(x))
        if tx.__module__.startswith("jpoke.data"):
            return ("shared", id(x))
        if hasattr(x, "getstate") and hasattr(x, "setstate"):
            return ("random", x.getstate())
        if id(x) in ids:
            return ("ref", ids[id(x)])
        ids[id(x)] = len(ids)
        if isinstance(x, (list, tuple)):
            return (tx.__name__, [walk(v) for v in x])
        if isinstance(x, dict):
            return ("dict", [(walk(k), walk(v)) for k, v in x.items()])
        if isinstance(x, (set, frozenset)):
            return (tx.__name__, sorted(repr(v) for v in x))
        # 属性の並びは複製の仕方で変わりうるため属性名順で比較する
        return (tx.__qualname__, [(k, walk(v)) for k, v in sorted(vars(x).items())
                                  if x is not battle or k not in skip_keys])

    return walk(battle)

def _reference(battle: Battle) -> Battle:
    """比較用に、複製元と同じ状態（複製の深さも含む）の盤面を作る。"""
    ref = battle.copy()
    ref.copy_depth = battle.copy_depth
    return ref

def _setup() -> Battle:
    """状態変化の多い盤面を用意する（持ち物・特性・場の効果・揮発状態が絡む）。"""
    battle = t.start_battle(
        team0=[
            Pokemon("ガブリアス", ability_name="さめはだ", item_name="ゴツゴツメット",
                    move_names=["じしん", "げきりん", "ステルスロック", "つるぎのまい"]),
            Pokemon("サーフゴー", ability_name="おうごんのからだ", item_name="たべのこし",
                    move_names=["ゴールドラッシュ", "シャドーボール", "わるだくみ", "じこさいせい"]),
        ],
        team1=[
            Pokemon("キョジオーン", ability_name="きよめのしお", item_name="たべのこし",
                    move_names=["しおづけ", "じこさいせい", "てっぺき", "のろい"]),
            Pokemon("ドラパルト", ability_name="クリアボディ", item_name="きあいのタスキ",
                    move_names=["ドラゴンアロー", "とんぼがえり", "おにび", "でんじは"]),
        ],
    )
    # 結果を再現可能にするため乱数を固定する
    battle.seed = 1
    battle.random.seed(1)
    return battle

def _commands(battle: Battle) -> list[tuple[Command, Command]]:
    # 木探索の内側の手番と同様に、行動フェーズの合法手を交代要求なしで列挙する
    # （渡された盤面を変更しないよう複製上で列挙する）
    battle = battle.copy()
    p0, p1 = battle.players
    for pl in battle.players:
        battle.player_states[pl].required_command_type = "any"
    with battle.phase_context("action"):
        return [
            (c0, c1)
            for c0 in battle.available_commands(p0)
            for c1 in battle.available_commands(p1)
        ]

def _step(battle: Battle, c0: Command, c1: Command) -> None:
    battle.step({battle.players[0]: c0, battle.players[1]: c1})


def test_BattleSnapshot_restoreでstep後の盤面が保存時の状態に戻る():
    """保存した盤面を step で進めてから restore() すると、保存時と同じ状態に戻る。"""
    battle = _setup()
    work = battle.copy()
    # 乱数生成器・ログは保存対象外（呼び出し側が設定し直す）のため比較から外す
    skip = Battle._CLONE_KEYS
    before = _fingerprint(work, skip)
    snapshot = BattleSnapshot(work, battle, skip_keys=skip)
    assert snapshot.n_objects > 0
    for c0, c1 in _commands(battle)[:6]:
        _step(work, c0, c1)
        assert _fingerprint(work, skip) != before
        snapshot.restore()
        assert _fingerprint(work, skip) == before


def test_BattleSnapshot_複製元と構造が対応しない盤面はSnapshotErrorになる():
    """複製元と対応の取れない盤面は保存の要否を判定できないため、明示的に失敗する。"""
    battle = _setup()
    work = battle.copy()
    work.player_states[work.players[0]].selected_indexes.append(99)
    with pytest.raises(SnapshotError):
        BattleSnapshot(work, battle, skip_keys=Battle._CLONE_KEYS)


def test_MinimaxPlayer_分岐盤面の使い回しで探索結果がcopyと一致する():
    """作業用盤面を使い回す探索（既定）と、分岐ごとに copy() する探索の評価値が一致する。"""

    class CopyEachBranch(MinimaxPlayer):
        """分岐ごとに copy() する従来方式（比較用）。"""

        def _branch_sim(self, battle: Battle) -> Battle:
            return battle.copy(reseed=True, copy_logs=False)

    def run(cls) -> tuple[list, list]:
        p0 = cls(username="A", max_plies=2)
        p1 = cls(username="B", max_plies=2)
        p0.team = [Pokemon("ガブリアス", move_names=["じしん", "つるぎのまい"]),
                   Pokemon("サーフゴー", move_names=["ゴールドラッシュ", "わるだくみ"])]
        p1.team = [Pokemon("キョジオーン", move_names=["しおづけ", "てっぺき"]),
                   Pokemon("ドラパルト", move_names=["ドラゴンアロー", "とんぼがえり"])]
        battle = Battle(p0, p1, n_selected=2, seed=7)
        battle.start()
        for pl in battle.players:
            for mon in battle.player_states[pl].team:
                for move in mon.moves:
                    move.revealed = True
                mon.revealed = True
        scores = []
        for _ in range(2):
            if battle.judge_winner() is not None:
                break
            obs = battle.build_observation(p0, copy_logs=False)
            with obs.phase_context("action"):
                scores.append(p0.evaluate_commands(obs))
            battle.step()
        return scores, [repr(c) for c in battle.command_log]

    assert run(MinimaxPlayer) == run(CopyEachBranch)


def test_branch_copier_copy_logsとreseedの指定がcopyと一致する():
    """reseed=False・copy_logs=True でも copy() と同じ盤面（乱数・ログを含む）になる。"""
    battle = _setup()
    ref = _reference(battle)
    copier = battle.branch_copier(reseed=False, copy_logs=True)
    for c0, c1 in _commands(battle)[:6]:
        sim = copier.next()
        expected = ref.copy(reseed=False, copy_logs=True)
        assert _fingerprint(sim) == _fingerprint(expected)
        assert len(sim.event_logger.logs) == len(battle.event_logger.logs)
        _step(sim, c0, c1)
        _step(expected, c0, c1)
        assert _fingerprint(sim) == _fingerprint(expected)
    assert battle.random.getstate() == ref.random.getstate()


def test_branch_copier_nextは同じ作業用盤面を使い回す():
    """2回目以降の next() は新しい盤面を作らず、1回目と同じオブジェクトを返す。"""
    battle = _setup()
    copier = battle.branch_copier(reseed=True, copy_logs=False)
    first = copier.next()
    mons = [mon for pl in first.players for mon in first.player_states[pl].team]
    (c0, c1), *_ = _commands(battle)
    _step(first, c0, c1)
    second = copier.next()
    assert second is first
    assert [mon for pl in second.players for mon in second.player_states[pl].team] == mons


def test_branch_copier_nextは毎回copyと同じ盤面と乱数系列を返す():
    """step で盤面を進めた後の next() が、同じ時点で copy() した盤面と完全に一致する。"""
    battle = _setup()
    # 複製元の派生回数の進み方も比べるため、同じ状態の参照用の複製元を用意する
    ref = _reference(battle)
    copier = battle.branch_copier(reseed=True, copy_logs=False)
    for c0, c1 in _commands(battle):
        sim = copier.next()
        expected = ref.copy(reseed=True, copy_logs=False)
        assert _fingerprint(sim) == _fingerprint(expected)
        _step(sim, c0, c1)
        _step(expected, c0, c1)
        assert _fingerprint(sim) == _fingerprint(expected)
    assert battle._reseed_count == ref._reseed_count


def test_branch_copier_保存できない盤面では毎回copyする方式に切り替わる(monkeypatch):
    """状態を保存できない場合も、next() は copy() と同じ盤面を返し続ける。"""
    import jpoke.core.branch_copier as branch_copier

    def raise_error(*args, **kwargs):
        raise SnapshotError("test")

    monkeypatch.setattr(branch_copier, "BattleSnapshot", raise_error)
    battle = _setup()
    ref = _reference(battle)
    copier = battle.branch_copier(reseed=True, copy_logs=False)
    sims = []
    for c0, c1 in _commands(battle)[:3]:
        sim = copier.next()
        expected = ref.copy(reseed=True, copy_logs=False)
        assert _fingerprint(sim) == _fingerprint(expected)
        _step(sim, c0, c1)
        sims.append(sim)
    assert len({id(sim) for sim in sims}) == len(sims)


def test_branch_copier_分岐の中で入れ子に分岐しても復元できる():
    """分岐盤面からさらに branch_copier で分岐（2手読み相当）しても、外側の復元が正しい。"""
    battle = _setup()
    ref = _reference(battle)
    outer = battle.branch_copier(reseed=True, copy_logs=False)
    for c0, c1 in _commands(battle)[:4]:
        sim = outer.next()
        expected = ref.copy(reseed=True, copy_logs=False)
        _step(sim, c0, c1)
        _step(expected, c0, c1)
        if sim.judge_winner() is not None:
            continue
        inner = sim.branch_copier(reseed=True, copy_logs=False)
        for d0, d1 in _commands(sim)[:4]:
            inner_sim = inner.next()
            inner_expected = expected.copy(reseed=True, copy_logs=False)
            _step(inner_sim, d0, d1)
            _step(inner_expected, d0, d1)
            assert _fingerprint(inner_sim) == _fingerprint(inner_expected)
        assert _fingerprint(sim) == _fingerprint(expected)


def test_branch_copier_複製元の状態を変更しない():
    """分岐を何度進めて復元しても、複製元は派生回数以外変わらない。"""
    battle = _setup()
    ref = _reference(battle)
    copier = battle.branch_copier(reseed=True, copy_logs=False)
    for c0, c1 in _commands(battle):
        _step(copier.next(), c0, c1)
    ref._reseed_count = battle._reseed_count
    assert _fingerprint(battle) == _fingerprint(ref)
