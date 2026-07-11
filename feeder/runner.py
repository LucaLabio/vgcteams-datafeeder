import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from pydantic import ValidationError

from config import Configurations
from feeder.types import DataSource
from mappers.sheet_columns import map_row_to_sheet_team
from models.team import SheetTeamRow, VgcTeam
from services.database import fetch_existing_team_ids, insert_teams
from services.log_storage import upload_run_log
from services.pokepaste import resolve_team_pokemon_and_items
from services.sheets import SheetTab, load_tab_rows
from utils.logger import configure_logger, get_logger


@dataclass
class RunStats:
    rows_read: int = 0
    skipped_existing: int = 0
    skipped_invalid: int = 0
    skipped_missing_mons: int = 0
    inserted: int = 0
    errors: list[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VGCTeams Google Sheets data feeder")
    parser.add_argument("--dry-run", action="store_true", help="Validate without inserting")
    parser.add_argument("--verbose", action="store_true", help="Override log level to debug")
    return parser.parse_args()


def process_tab(
    client: httpx.Client,
    source: DataSource,
    existing_ids: set[str],
    stats: RunStats,
) -> list[VgcTeam]:
    tab = SheetTab(title=source.tab_name)
    headers, rows = load_tab_rows(client, tab)
    if not rows:
        get_logger.warn(f"Tab '{source.tab_name}' has no data rows")
        return []

    teams: list[VgcTeam] = []

    for row in rows:
        stats.rows_read += 1
        sheet_row = map_row_to_sheet_team(row, headers, layout=source.layout)
        if sheet_row is None:
            stats.skipped_invalid += 1
            continue
        if sheet_row.id in existing_ids:
            stats.skipped_existing += 1
            get_logger.debug(f"Skipping existing id {sheet_row.id}")
            continue

        resolved = resolve_team_pokemon_and_items(
            sheet_pokemon=sheet_row.pokemon_names,
            sheet_items=sheet_row.item_names,
            pokepaste_url=sheet_row.pokepaste,
            client=client,
        )
        if resolved is None:
            stats.skipped_missing_mons += 1
            get_logger.warn(
                f"Skipping id {sheet_row.id} on tab '{source.tab_name}': "
                "could not resolve 6 pokemon names"
            )
            continue

        pokemon, items = resolved
        enriched = SheetTeamRow(
            **sheet_row.model_dump(exclude={"pokemon_names", "item_names"}),
            pokemon_names=pokemon,
            item_names=items,
        )
        try:
            team = VgcTeam.from_sheet_row(enriched, regulation=source.tab_name)
        except ValidationError as exc:
            stats.skipped_invalid += 1
            get_logger.warn(f"Validation failed for id {sheet_row.id}: {exc}")
            continue

        teams.append(team)
        get_logger.debug(f"Prepared team id {team.id} from tab '{source.tab_name}'")

    return teams


def run_source(source: DataSource, dry_run: bool) -> int:
    stats = RunStats()
    teams: list[VgcTeam] = []

    with httpx.Client() as client:
        existing_ids = fetch_existing_team_ids()
        get_logger.debug(f"Processing source '{source.slug}' (tab '{source.tab_name}')")
        try:
            teams = process_tab(client, source, existing_ids, stats)
        except Exception as exc:
            message = f"Failed processing tab '{source.tab_name}': {exc}"
            stats.errors.append(message)
            get_logger.error(message)

    if dry_run:
        get_logger.debug(f"Dry run: would insert {len(teams)} teams")
    else:
        try:
            stats.inserted = insert_teams(teams)
        except Exception as exc:
            message = f"Database insert failed: {exc}"
            stats.errors.append(message)
            get_logger.error(message)

    get_logger.info(
        f"Run summary [{source.slug}]: "
        f"rows={stats.rows_read}, "
        f"skipped_existing={stats.skipped_existing}, "
        f"skipped_invalid={stats.skipped_invalid}, "
        f"skipped_missing_mons={stats.skipped_missing_mons}, "
        f"inserted={stats.inserted}"
    )
    return 1 if stats.errors else 0


def run_source_main(source: DataSource) -> None:
    args = parse_args()
    configs = Configurations()
    log_level = "debug" if args.verbose else configs.LOG_LEVEL
    log_file = configure_logger(
        level=log_level,
        log_dir=Path(configs.LOCAL_LOG_DIR),
        source_slug=source.slug,
    )
    exit_code = 1

    try:
        get_logger.info(f"Starting VGCTeams data feeder [{source.slug}]")
        exit_code = run_source(source=source, dry_run=args.dry_run)
    except Exception as exc:
        get_logger.error(f"Fatal error: {exc}")
        exit_code = 1
    finally:
        if log_file:
            try:
                upload_run_log(log_file)
            except Exception as exc:
                get_logger.error(f"Failed to upload run log: {exc}")

    sys.exit(exit_code)
