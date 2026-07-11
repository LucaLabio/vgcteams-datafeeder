import re
from dataclasses import dataclass
from typing import Any, Optional

from mappers.item_columns import discover_sheet_items
from models.team import SheetTeamRow, parse_bool, parse_date_value, parse_optional_text

FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["Internal Team ID", "Team ID"],
    "description": [
        "Team Title Presentable",
        "Team Title",
        "Team Description",
    ],
    "player_name": ["Full Name"],
    "ingame_name": ["Owner", "Done By"],
    "pokepaste": ["Pokepaste"],
    "replica_code": [
        "Replica Code (Click text for image)",
        "Rental Code (Manual Entry)",
        "Rental Code",
    ],
    "replica_status": ["Rental?", "Rental Status"],
    "date_shared": ["Date Shared"],
    "event": ["Event or Source", "Tournament / Event"],
    "evs": ["EV? (For Bot)", "EVs", "EV?"],
    "rank": ["Position", "Rank"],
    "source_url": [
        "Input Tweet",
        "Secondary Link",
        "Other Links",
        "Link to Source",
    ],
}

POKEMON_COPYPASTA_HEADER = "Pokemon Text for Copypasta"
POKEMON_COLUMN_INDICES = list(range(37, 43))
REPLICA_CODE_HEADER = "Replica Code (Click text for image)"
REPLICA_CODE_COLUMN_AC = 28
REPLICA_CODE_PATTERN = re.compile(r"^[A-Z0-9]{4,12}$")


@dataclass(frozen=True)
class TeamIdSheetLayout:
    player_index: int
    ingame_index: int
    pokemon_start: int
    pokepaste_index: int
    evs_index: int
    replica_code_index: int
    replica_status_index: int
    date_index: int
    event_index: int
    rank_index: int
    source_index: int


LAYOUT_CHAMPIONS_MB = TeamIdSheetLayout(
    player_index=2,
    ingame_index=22,
    pokemon_start=23,
    pokepaste_index=11,
    evs_index=12,
    replica_code_index=15,
    replica_status_index=14,
    date_index=16,
    event_index=17,
    rank_index=18,
    source_index=19,
)

LAYOUT_CHAMPIONS_MA = TeamIdSheetLayout(
    player_index=2,
    ingame_index=26,
    pokemon_start=27,
    pokepaste_index=15,
    evs_index=16,
    replica_code_index=19,
    replica_status_index=16,
    date_index=20,
    event_index=21,
    rank_index=22,
    source_index=23,
)

LAYOUT_REGULATION_SV = TeamIdSheetLayout(
    player_index=2,
    ingame_index=23,
    pokemon_start=24,
    pokepaste_index=12,
    evs_index=15,
    replica_code_index=16,
    replica_status_index=13,
    date_index=17,
    event_index=18,
    rank_index=19,
    source_index=20,
)

LAYOUT_FEATURED = TeamIdSheetLayout(
    player_index=4,
    ingame_index=25,
    pokemon_start=27,
    pokepaste_index=14,
    evs_index=17,
    replica_code_index=18,
    replica_status_index=15,
    date_index=19,
    event_index=20,
    rank_index=21,
    source_index=22,
)


