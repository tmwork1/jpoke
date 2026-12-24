"""ダメージ計算のタイプ補正テスト"""
import pytest

from jpoke.data import MEGA_STONES, get_mega_base, get_mega_forms
from jpoke.data.ability import ABILITIES
from jpoke.data.pokedex import POKEDEX
from jpoke.model import Pokemon
from jpoke.enums import Command

from . import test_utils as t

stone_normal_mega = [
    (stone, normal_name, mega_name)
    for stone, forms in MEGA_STONES.items()
    for normal_name, mega_name in forms.items()
]

if __name__ == "__main__":
    pytest.main([__file__, "-v"])


def test_MEGA_STONES_メガ後フォルムの先頭特性は全てABILITIESに存在する():
    """メガ後フォルムの特性が未実装だとメガシンカ時にKeyErrorになるため、
    そのようなメガストーンはMEGA_STONESから除外されていること。"""
    for stone, forms in MEGA_STONES.items():
        for mega_name in forms.values():
            assert POKEDEX[mega_name].abilities[0] in ABILITIES, (stone, mega_name)


def test_get_mega_base_メガ形態からベース種族とメガストーンを引ける():
    assert get_mega_base("メガルカリオZ") == ("ルカリオ", "ルカリオナイトZ")
    assert get_mega_base("メガニャオニクス(メス)") == ("ニャオニクス(メス)", "ニャオニクスナイト")


def test_get_mega_base_メガ形態でなければNone():
    assert get_mega_base("ルカリオ") is None


def test_get_mega_forms_メガシンカしない種族は空():
    assert get_mega_forms("ピカチュウ") == {}


def test_get_mega_forms_戻り値を変更しても内部状態に影響しない():
    get_mega_forms("リザードン").clear()
    assert len(get_mega_forms("リザードン")) == 2


def test_get_mega_forms_種族から取りうるメガ形態を引ける():
    assert get_mega_forms("リザードン") == {
        "リザードナイトX": "メガリザードンX",
        "リザードナイトY": "メガリザードンY",
    }


def test_get_mega_forms_フォルム違い種族は接尾辞なしの名前でも引ける():
    expected = {"シャリタツナイト": "メガシャリタツ"}
    assert get_mega_forms("シャリタツ") == expected
    assert get_mega_forms("シャリタツ(そった)") == expected
    # 後方互換: get_mega_base は接尾辞付きのまま返す
    assert get_mega_base("メガシャリタツ") == ("シャリタツ(そった)", "シャリタツナイト")
    assert get_mega_base("メガフラエッテ") == ("フラエッテ(えいえん)", "フラエッテナイト")


def test_get_mega_forms_接尾辞なしで複数フォルムが該当する場合は先頭を採る():
    assert get_mega_forms("ニャオニクス") == {"ニャオニクスナイト": "メガニャオニクス(オス)"}
    assert get_mega_forms("ニャオニクス(メス)") == {"ニャオニクスナイト": "メガニャオニクス(メス)"}


@pytest.mark.parametrize("name,expected", [
    ("シャリタツ(たれた)", {"シャリタツナイト": "メガシャリタツ"}),
    ("シャリタツ(のびた)", {"シャリタツナイト": "メガシャリタツ"}),
    ("フラエッテ(えいえん)", {"フラエッテナイト": "メガフラエッテ"}),
    ("フラエッテ", {}),
    ("リザードン(キョダイ)", {}),
    ("ヤドラン", {"ヤドランナイト": "メガヤドラン"}),
    ("ヤドラン(ガラル)", {}),
    ("ライチュウ(アローラ)", {}),
    ("ライチュウ", {"ライチュウナイトX": "メガライチュウX", "ライチュウナイトY": "メガライチュウY"}),
])
def test_get_mega_forms_括弧付きフォームはメガシンカし_リージョンフォームはしない(name, expected):
    assert get_mega_forms(name) == expected


def test_calc_damages_場に出ていない攻撃側はValueError():
    """持ち物の有無・技によらず控えの攻撃側は同じ契約（なげつけるも [0] を返さない）。"""
    battle = t.start_battle(
        team0=[Pokemon("カビゴン"), Pokemon("ピカチュウ", move_names=["なげつける"])],
        team1=[Pokemon("カビゴン")],
    )
    bench = battle.players[0].team[1]
    with pytest.raises(ValueError):
        battle.calc_damages(bench, battle.actives[1], "なげつける")


def test_megaevolve_戻り値はNone():
    """Pokemon.megaevolve()はフォルムを切り替えるだけの内部メソッドであり、
    戻り値は常にNone（成功/失敗を示すbool値ではない）。"""
    battle = t.start_battle(
        team0=[Pokemon("バンギラス", item_name="バンギラスナイト")],
        team1=[Pokemon("ピカチュウ")],
    )
    mon = battle.actives[0]
    result = mon.megaevolve()
    assert result is None
    assert mon.name == "メガバンギラス"


