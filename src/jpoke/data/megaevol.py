from jpoke.types import PokemonName, ItemName

from .ability import ABILITIES
from .pokedex import data as _pokedex_data


def _pre_mega_forme(mega_forme: str) -> str:
    """メガ後フォルムのforme文字列から、メガシンカ前のforme文字列を推定する。

    例: "Mega" → "", "Mega-X" → "", "F-Mega" → "F", "M-Mega" → "M"
    """
    parts = [p for p in mega_forme.split("-") if p not in ("Mega", "X", "Y", "Z")]
    return "-".join(parts)


# メガ形態 -> メガシンカ前のフォルム名 (formeからの推定を上書きする)。
# フラエッテはえいえんのはな (フラエッテ(えいえん)) だけがメガシンカできる。
_PRE_MEGA_OVERRIDES: dict[PokemonName, PokemonName] = {"メガフラエッテ": "フラエッテ(えいえん)"}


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
        pre_form = _PRE_MEGA_OVERRIDES.get(mega_name) or next(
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

# フォルム違い種族（"シャリタツ(そった)" 等）をフォルム接尾辞なしの名前で引くための表。
# {接尾辞なしの名前: {メガストーン: メガ形態}}。同じストーンで複数フォルムが
# 該当する場合（ニャオニクス(オス)/(メス)）は pokedex 上で先に現れる側を採る。
_MEGA_FORMS_BY_SPECIES: dict[str, dict[ItemName, PokemonName]] = {}
for _base, _forms in _MEGA_FORMS.items():
    if "(" in _base:
        _species = _base.split("(", 1)[0]
        for _stone, _mega in _forms.items():
            _MEGA_FORMS_BY_SPECIES.setdefault(_species, {}).setdefault(_stone, _mega)


# 括弧内がこれで始まる/含むフォームは同種族でもメガシンカできない。
# リージョンフォーム (メガシンカできるのは無印のみ: "ヤドラン(ガラル)" "ライチュウ(アローラ)" など)
# と、対戦中の一時的な姿 (キョダイ・テラスタル)。
_REGIONAL_SUFFIXES = ("アローラ", "ガラル", "ヒスイ", "パルデア")
_NON_MEGA_FORM_WORDS = ("キョダイ", "テラスタル")

# 一般則の個別例外 (データ駆動)。フォーム名 -> メガシンカの種族名 (None でメガ不可)。
# フラエッテは無印だけメガ不可 ((えいえん) は MEGA_STONES の base なので完全一致で引ける)。
_FORM_MEGA_OVERRIDES: dict[str, str | None] = {"フラエッテ": None}


def get_mega_base(mega_name: PokemonName) -> tuple[PokemonName, ItemName] | None:
    """メガ形態名から (メガシンカ前の種族名, メガストーン名) を引く。

    メガ形態でない名前（未実装のメガ形態を含む）には None を返す。
    フォルム違い種族のメガ形態では、メガシンカ前の種族名はフォルム接尾辞付きの
    pokedex 名のまま返す（後方互換。例: "メガシャリタツ" → "シャリタツ(そった)"）。
    接尾辞なしの名前が欲しい場合は ``name.split("(")[0]`` で落とせる。

    例: "メガルカリオZ" → ("ルカリオ", "ルカリオナイトZ")
    """
    return _MEGA_BASE.get(mega_name)


def get_mega_forms(name: PokemonName) -> dict[ItemName, PokemonName]:
    """種族名から、取りうるメガ形態を {メガストーン名: メガ形態名} で返す。

    メガシンカできない種族には空の dict を返す。戻り値は呼び出しごとの新しい dict。
    フォルム違い種族は接尾辞なしの名前（"シャリタツ"）でも、全フォーム
    （"シャリタツ(たれた)" "フラエッテ(えいえん)" など）でも引ける。完全一致を優先し、
    なければ接尾辞を外した種族名で解決する。リージョンフォーム（アローラ・ガラル・
    ヒスイ・パルデア）とキョダイ・テラスタル姿はメガシンカできないので空を返す。
    フラエッテは (えいえん) のみメガシンカできる。

    例: "リザードン" → {"リザードナイトX": "メガリザードンX", "リザードナイトY": "メガリザードンY"}
    """
    forms = _MEGA_FORMS.get(name)
    if not forms and name in _FORM_MEGA_OVERRIDES:
        target = _FORM_MEGA_OVERRIDES[name]
        forms = _MEGA_FORMS.get(target) or _MEGA_FORMS_BY_SPECIES.get(target) if target else None
    elif not forms:
        species, sep, suffix = name.partition("(")
        if not sep:
            forms = _MEGA_FORMS_BY_SPECIES.get(name)
        elif not (suffix.startswith(_REGIONAL_SUFFIXES) or any(w in suffix for w in _NON_MEGA_FORM_WORDS)):
            # 括弧付きのフォーム名 ("シャリタツ(たれた)" "フラエッテ(えいえん)") は
            # 同じ種族のメガシンカを引き継ぐ。リージョンフォームは対象外。
            forms = _MEGA_FORMS.get(species) or _MEGA_FORMS_BY_SPECIES.get(species)
    return dict(forms or {})
