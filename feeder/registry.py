from feeder.types import DataSource
from sources.champions_ma import SOURCE as CHAMPIONS_MA
from sources.champions_ma_featured_teams import SOURCE as CHAMPIONS_MA_FEATURED
from sources.champions_mb import SOURCE as CHAMPIONS_MB
from sources.reg_i_featured_teams import SOURCE as REG_I_FEATURED
from sources.sv_regulation_i import SOURCE as SV_REGULATION_I

ALL_SOURCES: list[DataSource] = [
    CHAMPIONS_MB,
    CHAMPIONS_MA,
    CHAMPIONS_MA_FEATURED,
    SV_REGULATION_I,
    REG_I_FEATURED,
]

SOURCE_BY_SLUG: dict[str, DataSource] = {source.slug: source for source in ALL_SOURCES}
