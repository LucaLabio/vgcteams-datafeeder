import _bootstrap  # noqa: F401

from feeder.types import DataSource
from feeder.runner import run_source_main
from mappers.sheet_columns import LAYOUT_CHAMPIONS_MB

SOURCE = DataSource(
    slug="champions_mb",
    tab_name="Champions M-B",
    layout=LAYOUT_CHAMPIONS_MB,
)

if __name__ == "__main__":
    run_source_main(SOURCE)
