import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from pydantic import ValidationError

from config import Configurations
from mappers.sheet_columns import map_row_to_sheet_team
from models.team import SheetTeamRow, VgcTeam
from services.database import (
    fetch_blacklisted_tabs,
    fetch_existing_team_ids,
    insert_teams,
)
from services.log_storage import upload_run_log
from services.pokepaste import resolve_team_pokemon_and_items
from services.sheets import (
    SheetTab,
    discover_sheet_tabs,
    filter_tabs_by_blacklist,
    load_tab_rows,
)
from utils.logger import configure_logger, get_logger


@dataclass
class RunStats:
    tabs_processed: int = 0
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
    parser.add_argument("--sheet", type=str, default="", help="Process a single tab by name")
    return parser.parse_args()


def select_tabs(tabs: list[SheetTab], sheet_filter: str) -> list[SheetTab]:
    if not sheet_filter:
        return tabs
    target = sheet_filter.strip().lower()
    matched = [tab for tab in tabs if tab.title.strip().lower() == target]
    if not matched:
        raise ValueError(f"No sheet tab matched --sheet '{sheet_filter}'")
    return matched


def process_tab(
    client: httpx.Client,
    tab: SheetTab,
    existing_ids: set[str],
    stats: RunStats,
) -> list[VgcTeam]:
    headers, rows = load_tab_rows(client, tab)
    if not rows:
        get_logger.warn(f"Tab '{tab.title}' has no data rows")
        return []

    teams: list[VgcTeam] = []
    stats.tabs_processed += 1

    for row in rows:
        stats.rows_read += 1
        sheet_row = map_row_to_sheet_team(row, headers)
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
                f"Skipping id {sheet_row.id} on tab '{tab.title}': "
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
            team = VgcTeam.from_sheet_row(enriched, regulation=tab.title)
        except ValidationError as exc:
            stats.skipped_invalid += 1
            get_logger.warn(f"Validation failed for id {sheet_row.id}: {exc}")
            continue

        teams.append(team)
        get_logger.debug(f"Prepared team id {team.id} from tab '{tab.title}'")

    return teams


def run_feeder(dry_run: bool, sheet_filter: str) -> int:
    stats = RunStats()
    all_teams: list[VgcTeam] = []

    with httpx.Client() as client:
        blacklist = fetch_blacklisted_tabs()
        existing_ids = fetch_existing_team_ids()
        tabs = discover_sheet_tabs(client)
        tabs = filter_tabs_by_blacklist(tabs, blacklist)
        tabs = select_tabs(tabs, sheet_filter)

        for tab in tabs:
            get_logger.debug(f"Processing tab '{tab.title}'")
            try:
                tab_teams = process_tab(client, tab, existing_ids, stats)
                all_teams.extend(tab_teams)
            except Exception as exc:
                message = f"Failed processing tab '{tab.title}': {exc}"
                stats.errors.append(message)
                get_logger.error(message)

    if dry_run:
        get_logger.debug(f"Dry run: would insert {len(all_teams)} teams")
    else:
        try:
            stats.inserted = insert_teams(all_teams)
        except Exception as exc:
            message = f"Database insert failed: {exc}"
            stats.errors.append(message)
            get_logger.error(message)

    get_logger.info(
        "Run summary: "
        f"tabs={stats.tabs_processed}, rows={stats.rows_read}, "
        f"skipped_existing={stats.skipped_existing}, "
        f"skipped_invalid={stats.skipped_invalid}, "
        f"skipped_missing_mons={stats.skipped_missing_mons}, "
        f"inserted={stats.inserted}"
    )
    return 1 if stats.errors else 0


def main() -> None:
    args = parse_args()
    configs = Configurations()
    log_level = "debug" if args.verbose else configs.LOG_LEVEL
    log_file = configure_logger(level=log_level, log_dir=Path(configs.LOCAL_LOG_DIR))
    exit_code = 1

    try:
        get_logger.info("Starting VGCTeams data feeder")
        exit_code = run_feeder(dry_run=args.dry_run, sheet_filter=args.sheet)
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


if __name__ == "__main__":
    main()
