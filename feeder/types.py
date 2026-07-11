from dataclasses import dataclass

from mappers.sheet_columns import TeamIdSheetLayout


@dataclass(frozen=True)
class DataSource:
    slug: str
    tab_name: str
    layout: TeamIdSheetLayout | None = None
