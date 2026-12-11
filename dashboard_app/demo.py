"""Deterministic fictional funds for a demonstration without private inputs."""

import csv
import io
import math


def demo_csv() -> io.BytesIO:
    """Generate 13 monthly observations for eight fictional funds."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "MES",
            "CNPJ_FUNDO_CLASSE",
            "DENOMINACAO_SOCIAL",
            "VL_QUOTA",
            "VL_PATRIM_LIQ",
            "TAXA_ADM",
            "VALOR_CDI_DIA",
        ]
    )
    funds = [
        ("Alfa", 0.009, 0.004, 90_000_000, 0.004),
        ("Beta", 0.007, 0.011, 160_000_000, 0.013),
        ("Gama", 0.014, 0.012, 130_000_000, 0.010),
        ("Delta", 0.005, 0.014, 230_000_000, 0.016),
        ("Épsilon", 0.012, 0.007, 200_000_000, 0.011),
        ("Zeta", 0.007, 0.005, 72_000_000, 0.008),
        ("Eta", 0.010, 0.008, 153_000_000, 0.010),
        ("Teta", 0.006, 0.019, 315_000_000, 0.018),
    ]
    for index, (name, drift, amplitude, assets, fee) in enumerate(funds, 1):
        quota = 100.0
        for month in range(13):
            if month:
                quota *= 1 + drift + amplitude * math.sin(1.51 * month + index * 0.59)
            year, offset = divmod(month, 12)
            # With no daily dates, the panel treats this column as one monthly observation.
            writer.writerow(
                [
                    f"{2024 + year}-{offset + 1:02d}",
                    f"DEMO-{index:02d}",
                    f"Fundo {name} (fictício)",
                    f"{quota:.8f}",
                    assets,
                    fee,
                    0.80,
                ]
            )
    buffer = io.BytesIO(output.getvalue().encode("utf-8"))
    buffer.name = "fundos_sinteticos.csv"
    return buffer
