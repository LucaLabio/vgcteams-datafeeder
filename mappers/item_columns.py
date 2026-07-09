import re
from typing import Any

_ITEM_SKIP_VALUES = frozenset({
    "",
    "-",
    "x",
    "yes",
    "no",
    "none",
    "extracted",
    "owner's",
    "manual entry",
    "✓",
    "✔",
})
_ITEM_HINT_PATTERN = re.compile(
    r"(ite|berry|orb|sash|vest|mask|cloak|herb|plate|band|specs|glasses|seed|"
    r"powder|room|terrain|amulet|sword|shield|water|coal|ticket|leftovers|"
    r"eviolite|assault|choice|rocky|focus|life|expert|muscle|zoom|scope|"
    r"weakness|resist|charti|colbur|occa|roseli|chople|yache|shuca|kasib|"
    r"lum|sitrus|aguav|figy|iapapa|mago|wiki|custap|jaboca|rowap|mental|"
    r"power|white|black|clear|covert|booster|cornerstone|hearthflame|wellspring|"
    r"mystic|rusted|griseous|adamant|lustrous|splash|flame|pixie|fist|insect|"
    r"dread|iron|pixie|petaya|liechi|ganlon|salac|lansat|starf|enigma|micle|"
    r"custap|haban|passho|wacan|rindo|tanga|payapa|coba|shuca|chilan|babiri|"
    r"charti|kasib|colbur|babiri|chople|yache|rindo|wacan|passho|occa)$",
    re.IGNORECASE,
)
_REPLICA_CODE_PATTERN = re.compile(r"^[A-Z0-9]{4,12}$")
_POKEMON_LIKE_PATTERN = re.compile(r"^[A-Za-z]+(?:-[A-Za-z]+)+$")
_TEMPLATE_ITEM_COLUMNS = tuple(range(7, 23, 3))


def _normalize_item(value: str) -> str:
    cleaned = value.strip()
    return cleaned if cleaned else "None"


def _looks_like_held_item(value: str, team_id: str = "") -> bool:
    text = value.strip()
    if not text:
        return False
    lowered = text.lower()
    if lowered in _ITEM_SKIP_VALUES:
        return False
    if lowered.startswith("http"):
        return False
    if team_id and text == team_id:
        return False
    if _REPLICA_CODE_PATTERN.fullmatch(text):
        return False
    if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?", lowered):
        return False
    if re.search(r"\d{1,2}\s+[A-Za-z]{3}\s+\d{4}", text):
        return False
    if _POKEMON_LIKE_PATTERN.fullmatch(text) and not _ITEM_HINT_PATTERN.search(text):
        return False
    if _ITEM_HINT_PATTERN.search(text):
        return True
    if re.search(r"ite(\s|$)", text, re.IGNORECASE):
        return True
    if lowered in {"leftovers", "eviolite"}:
        return True
    return len(text) <= 32 and " " in text and not text.startswith("http")



def _is_valid_item_set(items: list[str]) -> bool:
    filled = [item for item in items if item != "None"]
    return len(filled) >= 6


def _scan_item_candidates(
    row: list[Any],
    start_index: int,
    end_index: int,
    team_id: str,
) -> list[str]:
    discovered: list[str] = []
    for idx in range(start_index, end_index):
        if idx >= len(row):
            break
        text = str(row[idx]).strip()
        if not _looks_like_held_item(text, team_id):
            continue
        discovered.append(_normalize_item(text))
        if len(discovered) == 6:
            break
    return discovered


def discover_sheet_items(
    row: list[Any],
    pokemon_start: int,
    team_id: str = "",
) -> list[str]:
    template_items: list[str] = []
    for idx in _TEMPLATE_ITEM_COLUMNS:
        text = str(row[idx]).strip() if idx < len(row) else ""
        if _looks_like_held_item(text, team_id):
            template_items.append(_normalize_item(text))
        else:
            template_items.append("None")
    if _is_valid_item_set(template_items):
        return template_items[:6]

    scan_end = pokemon_start if pokemon_start > 0 else len(row)
    scanned_items = _scan_item_candidates(row, 3, scan_end, team_id)
    if _is_valid_item_set(scanned_items):
        return scanned_items[:6]

    return []
