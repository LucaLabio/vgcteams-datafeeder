import _bootstrap  # noqa: F401

from feeder.types import DataSource
from feeder.runner import run_source_main
from mappers.sheet_columns import LAYOUT_REGULATION_SV

SOURCE = DataSource(
    slug="sv_regulation_i",
    tab_name="SV Regulation I",
    layout=LAYOUT_REGULATION_SV,
)

if __name__ == "__main__":
    run_source_main(SOURCE)