def normalize_header(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def build_header_index(headers: list[str]) -> dict[str, int]:
    index: dict[str, int] = {}
    for idx, header in enumerate(headers):
        normalized = normalize_header(header)
        if normalized and normalized not in index:
            index[normalized] = idx
    return index


def get_cell(row: list[Any], index: int) -> Any:
    if index < 0 or index >= len(row):
        return ""
    value = row[index]
    if value is None:
        return ""
    return value


def is_champions_layout(headers: list[str]) -> bool:
    if not headers:
        return False
    return normalize_header(headers[0]) == "Team ID"


def resolve_field(
    row: list[Any],
    header_index: dict[str, int],
    field_name: str,
) -> Any:
    for alias in FIELD_ALIASES.get(field_name, []):
        idx = header_index.get(alias)
        if idx is not None:
            return get_cell(row, idx)
    return ""


def find_pokepaste_url(row: list[Any]) -> Optional[str]:
    for cell in row:
        text = str(cell).strip()
        if "pokepast.es" in text.lower():
            return text
    return None


def _is_valid_team_id(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+", cleaned))


def _looks_like_pokepaste(value: Any) -> bool:
    return "pokepast.es" in str(value).strip().lower()


def detect_team_id_layout(row: list[Any], headers: list[str]) -> TeamIdSheetLayout:
    header_index = build_header_index(headers)
    if _looks_like_pokepaste(get_cell(row, LAYOUT_REGULATION_SV.pokepaste_index)):
        return LAYOUT_REGULATION_SV
    if header_index.get("Full Name") == LAYOUT_FEATURED.player_index:
        return LAYOUT_FEATURED
    if _looks_like_pokepaste(get_cell(row, LAYOUT_CHAMPIONS_MA.pokepaste_index)):
        return LAYOUT_CHAMPIONS_MA
    return LAYOUT_CHAMPIONS_MB


def resolve_replica_status(status_value: Any, replica_code: Optional[str]) -> bool:
    if replica_code is None:
        return False
    return parse_bool(status_value)


def _normalize_replica_code(value: Any, team_id: str) -> Optional[str]:
    text = parse_optional_text(value)
    if text is None:
        return None
    if text.upper() == "NONE":
        return None
    if text == team_id:
        return None
    return text


def _looks_like_replica_code(value: str, team_id: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    if cleaned.upper() == "NONE":
        return False
    if cleaned == team_id:
        return False
    if cleaned.lower().startswith("http"):
        return False
    return bool(REPLICA_CODE_PATTERN.fullmatch(cleaned))


def resolve_replica_code(
    row: list[Any],
    header_index: dict[str, int],
    team_id: str,
    layout: TeamIdSheetLayout | None = None,
) -> Optional[str]:
    candidates: list[Any] = []

    replica_header_index = header_index.get(REPLICA_CODE_HEADER)
    if replica_header_index is not None:
        candidates.append(get_cell(row, replica_header_index))
    elif REPLICA_CODE_COLUMN_AC < len(row):
        candidates.append(get_cell(row, REPLICA_CODE_COLUMN_AC))

    for alias in FIELD_ALIASES["replica_code"]:
        if alias == REPLICA_CODE_HEADER:
            continue
        idx = header_index.get(alias)
        if idx is not None:
            candidates.append(get_cell(row, idx))

    if layout is not None:
        candidates.append(get_cell(row, layout.replica_code_index))

    for value in candidates:
        text = str(value).strip()
        if _looks_like_replica_code(text, team_id):
            return text
    return None


def _extract_pokemon_block(row: list[Any], layout: TeamIdSheetLayout, team_id: str) -> list[str]:
    names = [
        str(get_cell(row, layout.pokemon_start + offset)).strip()
        for offset in range(6)
    ]
    names = [name for name in names if name and name != team_id]
    return names


def extract_items_from_columns(
    row: list[Any],
    layout: TeamIdSheetLayout | None = None,
    team_id: str = "",
) -> list[str]:
    pokemon_start = layout.pokemon_start if layout is not None else POKEMON_COLUMN_INDICES[0]
    return discover_sheet_items(row, pokemon_start, team_id)


def _resolve_http_cell(row: list[Any], index: int) -> Optional[str]:
    value = str(get_cell(row, index)).strip()
    if value.lower().startswith("http"):
        return value
    return None


def resolve_source_url(
    row: list[Any],
    header_index: dict[str, int],
    headers: list[str],
    layout: TeamIdSheetLayout | None = None,
) -> Optional[str]:
    if layout is not None:
        source = _resolve_http_cell(row, layout.source_index)
        if source:
            return source

    for alias in FIELD_ALIASES["source_url"]:
        idx = header_index.get(alias)
        if idx is None:
            continue
        value = str(get_cell(row, idx)).strip()
        if value.lower().startswith("http"):
            return value

    for cell in row:
        text = str(cell).strip()
        if text.lower().startswith("http") and "pokepast.es" not in text.lower():
            return text
    return None


def extract_pokemon_from_columns(
    row: list[Any],
    headers: list[str],
    layout: TeamIdSheetLayout | None = None,
    team_id: str = "",
) -> list[str]:
    if layout is not None:
        team_block = _extract_pokemon_block(row, layout, team_id)
        if team_block:
            return team_block[:6]

    names: list[str] = []
    for idx in POKEMON_COLUMN_INDICES:
        value = str(get_cell(row, idx)).strip()
        if value:
            names.append(value)
    if len(names) == 1 and ("," in names[0] or "\n" in names[0]):
        split_names = re.split(r"[,\n]+", names[0])
        names = [part.strip() for part in split_names if part.strip()]
    return names


def validate_copypasta_header(headers: list[str]) -> bool:
    if len(headers) <= POKEMON_COLUMN_INDICES[0]:
        return False
    header = normalize_header(headers[POKEMON_COLUMN_INDICES[0]])
    return header.lower() == POKEMON_COPYPASTA_HEADER.lower()


def _map_team_id_layout_row(
    row: list[Any],
    headers: list[str],
    id_text: str,
    layout: TeamIdSheetLayout | None = None,
) -> SheetTeamRow:
    resolved_layout = layout or detect_team_id_layout(row, headers)
    header_index = build_header_index(headers)

    pokepaste = parse_optional_text(get_cell(row, resolved_layout.pokepaste_index))
    if pokepaste is None or not _looks_like_pokepaste(pokepaste):
        pokepaste = find_pokepaste_url(row)

    replica_code = resolve_replica_code(row, header_index, id_text, resolved_layout)

    return SheetTeamRow(
        id=id_text,
        description=parse_optional_text(get_cell(row, 1)),
        player_name=parse_optional_text(get_cell(row, resolved_layout.player_index)),
        ingame_name=parse_optional_text(get_cell(row, resolved_layout.ingame_index)),
        pokepaste=pokepaste,
        replica_code=replica_code,
        replica_status=resolve_replica_status(
            get_cell(row, resolved_layout.replica_status_index),
            replica_code,
        ),
        date_shared=parse_date_value(get_cell(row, resolved_layout.date_index)),
        event=parse_optional_text(get_cell(row, resolved_layout.event_index)),
        evs=parse_bool(get_cell(row, resolved_layout.evs_index)),
        rank=parse_optional_text(get_cell(row, resolved_layout.rank_index)),
        source_url=resolve_source_url(row, header_index, headers, resolved_layout),
        pokemon_names=extract_pokemon_from_columns(row, headers, resolved_layout, id_text),
        item_names=extract_items_from_columns(row, resolved_layout, id_text),
    )


def map_row_to_sheet_team(
    row: list[Any],
    headers: list[str],
    layout: TeamIdSheetLayout | None = None,
) -> Optional[SheetTeamRow]:
    header_index = build_header_index(headers)
    team_id_layout = is_champions_layout(headers)

    raw_id = resolve_field(row, header_index, "id")
    if raw_id is None or str(raw_id).strip() == "":
        return None
    id_text = str(raw_id).strip()
    if not _is_valid_team_id(id_text):
        return None

    if team_id_layout:
        return _map_team_id_layout_row(row, headers, id_text, layout)

    legacy_replica_code = resolve_replica_code(row, header_index, id_text)
    return SheetTeamRow(
        id=id_text,
        description=parse_optional_text(resolve_field(row, header_index, "description")),
        player_name=parse_optional_text(resolve_field(row, header_index, "player_name")),
        ingame_name=parse_optional_text(resolve_field(row, header_index, "ingame_name")),
        pokepaste=parse_optional_text(resolve_field(row, header_index, "pokepaste"))
        or find_pokepaste_url(row),
        replica_code=legacy_replica_code,
        replica_status=resolve_replica_status(
            resolve_field(row, header_index, "replica_status"),
            legacy_replica_code,
        ),
        date_shared=parse_date_value(resolve_field(row, header_index, "date_shared")),
        event=parse_optional_text(resolve_field(row, header_index, "event")),
        evs=parse_bool(resolve_field(row, header_index, "evs")),
        rank=parse_optional_text(resolve_field(row, header_index, "rank")),
        source_url=resolve_source_url(row, header_index, headers),
        pokemon_names=extract_pokemon_from_columns(row, headers, team_id=id_text),
        item_names=extract_items_from_columns(row, team_id=id_text),
    )
