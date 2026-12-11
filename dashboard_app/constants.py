from __future__ import annotations

APP_TITLE = "Eficiência de fundos com DEA-SBM"
APP_CAPTION = (
    "Compare fundos por rentabilidade, risco e taxa de administração. "
    "O modelo estima a fronteira de eficiência e os ajustes em relação aos pares."
)
APP_SCRIPT_NAME = "dashboard.py"
APP_CSS = """
<style>
    body { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; }
    h1, h2, h3 { color: #0f172a; font-weight: 800; letter-spacing: -0.4px; }
    div[data-testid="stMetricValue"] { color: #0ea5e9; font-weight: 800; font-size: 26px; }
    .streamlit-expanderHeader { font-weight: 700; color: #334155; }
    .stDataFrame { border-radius: 10px; }
</style>
"""

DEFAULT_NW_LAGS = 3
DEFAULT_EFFICIENT_TOL = 99.95
DEA_INPUT_SCALES = (1e9, 1.0, 1.0)

COLUMN_SYNONYMS = {
    "DT_COMPTC": ["DT_COMPTC", "DATA", "DT", "DATE"],
    "CNPJ_FUNDO_CLASSE": ["CNPJ_FUNDO_CLASSE", "CNPJ_FUNDO", "CNPJ"],
    "DENOMINACAO_SOCIAL": ["DENOMINACAO_SOCIAL", "FUNDO", "NOME_FUNDO", "DENOMINACAO"],
    "VL_QUOTA": ["VL_QUOTA", "VALOR_QUOTA", "COTA", "QUOTA"],
    "VL_PATRIM_LIQ": ["VL_PATRIM_LIQ", "PATRIMONIO_LIQUIDO", "VL_PL", "PL"],
    "VL_PATRIM_MEDIO_MES": ["VL_PATRIM_MEDIO_MES", "PL_MEDIO_MES", "PL_MES"],
    "TAXA_ADM_MIX": [
        "TAXA_ADM_MIX",
        "TAXA_ADM_MEDIA_POND_MES",
        "TAXA_ADM_MEDIA_MES",
        "TAXA_ADM_AJUST",
        "TAXA_ADM",
        "TX_ADM",
    ],
    "VALOR_CDI_DIA": ["VALOR_CDI_DIA", "CDI_DIA", "CDI", "TAXA_CDI_DIA"],
    "MES": ["MES", "MONTH"],
}

REQUIRED_COLUMNS = frozenset({"MES", "CNPJ_FUNDO_CLASSE", "DENOMINACAO_SOCIAL", "VL_QUOTA"})
NUMERIC_COLUMNS = (
    "VL_QUOTA",
    "VL_PATRIM_LIQ",
    "VL_PATRIM_MEDIO_MES",
    "TAXA_ADM_MIX",
    "VALOR_CDI_DIA",
)

AGGREGATE_DISPLAY_COLUMNS = [
    "DENOMINACAO_SOCIAL",
    "RENT_AGG",
    "VOL_ANUAL",
    "PL_MEDIO",
    "TX_ADM_MEDIA",
    "TX_ADM_MEDIA_NORM",
    "CDI_AGG",
    "N_MESES",
]

DEA_DISPLAY_COLUMNS = [
    "DENOMINACAO_SOCIAL",
    "DEA_SBM_SCORE",
    "FRONTEIRA",
    "RENT_AGG",
    "VOL_ANUAL",
    "PL_MEDIO",
    "TX_ADM_MEDIA_NORM",
    "SLACK_VOL",
    "SLACK_TXADM",
    "SLACK_OUT_GROSS",
    "REDUZIR_VOL_%",
    "REDUZIR_TXADM_%",
    "VOL_TARGET",
    "TXADM_TARGET",
    "RENT_TARGET",
]
