"""Transactional and product email templates for Draft Analytica."""

from __future__ import annotations

import html
import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

REGISTERED_WELCOME_CAMPAIGN = "registered_welcome_worldcup_2026"
WORLD_CUP_PASS_THANK_YOU_CAMPAIGN = "worldcup_pass_purchase_thank_you_2026"


class EmailTemplateError(ValueError):
    """Raised when a template key or payload is invalid."""


@dataclass(frozen=True)
class RenderedEmail:
    subject: str
    text_body: str
    html_body: str


def render_email(template_key: str, payload: dict[str, Any], recipient_email: str) -> RenderedEmail:
    """Render one supported email in text and HTML form."""
    name = _recipient_name(payload, recipient_email)
    unsubscribe_url = _unsubscribe_url(str(payload.get("unsubscribe_token") or ""))
    if template_key == REGISTERED_WELCOME_CAMPAIGN:
        return _welcome_email(name, unsubscribe_url)
    if template_key == WORLD_CUP_PASS_THANK_YOU_CAMPAIGN:
        return _purchase_email(name, unsubscribe_url)
    raise EmailTemplateError(f"Unsupported email template: {template_key}")


def _welcome_email(name: str, unsubscribe_url: str) -> RenderedEmail:
    subject = "Bienvenido a Draft Analytica"
    paragraphs = [
        f"Hola {name},",
        "Gracias por crear tu cuenta en Draft Analytica.",
        "Construimos una plataforma para entender mejor el fútbol con datos, simulaciones y análisis claros.",
        "Seguimos en mejora continua: estamos añadiendo más contenido, más análisis y nuevas capas de información.",
        "También incorporaremos información de jugadores y nuevos datos alimentados por SportMonks.",
        "Te invitamos a explorar el World Cup Pass 2026 y las herramientas disponibles en la plataforma.",
        "Harold Castro Chávez\nFundador de Draft Analytica",
    ]
    return RenderedEmail(
        subject=subject,
        text_body=_text_body(paragraphs, unsubscribe_url),
        html_body=_html_body(subject, paragraphs, unsubscribe_url, accent="#22d3ee"),
    )


def _purchase_email(name: str, unsubscribe_url: str) -> RenderedEmail:
    subject = "Gracias por ser parte de Draft Analytica"
    paragraphs = [
        f"Hola {name},",
        "Gracias por ser parte del pase especial de la Copa del Mundo 2026. Tu apoyo ayuda directamente al crecimiento de Draft Analytica.",
        "Seguimos en mejora continua, añadiendo más contenido, más análisis y nuevas capas de información.",
        "También incorporaremos cobertura e información de jugadores alimentada por SportMonks.",
        "Por haber estado suscrito al World Cup Pass 2026, tendrás el primer mes gratis cuando lancemos las plataformas de Liga MX, Premier League y LaLiga.",
        "Nuestra visión es construir desde México una plataforma seria de inteligencia futbolística, comprometida con el fútbol mexicano e internacional.",
        "Gracias por ayudarnos a crecer desde esta primera etapa. Esto apenas empieza.",
        "Harold Castro Chávez\nFundador de Draft Analytica",
    ]
    return RenderedEmail(
        subject=subject,
        text_body=_text_body(paragraphs, unsubscribe_url),
        html_body=_html_body(subject, paragraphs, unsubscribe_url, accent="#c4a84b"),
    )


def _recipient_name(payload: dict[str, Any], recipient_email: str) -> str:
    value = str(payload.get("display_name") or payload.get("username") or "").strip()
    if value:
        return value
    local_part = str(recipient_email or "").split("@", 1)[0].strip()
    return local_part or "aficionado"


def _unsubscribe_url(token: str) -> str:
    base_url = (
        os.getenv("EMAIL_PUBLIC_BASE_URL")
        or os.getenv("API_BASE_URL")
        or "http://localhost:8000"
    ).rstrip("/")
    query = urlencode({"token": token})
    return f"{base_url}/email/unsubscribe?{query}"


def _text_body(paragraphs: list[str], unsubscribe_url: str) -> str:
    footer = (
        "Si prefieres no recibir futuras comunicaciones, puedes darte de baja "
        f"desde este enlace: {unsubscribe_url} o responder con BAJA."
    )
    return "\n\n".join([*paragraphs, footer])


def _html_body(subject: str, paragraphs: list[str], unsubscribe_url: str, *, accent: str) -> str:
    safe_subject = html.escape(subject)
    content = "".join(
        f'<p style="margin:0 0 18px;line-height:1.7;color:#dbe7f5">{html.escape(paragraph).replace(chr(10), "<br>")}</p>'
        for paragraph in paragraphs
    )
    safe_unsubscribe_url = html.escape(unsubscribe_url, quote=True)
    return f"""<!doctype html>
<html lang="es">
  <body style="margin:0;background:#07111f;font-family:Inter,Arial,sans-serif;color:#f8fafc">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#07111f;padding:28px 12px">
      <tr><td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:640px;background:#0b1628;border:1px solid #263a55;border-radius:18px;overflow:hidden">
          <tr><td style="padding:28px 32px;border-top:4px solid {accent}">
            <p style="margin:0 0 8px;color:{accent};font-size:12px;font-weight:800;letter-spacing:2px;text-transform:uppercase">Draft Analytica</p>
            <h1 style="margin:0 0 26px;color:#ffffff;font-size:28px;line-height:1.25">{safe_subject}</h1>
            {content}
            <div style="margin-top:28px;padding-top:18px;border-top:1px solid #263a55;color:#94a3b8;font-size:12px;line-height:1.6">
              Si prefieres no recibir futuras comunicaciones, puedes
              <a href="{safe_unsubscribe_url}" style="color:{accent}">darte de baja desde este enlace</a>
              o responder con BAJA.
            </div>
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>"""
