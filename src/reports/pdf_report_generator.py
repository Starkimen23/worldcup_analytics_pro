"""Minimal PDF report generator for beta report downloads."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Iterable

import pandas as pd

from backend.services.ranking_service import get_model_rankings
from src.config import PROJECT_NAME
from src.worldcup_data_loader import load_worldcup_csv


def build_simple_pdf(title: str, lines: Iterable[str]) -> bytes:
    """Build a small valid PDF using built-in Helvetica text."""
    safe_title = _clean_pdf_text(title)
    safe_lines = [_clean_pdf_text(line) for line in lines]
    content_lines = [
        "BT",
        "/F1 18 Tf",
        "72 760 Td",
        f"({_escape_pdf(safe_title)}) Tj",
        "/F1 10 Tf",
        "0 -26 Td",
        f"({_escape_pdf(PROJECT_NAME)}) Tj",
        "0 -18 Td",
        f"({_escape_pdf('Generado: ' + datetime.now(timezone.utc).isoformat())}) Tj",
    ]
    for line in safe_lines[:35]:
        content_lines.extend(["0 -16 Td", f"({_escape_pdf(line)}) Tj"])
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    return _assemble_pdf(objects)


def generate_team_report_pdf(team: str) -> bytes:
    """Generate a compact team report PDF."""
    rankings = pd.DataFrame(get_model_rankings(limit=500, eligible_only=False))
    row = _find_team_row(rankings, team)
    lines = [
        "Reporte de seleccion",
        f"Seleccion: {team}",
        f"Indice estimado: {_value(row.get('model_score_v3'))}",
        f"Ranking ref.: {_value(row.get('fifa_rank'))}",
        f"Puntos ref.: {_value(row.get('fifa_points'))}",
        f"Rating Elo: {_value(row.get('elo_rating'))}",
        f"Estado de cobertura: {_value(row.get('model_score_v3_status'))}",
        "Este reporte es analitico y probabilistico; no garantiza resultados deportivos.",
    ]
    return build_simple_pdf(f"Reporte de seleccion - {team}", lines)


def generate_matchup_report_pdf(home: str, away: str) -> bytes:
    """Generate a compact matchup report PDF."""
    rankings = pd.DataFrame(get_model_rankings(limit=500, eligible_only=False))
    home_row = _find_team_row(rankings, home)
    away_row = _find_team_row(rankings, away)
    lines = [
        "Reporte de enfrentamiento",
        f"Equipo A: {home}",
        f"Equipo B: {away}",
        f"Indice {home}: {_value(home_row.get('model_score_v3'))}",
        f"Indice {away}: {_value(away_row.get('model_score_v3'))}",
        f"Ranking ref. {home}: {_value(home_row.get('fifa_rank'))}",
        f"Ranking ref. {away}: {_value(away_row.get('fifa_rank'))}",
        "Para probabilidades exactas, ejecuta el Centro de Partido en la app.",
    ]
    return build_simple_pdf(f"Reporte de partido - {home} vs {away}", lines)


def generate_tournament_summary_pdf() -> bytes:
    """Generate a compact tournament report PDF."""
    rankings = pd.DataFrame(get_model_rankings(limit=12, eligible_only=False))
    lines = ["Resumen Mundial 2026", "Top favoritos por indice estimado:"]
    for row in rankings.to_dict("records")[:12]:
        lines.append(f"- {_value(row.get('model_team_name') or row.get('team_name'))}: {_value(row.get('model_score_v3'))}")
    lines.append("El desglose completo requiere ejecutar la simulacion oficial en la app.")
    return build_simple_pdf("Resumen Mundial 2026", lines)


def generate_group_report_pdf(group: str) -> bytes:
    """Generate a compact group report PDF."""
    try:
        groups = load_worldcup_csv("groups")
    except FileNotFoundError:
        groups = pd.DataFrame()
    lines = [f"Reporte de grupo: {group}"]
    if not groups.empty:
        matches = groups[groups.astype(str).apply(lambda col: col.str.contains(group, case=False, na=False)).any(axis=1)]
        for row in matches.head(12).to_dict("records"):
            lines.append(" - " + " | ".join(f"{key}: {_value(value)}" for key, value in list(row.items())[:4]))
    else:
        lines.append("No se encontro tabla historica de grupos.")
    lines.append("Para grupos oficiales 2026, consulta la pagina Grupos Oficiales.")
    return build_simple_pdf(f"Reporte de grupo - {group}", lines)


def _assemble_pdf(objects: list[bytes]) -> bytes:
    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{index} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref_offset = sum(len(chunk) for chunk in chunks)
    chunks.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    chunks.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        chunks.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    chunks.append(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return b"".join(chunks)


def _find_team_row(df: pd.DataFrame, team: str) -> dict:
    if df.empty:
        return {}
    text = team.strip().lower()
    for column in ["model_team_name", "team_name", "fifa_team_name"]:
        if column in df.columns:
            exact = df[df[column].astype(str).str.lower() == text]
            if not exact.empty:
                return exact.iloc[0].where(pd.notna(exact.iloc[0]), None).to_dict()
    return {}


def _escape_pdf(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _clean_pdf_text(value: object) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text).strip()


def _value(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "No disponible"
    return str(value)
