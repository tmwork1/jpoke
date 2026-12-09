# mypyc 試験導入の結果（2026-12-10）

## 結論

- `core/` の大半（18 モジュール）を mypyc でコンパイルでき、**全テスト通過・バトルログ完全一致**
  （RandomPlayer 200 seed + 木探索 30 seed）を確認した。
- 速度向上は **約 1.2 倍前後**（盤面複製 CPU 時間の中央値 447µs → 372µs、
  calc_damages 49µs → 35µs、Minimax 27.4 → 24.6 ms/step）。計測時はマシンが別の学習ジョブで
  高負荷だったため数値は参考値。
- 当初見込み（1.5〜3 倍）に届かない主因: jpoke の盤面複製が `__dict__` 前提のため
  クラスを **非ネイティブ（通常の Python クラス）のまま** コンパイルしている。属性アクセスが
  C 構造体にならず、mypyc の主な利得が出ない。`model/`（Pokemon/Move 等）と `battle.py` が
  対象外なのも効いている。
- 現時点では **パッケージ既定のビルドには組み込まず**、実験用スクリプト
  `scripts/mypyc/build_mypyc.py` でコンパイル版ソースツリーを別に生成する形に留める。

## 使い方

```powershell
python scripts/mypyc/build_mypyc.py --out build/mypyc
python -m pytest -o pythonpath=build/mypyc/src tests/
$env:PYTHONPATH = "build/mypyc/src"   # 自前スクリプトから使う場合
```

Windows では Visual Studio Build Tools（C++）が必要（スクリプトが vswhere で vcvars64 を探す）。

## コンパイルのために本体側で直したこと（通常の Python 実行でも無害）

| 箇所 | 内容 | 理由 |
|---|---|---|
| `ability_manager._events` / `turn_controller._events` `_switch` | property に戻り値型注釈 | 注釈のない property で mypyc が内部エラー |
| `event_manager._sort_handlers` | クロージャのキー関数をやめ (priority, -speed, 元位置) のタプルをソート | 入れ子関数で mypyc が内部エラー。元位置を含めて安定ソートと同順 |
| `turn_controller` の勝敗確定判定 | `self._is_decided()` 経由に | mypy は `winner_index is None` の絞り込みを関数呼び出し後も保持するため、コンパイル版で `TypeError: None object expected; got int` |
| `event_manager.emit` 内の同判定 | ローカル変数に読み直す | 同上 |
| `move_executor` の `accuracy` | `int \| None` 注釈 | None からの型推論でエラー |

## 対象外にしたモジュールと理由

- `core/battle.py`: property の setter（`winner` 等）は非ネイティブクラスで未対応
- `core/player.py`, `model/effect.py`: Python 側でサブクラス化される。コンパイル済みメソッドが
  Python のサブクラスを self として受けない（`allow_interpreted_subclasses` でも解消せず）
- dataclass を含む `context.py` `handler.py` `lethal.py` `log_payload.py` `event_logger.py`
  `replay.py`: `TYPE_CHECKING` 下でのみ import した型名を実行時に解決しようとして
  `KeyError: 'Pokemon'`
- `model/` の残り: mypy の型エラーが残る（CI の mypy 対象は core のみ）

## さらに伸ばすなら

1. 盤面複製を `__dict__` 非依存の明示コピー（`__copy_state__`）に置き換え → ネイティブクラス化
   （ここが最大の伸びしろ）
2. `model/` の型エラー解消 → Pokemon/Move をコンパイル対象へ
3. dataclass モジュールは実行時 import に変える
4. パッケージ化する場合は setuptools + `mypycify` で wheel を作り、純 Python 版を
   フォールバックとして残す（`mypy_extensions` を実行時依存に追加が必要）

それまでは、効果の大きい **プロセス並列（自己対戦・根並列）** を優先する方が費用対効果が高い。