def test_megaevolved_繰り返し判定しても結果が変わらない():
    """MEGA_POKEMONSがジェネレータ式に戻ると、in判定を繰り返すうちに
    非メガシンカ形の判定（イテレータ消費）を経て以後megaevolvedが常にFalseを返す
    退行バグが再発する。frozenset化により何度呼び出しても結果が安定することを確認する"""
    battle = t.start_battle(
        team0=[Pokemon("バンギラス", item_name="バンギラスナイト")],
        team1=[Pokemon("ピカチュウ")],
    )
    t.reserve_command(battle, Command.MEGAEVOL_0)
    battle.step()

    mon = battle.actives[0]
    assert mon.name == "メガバンギラス"
    # 非メガシンカ形を含め繰り返し判定しても、メガシンカ形の判定結果が変わらないこと
    for _ in range(3):
        assert battle.actives[1].megaevolved is False
    assert mon.megaevolved is True


@pytest.mark.parametrize(
    ("stone", "normal_name", "mega_name"),
    stone_normal_mega[:1]
)
def test_メガシンカ_コマンドが追加される(stone: str, normal_name: str, mega_name: str):
    battle = t.start_battle(
        team0=[Pokemon(normal_name, item_name=stone)],
        team1=[Pokemon("ピカチュウ")],
    )
    player = battle.players[0]
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    assert Command.MEGAEVOL_0 in commands


def test_メガシンカ_コマンドは合法手にちょうど1回だけ含まれる():
    """メガシンカコマンドの追加経路が一本化され、MEGAEVOL_k が重複しないこと。"""
    battle = t.start_battle(
        team0=[
            Pokemon("リザードン", item_name="リザードナイトX"),
            Pokemon("ピカチュウ"),
        ],
        team1=[Pokemon("ピカチュウ")],
    )
    player = battle.players[0]
    with battle.phase_context("action"):
        commands = battle.available_commands(player)
    megaevol_commands = [cmd for cmd in commands if cmd.is_megaevol]
    assert megaevol_commands.count(Command.MEGAEVOL_0) == 1
    assert len(commands) == len(set(commands))


@pytest.mark.parametrize(
    ("normal_name", "mega_name"),
    [
        ("ニャオニクス(オス)", "メガニャオニクス(オス)"),
        ("ニャオニクス(メス)", "メガニャオニクス(メス)"),
    ],
)
def test_メガシンカ_ニャオニクスナイトは性別ごとのメガフォルムになる(normal_name: str, mega_name: str):
    battle = t.start_battle(
        team0=[Pokemon(normal_name, item_name="ニャオニクスナイト")],
        team1=[Pokemon("ピカチュウ")],
    )
    t.reserve_command(battle, Command.MEGAEVOL_0)
    battle.step()

    mon = battle.actives[0]
    assert mon.name == mega_name
    assert mon.ability.name == "トレース"


@pytest.mark.parametrize(
    ("stone", "normal_name", "mega_name"),
    stone_normal_mega
)
def test_メガシンカ_フォルムが変わる(stone: str, normal_name: str, mega_name: str):
    battle = t.start_battle(
        team0=[Pokemon(normal_name, item_name=stone)],
        team1=[Pokemon("ピカチュウ")],
    )
    t.reserve_command(battle, Command.MEGAEVOL_0)
    battle.step()

    mon = battle.actives[0]
    assert mon.name == mega_name
    assert mon.ability.name == mon.data.abilities[0]


def test_メガシンカ_メガシャリタツはとくじょうで特攻が1段階上がる():
    battle = t.start_battle(
        team0=[Pokemon("シャリタツ(そった)", item_name="シャリタツナイト")],
        team1=[Pokemon("ピカチュウ")],
    )
    assert battle.actives[0].boosts["spa"] == 0

    t.reserve_command(battle, Command.MEGAEVOL_0)
    battle.step()

    mon = battle.actives[0]
    assert mon.name == "メガシャリタツ"
    assert mon.ability.name == "とくじょう"
    assert mon.boosts["spa"] == 1


def test_メガシンカ_メガヒードランはみずがためでみず技を受けると防御が2段階上がる():
    battle = t.start_battle(
        team0=[Pokemon("ヒードラン", item_name="ヒードラナイト")],
        team1=[Pokemon("ピカチュウ", move_names=["みずでっぽう"])],
    )
    t.reserve_command(battle, Command.MEGAEVOL_0)
    battle.step()

    mon = battle.actives[0]
    assert mon.name == "メガヒードラン"
    assert mon.ability.name == "みずがため"
    assert 0 < mon.hp < mon.max_hp
    assert mon.boosts["def"] == 2


def test_メガシンカ_直後に特性が起動する():
    battle = t.start_battle(
        team0=[Pokemon("バンギラス", item_name="バンギラスナイト")],
        team1=[Pokemon("ピカチュウ")],
    )
    assert battle.weather.name == ""

    t.reserve_command(battle, Command.MEGAEVOL_0)
    battle.step()

    mon = battle.actives[0]
    assert mon.name == "メガバンギラス"
    assert mon.ability.name == "すなおこし"
    assert battle.weather.name == "すなあらし"


def test_メガシンカすると変わっていたタイプが戻り登場時1回の特性を再び使える():
    battle = t.start_battle(
        team0=[Pokemon("ゲッコウガ", ability_name="へんげんじざい", item_name="ゲッコウガナイト",
                       move_names=["れいとうビーム", "まもる"])],
        team1=[Pokemon("カビゴン", move_names=["はねる"])],
    )
    mon = battle.actives[0]
    battle.set_type_override(mon, ["こおり"])
    battle.set_ability_activated(mon)

    mon.megaevolve()

    assert (mon.name, mon.types) == ("メガゲッコウガ", ["みず", "あく"])
    assert not battle.get_ability_activated(mon)
