from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from dashboard_app.analytics.core import AnalysisRegistry
from dashboard_app.analytics.dea import DeaAnalysis
from dashboard_app.analytics.panel import aggregate_window, build_monthly_panel
from dashboard_app.analytics.regression import HAS_STATSMODELS, RegressionAnalysis
from dashboard_app.constants import (
    APP_CAPTION,
    APP_CSS,
    APP_SCRIPT_NAME,
    APP_TITLE,
    DEFAULT_EFFICIENT_TOL,
    DEFAULT_NW_LAGS,
)
from dashboard_app.demo import demo_csv
from dashboard_app.ingestion import load_and_standardize
from dashboard_app.models import AnalysisContext, AppFilters
from dashboard_app.presentation.charts import (
    build_cdi_chart,
    build_correlation_heatmap,
    build_dea_adjustments_chart,
    build_dea_histogram,
    build_fund_return_chart,
    build_risk_return_chart,
)
from dashboard_app.presentation.tables import (
    aggregate_table_style,
    dea_table_style,
    regression_table_style,
    to_csv_bytes,
    vif_table_style,
)


def build_fund_options(panel: pd.DataFrame) -> pd.DataFrame:
    options = panel[["CNPJ_FUNDO_CLASSE", "DENOMINACAO_SOCIAL"]].drop_duplicates().copy()
    options["LABEL"] = (
        options["DENOMINACAO_SOCIAL"].astype(str) + " | " + options["CNPJ_FUNDO_CLASSE"].astype(str)
    )
    return options


def build_filter_state(panel: pd.DataFrame) -> AppFilters:
    min_month = panel["MES"].min()
    max_month = panel["MES"].max()

    with st.sidebar:
        st.markdown("---")
        st.subheader("Janela (mensal)")
        date_range = st.date_input("Período", [min_month.date(), max_month.date()])

    if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
        st.info("Selecione o início e o fim do período.")
        st.stop()

    options = build_fund_options(panel)
    labels = sorted(options["LABEL"].tolist())

    with st.sidebar:
        st.subheader("Fundos (DMUs)")
        select_all = st.checkbox("Selecionar todos", value=False)
        defaults = labels if select_all else labels[: min(10, len(labels))]
        selected_labels = st.multiselect("Selecionar:", options=labels, default=defaults)

    selected = options[options["LABEL"].isin(selected_labels)]
    return AppFilters(
        start=pd.Timestamp(date_range[0]).to_period("M").to_timestamp(),
        end=pd.Timestamp(date_range[1]).to_period("M").to_timestamp(),
        selected_labels=selected_labels,
        selected_cnpjs=selected["CNPJ_FUNDO_CLASSE"].tolist(),
        use_excess=st.session_state["use_excess"],
        nw_lags=int(st.session_state["nw_lags"]),
        efficient_tol=float(st.session_state["efficient_tol"]),
    )


def filter_panel_by_filters(panel: pd.DataFrame, filters: AppFilters) -> pd.DataFrame:
    filtered = panel[(panel["MES"] >= filters.start) & (panel["MES"] <= filters.end)]
    return filtered[filtered["CNPJ_FUNDO_CLASSE"].isin(filters.selected_cnpjs)].copy()


def render_sidebar_inputs():
    with st.sidebar:
        st.header("Entrada")
        uploaded_files = st.file_uploader(
            "Carregar CSV(s) (consolidado)",
            type=["csv"],
            accept_multiple_files=True,
        )
        files = list(uploaded_files) if uploaded_files else [demo_csv()]
        if not uploaded_files:
            st.info(
                "Modo demonstração: oito fundos fictícios. Carregue um CSV para usar seus dados."
            )
        st.markdown("---")
        st.subheader("Opções metodológicas")
        st.checkbox(
            "Regressão com retorno em excesso (composto) ao CDI",
            value=True,
            key="use_excess",
        )
        st.slider("Newey–West: maxlags", 1, 12, DEFAULT_NW_LAGS, 1, key="nw_lags")
        st.slider(
            "Tolerância para ‘Fronteira eficiente’ (score ≥)",
            99.0,
            100.0,
            DEFAULT_EFFICIENT_TOL,
            0.01,
            key="efficient_tol",
        )
    return files


