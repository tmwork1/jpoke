"""性能改善の前後でバトルログが完全一致することを確認するスクリプト。

fuzz 用の `dump_battle_log.run_and_dump`（シード付きランダムパーティ）で
RandomPlayer と木探索プレイヤーの対戦を実行し、シードごとのログのハッシュを
JSON に保存・比較する。挙動を変えない最適化の検証に使う。

使い方（比較したい2つのソースツリーで、それぞれ PYTHONPATH を切り替えて実行する）:
    PYTHONPATH=<基準ツリー>/src python scripts/perf/compare_logs.py --out base.json
    PYTHONPATH=src python scripts/perf/compare_logs.py --out new.json --compare base.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fuzz"))

from dump_battle_log import run_and_dump  # noqa: E402


def _run(args: tuple[str, int]) -> tuple[str, str]:
    kind, seed = args
    try:
        text = run_and_dump(seed, player_kind=kind,
                            max_turns=100 if kind == "random" else 20,
                            n_pokemon=6 if kind == "random" else 3)
    except Exception as exc:  # 例外も「同じ例外が出ること」として比較対象にする
        text = f"EXCEPTION: {type(exc).__name__}: {exc}"
    return f"{kind}:{seed}", hashlib.sha256(text.encode()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--random-seeds", type=int, default=230)
    parser.add_argument("--tree-seeds", type=int, default=30)
    parser.add_argument("--out", type=Path, required=True, help="ハッシュの保存先 JSON")
    parser.add_argument("--compare", type=Path, help="比較対象の JSON（指定時は差分を報告）")
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    jobs = ([("random", s) for s in range(args.random_seeds)]
            + [("tree_search", s) for s in range(args.tree_seeds)])
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        result = dict(ex.map(_run, jobs, chunksize=4))
    args.out.write_text(json.dumps(result, indent=0, sort_keys=True), encoding="utf-8")
    print(f"{len(result)} バトルのログハッシュを {args.out} に保存しました")

    if args.compare:
        base = json.loads(args.compare.read_text(encoding="utf-8"))
        diff = sorted(k for k in result if base.get(k) != result[k])
        if diff:
            print(f"不一致 {len(diff)} 件: {diff[:20]}")
            sys.exit(1)
        print("すべて一致")


if __name__ == "__main__":
    main()
