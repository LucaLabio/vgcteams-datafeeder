import re
from typing import Optional

import httpx

from utils.logger import get_logger

_MEGA_STONE_PATTERN = re.compile(r"ite$", re.IGNORECASE)
_DUAL_MEGA_STONE_PATTERN = re.compile(r"^(.+?)ite\s+([XYZxyz])$")
_SINGLE_MEGA_STONE_PATTERN = re.compile(r"^(.+?)ite$", re.IGNORECASE)
_DUAL_MEGA_SPECIES_PATTERN = re.compile(r"-mega-[xyz]$", re.IGNORECASE)
_SPECIES_ITEM_PATTERN = re.compile(r"^(.+?)\s*@\s*(.+)$")
_SHOWDOWN_HEADER_PATTERN = re.compile(
    r"^(Ability|Level|EVs|Tera Type|IVs|Shiny|Happiness|Language|"
    r"Gigantamax|Dynamax|Ball|Hidden Power|Nature):",
    re.IGNORECASE,
)


def _title_case_species(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        return cleaned
    if "-" in cleaned:
        parts = cleaned.split("-")
        return "-".join(part[:1].upper() + part[1:] if part else part for part in parts)
    return cleaned[:1].upper() + cleaned[1:]


def _is_mega_item(item: str) -> bool:
    cleaned = item.strip()
    if not cleaned:
        return False
    if _DUAL_MEGA_STONE_PATTERN.match(cleaned):
        return True
    return bool(_MEGA_STONE_PATTERN.search(cleaned))


def _mega_form_from_item(item: str, species: str) -> str:
    cleaned_item = item.strip()
    species_base = _title_case_species(species.split("-")[0].strip())

    dual_match = _DUAL_MEGA_STONE_PATTERN.match(cleaned_item)
    if dual_match:
        suffix = dual_match.group(2).upper()
        return f"{species_base}-Mega-{suffix}"

    if _SINGLE_MEGA_STONE_PATTERN.match(cleaned_item):
        return f"{species_base}-Mega"

    return f"{species_base}-Mega"


def _normalize_species(species: str, item: str, from_pokepaste: bool) -> str:
    species = species.strip()
    if not species:
        return species
    if _DUAL_MEGA_SPECIES_PATTERN.search(species):
        return _title_case_species(species)
    if from_pokepaste and _is_mega_item(item):
        return _mega_form_from_item(item, species)
    if species.lower().endswith("-mega"):
        base = species.rsplit("-", 1)[0]
        return f"{_title_case_species(base)}-Mega"
    return _title_case_species(species)


def _extract_species_from_set_line(left: str) -> str:
    gender_match = re.match(r"^(.+?)\s*\([FM]\)\s*$", left.strip())
    if gender_match:
        left = gender_match.group(1).strip()
    species_match = re.match(r"^(.+?)\s*\(([^)]+)\)\s*$", left.strip())
    if species_match:
        candidate = species_match.group(2).strip()
        if candidate.upper() not in {"F", "M"}:
            return candidate
    return left.strip()


def parse_showdown_paste(paste_text: str) -> list[tuple[str, str]]:
    mons: list[tuple[str, str]] = []
    for raw_line in paste_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("===") or line.startswith("---"):
            continue
        if _SHOWDOWN_HEADER_PATTERN.match(line):
            continue
        match = _SPECIES_ITEM_PATTERN.match(line)
        if not match:
            continue
        species = _extract_species_from_set_line(match.group(1))
        item = match.group(2).strip() or "None"
        species = _normalize_species(species, item, from_pokepaste=True)
        mons.append((species, item))
        if len(mons) == 6:
            break
    return mons


def fetch_pokepaste(paste_url: str, client: httpx.Client) -> Optional[str]:
    url = paste_url.rstrip("/")
    if not url.startswith("http"):
        return None
    json_url = f"{url}/json"
    try:
        response = client.get(json_url, timeout=30.0, follow_redirects=True)
        response.raise_for_status()
        payload = response.json()
        paste = payload.get("paste")
        if isinstance(paste, str) and paste.strip():
            return paste
    except (httpx.HTTPError, ValueError) as exc:
        get_logger.warn(f"Failed to fetch pokepaste {paste_url}: {exc}")
    return None


def _pad_items(items: list[str]) -> list[str]:
    padded = [item.strip() if item.strip() else "None" for item in items]
    while len(padded) < 6:
        padded.append("None")
    return padded


def resolve_team_pokemon_and_items(
    sheet_pokemon: list[str],
    sheet_items: list[str],
    pokepaste_url: Optional[str],
    client: httpx.Client,
) -> Optional[tuple[list[str], list[str]]]:
    sheet_pokemon_names = [name.strip() for name in sheet_pokemon if name.strip()]
    sheet_item_names = _pad_items(sheet_items)

    parsed: list[tuple[str, str]] = []
    if pokepaste_url:
        paste_text = fetch_pokepaste(pokepaste_url, client)
        if paste_text:
            parsed = parse_showdown_paste(paste_text)

    if len(parsed) >= 6:
        pokemon = [species for species, _ in parsed[:6]]
        items = [item for _, item in parsed[:6]]
    else:
        pokemon = sheet_pokemon_names
        items = sheet_item_names

    if len(pokemon) < 6:
        return None

    pokemon = [_title_case_species(name) for name in pokemon[:6]]
    items = [item if item else "None" for item in _pad_items(items)[:6]]
    return pokemon, items
