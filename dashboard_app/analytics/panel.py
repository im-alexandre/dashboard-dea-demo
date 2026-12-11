from __future__ import annotations

import numpy as np
import pandas as pd


def build_cdi_monthly(df: pd.DataFrame) -> pd.DataFrame:
    if "VALOR_CDI_DIA" not in df.columns:
        return pd.DataFrame(columns=["MES", "CDI_RET_M"])

    cdi = df[["MES", "VALOR_CDI_DIA"]].dropna().copy()
    if cdi.empty:
        return pd.DataFrame(columns=["MES", "CDI_RET_M"])

    if "DT_COMPTC" in df.columns and df["DT_COMPTC"].notna().any():
        cdi = df[["DT_COMPTC", "MES", "VALOR_CDI_DIA"]].dropna().copy()
        cdi = cdi.groupby("DT_COMPTC", as_index=False).agg(
            MES=("MES", "first"),
            VALOR_CDI_DIA=("VALOR_CDI_DIA", "mean"),
        )
        cdi["CDI_RET_D"] = cdi["VALOR_CDI_DIA"] / 100.0
        return (
            cdi.groupby("MES", as_index=False)["CDI_RET_D"]
            .apply(lambda values: (1.0 + values).prod() - 1.0)
            .rename(columns={"CDI_RET_D": "CDI_RET_M"})
        )

    cdi = (
        cdi.groupby("MES", as_index=False)["VALOR_CDI_DIA"]
        .mean()
        .rename(columns={"VALOR_CDI_DIA": "CDI_RET_M"})
    )
    cdi["CDI_RET_M"] = cdi["CDI_RET_M"] / 100.0
    return cdi


def build_monthly_panel(df_daily: pd.DataFrame) -> pd.DataFrame:
    df = df_daily.copy().reset_index(drop=True)
    df["_SOURCE_ORDER"] = np.arange(len(df))
    sort_columns = ["CNPJ_FUNDO_CLASSE", "MES"]
    if "DT_COMPTC" in df.columns and df["DT_COMPTC"].notna().any():
        sort_columns.append("DT_COMPTC")
    sort_columns.append("_SOURCE_ORDER")
    df = df.sort_values(sort_columns)

    base_columns = ["CNPJ_FUNDO_CLASSE", "DENOMINACAO_SOCIAL", "MES", "VL_QUOTA"]
    if "DT_COMPTC" in df.columns:
        base_columns.insert(3, "DT_COMPTC")
    last_in_month = (
        df.groupby(["CNPJ_FUNDO_CLASSE", "MES"], as_index=False)
        .tail(1)[base_columns]
        .rename(columns={"VL_QUOTA": "QUOTA_FECHAMENTO"})
    )
    last_in_month["RET_M"] = last_in_month.groupby("CNPJ_FUNDO_CLASSE")[
        "QUOTA_FECHAMENTO"
    ].pct_change(fill_method=None)

    if "VL_PATRIM_MEDIO_MES" in df.columns and df["VL_PATRIM_MEDIO_MES"].notna().any():
        pl_monthly = (
            df.groupby(["CNPJ_FUNDO_CLASSE", "MES"], as_index=False)["VL_PATRIM_MEDIO_MES"]
            .mean()
            .rename(columns={"VL_PATRIM_MEDIO_MES": "PL_M"})
        )
    elif "VL_PATRIM_LIQ" in df.columns:
        pl_monthly = (
            df.groupby(["CNPJ_FUNDO_CLASSE", "MES"], as_index=False)["VL_PATRIM_LIQ"]
            .mean()
            .rename(columns={"VL_PATRIM_LIQ": "PL_M"})
        )
    else:
        pl_monthly = last_in_month[["CNPJ_FUNDO_CLASSE", "MES"]].assign(PL_M=np.nan)

    if "TAXA_ADM_MIX" in df.columns and df["TAXA_ADM_MIX"].notna().any():
        tax_monthly = (
            df.groupby(["CNPJ_FUNDO_CLASSE", "MES"], as_index=False)["TAXA_ADM_MIX"]
            .mean()
            .rename(columns={"TAXA_ADM_MIX": "TAXA_ADM_M"})
        )
    else:
        tax_monthly = pd.DataFrame({"CNPJ_FUNDO_CLASSE": [], "MES": [], "TAXA_ADM_M": []})

    panel = last_in_month.merge(pl_monthly, on=["CNPJ_FUNDO_CLASSE", "MES"], how="left")
    panel = panel.merge(tax_monthly, on=["CNPJ_FUNDO_CLASSE", "MES"], how="left")
    panel = panel.merge(build_cdi_monthly(df), on="MES", how="left")
    panel["LN_PL_M"] = np.log(panel["PL_M"].where(panel["PL_M"].gt(0)))
    panel["EXCESS_RET_M"] = panel["RET_M"] - panel["CDI_RET_M"]
    return panel.drop(columns="_SOURCE_ORDER", errors="ignore")


def normalize_tax_rate(values: pd.Series) -> pd.Series:
    median = np.nanmedian(values.values) if values.notna().any() else np.nan
    if np.isfinite(median) and median > 1.5:
        return values / 100.0
    return values


def aggregate_window(panel: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    filtered = panel[(panel["MES"] >= start) & (panel["MES"] <= end)].copy()
    filtered = filtered.dropna(subset=["RET_M"])

    aggregate = filtered.groupby(["CNPJ_FUNDO_CLASSE", "DENOMINACAO_SOCIAL"], as_index=False).agg(
        RENT_AGG=("RET_M", lambda values: (1.0 + values).prod() - 1.0),
        VOL_ANUAL=(
            "RET_M",
            lambda values: (
                np.nanstd(values, ddof=1) * np.sqrt(12.0) if values.notna().sum() >= 2 else np.nan
            ),
        ),
        PL_MEDIO=("PL_M", "mean"),
        TX_ADM_MEDIA=("TAXA_ADM_M", "mean"),
        CDI_AGG=(
            "CDI_RET_M",
            lambda values: (1.0 + values.dropna()).prod() - 1.0 if values.dropna().size else np.nan,
        ),
        N_MESES=("RET_M", "count"),
    )

    aggregate["TX_ADM_MEDIA_NORM"] = normalize_tax_rate(aggregate["TX_ADM_MEDIA"])
    aggregate["Y_GROSS"] = 1.0 + aggregate["RENT_AGG"]
    aggregate.loc[aggregate["Y_GROSS"] <= 0, "Y_GROSS"] = np.nan
    return aggregate
