from __future__ import annotations

import re
from typing import BinaryIO, Iterable

import pandas as pd

from dashboard_app.constants import COLUMN_SYNONYMS, NUMERIC_COLUMNS, REQUIRED_COLUMNS
from dashboard_app.models import IngestionResult

MONTH_NAME_TO_NUMBER = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "março": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}


def normalize_numeric_token(value) -> str | None:
    if pd.isna(value):
        return None

    token = str(value).strip()
    if not token or token.lower() in {"nan", "none", "null"}:
        return None

    token = token.replace(" ", "")
    if "," in token and "." in token:
        if token.rfind(",") > token.rfind("."):
            return token.replace(".", "").replace(",", ".")
        return token.replace(",", "")
    if "," in token:
        return token.replace(".", "").replace(",", ".")
    if token.count(".") > 1:
        head, tail = token.split(".", 1)
        return head + tail.replace(".", "")
    return token


def to_numeric_flexible(series: pd.Series) -> pd.Series:
    if series.dtype != object:
        return pd.to_numeric(series, errors="coerce")
    normalized = series.map(normalize_numeric_token)
    return pd.to_numeric(normalized, errors="coerce")


def parse_mes_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.dt.to_period("M").dt.to_timestamp()

    normalized = series.astype(str).str.strip().str.lower()
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    month_pattern = re.compile(r"^(?P<month>[a-zç]+)[/-](?P<year>\d{4})$")
    for idx, value in normalized.items():
        if not value or value in {"nan", "nat", "none"}:
            continue

        match = month_pattern.match(value)
        if match:
            month_number = MONTH_NAME_TO_NUMBER.get(match.group("month"))
            if month_number is not None:
                parsed.at[idx] = pd.Timestamp(
                    year=int(match.group("year")), month=month_number, day=1
                )
                continue

        timestamp = pd.to_datetime(value, errors="coerce", dayfirst=not value[:4].isdigit())
        if pd.notna(timestamp):
            parsed.at[idx] = timestamp.to_period("M").to_timestamp()

    return parsed


def pick_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for candidate in candidates:
        if candidate in df.columns:
            return candidate
    return None


def rename_first(df: pd.DataFrame, std_name: str, candidates: list[str]) -> pd.DataFrame:
    current = pick_col(df, candidates)
    if current and current != std_name:
        return df.rename(columns={current: std_name})
    return df


def read_csv_with_fallback(file_obj: BinaryIO) -> pd.DataFrame:
    try:
        file_obj.seek(0)
        return pd.read_csv(file_obj, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        file_obj.seek(0)
        return pd.read_csv(file_obj, sep=None, engine="python", dtype=str, encoding="latin1")


def normalize_schema(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized.columns = [str(col).upper().strip().replace('"', "") for col in normalized.columns]

    for std_name, candidates in COLUMN_SYNONYMS.items():
        normalized = rename_first(normalized, std_name, candidates)

    if "DT_COMPTC" in normalized.columns:
        dates = normalized["DT_COMPTC"].astype("string").str.strip()
        iso = dates.str.match(r"^\d{4}-\d{2}-\d{2}", na=False)
        normalized["DT_COMPTC"] = pd.to_datetime(
            dates.where(iso), format="mixed", errors="coerce"
        ).fillna(pd.to_datetime(dates.where(~iso), format="mixed", dayfirst=True, errors="coerce"))
    if "MES" in normalized.columns:
        normalized["MES"] = parse_mes_series(normalized["MES"])

    for col in NUMERIC_COLUMNS:
        if col in normalized.columns:
            normalized[col] = to_numeric_flexible(normalized[col])

    if "MES" not in normalized.columns and "DT_COMPTC" in normalized.columns:
        normalized["MES"] = normalized["DT_COMPTC"].dt.to_period("M").dt.to_timestamp()
    elif "MES" in normalized.columns and "DT_COMPTC" in normalized.columns:
        missing_mes = normalized["MES"].isna()
        if missing_mes.any():
            normalized.loc[missing_mes, "MES"] = (
                normalized.loc[missing_mes, "DT_COMPTC"].dt.to_period("M").dt.to_timestamp()
            )

    return normalized


def load_and_standardize(files: Iterable[BinaryIO]) -> IngestionResult:
    dataframes: list[pd.DataFrame] = []
    warnings: list[str] = []

    for file_obj in files:
        try:
            frame = read_csv_with_fallback(file_obj)
        except (
            UnicodeError,
            pd.errors.ParserError,
            pd.errors.EmptyDataError,
            OSError,
            ValueError,
        ) as exc:
            filename = getattr(file_obj, "name", "arquivo")
            warnings.append(f"Erro ao ler {filename}: {exc}")
            continue

        dataframes.append(normalize_schema(frame))

    if not dataframes:
        return IngestionResult(pd.DataFrame(), warnings)

    merged = pd.concat(dataframes, ignore_index=True)
    missing = REQUIRED_COLUMNS - set(merged.columns)
    if missing:
        warnings.append(f"Colunas obrigatórias ausentes: {', '.join(sorted(missing))}.")
        return IngestionResult(pd.DataFrame(), warnings)

    valid = merged.dropna(subset=sorted(REQUIRED_COLUMNS))
    valid = valid[valid["VL_QUOTA"] > 0]
    if len(valid) < len(merged):
        warnings.append(
            f"{len(merged) - len(valid)} linha(s) sem identificação, data ou cota positiva."
        )
    return IngestionResult(valid, warnings)
