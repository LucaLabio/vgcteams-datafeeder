import _bootstrap  # noqa: F401

from feeder.types import DataSource
from feeder.runner import run_source_main
from mappers.sheet_columns import LAYOUT_CHAMPIONS_MA

SOURCE = DataSource(
    slug="champions_ma",
    tab_name="Champions M-A",
    layout=LAYOUT_CHAMPIONS_MA,
)

if __name__ == "__main__":
    run_source_main(SOURCE)
