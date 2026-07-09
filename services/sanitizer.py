from io import StringIO
from typing import Any

import pandas as pd

from mappers.sheet_columns import POKEMON_COLUMN_INDICES, normalize_header, validate_copypasta_header
from utils.logger import get_logger


def _ensure_min_columns(df: pd.DataFrame, min_columns: int) -> pd.DataFrame:
    if len(df.columns) >= min_columns:
        return df
    extra = min_columns - len(df.columns)
    for offset in range(extra):
        df[f"_pad_{offset}"] = ""
    return df


def _drop_empty_columns_except_reserved(df: pd.DataFrame) -> pd.DataFrame:
    reserved = set(POKEMON_COLUMN_INDICES)
    columns_to_drop: list[Any] = []
    for idx, column in enumerate(df.columns):
        if idx in reserved:
            continue
        series = df[column]
        if series.astype(str).str.strip().eq("").all():
            columns_to_drop.append(column)
    if columns_to_drop:
        df = df.drop(columns=columns_to_drop)
    return df


def clean_sheet_dataframe(raw_csv: str, sheet_name: str) -> tuple[list[str], list[list[Any]]]:
    df = pd.read_csv(
        StringIO(raw_csv),
        header=None,
        dtype=str,
        keep_default_na=False,
    )
    df = df.fillna("")

    if len(df) < 3:
        get_logger.warn(f"Tab '{sheet_name}' has fewer than 3 rows; skipping")
        return [], []

    df = df.iloc[2:].reset_index(drop=True)
    if df.empty:
        return [], []

    headers = [normalize_header(value) for value in df.iloc[0].tolist()]
    df = _ensure_min_columns(df, max(POKEMON_COLUMN_INDICES) + 1)
    headers = [normalize_header(value) for value in df.iloc[0].tolist()]

    if not validate_copypasta_header(headers):
        get_logger.warn(
            f"Tab '{sheet_name}' missing expected header "
            f"'Pokemon Text for Copypasta' at column AL; using positional columns"
        )

    data_df = df.iloc[1:].reset_index(drop=True)
    data_df.columns = list(range(len(data_df.columns)))
    data_df = _drop_empty_columns_except_reserved(data_df)
    data_df = _ensure_min_columns(data_df, max(POKEMON_COLUMN_INDICES) + 1)

    rows = data_df.values.tolist()
    return headers, rows
