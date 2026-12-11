from __future__ import annotations


def apply_chart_style(fig, title: str = "", height: int = 520, show_legend: bool = True):
    fig.update_layout(
        template="plotly_white",
        title=dict(text=f"<b>{title}</b>", font=dict(size=22, color="#0f172a"), x=0, y=0.96),
        legend=(
            dict(
                orientation="h",
                yanchor="top",
                y=-0.20,
                xanchor="center",
                x=0.5,
                font=dict(size=12),
                bgcolor="rgba(0,0,0,0)",
            )
            if show_legend
            else dict(visible=False)
        ),
        margin=dict(l=15, r=15, t=70, b=90),
        height=height,
        hovermode="x unified",
        font=dict(family="Arial, sans-serif", color="#334155"),
    )
    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor="#f1f5f9", linecolor="#cbd5e1")
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor="#f1f5f9", linecolor="#cbd5e1")
    return fig
