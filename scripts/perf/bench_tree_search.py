"""木探索（MinimaxPlayer 同士）の対戦速度を測るベンチマーク。

1 step（1ターン分の行動決定と進行）あたりの所要時間と、盤面複製
（`Battle._clone`）1回あたりの所要時間を表示する。

使い方:
    python scripts/perf/bench_tree_search.py              # 3匹チーム・全員選出
    python scripts/perf/bench_tree_search.py --team6      # 6匹チームから3匹選出
    python scripts/perf/bench_tree_search.py --profile    # cProfile の上位を表示
"""
from __future__ import annotations

import argparse
import cProfile
import pstats
import time

from jpoke import Battle, Pokemon
from jpoke.players import MinimaxPlayer


def _mk(name: str, ability: str, item: str, moves: list[str]) -> Pokemon:
    return Pokemon(name, ability_name=ability, item_name=item, move_names=moves)


def _team1(n: int) -> list[Pokemon]:
    team = [
        _mk("ガブリアス", "さめはだ", "こだわりスカーフ", ["じしん", "げきりん", "ストーンエッジ", "つるぎのまい"]),
        _mk("サーフゴー", "おうごんのからだ", "たべのこし", ["ゴールドラッシュ", "シャドーボール", "わるだくみ", "じこさいせい"]),
        _mk("カイリュー", "マルチスケイル", "", ["しんそく", "じしん", "りゅうのまい", "はねやすめ"]),
        _mk("ミミッキュ", "ばけのかわ", "いのちのたま", ["じゃれつく", "シャドークロー", "かげうち", "つるぎのまい"]),
        _mk("ドドゲザン", "そうだいしょう", "", ["ドゲザン", "アイアンヘッド", "ふいうち", "つるぎのまい"]),
        _mk("ラウドボーン", "てんねん", "", ["フレアソング", "シャドーボール", "なまける", "おにび"]),
    ]
    return team[:n]


def _team2(n: int) -> list[Pokemon]:
    team = [
        _mk("ハバタクカミ", "こだいかっせい", "ブーストエナジー", ["ムーンフォース", "シャドーボール", "マジカルフレイム", "めいそう"]),
        _mk("キョジオーン", "きよめのしお", "たべのこし", ["しおづけ", "じこさいせい", "てっぺき", "のろい"]),
        _mk("ウーラオス(れんげき)", "ふかしのこぶし", "", ["すいりゅうれんだ", "インファイト", "アクアジェット", "とんぼがえり"]),
        _mk("ドラパルト", "クリアボディ", "", ["ドラゴンアロー", "ゴーストダイブ", "とんぼがえり", "おにび"]),
        _mk("ヘイラッシャ", "てんねん", "たべのこし", ["ウェーブタックル", "あくび", "ねむる", "まもる"]),
        _mk("イーユイ", "わざわいのたま", "こだわりメガネ", ["オーバーヒート", "あくのはどう", "だいもんじ", "テラバースト"]),
    ]
    return team[:n]


def play(seed: int, team6: bool, max_turns: int = 50) -> int:
    """1戦を実行し、進めた step 数を返す。"""
    n = 6 if team6 else 3
    p1 = MinimaxPlayer(username="A")
    p1.team = _team1(n)
    p2 = MinimaxPlayer(username="B")
    p2.team = _team2(n)
    battle = Battle(p1, p2, n_selected=3, seed=seed)
    battle.start()
    steps = 0
    while battle.judge_winner() is None and battle.turn < max_turns:
        battle.step()
        steps += 1
    return steps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=10)
    parser.add_argument("--team6", action="store_true", help="6匹チームから3匹選出する")
    parser.add_argument("--profile", action="store_true", help="cProfile の上位を表示する")
    args = parser.parse_args()

    clone_time = 0.0
    clone_count = 0
    orig_clone = Battle._clone

    def timed_clone(self, **kwargs):
        nonlocal clone_time, clone_count
        t = time.perf_counter()
        new = orig_clone(self, **kwargs)
        clone_time += time.perf_counter() - t
        clone_count += 1
        return new

    if args.profile:
        prof = cProfile.Profile()
        prof.enable()
        for seed in range(args.games):
            play(seed, args.team6)
        prof.disable()
        stats = pstats.Stats(prof)
        stats.sort_stats("tottime").print_stats(40)
        stats.sort_stats("cumulative").print_stats(40)
        return

    Battle._clone = timed_clone  # type: ignore[method-assign]
    t = time.perf_counter()
    steps = sum(play(seed, args.team6) for seed in range(args.games))
    total = time.perf_counter() - t
    Battle._clone = orig_clone  # type: ignore[method-assign]
    print(f"{args.games} 戦 / {steps} step / {total:.2f} 秒 / {total / steps * 1e3:.1f} ms/step")
    print(f"複製 {clone_count} 回 / {clone_time / clone_count * 1e6:.0f} us/回"
          f"（全体の {clone_time / total * 100:.0f}%）")


if __name__ == "__main__":
    main()