def render_performance_section(filtered_panel: pd.DataFrame) -> None:
    st.subheader("2) Desempenho — Rentabilidade acumulada (mensal)")

    series = filtered_panel.dropna(subset=["RET_M"]).copy()
    series["RET_ACC"] = series.groupby("CNPJ_FUNDO_CLASSE")["RET_M"].transform(
        lambda values: (1.0 + values).cumprod() - 1.0
    )
    st.plotly_chart(build_fund_return_chart(series), use_container_width=True)

    cdi_series = filtered_panel[["MES", "CDI_RET_M"]].drop_duplicates().dropna().sort_values("MES")
    if not cdi_series.empty:
        cdi_series["CDI_ACC"] = (1.0 + cdi_series["CDI_RET_M"]).cumprod() - 1.0
        st.plotly_chart(build_cdi_chart(cdi_series), use_container_width=True)


def render_aggregate_section(aggregate: pd.DataFrame) -> None:
    st.markdown("---")
    st.subheader("3) Métricas agregadas (janela) — base de DEA e regressão")

    metric_columns = st.columns(4)
    metric_columns[0].metric("DMUs", f"{aggregate.shape[0]}")
    metric_columns[1].metric(
        "Meses (mediana)",
        f"{int(np.nanmedian(aggregate['N_MESES'])) if aggregate['N_MESES'].notna().any() else 0}",
    )
    metric_columns[2].metric("Rent. média", f"{(aggregate['RENT_AGG'].mean() * 100):.2f}%")
    metric_columns[3].metric("Vol. anual média", f"{(aggregate['VOL_ANUAL'].mean() * 100):.2f}%")

    tx_med = (
        np.nanmedian(aggregate["TX_ADM_MEDIA"].values)
        if aggregate["TX_ADM_MEDIA"].notna().any()
        else np.nan
    )
    tx_med_norm = (
        np.nanmedian(aggregate["TX_ADM_MEDIA_NORM"].values)
        if aggregate["TX_ADM_MEDIA_NORM"].notna().any()
        else np.nan
    )
    with st.expander("Diagnóstico: taxa de administração (padronização)", expanded=False):
        st.write(f"Mediana TX_ADM_MEDIA (bruta): {tx_med}")
        st.write(f"Mediana TX_ADM_MEDIA_NORM (após regra): {tx_med_norm}")
        st.caption(
            "Regra aplicada apenas se a mediana bruta > 1.5 (assumindo ‘em %’). Caso contrário, mantém."
        )

    st.dataframe(aggregate_table_style(aggregate), use_container_width=True)
    st.download_button(
        "⬇️ Baixar métricas agregadas (CSV)",
        data=to_csv_bytes(aggregate),
        file_name="metricas_agregadas_janela.csv",
        mime="text/csv",
    )
    st.plotly_chart(build_risk_return_chart(aggregate), use_container_width=True)


def render_regression_section(result) -> None:
    st.markdown("---")
    st.subheader("4) Regressão (cross-section agregada) — HAC (Newey–West) + HC3 + VIF")

    if not HAS_STATSMODELS:
        st.error("statsmodels não encontrado. Instale com: pip install statsmodels")
        return
    if result.error:
        st.warning(result.error)
        return

    metric_columns = st.columns([1, 1, 1])
    metric_columns[0].metric("R² (HAC)", f"{result.hac_model.rsquared:.2%}")
    metric_columns[1].metric("R² (HC3)", f"{result.hc3_model.rsquared:.2%}")
    metric_columns[2].metric("Obs (fundos)", f"{int(result.hac_model.nobs)}")

    export_table, styled = regression_table_style(result.hac_model, result.hc3_model)
    st.dataframe(styled, use_container_width=True)
    if not result.vif_frame.empty:
        st.markdown("**VIF (colinearidade)**")
        st.dataframe(vif_table_style(result.vif_frame), use_container_width=True)

    st.download_button(
        "⬇️ Baixar coeficientes da regressão (CSV)",
        data=to_csv_bytes(export_table.reset_index().rename(columns={"index": "Termo"})),
        file_name="regressao_coeficientes.csv",
        mime="text/csv",
    )


