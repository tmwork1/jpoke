"""jpoke.cli（`jpoke` コマンド）のテスト。"""
import json

import pytest

from jpoke import Battle, Player
from jpoke.cli import CLIError, main, parse_hp_percent, parse_stat_spec, resolve_name

def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err

def _run_json(capsys, *argv: str) -> dict:
    code, out, _ = _run(capsys, *argv, "--json")
    assert code == 0
    return json.loads(out)

def _expected_damages(atk_kwargs: dict, def_kwargs: dict, move: str) -> list[int]:
    """CLIを通さず公開APIで同条件のダメージを計算する（期待値用）。"""
    p1, p2 = Player("攻撃側"), Player("防御側")
    p1.add_pokemon(**atk_kwargs)
    p2.add_pokemon(**def_kwargs)
    battle = Battle(p1, p2, n_selected=1, seed=0)
    battle.start()
    return battle.calc_damages(battle.get_active(p1), battle.get_active(p2), move)


def test_damage_JSONのダメージ幅が公開APIの計算結果と一致する(capsys):
    data = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "げきりん",
                     "--atk-nature", "いじっぱり", "--atk-evs", "A32", "--def-ability", "マルチスケイル")
    expected = _expected_damages(
        {"name": "ガブリアス", "nature": "いじっぱり", "ability": "すながくれ",
         "moves": ["げきりん"], "evs": {"atk": 32}},
        {"name": "カイリュー", "ability": "マルチスケイル"},
        "げきりん",
    )
    result = data["results"][0]
    assert result["damages"] == expected
    assert (result["min"], result["max"]) == (min(expected), max(expected))


def test_damage_タイプ無効ならダメージなしと表示する(capsys):
    code, out, _ = _run(capsys, "damage", "ガブリアス", "カイリュー", "じしん")
    assert code == 0
    assert "じしん: 0~0" in out
    assert "ダメージなし" in out


def test_damage_テラスタルとやけどが反映される(capsys):
    data = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "ドラゴンクロー",
                     "--atk-tera", "ドラゴン", "--atk-ailment", "やけど")
    assert data["attacker"]["terastallized"] is True
    assert data["attacker"]["ailment"] == "やけど"


def test_damage_ランク指定は場に出た時のいかくを上書きする(capsys):
    data = _run_json(capsys, "damage", "ガブリアス", "ギャラドス", "げきりん", "--atk-rank", "A+0")
    assert data["defender"]["ability"] == "いかく"
    assert data["attacker"]["rank"] == {}


def test_damage_ランク未指定ならいかくが反映される(capsys):
    data = _run_json(capsys, "damage", "ガブリアス", "ギャラドス", "げきりん")
    assert data["attacker"]["rank"] == {"atk": -1}


def test_damage_リフレクターでダメージが下がる(capsys):
    base = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "ドラゴンクロー")
    wall = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "ドラゴンクロー", "--def-side", "リフレクター")
    assert wall["results"][0]["max"] < base["results"][0]["max"]
    assert wall["field"]["defender_side"] == ["リフレクター"]


def test_damage_変化技は計算対象外と表示する(capsys):
    data = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "つるぎのまい")
    assert data["results"][0]["note"] == "変化技のため計算対象外"


def test_damage_存在しない名前は候補付きエラーで終了コード2(capsys):
    code, _, err = _run(capsys, "damage", "ガブリアス", "カイリュ", "じしん")
    assert code == 2
    assert "カイリュー" in err


def test_damage_確定数が残りHP指定で変わる(capsys):
    full = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "ドラゴンクロー", "--def-ability", "なし")
    half = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "ドラゴンクロー", "--def-ability", "なし",
                     "--def-hp", "30")
    assert full["results"][0]["ko"]["count"] > 1
    assert half["results"][0]["ko"]["label"] == "確定1発"
    assert half["defender"]["hp"] < half["defender"]["max_hp"]


def test_damage_連続技はヒット数分の割合と確定数を返す(capsys):
    data = _run_json(capsys, "damage", "ガブリアス", "カイリュー", "スケイルショット", "--hits", "3")
    result = data["results"][0]
    assert result["hits"] == 3
    max_hp = data["defender"]["max_hp"]
    assert result["max_percent"] == round(result["max"] * 3 / max_hp * 100, 1)


def test_info_ポケモンの種族値と実数値を表示する(capsys):
    data = _run_json(capsys, "info", "ガブリアス", "--nature", "ようき", "--evs", "A32S32")
    assert data["kind"] == "pokemon"
    assert data["base_total"] == sum(data["base_stats"].values())
    assert data["stats"]["values"]["spe"] > data["stats"]["values"]["spa"]


def test_info_技の性能を表示する(capsys):
    data = _run_json(capsys, "info", "スケイルショット")
    assert data["kind"] == "move"
    assert data["hits"] == [2, 5]


def test_parse_hp_percent_範囲外はエラー():
    assert parse_hp_percent("50%") == 50.0
    with pytest.raises(CLIError):
        parse_hp_percent("0")
    with pytest.raises(CLIError):
        parse_hp_percent("abc")


def test_parse_stat_spec_ランク指定は符号付きを許す():
    assert parse_stat_spec("A+2 C-1", allow_sign=True) == {"atk": 2, "spa": -1}
    with pytest.raises(CLIError):
        parse_stat_spec("A+2")
    with pytest.raises(CLIError):
        parse_stat_spec("X32")


@pytest.mark.parametrize("spec, expected", [
    ("A32S32", {"atk": 32, "spe": 32}),
    ("atk=32, spe=2", {"atk": 32, "spe": 2}),
    ("h2 b32", {"hp": 2, "def": 32}),
])
def test_parse_stat_spec_表記揺れを解釈する(spec, expected):
    assert parse_stat_spec(spec) == expected


def test_resolve_name_ひらがなをカタカナに読み替える():
    assert resolve_name("がぶりあす", ["ガブリアス"], "ポケモン") == "ガブリアス"


def test_type_攻撃タイプから防御タイプへの倍率を返す(capsys):
    data = _run_json(capsys, "type", "でんき", "みず", "ひこう")
    assert data["multiplier"] == 4.0


def test_type_防御側の相性一覧を返す(capsys):
    data = _run_json(capsys, "type", "--def", "はがね", "フェアリー")
    assert "どく" in data["table"]["0.0"]
    assert "むし" in data["table"]["0.25"]
