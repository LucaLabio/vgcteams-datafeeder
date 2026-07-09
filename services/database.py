from typing import Any

import psycopg

from config import Configurations
from models.team import VgcTeam
from utils.logger import get_logger

_CONFIGS = Configurations()


def _build_insert_sql() -> str:
    teams_table = _CONFIGS.TEAMS_TABLE_QUALIFIED
    return f"""
INSERT INTO {teams_table} (
    id, description, player_name, ingame_name,
    poke1, item1, poke2, item2, poke3, item3,
    poke4, item4, poke5, item5, poke6, item6,
    replica_code, replica_status, date_shared, event,
    pokepaste, evs, rank, source_url, regulation
) VALUES (
    %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s,
    %s, %s, %s, %s, %s
)
"""


def _connect() -> psycopg.Connection[Any]:
    return psycopg.connect(_CONFIGS.DATABASE_URL)


def fetch_blacklisted_tabs() -> dict[str, str]:
    blacklist_table = _CONFIGS.BLACKLIST_TABLE_QUALIFIED
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT name, comment FROM {blacklist_table}")
            rows = cur.fetchall()
    blacklist: dict[str, str] = {}
    for name, comment in rows:
        key = str(name).strip().lower()
        blacklist[key] = str(comment or "").strip()
    get_logger.debug(f"Loaded {len(blacklist)} blacklisted tabs")
    return blacklist


def fetch_existing_team_ids() -> set[str]:
    teams_table = _CONFIGS.TEAMS_TABLE_QUALIFIED
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT id FROM {teams_table}")
            rows = cur.fetchall()
    existing = {str(row[0]) for row in rows}
    get_logger.debug(f"Found {len(existing)} existing team ids in database")
    return existing


def insert_teams(teams: list[VgcTeam]) -> int:
    if not teams:
        return 0
    tuples = [team.to_insert_tuple() for team in teams]
    insert_sql = _build_insert_sql()
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(insert_sql, tuples)
        conn.commit()
    get_logger.info(f"Inserted {len(teams)} new teams")
    return len(teams)
