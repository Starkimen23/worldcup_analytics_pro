# PDF Reports

Los reportes PDF existen como modulo interno, pero estan desactivados por defecto en la API publica para mantener rapido el backend de simulacion y prediccion durante el Mundial.

Para habilitarlos en un servidor dedicado, configurar:

```bash
PDF_REPORTS_ENABLED=true
```

Si no estan habilitados, los endpoints responden `503` con un mensaje seguro y el correo de soporte: `support@draftanalytica.com`.

## Endpoints

- `GET /reports/team/{team}/pdf`
- `GET /reports/matchup/pdf?home=France&away=Brazil`
- `GET /reports/tournament-summary/pdf`
- `GET /reports/group/{group}/pdf`
- `GET /reports/status`

## Alcance

La experiencia principal usa exportaciones ligeras CSV/JSON desde el frontend. Los PDFs quedan reservados para reportes personalizados o despliegues con capacidad dedicada.

El modulo PDF interno conserva:

- Branding basico.
- Datos clave del modelo.
- Descarga `application/pdf` cuando `PDF_REPORTS_ENABLED=true`.

No debe tratarse como parte critica del flujo premium mientras comparta recursos con simulaciones en vivo.
