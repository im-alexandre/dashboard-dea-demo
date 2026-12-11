"""Adapt fund metrics to SBM and return results ready for tables and CSV."""

from __future__ import annotations

import numpy as np
import pandas as pd

from dashboard_app.analytics.sbm import SbmVrs
from dashboard_app.constants import DEA_INPUT_SCALES, DEFAULT_EFFICIENT_TOL
from dashboard_app.models import AnalysisContext, DeaResult

INPUT_COLUMNS = ("PL_MEDIO", "VOL_ANUAL", "TX_ADM_MEDIA_NORM")
OUTPUT_COLUMNS = ("Y_GROSS",)
INPUT_SLACK_COLUMNS = ("SLACK_PL", "SLACK_VOL", "SLACK_TXADM")
OUTPUT_SLACK_COLUMN = "SLACK_OUT_GROSS"
ZERO_INPUT_FLOOR = 1e-9


def _eligible_funds(frame: pd.DataFrame) -> pd.DataFrame:
    columns = [*INPUT_COLUMNS, *OUTPUT_COLUMNS]
    metrics = frame.loc[:, columns].apply(pd.to_numeric, errors="coerce")
    valid = (
        np.isfinite(metrics).all(axis=1)
        & metrics.loc[:, list(INPUT_COLUMNS)].ge(0).all(axis=1)
        & metrics.loc[:, list(OUTPUT_COLUMNS)].gt(0).all(axis=1)
    )
    funds = frame.loc[valid].copy().reset_index(drop=True)
    funds[columns] = metrics.loc[valid].to_numpy(dtype=float)
    return funds


def _evaluate_funds(funds: pd.DataFrame, efficient_tol: float) -> pd.DataFrame:
    scores = np.full(len(funds), np.nan)
    input_slacks = np.full((len(funds), len(INPUT_COLUMNS)), np.nan)
    output_slacks = np.full(len(funds), np.nan)
    scales = np.asarray(DEA_INPUT_SCALES, dtype=float)

    if len(funds) >= 2:
        # SBM divides by the inputs. Keep the original epsilon convention for zeros.
        inputs = np.maximum(funds.loc[:, list(INPUT_COLUMNS)].to_numpy() / scales, ZERO_INPUT_FLOOR)
        outputs = funds.loc[:, list(OUTPUT_COLUMNS)].to_numpy()
        model = SbmVrs(inputs, outputs)
        for index in range(len(funds)):
            solution = model.solve(index)
            if solution is None:
                continue
            scores[index] = 100 * solution.score
            input_slacks[index] = solution.input_slacks * scales
            output_slacks[index] = solution.output_slacks[0]

    result = funds.copy()
    result["DEA_SBM_SCORE"] = scores
    result[list(INPUT_SLACK_COLUMNS)] = input_slacks
    result[OUTPUT_SLACK_COLUMN] = output_slacks
    result["PL_TARGET"] = result["PL_MEDIO"] - result["SLACK_PL"]
    result["VOL_TARGET"] = result["VOL_ANUAL"] - result["SLACK_VOL"]
    result["TXADM_TARGET"] = result["TX_ADM_MEDIA_NORM"] - result["SLACK_TXADM"]
    result["Y_GROSS_TARGET"] = result["Y_GROSS"] + result[OUTPUT_SLACK_COLUMN]
    result["RENT_TARGET"] = result["Y_GROSS_TARGET"] - 1
    result["REDUZIR_VOL_%"] = result["SLACK_VOL"] / result["VOL_ANUAL"].replace(0, np.nan)
    result["REDUZIR_TXADM_%"] = result["SLACK_TXADM"] / result["TX_ADM_MEDIA_NORM"].replace(
        0, np.nan
    )
    result["FRONTEIRA"] = np.select(
        [result["DEA_SBM_SCORE"].isna(), result["DEA_SBM_SCORE"].ge(efficient_tol)],
        ["Não calculado", "Eficiente"],
        default="Ineficiente",
    )
    return result.sort_values("DEA_SBM_SCORE", ascending=False, kind="stable")


def dea_sbm_vrs(
    df_dmus: pd.DataFrame, efficient_tol: float = DEFAULT_EFFICIENT_TOL
) -> pd.DataFrame:
    """Evaluate funds with valid data. A solver failure never means inefficiency."""
    return _evaluate_funds(_eligible_funds(df_dmus), efficient_tol)


class DeaAnalysis:
    name = "dea"

    def run(self, context: AnalysisContext) -> DeaResult:
        base = context.aggregate_data
        funds = _eligible_funds(base)
        excluded = len(base) - len(funds)
        if len(funds) < 2:
            return DeaResult(
                pd.DataFrame(),
                f"Amostra insuficiente para DEA: {len(funds)} fundo(s) válido(s); mínimo de 2.",
            )

        result = _evaluate_funds(funds, context.filters.efficient_tol)
        failed = int(result["DEA_SBM_SCORE"].isna().sum())
        warnings = []
        if excluded:
            warnings.append(f"{excluded} fundo(s) excluído(s) por dados inválidos para o DEA.")
        if failed:
            warnings.append(f"HiGHS não retornou um ótimo utilizável para {failed} fundo(s).")
        return DeaResult(result, warnings=warnings)
