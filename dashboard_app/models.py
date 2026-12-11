from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass(slots=True)
class IngestionResult:
    dataframe: pd.DataFrame
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AppFilters:
    start: pd.Timestamp
    end: pd.Timestamp
    selected_labels: list[str]
    selected_cnpjs: list[str]
    use_excess: bool
    nw_lags: int
    efficient_tol: float


@dataclass(slots=True)
class AnalysisContext:
    raw_data: pd.DataFrame
    panel_data: pd.DataFrame
    aggregate_data: pd.DataFrame
    filtered_panel_data: pd.DataFrame
    filters: AppFilters


@dataclass(slots=True)
class RegressionResult:
    hac_model: Any | None
    hc3_model: Any | None
    vif_frame: pd.DataFrame
    error: str | None = None


@dataclass(slots=True)
class DeaResult:
    dataframe: pd.DataFrame
    error: str | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SimulationResult:
    title: str
    description: str
    is_available: bool = False
