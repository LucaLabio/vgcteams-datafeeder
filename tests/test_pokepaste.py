import pytest

from services.pokepaste import _mega_form_from_item, _normalize_species, parse_showdown_paste


@pytest.mark.parametrize(
    ("item", "species", "expected"),
    [
        ("Charizardite X", "Charizard", "Charizard-Mega-X"),
        ("Charizardite Y", "Charizard", "Charizard-Mega-Y"),
        ("Raichunite X", "Raichu", "Raichu-Mega-X"),
        ("Raichunite Y", "Raichu", "Raichu-Mega-Y"),
        ("Garchompite", "Garchomp", "Garchomp-Mega"),
        ("Lucarionite", "Lucario", "Lucario-Mega"),
    ],
)
def test_mega_form_from_item(item: str, species: str, expected: str) -> None:
    assert _mega_form_from_item(item, species) == expected


def test_normalize_species_preserves_existing_dual_mega_form() -> None:
    assert (
        _normalize_species("Charizard-Mega-Y", "Charizardite Y", from_pokepaste=True)
        == "Charizard-Mega-Y"
    )


def test_parse_showdown_paste_assigns_dual_mega_forms() -> None:
    paste = """
Charizard @ Charizardite X
Raichu @ Raichunite Y
Garchomp @ Garchompite
"""
    parsed = parse_showdown_paste(paste)
    assert parsed[0] == ("Charizard-Mega-X", "Charizardite X")
    assert parsed[1] == ("Raichu-Mega-Y", "Raichunite Y")
    assert parsed[2] == ("Garchomp-Mega", "Garchompite")
