from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from dashboard_app.models import AnalysisContext, RegressionResult

try:
    import statsmodels.api as sm

    HAS_STATSMODELS = True
except ImportError:
    HAS_STATSMODELS = False
    sm = None


def compute_vif(frame: pd.DataFrame) -> pd.DataFrame:
    if not HAS_STATSMODELS or frame.shape[0] < 3 or frame.shape[1] < 2:
        return pd.DataFrame()

    cleaned = frame.replace([np.inf, -np.inf], np.nan).dropna()
    if cleaned.shape[0] < 3 or cleaned.shape[1] < 2:
        return pd.DataFrame()

    output: list[tuple[str, float]] = []
    for col in cleaned.columns:
        y = cleaned[col]
        predictors = sm.add_constant(cleaned.drop(columns=[col]), has_constant="add")
        try:
            r_squared = sm.OLS(y, predictors).fit().rsquared
            vif = 1.0 / (1.0 - r_squared) if (1.0 - r_squared) > 1e-12 else np.inf
        except Exception:
            vif = np.nan
        output.append((col, vif))
    return pd.DataFrame(output, columns=["Variável", "VIF"])


def run_regressions(aggregate: pd.DataFrame, use_excess: bool, maxlags: int) -> RegressionResult:
    if not HAS_STATSMODELS:
        return RegressionResult(None, None, pd.DataFrame(), "statsmodels não instalado.")

    dataset = aggregate.dropna(
        subset=["VOL_ANUAL", "PL_MEDIO", "TX_ADM_MEDIA_NORM", "Y_GROSS"]
    ).copy()
    if dataset.shape[0] < 5:
        return RegressionResult(
            None, None, pd.DataFrame(), "Amostra insuficiente (mín. ~5 fundos)."
        )

    if use_excess:
        dataset["EXCESS_AGG"] = (1.0 + dataset["RENT_AGG"]) / (1.0 + dataset["CDI_AGG"]) - 1.0
        response = dataset["EXCESS_AGG"]
    else:
        response = dataset["RENT_AGG"]

    predictors = pd.DataFrame(
        {
            "LN_PL": np.log(dataset["PL_MEDIO"].replace({0: np.nan})),
            "VOL": dataset["VOL_ANUAL"],
            "TX_ADM": dataset["TX_ADM_MEDIA_NORM"],
        }
    )
    complete = predictors.assign(response=response).replace([np.inf, -np.inf], np.nan).dropna()
    if len(complete) < 5:
        reason = " Verifique se a série do CDI está disponível." if use_excess else ""
        return RegressionResult(
            None, None, pd.DataFrame(), f"Amostra insuficiente (mín. 5 fundos).{reason}"
        )
    predictors = complete.drop(columns="response")
    response = complete["response"]
    predictors_with_const = sm.add_constant(predictors, has_constant="add")
    hac_model = sm.OLS(response, predictors_with_const).fit(
        cov_type="HAC", cov_kwds={"maxlags": min(int(maxlags), len(complete) - 1)}
    )
    hc3_model = sm.OLS(response, predictors_with_const).fit(cov_type="HC3")
    return RegressionResult(hac_model, hc3_model, compute_vif(predictors))


def coef_table(model: Any, label: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Modelo": label,
            "Coef": model.params,
            "SE": model.bse,
            "t": model.tvalues,
            "p": model.pvalues,
        }
    )


class RegressionAnalysis:
    name = "regression"

    def run(self, context: AnalysisContext) -> RegressionResult:
        return run_regressions(
            context.aggregate_data,
            use_excess=context.filters.use_excess,
            maxlags=context.filters.nw_lags,
        )
