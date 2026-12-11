from io import BytesIO

import pandas as pd
import pytest

from dashboard_app.analytics.dea import dea_sbm_vrs
from dashboard_app.analytics.panel import aggregate_window, build_monthly_panel
from dashboard_app.demo import demo_csv
from dashboard_app.ingestion import load_and_standardize


def test_demo_runs_from_csv_to_frontier():
    assert demo_csv().getvalue() == demo_csv().getvalue()
    ingestion = load_and_standardize([demo_csv()])
    assert not ingestion.warnings
    assert len(ingestion.dataframe) == 8 * 13
    panel = build_monthly_panel(ingestion.dataframe)
    base = aggregate_window(panel, panel["MES"].min(), panel["MES"].max())
    result = dea_sbm_vrs(base)
    assert len(result) == 8
    assert base["N_MESES"].eq(12).all()
    assert result["DEA_SBM_SCORE"].between(0, 100).all()
    assert set(result["FRONTEIRA"]) == {"Eficiente", "Ineficiente"}


def test_csv_preserves_identifiers_and_legacy_decimals():
    csv = BytesIO("DATA;CNPJ;FUNDO;COTA\n31/01/2025;0000123;Fundo É;1.234,50\n".encode("latin1"))
    ingestion = load_and_standardize([csv])
    assert not ingestion.warnings
    row = ingestion.dataframe.iloc[0]
    assert row["CNPJ_FUNDO_CLASSE"] == "0000123"
    assert row["MES"] == pd.Timestamp("2025-01-01")
    assert row["VL_QUOTA"] == pytest.approx(1234.50)


def test_incomplete_csv_returns_warning_instead_of_crashing_ui():
    result = load_and_standardize([BytesIO(b"CNPJ,FUNDO\n0123,Fundo X\n")])
    assert result.dataframe.empty
    assert "VL_QUOTA" in result.warnings[0]


def test_two_valid_months_without_assets_still_produce_a_return():
    csv = BytesIO(b"MES,CNPJ,FUNDO,QUOTA\n2025-01,0001,Fundo X,100\n2025-02,0001,Fundo X,110\n")
    panel = build_monthly_panel(load_and_standardize([csv]).dataframe)
    assert panel["PL_M"].isna().all()
    assert panel["RET_M"].iloc[1] == pytest.approx(0.10)
