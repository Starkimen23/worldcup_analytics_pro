"""Small reusable Streamlit UI components."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from access import get_upgrade_message


def _fmt_pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.1%}"


def hero_header(title: str, subtitle: str, badge: str | None = None) -> None:
    badge_html = f'<span class="wc-badge">{badge}</span>' if badge else ""
    st.markdown(
        f"""
        <div class="wc-hero">
            {badge_html}
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_card(
    label: str,
    value: str,
    delta: str | None = None,
    help_text: str | None = None,
) -> None:
    st.metric(label=label, value=value, delta=delta, help=help_text)


def section_header(title: str, subtitle: str | None = None) -> None:
    subtitle_html = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(
        f"""
        <div class="wc-section">
            <h2>{title}</h2>
            {subtitle_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def info_callout(title: str, body: str, kind: str = "info") -> None:
    safe_kind = kind if kind in {"info", "success", "warning", "danger"} else "info"
    st.markdown(
        f"""
        <div class="wc-callout {safe_kind}">
            <strong>{title}</strong>
            <p>{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def api_status_card(status: dict[str, Any]) -> None:
    if status.get("status") == "ok":
        info_callout(
            "API en línea",
            (
                f"{status.get('project', 'WC2026 Analytics Pro')} "
                f"v{status.get('version', 'unknown')} está respondiendo. "
                f"Motor: {status.get('engine', 'unknown')}."
            ),
            kind="success",
        )
    else:
        info_callout("Advertencia de API", "El backend respondió, pero el estado no es OK.", kind="warning")
        st.json(status)


def probability_table(prediction: dict[str, Any]) -> None:
    team_a = prediction.get("team_a", "Team A")
    team_b = prediction.get("team_b", "Team B")
    rows = [
        {"Resultado": f"Gana {team_a}", "Probabilidad": prediction.get("prob_team_a_win")},
        {"Resultado": "Empate", "Probabilidad": prediction.get("prob_draw")},
        {"Resultado": f"Gana {team_b}", "Probabilidad": prediction.get("prob_team_b_win")},
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def disclaimer_box(text: str) -> None:
    if text:
        info_callout("Aviso de análisis responsable", text, kind="warning")


def pro_badge(label: str = "Baseline v1") -> None:
    st.markdown(f'<span class="wc-pro-badge">{label}</span>', unsafe_allow_html=True)


def probability_cards(team_a: str, team_b: str, prob_a: float, prob_draw: float, prob_b: float) -> None:
    col_a, col_draw, col_b = st.columns(3)
    with col_a:
        metric_card(f"Gana {team_a}", _fmt_pct(prob_a))
    with col_draw:
        metric_card("Empate", _fmt_pct(prob_draw))
    with col_b:
        metric_card(f"Gana {team_b}", _fmt_pct(prob_b))


def model_explanation_card() -> None:
    info_callout(
        "Notas del modelo",
        (
            "El motor default usa fifa_weighted_v2, una capa interna con fuerte peso de puntos FIFA, "
            "un modelo Poisson calibrado y simulación Monte Carlo. No usa Elo ni datos externos de apuestas."
        ),
        kind="info",
    )


def plan_badge(plan: str) -> None:
    plan_labels = {"Free": "Gratis", "Basic": "Básico", "Pro": "Pro", "Admin": "Admin"}
    st.markdown(f'<span class="wc-pro-badge">Plan: {plan_labels.get(plan, plan)}</span>', unsafe_allow_html=True)


def locked_feature_card(feature_name: str, required_plan: str = "Pro") -> None:
    info_callout(
        f"{feature_name} está bloqueado",
        (
            f"Este módulo está disponible desde el plan {required_plan} en el mock de acceso. "
            "Todavía no hay login, cobros ni integración de pagos reales."
        ),
        kind="warning",
    )


def upgrade_callout(feature: str) -> None:
    info_callout("Upgrade simulado", get_upgrade_message(feature), kind="warning")
