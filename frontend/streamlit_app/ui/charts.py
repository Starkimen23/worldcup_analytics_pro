"""Plotly chart helpers for the Streamlit premium foundation."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from ui.theme import COLORS


NEUTRAL_BAR_COLOR = "#64748B"


def _safe_float(value: float | int | None) -> float:
    if value is None:
        return 0.0
    return float(value)


def apply_plotly_layout(fig: go.Figure, title: str | None = None) -> go.Figure:
    """Apply a high-contrast Plotly layout used across the Streamlit app."""

    if title:
        fig.update_layout(title=title)
    fig.update_layout(
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        font={
            "family": "Inter, system-ui, sans-serif",
            "color": COLORS["text"],
            "size": 13,
        },
        title={
            "font": {"color": COLORS["text"], "size": 17},
            "x": 0.01,
            "xanchor": "left",
        },
        legend={
            "font": {"color": COLORS["text"], "size": 12},
            "bgcolor": "rgba(255,255,255,0.92)",
            "bordercolor": COLORS["border"],
            "borderwidth": 1,
        },
        margin={"l": 18, "r": 28, "t": 56, "b": 42},
        hoverlabel={
            "bgcolor": COLORS["card"],
            "font_color": COLORS["text"],
            "bordercolor": COLORS["border"],
        },
    )
    fig.update_xaxes(
        tickfont={"color": COLORS["text"], "size": 12},
        title_font={"color": COLORS["text"], "size": 13},
        gridcolor="#E2E8F0",
        zerolinecolor="#CBD5E1",
        linecolor=COLORS["border"],
        automargin=True,
    )
    fig.update_yaxes(
        tickfont={"color": COLORS["text"], "size": 12},
        title_font={"color": COLORS["text"], "size": 13},
        gridcolor="#E2E8F0",
        zerolinecolor="#CBD5E1",
        linecolor=COLORS["border"],
        automargin=True,
    )
    return fig


def probability_bar_chart(team_a: str, team_b: str, prob_a: float, prob_draw: float, prob_b: float) -> go.Figure:
    data = pd.DataFrame(
        [
            {"Outcome": f"Gana {team_a}", "Probability": _safe_float(prob_a), "Color": COLORS["accent"]},
            {"Outcome": "Empate", "Probability": _safe_float(prob_draw), "Color": NEUTRAL_BAR_COLOR},
            {"Outcome": f"Gana {team_b}", "Probability": _safe_float(prob_b), "Color": COLORS["primary"]},
        ]
    )
    fig = px.bar(data, x="Outcome", y="Probability", text="Probability")
    fig.update_traces(
        marker_color=data["Color"],
        texttemplate="%{text:.1%}",
        textposition="outside",
        textfont={"color": COLORS["text"], "size": 13},
        cliponaxis=False,
    )
    fig.update_yaxes(tickformat=".0%", range=[0, max(0.55, float(data["Probability"].max()) + 0.14)])
    fig.update_layout(height=420, showlegend=False)
    return apply_plotly_layout(fig, title="Vista de probabilidades 1X2")


def ranking_bar_chart(
    rankings: list[dict[str, Any]],
    limit: int = 15,
    metric: str = "ranking_score",
) -> go.Figure:
    df = pd.DataFrame(rankings).head(limit)
    if df.empty or metric not in df.columns:
        return apply_plotly_layout(go.Figure(), title=f"Top {metric}")
    fig = px.bar(
        df,
        x=metric,
        y="model_team_name",
        orientation="h",
        color_discrete_sequence=[COLORS["primary"]],
        text=metric,
    )
    fig.update_traces(
        texttemplate="%{text:.2f}",
        textposition="outside",
        textfont={"color": COLORS["text"], "size": 12},
        cliponaxis=False,
    )
    fig.update_layout(
        yaxis={"categoryorder": "total ascending"},
        height=max(430, len(df) * 32 + 120),
        showlegend=False,
    )
    return apply_plotly_layout(fig, title=f"Top {min(limit, len(df))} {metric}")


def champion_probability_chart(probabilities: dict[str, float], limit: int = 15) -> go.Figure:
    return phase_probability_chart(probabilities, "Champion probabilities", limit=limit)


def phase_probability_chart(probabilities: dict[str, float], title: str, limit: int = 15) -> go.Figure:
    df = pd.DataFrame(
        [{"Team": team, "Probability": probability} for team, probability in probabilities.items()]
    ).sort_values("Probability", ascending=False)
    df = df.head(limit)
    if df.empty:
        return apply_plotly_layout(go.Figure(), title=title)
    fig = px.bar(
        df,
        x="Probability",
        y="Team",
        orientation="h",
        color_discrete_sequence=[COLORS["accent"]],
        text="Probability",
    )
    fig.update_traces(
        texttemplate="%{text:.1%}",
        textposition="outside",
        textfont={"color": COLORS["text"], "size": 12},
        cliponaxis=False,
    )
    fig.update_xaxes(tickformat=".0%", range=[0, max(0.15, float(df["Probability"].max()) + 0.08)])
    fig.update_layout(
        yaxis={"categoryorder": "total ascending"},
        height=max(430, len(df) * 32 + 120),
        showlegend=False,
    )
    return apply_plotly_layout(fig, title=title)


def team_metric_radar_chart(team_name: str, metrics: dict[str, float | int | None]) -> go.Figure:
    """Build a compact radar chart for one team's available model metrics."""
    rows = [
        {"Metric": metric, "Value": _safe_float(value)}
        for metric, value in metrics.items()
        if value is not None
    ]
    if not rows:
        return apply_plotly_layout(go.Figure(), title=f"{team_name} profile")
    labels = [row["Metric"] for row in rows]
    values = [row["Value"] for row in rows]
    fig = go.Figure(
        data=[
            go.Scatterpolar(
                r=values + [values[0]],
                theta=labels + [labels[0]],
                fill="toself",
                name=team_name,
                line={"color": COLORS["accent"], "width": 3},
                fillcolor="rgba(37, 99, 235, 0.20)",
            )
        ]
    )
    fig.update_layout(
        polar={
            "bgcolor": COLORS["card"],
            "radialaxis": {
                "visible": True,
                "range": [0, 100],
                "gridcolor": "#E2E8F0",
                "tickfont": {"color": COLORS["text"]},
            },
            "angularaxis": {"tickfont": {"color": COLORS["text"]}},
        },
        height=440,
        showlegend=False,
    )
    return apply_plotly_layout(fig, title=f"{team_name} intelligence radar")


