from jpoke.types import PokemonName, ItemName

from .ability import ABILITIES
from .pokedex import data as _pokedex_data


def _pre_mega_forme(mega_forme: str) -> str:
    """メガ後フォルムのforme文字列から、メガシンカ前のforme文字列を推定する。

    例: "Mega" → "", "Mega-X" → "", "F-Mega" → "F", "M-Mega" → "M"
    """
    parts = [p for p in mega_forme.split("-") if p not in ("Mega", "X", "Y", "Z")]
    return "-".join(parts)


def _build_mega_stones() -> dict[ItemName, dict[PokemonName, PokemonName]]:
    """pokedex.jsonのrequiredItem・forme・numから、メガストーンと
    {メガシンカ前のフォルム: メガ後のフォルム} の対応表を再構築する。

    同じアイテムでメガ後のフォルムが複数に分岐するもの（例: ニャオニクスナイト →
    ニャオニクス(オス)/ニャオニクス(メス) がそれぞれメガニャオニクス(オス)/(メス) に
    なる）は、forme文字列でメガシンカ前のフォルムを対応づける。対応するformeのフォルムが
    存在しない場合（オスが既定フォルムでforme=""の場合など）は既定フォルムに対応づける。

    また、メガ後フォルムの先頭の特性が`ABILITIES`に存在しないもの（pokedex.jsonで特性が
    日本語に翻訳されておらず、特性も未実装のフォルム）は対象外とする。対象に含めると
    メガシンカ時に特性の解決でKeyErrorになるため。
    """
    by_num: dict[int, list[tuple[PokemonName, dict]]] = {}
    for name, entry in _pokedex_data.items():
        by_num.setdefault(entry["num"], []).append((name, entry))

    mega_stones: dict[ItemName, dict[PokemonName, PokemonName]] = {}
    for mega_name, entry in _pokedex_data.items():
        item = entry.get("requiredItem", "")
        mega_forme = entry.get("forme", "")
        if not item or "Mega" not in mega_forme:
            continue
        if entry["abilities"][0] not in ABILITIES:
            continue
        candidates = by_num[entry["num"]]
        pre_forme = _pre_mega_forme(mega_forme)
        pre_form = next(
            (n for n, e in candidates if e.get("forme", "") == pre_forme),
            None,
        )
        if pre_form is None:
            pre_form = next(n for n, e in candidates if e.get("forme", "") == "")
        mega_stones.setdefault(item, {})[pre_form] = mega_name

    return mega_stones


MEGA_STONES: dict[ItemName, dict[PokemonName, PokemonName]] = _build_mega_stones()

MEGA_POKEMONS = frozenset(
    mega for forms in MEGA_STONES.values() for mega in forms.values()
)

_MEGA_BASE: dict[PokemonName, tuple[PokemonName, ItemName]] = {
    mega: (base, stone)
    for stone, forms in MEGA_STONES.items()
    for base, mega in forms.items()
}

_MEGA_FORMS: dict[PokemonName, dict[ItemName, PokemonName]] = {}
for _stone, _forms in MEGA_STONES.items():
    for _base, _mega in _forms.items():
        _MEGA_FORMS.setdefault(_base, {})[_stone] = _mega


def get_mega_base(mega_name: PokemonName) -> tuple[PokemonName, ItemName] | None:
    """メガ形態名から (メガシンカ前の種族名, メガストーン名) を引く。

    メガ形態でない名前（未実装のメガ形態を含む）には None を返す。

    例: "メガルカリオZ" → ("ルカリオ", "ルカリオナイトZ")
    """
    return _MEGA_BASE.get(mega_name)


def get_mega_forms(name: PokemonName) -> dict[ItemName, PokemonName]:
    """種族名から、取りうるメガ形態を {メガストーン名: メガ形態名} で返す。

    メガシンカできない種族には空の dict を返す。戻り値は呼び出しごとの新しい dict。

    例: "リザードン" → {"リザードナイトX": "メガリザードンX", "リザードナイトY": "メガリザードンY"}
    """
    return dict(_MEGA_FORMS.get(name, {}))
