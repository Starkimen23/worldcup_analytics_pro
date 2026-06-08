# PDF Reports

La API incluye reportes PDF compactos para beta.

## Endpoints

- `GET /reports/team/{team}/pdf`
- `GET /reports/matchup/pdf?home=France&away=Brazil`
- `GET /reports/tournament-summary/pdf`
- `GET /reports/group/{group}/pdf`

## Alcance

Los PDFs son fundacionales:

- Branding basico.
- Datos clave del modelo.
- Descarga `application/pdf`.

No son todavia reportes editoriales premium, ni incluyen PDF avanzado con graficas renderizadas.