def team_comparison_bar_chart(team_a: dict[str, Any], team_b: dict[str, Any]) -> go.Figure:
    """Compare two teams across common numeric model metrics."""
    metrics = [
        "model_score_v2",
        "ranking_score",
        "historical_strength_score",
        "reliability_score",
        "fifa_current_strength_score",
        "dark_horse_score",
        "favorite_risk_score",
    ]
    rows = []
    for metric in metrics:
        if metric in team_a or metric in team_b:
            rows.append({"Metric": metric, "Team": team_a.get("model_team_name"), "Value": _safe_float(team_a.get(metric))})
            rows.append({"Metric": metric, "Team": team_b.get("model_team_name"), "Value": _safe_float(team_b.get(metric))})
    df = pd.DataFrame(rows)
    if df.empty:
        return apply_plotly_layout(go.Figure(), title="Team comparison")
    fig = px.bar(
        df,
        x="Metric",
        y="Value",
        color="Team",
        barmode="group",
        color_discrete_sequence=[COLORS["accent"], COLORS["gold"]],
        text="Value",
    )
    fig.update_traces(
        texttemplate="%{text:.2f}",
        textposition="outside",
        textfont={"color": COLORS["text"], "size": 12},
        cliponaxis=False,
    )
    fig.update_yaxes(range=[0, max(100, float(df["Value"].max()) + 10)])
    fig.update_layout(height=460)
    return apply_plotly_layout(fig, title="Side-by-side team metrics")


def scoreline_matrix_chart(top_scorelines: list[dict[str, Any]], title: str = "Matriz de marcadores probables") -> go.Figure:
    """Render a compact 0-5 scoreline heatmap from available scoreline probabilities."""
    matrix = pd.DataFrame(0.0, index=range(6), columns=range(6))
    for row in top_scorelines:
        a_goals = row.get("team_a_goals")
        b_goals = row.get("team_b_goals")
        if a_goals is None or b_goals is None:
            scoreline = str(row.get("scoreline", ""))
            if "-" in scoreline:
                left, right = scoreline.split("-", 1)
                a_goals, b_goals = int(left), int(right)
        if a_goals is None or b_goals is None:
            continue
        if 0 <= int(a_goals) <= 5 and 0 <= int(b_goals) <= 5:
            matrix.loc[int(b_goals), int(a_goals)] = float(row.get("probability", 0))
    fig = go.Figure(
        data=go.Heatmap(
            z=matrix.values,
            x=[f"A {goal}" for goal in matrix.columns],
            y=[f"B {goal}" for goal in matrix.index],
            colorscale=[[0, "#EFF6FF"], [1, COLORS["accent"]]],
            text=[[f"{value:.1%}" for value in row] for row in matrix.values],
            texttemplate="%{text}",
            hovertemplate="Goles A: %{x}<br>Goles B: %{y}<br>Prob: %{z:.2%}<extra></extra>",
        )
    )
    fig.update_layout(height=420)
    return apply_plotly_layout(fig, title=title)
