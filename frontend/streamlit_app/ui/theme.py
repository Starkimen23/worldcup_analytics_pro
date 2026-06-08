"""Visual theme for the Streamlit premium foundation."""

from __future__ import annotations

import streamlit as st


COLORS = {
    "primary": "#1E3A5F",
    "accent": "#2563EB",
    "gold": "#C4A84B",
    "background": "#EEF2F7",
    "card": "#FFFFFF",
    "text": "#0F172A",
    "muted": "#475569",
    "success": "#16A34A",
    "danger": "#DC2626",
    "warning": "#D97706",
    "border": "#CBD5E1",
}


def apply_global_styles() -> None:
    """Apply restrained SaaS-style CSS on top of Streamlit defaults."""

    st.markdown(
        f"""
        <style>
        :root {{
            --wc-primary: {COLORS["primary"]};
            --wc-accent: {COLORS["accent"]};
            --wc-gold: {COLORS["gold"]};
            --wc-bg: {COLORS["background"]};
            --wc-card: {COLORS["card"]};
            --wc-text: {COLORS["text"]};
            --wc-muted: {COLORS["muted"]};
            --wc-success: {COLORS["success"]};
            --wc-danger: {COLORS["danger"]};
            --wc-warning: {COLORS["warning"]};
            --wc-border: {COLORS["border"]};
        }}

        .stApp {{
            background: var(--wc-bg);
            color: var(--wc-text);
            font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }}

        .main .block-container {{
            padding-top: 1.75rem;
            padding-bottom: 2rem;
        }}

        h1, h2, h3 {{
            color: var(--wc-text);
            letter-spacing: 0;
        }}

        p, li, label, div[data-testid="stMarkdownContainer"] {{
            color: var(--wc-text);
        }}

        div[data-testid="stCaptionContainer"],
        div[data-testid="stCaptionContainer"] p {{
            color: var(--wc-muted);
        }}

        small, .wc-muted {{
            color: var(--wc-muted);
        }}

        section[data-testid="stSidebar"] {{
            background: #0F2742;
            border-right: 1px solid rgba(255, 255, 255, 0.08);
        }}

        section[data-testid="stSidebar"] * {{
            color: #E2E8F0;
        }}

        section[data-testid="stSidebar"] div[data-testid="stInfo"] {{
            background: rgba(37, 99, 235, 0.16);
            border: 1px solid rgba(148, 163, 184, 0.24);
        }}

        .stButton > button {{
            background: var(--wc-accent);
            color: #FFFFFF;
            border: 1px solid var(--wc-accent);
            border-radius: 8px;
            font-weight: 650;
            min-height: 2.5rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.16);
        }}

        .stButton > button:hover {{
            background: var(--wc-primary);
            color: #FFFFFF;
            border-color: var(--wc-primary);
        }}

        .stButton > button:focus,
        .stButton > button:active {{
            color: #FFFFFF;
            border-color: var(--wc-primary);
        }}

        div[data-baseweb="input"],
        div[data-baseweb="select"],
        textarea {{
            background: var(--wc-card);
            border-color: var(--wc-border);
            color: var(--wc-text);
        }}

        input,
        textarea,
        div[data-baseweb="select"] span {{
            color: var(--wc-text);
        }}

        div[data-testid="stSlider"] label,
        div[data-testid="stNumberInput"] label,
        div[data-testid="stTextInput"] label,
        div[data-testid="stCheckbox"] label {{
            color: var(--wc-text);
            font-weight: 600;
        }}

        div[data-testid="stMetric"] {{
            background: var(--wc-card);
            border: 1px solid var(--wc-border);
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.07);
        }}

        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] [data-testid="stMetricLabel"],
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
            color: var(--wc-text);
        }}

        div[data-testid="stDataFrame"] {{
            border: 1px solid var(--wc-border);
            border-radius: 8px;
            overflow: hidden;
            background: var(--wc-card);
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);
        }}

        div[data-testid="stPlotlyChart"] {{
            background: var(--wc-card);
            border: 1px solid var(--wc-border);
            border-radius: 8px;
            padding: 0.35rem;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);
        }}

        .wc-hero {{
            background: linear-gradient(135deg, var(--wc-primary), #142A46);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 8px;
            padding: 1.5rem 1.6rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 12px 28px rgba(15, 39, 66, 0.16);
        }}

        .wc-hero h1 {{
            color: #FFFFFF;
            font-size: 2.2rem;
            line-height: 1.1;
            margin: 0.35rem 0 0.45rem 0;
        }}

        .wc-hero p {{
            color: #E2E8F0;
            font-size: 1rem;
            margin: 0;
            max-width: 860px;
        }}

        .wc-badge {{
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            background: rgba(196, 168, 75, 0.16);
            color: #FEF3C7;
            border: 1px solid rgba(196, 168, 75, 0.44);
            border-radius: 999px;
            padding: 0.22rem 0.7rem;
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0;
        }}

        .wc-section {{
            margin-top: 1.35rem;
            margin-bottom: 0.75rem;
        }}

        .wc-section h2 {{
            font-size: 1.22rem;
            margin-bottom: 0.15rem;
        }}

        .wc-section p {{
            color: var(--wc-muted);
            margin-top: 0;
            font-weight: 500;
        }}

        .wc-callout {{
            background: var(--wc-card);
            border: 1px solid var(--wc-border);
            border-left: 4px solid var(--wc-accent);
            border-radius: 8px;
            padding: 0.9rem 1rem;
            margin: 0.65rem 0 1rem 0;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);
        }}

        .wc-callout.warning {{
            border-left-color: var(--wc-warning);
        }}

        .wc-callout.success {{
            border-left-color: var(--wc-success);
        }}

        .wc-callout.danger {{
            border-left-color: var(--wc-danger);
        }}

        .wc-callout strong {{
            color: var(--wc-text);
        }}

        .wc-callout p {{
            color: var(--wc-muted);
            margin: 0.25rem 0 0 0;
            font-weight: 500;
        }}

        .wc-pro-badge {{
            display: inline-block;
            color: var(--wc-primary);
            background: rgba(196, 168, 75, 0.16);
            border: 1px solid rgba(196, 168, 75, 0.55);
            border-radius: 999px;
            padding: 0.18rem 0.6rem;
            font-size: 0.76rem;
            font-weight: 700;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
