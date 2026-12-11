import numpy as np
import pandas as pd
import pytest

from dashboard_app.analytics import dea, sbm
from dashboard_app.analytics.sbm import SbmVrs


def test_known_frontier_and_slacks():
    inputs = np.array([[1.0, 2, 3], [2.0, 4, 6]])
    outputs = np.array([[1.2], [1.0]])
    model = SbmVrs(inputs, outputs)

    efficient = model.solve(0)
    dominated = model.solve(1)
    assert efficient is not None and dominated is not None
    assert efficient.score == pytest.approx(1)
    np.testing.assert_allclose(efficient.input_slacks, [0, 0, 0], atol=1e-10)
    assert dominated.score == pytest.approx(5 / 12)
    np.testing.assert_allclose(dominated.input_slacks, [1, 2, 3])
    np.testing.assert_allclose(dominated.output_slacks, [0.2])
    np.testing.assert_allclose(inputs[1] - dominated.input_slacks, inputs[0])
    np.testing.assert_allclose(outputs[1] + dominated.output_slacks, outputs[0])


def test_score_is_invariant_to_positive_changes_of_units():
    inputs = np.array([[1.0, 2.0], [2.0, 4.0], [4.0, 1.0]])
    outputs = np.array([[1.2], [1.0], [1.5]])
    base = SbmVrs(inputs, outputs)
    scaled = SbmVrs(inputs * [1_000.0, 0.01], outputs * 100)
    for i in range(len(inputs)):
        assert base.solve(i).score == pytest.approx(scaled.solve(i).score)


def test_vrs_does_not_scale_a_single_peer_to_arbitrary_size():
    model = SbmVrs(np.array([[1.0], [2.0]]), np.array([[1.0], [1.5]]))
    assert model.solve(0).score == pytest.approx(1)
    assert model.solve(1).score == pytest.approx(1)


@pytest.mark.parametrize("bad", [0.0, -1.0, np.nan, np.inf])
def test_mathematical_core_rejects_invalid_values(bad):
    with pytest.raises(ValueError, match="strictly positive"):
        SbmVrs(np.array([[1.0], [bad]]), np.ones((2, 1)))


def _funds():
    return pd.DataFrame(
        {
            "PL_MEDIO": [1e9, 2e9, 8e9],
            "VOL_ANUAL": [0.10, 0.20, 0.3],
            "TX_ADM_MEDIA_NORM": [0.01, 0.02, -0.03],
            "Y_GROSS": [1.2, 1.0, 1.1],
        }
    )


def test_fund_adapter_restores_units_and_skips_invalid_fund():
    result = dea.dea_sbm_vrs(_funds())
    assert len(result) == 2
    inefficient = result.iloc[1]
    assert inefficient["DEA_SBM_SCORE"] == pytest.approx(100 * 5 / 12)
    assert inefficient["PL_TARGET"] == pytest.approx(1e9)
    assert inefficient["VOL_TARGET"] == pytest.approx(0.10)
    assert inefficient["TXADM_TARGET"] == pytest.approx(0.01)
    assert inefficient["RENT_TARGET"] == pytest.approx(0.20)
    assert inefficient["REDUZIR_VOL_%"] == pytest.approx(0.50)


def test_missing_optimum_never_counts_as_inefficient(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(sbm, "linprog", lambda *args, **kwargs: SimpleNamespace(success=False))
    result = dea.dea_sbm_vrs(_funds())
    assert result["DEA_SBM_SCORE"].isna().all()
    assert list(result["FRONTEIRA"]) == ["Não calculado", "Não calculado"]


def test_one_valid_fund_has_no_score():
    result = dea.dea_sbm_vrs(_funds().iloc[:1])
    assert result["DEA_SBM_SCORE"].isna().all()
    assert result.iloc[0]["FRONTEIRA"] == "Não calculado"
