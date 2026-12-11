from __future__ import annotations

import plotly.express as px

from dashboard_app.presentation.style import apply_chart_style


def build_fund_return_chart(series):
    fig = px.line(series, x="MES", y="RET_ACC", color="DENOMINACAO_SOCIAL")
    return apply_chart_style(fig, "Fundos: rentabilidade acumulada (mensal)")


def build_cdi_chart(cdi_series):
    fig = px.line(cdi_series, x="MES", y="CDI_ACC")
    return apply_chart_style(fig, "CDI acumulado (mensal)")


def build_risk_return_chart(aggregate):
    fig = px.scatter(
        aggregate.dropna(subset=["RENT_AGG", "VOL_ANUAL", "PL_MEDIO"]),
        x="VOL_ANUAL",
        y="RENT_AGG",
        size="PL_MEDIO",
        color="DENOMINACAO_SOCIAL",
        hover_data=["TX_ADM_MEDIA_NORM", "N_MESES"],
    )
    fig = apply_chart_style(fig, "Risco x Retorno (tamanho = PL médio)", height=540)
    fig.update_xaxes(tickformat=".1%")
    fig.update_yaxes(tickformat=".1%")
    return fig


def build_dea_histogram(dea_frame):
    fig = px.histogram(dea_frame.dropna(subset=["DEA_SBM_SCORE"]), x="DEA_SBM_SCORE", nbins=12)
    return apply_chart_style(
        fig, "Distribuição dos escores DEA-SBM (VRS)", height=420, show_legend=False
    )


def build_dea_adjustments_chart(melted):
    fig = px.bar(melted, y="DENOMINACAO_SOCIAL", x="Magnitude", color="Ajuste", orientation="h")
    fig = apply_chart_style(
        fig,
        "Ineficiência: reduções necessárias (relativas) — risco e custo",
        height=560,
    )
    fig.update_xaxes(tickformat=".1%")
    return fig


def build_correlation_heatmap(correlation):
    fig = px.imshow(correlation, text_auto=".2f", aspect="auto")
    fig.update_layout(template="plotly_white", margin=dict(l=0, r=0, t=40, b=0))
    return fig
