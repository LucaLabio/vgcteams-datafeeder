import _bootstrap  # noqa: F401

from feeder.types import DataSource
from feeder.runner import run_source_main
from mappers.sheet_columns import LAYOUT_FEATURED

SOURCE = DataSource(
    slug="champions_ma_featured_teams",
    tab_name="Champions M-A Featured Teams",
    layout=LAYOUT_FEATURED,
)

if __name__ == "__main__":
    run_source_main(SOURCE)
