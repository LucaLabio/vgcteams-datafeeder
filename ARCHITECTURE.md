# VGCTeams Data Feeder — Architecture

## Intention

This project syncs new competitive Pokémon VGC team rows from the public [VGCPastes Google Sheet](https://docs.google.com/spreadsheets/d/1axlwmzPA49rYkqXh7zHvAtSP-TKbM0ijGYBPRflLSWw/edit) into `vgcteams` on Supabase. Each sheet tab is handled by a dedicated source script under `sources/` with a pinned column layout. The orchestrator (`main.py`) runs all sources sequentially, or a single source via `--source`. Run logs are uploaded to `logs/data_feeder/` in Supabase Storage after every execution.

## Architecture

```mermaid
flowchart LR
  registry[feeder/registry] --> runner[main.py]
  sources[sources/*.py] --> runner
  runner --> fetch[gviz_CSV_fetch]
  fetch --> clean[clean_and_trim]
  clean --> map[sheet_to_team_mapper]
  map --> parse[pokepaste_parser]
  parse --> model[Pydantic_VgcTeam]
  model --> dedupe[filter_existing_ids]
  dedupe --> db[Postgres_insert]
  db --> supabase[(public.vgcteams)]
  runner --> logUpload[log_storage]
  logUpload --> logsBucket[(Storage_logs/data_feeder)]
```





## Low-level module guide

- `main.py` — CLI orchestrator; runs all registered sources or one via `--source`, handles `--dry-run` and `--verbose`.
- `feeder/runner.py` — shared pipeline for a single `DataSource`: fetch tab, map rows, resolve pokemon/items, insert.
- `feeder/registry.py` — ordered list of all `DataSource` definitions.
- `feeder/types.py` — `DataSource` dataclass (`slug`, `tab_name`, `layout`).
- `sources/*.py` — one entry script per sheet tab; each defines a `SOURCE` with pinned layout and is runnable standalone.
- `config.py` — `Configurations` class; loads `.env`, validates settings, exposes uppercase attributes. Sole module allowed to read environment variables.
- `utils/logger.py` — shared `get_logger` singleton; UTC−3 timestamps, level filtering, stdout + local file output.
- `services/sheets.py` — downloads CSV via Google gviz export by sheet name.
- `services/sanitizer.py` — drops first 2 fluff rows, normalizes headers, preserves columns AL–AQ, trims empty columns elsewhere.
- `services/pokepaste.py` — resolves pokemon/items from sheet columns or pokepaste fallback; applies mega-stone naming rules on pokepaste path.
- `services/database.py` — reads existing IDs; bulk-inserts validated teams via psycopg.
- `services/log_storage.py` — uploads the local run log file to Supabase Storage at `{LOGS_BUCKET}/{LOGS_PREFIX}/`.
- `models/team.py` — `SheetTeamRow` and `VgcTeam` Pydantic models with sanitization validators.
- `mappers/sheet_columns.py` — maps spreadsheet headers to domain fields; supports both legacy and Champions sheet layouts.



## Data flow

1. Load configuration from `.env` via `Configurations`.
2. Configure logger using `LEVEL` (or `--verbose` override to `debug`).
3. For each registered `DataSource` (or the one selected by `--source`):
4. Fetch existing team IDs from Postgres.
5. Download CSV for the source's tab via gviz (`?tqx=out:csv&sheet={name}`).
6. Clean rows: skip first 2 fluff rows, promote row 3 as headers.
7. Map each row to `SheetTeamRow` using the source's pinned layout; skip rows without a valid team ID.
8. Skip rows whose `id` already exists in the database.
9. Resolve six pokemon names from positional columns; fall back to pokepaste if needed.
10. Resolve items from positional columns or pokepaste; default missing items to `None`.
11. Validate as `VgcTeam`; skip invalid or incomplete rows.
12. Insert new teams in a transaction (unless `--dry-run`).
13. Upload the run log file to Supabase Storage at `logs/data_feeder/`.



## Pokemon and item resolution

**Pokemon names (priority order):**

1. Columns AL–AQ (`Pokemon Text for Copypasta` header at AL3) — one name per column.
2. Champions layout columns 23–28 — used when AL–AQ are empty on Champions-format tabs.
3. Pokepaste fallback — parse Showdown paste via `{url}/json` when fewer than 6 names are found.

**Mega stone rule (pokepaste path only):** holders of mega stones are stored as `{Pokemon}-Mega` with title case on both segments (e.g. `Charizard-Mega`).

**Items:** resolved from pokepaste when a URL is present; Champions tabs also read items from positional columns 3, 4, 6, 7, 8, 9. Missing items default to `None`.

## Database schema



### `public.vgcteams`


| Column           | Type      | Notes                                   |
| ---------------- | --------- | --------------------------------------- |
| `id`             | `varchar` | PK; from `Team ID` / `Internal Team ID` |
| `description`    | `text`    | Team title                              |
| `player_name`    | `text`    | Player full name                        |
| `ingame_name`    | `text`    | In-game / Twitter handle                |
| `poke1`–`poke6`  | `text`    | Pokemon names                           |
| `item1`–`item6`  | `text`    | Held items                              |
| `replica_code`   | `text`    | Rental / replica code                   |
| `replica_status` | `bool`    | Has replica                             |
| `date_shared`    | `date`    | Date shared                             |
| `event`          | `text`    | Tournament or source event              |
| `pokepaste`      | `text`    | Pokepaste URL                           |
| `evs`            | `bool`    | EVs available                           |
| `rank`           | `text`    | Placement / rank                        |
| `source_url`     | `text`    | Source link                             |




### `public.blacklist`


| Column    | Type     | Notes                                       |
| --------- | -------- | ------------------------------------------- |
| `id`      | `bigint` | PK, autoincrement                           |
| `name`    | `text`   | Sheet tab name (matched case-insensitively) |
| `comment` | `text`   | Reason for exclusion                        |


Add rows directly in Supabase to exclude additional tabs without code changes.

## Configuration

All environment variables are loaded by `Configurations` in `config.py`. No other module may call `os.getenv` or `load_dotenv`.

```python
from config import Configurations

_CONFIGS = Configurations()

database_url = _CONFIGS.DATABASE_URL
sheet_url = _CONFIGS.SHEET_URL
spreadsheet_id = _CONFIGS.SPREADSHEET_ID
```


| `.env` key                  | `Configurations` attribute  | Required | Description                                           |
| --------------------------- | --------------------------- | -------- | ----------------------------------------------------- |
| `DATABASE_URL`              | `DATABASE_URL`              | yes      | Postgres connection string                            |
| `SHEET_URL`                 | `SHEET_URL`                 | yes      | Full VGCPastes Google Sheet URL                       |
| *(derived)*                 | `SPREADSHEET_ID`            | —        | Parsed from `SHEET_URL`                               |
| `LEVEL`                     | `LOG_LEVEL`                 | no       | `debug`, `info`, `warn`, `error` (default `info`)     |
| `SUPABASE_URL`              | `SUPABASE_URL`              | yes      | Project URL for Storage upload                        |
| `SUPABASE_SERVICE_ROLE_KEY` | `SUPABASE_SERVICE_ROLE_KEY` | yes      | Service role key for Storage upload                   |
| `DB_SCHEMA`                 | `DB_SCHEMA`                 | no       | Postgres schema (default `public`)                    |
| `TEAMS_TABLE`               | `TEAMS_TABLE`               | no       | Teams table name (default `vgcteams`)                 |
| `BLACKLIST_TABLE`           | `BLACKLIST_TABLE`           | no       | Blacklist table name (default `blacklist`)            |
| `LOGS_BUCKET`               | `LOGS_BUCKET`               | no       | Supabase Storage bucket for run logs (default `logs`) |
| `LOCAL_LOG_DIR`             | `LOCAL_LOG_DIR`             | no       | Local directory for run log files (default `logs`)    |




## Logging

Import and use the shared logger from any module:

```python
from utils.logger import get_logger

get_logger.info("Inserted 42 new teams")
get_logger.warn("Skipped row: missing pokemon")
get_logger.error("CSV export failed")
```

- Format: `[dd/mm/yyyy hour:minute:second] - [level]: Message`
- Timezone: fixed UTC−3
- Output: stdout + local file under `logs/run_YYYYMMDD_HHMMSS.log`
- On exit (success or failure), the run log is uploaded to the Supabase `logs` bucket



## How to run

```bash
cd vgcteams-datafeeder
pip install -r requirements.txt
# Copy .env.example → .env and fill in values
python main.py --dry-run          # validate only
python main.py                      # insert new teams
python main.py --sheet "Champions M-B"
python main.py --verbose            # debug logging
```



## File layout

```
vgcteams-datafeeder/
  ARCHITECTURE.md
  .env.example
  .gitignore
  requirements.txt
  main.py
  config.py
  utils/
    logger.py
  models/
    team.py
  services/
    log_storage.py
    sheets.py
    sanitizer.py
    pokepaste.py
    database.py
  mappers/
    sheet_columns.py
```
