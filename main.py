import argparse
import sys
from pathlib import Path

from config import Configurations
from feeder.registry import ALL_SOURCES, SOURCE_BY_SLUG
from feeder.runner import run_source
from services.log_storage import upload_run_log
from utils.logger import configure_logger, get_logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VGCTeams Google Sheets data feeder")
    parser.add_argument("--dry-run", action="store_true", help="Validate without inserting")
    parser.add_argument("--verbose", action="store_true", help="Override log level to debug")
    parser.add_argument(
        "--source",
        type=str,
        default="",
        help="Run a single data source by slug (see sources/)",
    )
    return parser.parse_args()


def resolve_sources(source_filter: str):
    if not source_filter:
        return ALL_SOURCES
    slug = source_filter.strip().lower()
    source = SOURCE_BY_SLUG.get(slug)
    if source is None:
        available = ", ".join(sorted(SOURCE_BY_SLUG))
        raise ValueError(f"No data source matched --source '{source_filter}'. Available: {available}")
    return [source]


def main() -> None:
    args = parse_args()
    configs = Configurations()
    log_level = "debug" if args.verbose else configs.LOG_LEVEL
    exit_code = 0

    try:
        sources = resolve_sources(args.source)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)

    for source in sources:
        log_file = configure_logger(
            level=log_level,
            log_dir=Path(configs.LOCAL_LOG_DIR),
            source_slug=source.slug,
        )
        source_exit_code = 1

        try:
            get_logger.info(f"Starting VGCTeams data feeder [{source.slug}]")
            source_exit_code = run_source(source=source, dry_run=args.dry_run)
        except Exception as exc:
            get_logger.error(f"Fatal error: {exc}")
            source_exit_code = 1
        finally:
            if log_file:
                try:
                    upload_run_log(log_file)
                except Exception as exc:
                    get_logger.error(f"Failed to upload run log: {exc}")

        if source_exit_code != 0:
            exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
