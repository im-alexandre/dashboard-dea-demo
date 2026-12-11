from __future__ import annotations

import pandas as pd

from dashboard_app.analytics.regression import coef_table
from dashboard_app.constants import AGGREGATE_DISPLAY_COLUMNS, DEA_DISPLAY_COLUMNS


def aggregate_table_style(aggregate: pd.DataFrame):
    return (
        aggregate[AGGREGATE_DISPLAY_COLUMNS]
        .sort_values("RENT_AGG", ascending=False)
        .style.format(
            {
                "RENT_AGG": "{:.2%}",
                "VOL_ANUAL": "{:.2%}",
                "PL_MEDIO": "{:,.0f}",
                "TX_ADM_MEDIA": "{:.6f}",
                "TX_ADM_MEDIA_NORM": "{:.6f}",
                "CDI_AGG": "{:.2%}",
                "N_MESES": "{:.0f}",
            }
        )
    )


def regression_table_style(hac_model, hc3_model):
    table = pd.concat(
        [
            coef_table(hac_model, "OLS + HAC (NW)"),
            coef_table(hc3_model, "OLS + HC3"),
        ],
        axis=0,
    )
    return table, table.style.format(
        {"Coef": "{:.6f}", "SE": "{:.6f}", "t": "{:.3f}", "p": "{:.4f}"}
    )


def vif_table_style(vif_frame: pd.DataFrame):
    return vif_frame.style.format({"VIF": "{:.2f}"})


def dea_table_style(dea_frame: pd.DataFrame):
    return dea_frame[DEA_DISPLAY_COLUMNS].style.format(
        {
            "DEA_SBM_SCORE": "{:.2f}",
            "RENT_AGG": "{:.2%}",
            "VOL_ANUAL": "{:.2%}",
            "PL_MEDIO": "{:,.0f}",
            "TX_ADM_MEDIA_NORM": "{:.6f}",
            "SLACK_VOL": "{:.6f}",
            "SLACK_TXADM": "{:.6f}",
            "SLACK_OUT_GROSS": "{:.6f}",
            "REDUZIR_VOL_%": "{:.2%}",
            "REDUZIR_TXADM_%": "{:.2%}",
            "VOL_TARGET": "{:.2%}",
            "TXADM_TARGET": "{:.6f}",
            "RENT_TARGET": "{:.2%}",
        }
    )


def to_csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8")
