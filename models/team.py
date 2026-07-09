from datetime import date, datetime, timedelta
import re
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

_TRUE_VALUES = frozenset({"y", "yes", "true", "1", "✓", "✔"})
_FALSE_VALUES = frozenset({"n", "no", "false", "0", "", "X", "x"})
_REPLICA_CODE_PATTERN = re.compile(r"^[A-Z0-9]{4,12}$")


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    normalized = str(value).strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    return False


def parse_optional_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.upper() == "NULL":
        return None
    return text


def parse_date_value(value: Any) -> Optional[date]:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    try:
        serial = float(text)
        base = datetime(1899, 12, 30)
        return (base + timedelta(days=serial)).date()
    except (ValueError, OverflowError):
        pass
    return None


class SheetTeamRow(BaseModel):
    id: str
    description: Optional[str] = None
    player_name: Optional[str] = None
    ingame_name: Optional[str] = None
    pokepaste: Optional[str] = None
    replica_code: Optional[str] = None
    replica_status: bool = False
    date_shared: Optional[date] = None
    event: Optional[str] = None
    evs: bool = False
    rank: Optional[str] = None
    source_url: Optional[str] = None
    pokemon_names: list[str] = Field(default_factory=list)
    item_names: list[str] = Field(default_factory=list)


class VgcTeam(BaseModel):
    id: str
    description: Optional[str] = None
    player_name: Optional[str] = None
    ingame_name: Optional[str] = None
    poke1: str
    item1: str
    poke2: str
    item2: str
    poke3: str
    item3: str
    poke4: str
    item4: str
    poke5: str
    item5: str
    poke6: str
    item6: str
    replica_code: Optional[str] = None
    replica_status: bool
    date_shared: Optional[date] = None
    event: Optional[str] = None
    pokepaste: Optional[str] = None
    evs: bool
    rank: Optional[str] = None
    source_url: Optional[str] = None
    regulation: str

    @field_validator("id", mode="before")
    @classmethod
    def validate_id(cls, value: Any) -> str:
        if value is None:
            raise ValueError("id is required")
        text = str(value).strip()
        if not text:
            raise ValueError("id cannot be empty")
        return text

    @field_validator("regulation", mode="before")
    @classmethod
    def validate_regulation(cls, value: Any) -> str:
        if value is None:
            raise ValueError("regulation is required")
        text = str(value).strip()
        if not text:
            raise ValueError("regulation cannot be empty")
        return text

    @field_validator(
        "description",
        "player_name",
        "ingame_name",
        "replica_code",
        "event",
        "pokepaste",
        "rank",
        "source_url",
        mode="before",
    )
    @classmethod
    def validate_optional_text(cls, value: Any) -> Optional[str]:
        return parse_optional_text(value)

    @field_validator("replica_code", mode="after")
    @classmethod
    def validate_replica_code(cls, value: Optional[str], info: Any) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        team_id = ""
        if isinstance(info.data, dict):
            team_id = str(info.data.get("id", "")).strip()
        if team_id and cleaned == team_id:
            return None
        if not _REPLICA_CODE_PATTERN.fullmatch(cleaned):
            return None
        return cleaned

    @model_validator(mode="before")
    @classmethod
    def build_from_sheet_row(cls, data: Any) -> Any:
        if isinstance(data, SheetTeamRow):
            pokemon = list(data.pokemon_names)
            items = list(data.item_names)
            while len(items) < 6:
                items.append("None")
            return {
                "id": data.id,
                "description": data.description,
                "player_name": data.player_name,
                "ingame_name": data.ingame_name,
                "poke1": pokemon[0],
                "item1": items[0],
                "poke2": pokemon[1],
                "item2": items[1],
                "poke3": pokemon[2],
                "item3": items[2],
                "poke4": pokemon[3],
                "item4": items[3],
                "poke5": pokemon[4],
                "item5": items[4],
                "poke6": pokemon[5],
                "item6": items[5],
                "replica_code": data.replica_code,
                "replica_status": data.replica_status,
                "date_shared": data.date_shared,
                "event": data.event,
                "pokepaste": data.pokepaste,
                "evs": data.evs,
                "rank": data.rank,
                "source_url": data.source_url,
            }
        return data

    @classmethod
    def from_sheet_row(cls, sheet_row: SheetTeamRow, regulation: str) -> "VgcTeam":
        payload = sheet_row.model_dump(exclude={"pokemon_names", "item_names"})
        pokemon = list(sheet_row.pokemon_names)
        items = list(sheet_row.item_names)
        while len(items) < 6:
            items.append("None")
        return cls.model_validate(
            {
                **payload,
                "poke1": pokemon[0],
                "item1": items[0],
                "poke2": pokemon[1],
                "item2": items[1],
                "poke3": pokemon[2],
                "item3": items[2],
                "poke4": pokemon[3],
                "item4": items[3],
                "poke5": pokemon[4],
                "item5": items[4],
                "poke6": pokemon[5],
                "item6": items[5],
                "regulation": regulation,
            }
        )

    def to_insert_tuple(self) -> tuple[Any, ...]:
        return (
            self.id,
            self.description,
            self.player_name,
            self.ingame_name,
            self.poke1,
            self.item1,
            self.poke2,
            self.item2,
            self.poke3,
            self.item3,
            self.poke4,
            self.item4,
            self.poke5,
            self.item5,
            self.poke6,
            self.item6,
            self.replica_code,
            self.replica_status,
            self.date_shared,
            self.event,
            self.pokepaste,
            self.evs,
            self.rank,
            self.source_url,
            self.regulation,
        )
