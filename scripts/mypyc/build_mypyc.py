"""jpoke の一部モジュールを mypyc でコンパイルした「高速版のソースツリー」を作る実験用スクリプト。

リポジトリの `src/` は変更しない。`src/` を出力先にコピーし、コピー側で
対象モジュールのクラスに `@mypyc_attr(native_class=False, allow_interpreted_subclasses=True)`
を付けてからコンパイルする（jpoke の盤面複製は `__dict__` を前提にしているため、
クラスはネイティブクラスにせず通常の Python クラスのまま残す）。

使い方:
    python scripts/mypyc/build_mypyc.py --out build/mypyc
    # 出力された src を優先して import させる
    $env:PYTHONPATH = "build/mypyc/src"   # PowerShell
    python -m pytest -o pythonpath=build/mypyc/src tests/

必要なもの:
    - mypy（mypyc 同梱）と mypy_extensions
    - C コンパイラ。Windows では Visual Studio Build Tools（C++ ワークロード）。
      `cl` が PATH に無い場合は vswhere で vcvars64.bat を探して環境を設定する

コンパイル対象から外しているもの（理由は .internal/plan/mypyc_experiment.md）:
    - core/battle.py: property の setter（非ネイティブクラスでは未対応）
    - core/player.py, model/effect.py: Python 側でサブクラス化されるクラス
      （コンパイル済みメソッドが Python のサブクラスを self として受け付けない）
    - core の dataclass を含むモジュール: TYPE_CHECKING でのみ import した型名を
      実行時に解決しようとして失敗する
    - model/ の残り: mypy の型エラーが残っている（CI の mypy 対象は core のみ）

コンパイル版の .pyd は Python のバージョンごとに別物になる。使う Python で実行すること。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MODULES = [
    "jpoke/core/ability_manager.py",
    "jpoke/core/ailment_manager.py",
    "jpoke/core/command_manager.py",
    "jpoke/core/damage.py",
    "jpoke/core/event_manager.py",
    "jpoke/core/field_manager.py",
    "jpoke/core/item_manager.py",
    "jpoke/core/move_executor.py",
    "jpoke/core/observation_builder.py",
    "jpoke/core/player_state.py",
    "jpoke/core/query.py",
    "jpoke/core/speed_calculator.py",
    "jpoke/core/status_manager.py",
    "jpoke/core/switch_manager.py",
    "jpoke/core/turn_controller.py",
    "jpoke/core/volatile_manager.py",
    "jpoke/utils/copy_utils.py",
    "jpoke/utils/math.py",
]

# mypyc 用の mypy 設定（プロジェクトの [tool.mypy] と同じ方針で、対象外モジュールの
# 型エラーは黙殺する。annotation-unchecked の note も mypyc はエラー扱いするため無効化）
MYPY_INI = """[mypy]
python_version = {version}
ignore_missing_imports = True
check_untyped_defs = False
follow_imports = silent
disable_error_code = annotation-unchecked
"""

DECORATOR = "@mypyc_attr(native_class=False, allow_interpreted_subclasses=True)\n"
IMPORT = "from mypy_extensions import mypyc_attr\n"
# Enum / Protocol / NamedTuple / TypedDict / 例外クラスには付けない
SKIP_BASES = re.compile(
    r"\((?:[^)]*\b(?:Enum|IntEnum|StrEnum|Flag|Protocol|NamedTuple|TypedDict|Exception|Error)\b)"
)


def add_non_native_decorators(path: Path) -> int:
    """トップレベルのクラス定義に非ネイティブ指定のデコレータを付ける。"""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    out: list[str] = []
    count = 0
    for line in lines:
        if line.startswith("class ") and not SKIP_BASES.search(line):
            # 既存のデコレータ群より外側に置く
            pos = len(out)
            while pos > 0 and out[pos - 1].startswith("@"):
                pos -= 1
            out.insert(pos, DECORATOR)
            count += 1
        out.append(line)
    text = "".join(out)
    if count:
        m = re.search(r"^from __future__ import [^\n]+\n", text, flags=re.M)
        pos = m.end() if m else 0
        text = text[:pos] + IMPORT + text[pos:]
    path.write_text(text, encoding="utf-8", newline="\n")
    return count


def find_vcvars64() -> Path | None:
    """Visual Studio の vcvars64.bat を vswhere で探す。"""
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / (
        "Microsoft Visual Studio/Installer/vswhere.exe"
    )
    if not vswhere.exists():
        return None
    result = subprocess.run(
        [str(vswhere), "-latest", "-products", "*", "-property", "installationPath"],
        capture_output=True, text=True, check=False,
    )
    base = result.stdout.strip()
    if not base:
        return None
    path = Path(base) / "VC/Auxiliary/Build/vcvars64.bat"
    return path if path.exists() else None


def run_mypyc(src_dir: Path, modules: list[str]) -> None:
    """src_dir をカレントにして mypyc を実行する。"""
    env = dict(os.environ)
    # 生成される C ソースは UTF-8（日本語の文字列リテラルを含む）
    env["CL"] = (env.get("CL", "") + " /utf-8").strip()
    cmd = [sys.executable, "-m", "mypyc", *modules]
    if sys.platform == "win32" and shutil.which("cl") is None:
        vcvars = find_vcvars64()
        if vcvars is None:
            sys.exit("C コンパイラが見つからない。Visual Studio Build Tools（C++）を導入すること")
        env["DISTUTILS_USE_SDK"] = "1"
        env["MSSdk"] = "1"
        joined = subprocess.list2cmdline(cmd)
        subprocess.run(f'call "{vcvars}" >nul && {joined}', shell=True, cwd=src_dir, env=env, check=True)
    else:
        subprocess.run(cmd, cwd=src_dir, env=env, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="build/mypyc", help="出力先（既定: build/mypyc）")
    parser.add_argument("modules", nargs="*", help="コンパイルするモジュール（src からの相対パス）")
    args = parser.parse_args()

    out = (ROOT / args.out).resolve()
    src_dir = out / "src"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "src", src_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyd", "*.so"))

    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    (src_dir / "mypy.ini").write_text(MYPY_INI.format(version=version), encoding="utf-8")

    modules = args.modules or DEFAULT_MODULES
    n_classes = sum(add_non_native_decorators(src_dir / m) for m in modules)
    print(f"{len(modules)} モジュール / {n_classes} クラスを非ネイティブ指定してコンパイルする")
    run_mypyc(src_dir, modules)
    built = sorted(p.relative_to(src_dir) for p in (src_dir / "jpoke").rglob("*.pyd"))
    built += sorted(p.relative_to(src_dir) for p in (src_dir / "jpoke").rglob("*.so"))
    print(f"完了: {len(built)} 個の拡張モジュール -> {src_dir}")


if __name__ == "__main__":
    main()
