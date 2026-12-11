from io import BytesIO
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard_app.presentation.tables import to_csv_bytes


def test_dashboard_opens_with_synthetic_funds_and_calculates_dea():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "dashboard.py", default_timeout=30
    ).run()

    assert not app.exception
    assert not app.error
    assert any("oito fundos fictícios" in item.value for item in app.info)
    tables = [element.value for element in app.dataframe]
    dea = next(table for table in tables if "DEA_SBM_SCORE" in table)
    assert len(dea) == 8
    assert dea["DEA_SBM_SCORE"].between(0, 100).all()
    assert dea["FRONTEIRA"].value_counts().to_dict() == {"Eficiente": 4, "Ineficiente": 4}
    assert any(
        "Baixar resultados DEA" in button.proto.label for button in app.get("download_button")
    )
    exported = pd.read_csv(BytesIO(to_csv_bytes(dea)))
    pd.testing.assert_frame_equal(exported, dea.reset_index(drop=True), check_dtype=False)