def render_dea_section(result) -> None:
    st.markdown("---")
    st.subheader("1) DEA-SBM: eficiência e metas de referência")

    if result.error:
        st.warning(result.error)
        return
    for warning in result.warnings:
        st.warning(warning)

    classifications = result.dataframe["FRONTEIRA"].value_counts()
    columns = st.columns(3)
    columns[0].metric("Fundos avaliados", int(result.dataframe["DEA_SBM_SCORE"].notna().sum()))
    columns[1].metric("Na fronteira", int(classifications.get("Eficiente", 0)))
    columns[2].metric("Fora da fronteira", int(classifications.get("Ineficiente", 0)))
    st.caption("A fronteira e as metas são relativas aos fundos e ao período selecionados.")
    st.dataframe(dea_table_style(result.dataframe), use_container_width=True)
    st.download_button(
        "⬇️ Baixar resultados DEA (CSV)",
        data=to_csv_bytes(result.dataframe),
        file_name="dea_sbm_vrs_resultados.csv",
        mime="text/csv",
    )
    st.plotly_chart(build_dea_histogram(result.dataframe), use_container_width=True)

    melted = result.dataframe.melt(
        id_vars=["DENOMINACAO_SOCIAL", "DEA_SBM_SCORE", "FRONTEIRA"],
        value_vars=["REDUZIR_VOL_%", "REDUZIR_TXADM_%"],
        var_name="Ajuste",
        value_name="Magnitude",
    ).dropna()
    if not melted.empty:
        st.plotly_chart(build_dea_adjustments_chart(melted), use_container_width=True)


def render_correlation_section(aggregate: pd.DataFrame) -> None:
    st.markdown("---")
    st.subheader("5) Evidência exploratória — correlação entre variáveis estruturais e retorno")

    corr_base = aggregate[["RENT_AGG", "VOL_ANUAL", "PL_MEDIO", "TX_ADM_MEDIA_NORM"]].dropna()
    if corr_base.shape[0] < 3:
        st.info("Amostra insuficiente para correlação (mín. 3 fundos).")
        return

    st.plotly_chart(build_correlation_heatmap(corr_base.corr()), use_container_width=True)


def render_footer(filters: AppFilters) -> None:
    st.markdown("---")
    st.caption(
        f"Log | Período: {filters.start.date()} a {filters.end.date()} | "
        f"Fundos selecionados: {len(filters.selected_cnpjs)} | "
        f"DEA: SBM-VRS, tol={filters.efficient_tol:.2f} | "
        f"Regressão: HAC maxlags={filters.nw_lags} + HC3 | "
        f"CDI: diário→mensal por produto | Script: {APP_SCRIPT_NAME}"
    )
    st.caption(f"Execução: streamlit run {APP_SCRIPT_NAME}")


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    st.markdown(APP_CSS, unsafe_allow_html=True)
    st.title(APP_TITLE)
    st.caption(APP_CAPTION)

    files = render_sidebar_inputs()
    ingestion_result = load_and_standardize(files)
    if ingestion_result.warnings:
        with st.expander("⚠️ Avisos / validações do carregamento", expanded=True):
            for warning in ingestion_result.warnings:
                st.warning(warning)

    if ingestion_result.dataframe.empty:
        st.error("Não foi possível carregar dados válidos.")
        st.stop()

    panel = build_monthly_panel(ingestion_result.dataframe)
    if panel.empty:
        st.warning("O arquivo não contém observações mensais válidas.")
        st.stop()
    filters = build_filter_state(panel)
    filtered_panel = filter_panel_by_filters(panel, filters)
    if filtered_panel.empty:
        st.warning("Sem dados para o período/fundos selecionados.")
        st.stop()

    aggregate = aggregate_window(panel, filters.start, filters.end)
    aggregate = aggregate[aggregate["CNPJ_FUNDO_CLASSE"].isin(filters.selected_cnpjs)].copy()

    context = AnalysisContext(
        raw_data=ingestion_result.dataframe,
        panel_data=panel,
        aggregate_data=aggregate,
        filtered_panel_data=filtered_panel,
        filters=filters,
    )

    registry = AnalysisRegistry()
    registry.register(RegressionAnalysis())
    registry.register(DeaAnalysis())

    render_dea_section(registry.run("dea", context))
    render_performance_section(filtered_panel)
    render_aggregate_section(aggregate)
    render_regression_section(registry.run("regression", context))
    render_correlation_section(aggregate)
    render_footer(filters)
