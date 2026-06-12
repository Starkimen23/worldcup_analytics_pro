# Copa del Mundo 2026 Beta Deployment by Draft Analytica

## Dominio confirmado

El dominio activo es:

```text
draftanalytica.com
```

Cloudflare Tunnel ya tiene estas rutas estables:

```text
https://wc2026.draftanalytica.com      -> http://localhost:3000
https://api-wc2026.draftanalytica.com  -> http://localhost:8000
```

El backend publico debe responder:

```text
https://api-wc2026.draftanalytica.com/health
```

## Variables requeridas

### Frontend React

Archivo:

```text
frontend/react_app/.env.local
```

Contenido:

```text
NEXT_PUBLIC_API_BASE_URL=https://api-wc2026.draftanalytica.com
```

Importante: Next.js lee variables `NEXT_PUBLIC_*` al arrancar. Si cambias `.env.local`, reinicia `npm run dev`.

### Backend FastAPI

Archivo:

```text
.env
```

Valores esperados:

```text
CORS_ALLOWED_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
CORS_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
BETA_AUTH_ENABLED=true
JWT_EXPIRE_MINUTES=1440
```

No sobrescribas `JWT_SECRET_KEY`.

## Orden de arranque

1. Verifica que el conector de Cloudflare este healthy.
2. Arranca FastAPI:

```powershell
cd R:\worldcup_analytics_pro
.\.venv\Scripts\Activate.ps1
uvicorn backend.api.main:app --reload
```

3. Arranca React:

```powershell
cd R:\worldcup_analytics_pro\frontend\react_app
npm run dev
```

4. Verifica backend:

```text
https://api-wc2026.draftanalytica.com/health
```

5. Abre frontend:

```text
https://wc2026.draftanalytica.com/login
```

6. Inicia sesion beta.

## Scripts utiles

Configurar env para dominio estable:

```powershell
.\scripts\dev\configure_beta_domain_env.ps1
```

Arrancar backend y React en ventanas separadas:

```powershell
.\scripts\dev\start_beta_domain.ps1
```

Chequear salud publica y local:

```powershell
.\scripts\dev\check_beta_domain_health.ps1
```

## Troubleshooting

### API OFFLINE aunque `/health` funciona

Revisa:

- `frontend/react_app/.env.local` debe tener `NEXT_PUBLIC_API_BASE_URL=https://api-wc2026.draftanalytica.com`.
- Reinicia `npm run dev` despues de cambiar `.env.local`.
- Abre DevTools y revisa si React intenta llamar a una URL vieja.
- En desarrollo, el frontend imprime diagnosticos seguros con API base URL, health endpoint, status y fetch error.

### Token viejo o dashboard abre sin login

El token beta vive en `localStorage`:

```text
wc2026_beta_token
wc2026_beta_user
```

Si `/auth/me` falla, React limpia la sesion y redirige a `/login`.

Tambien puedes abrir `/login` y usar el boton:

```text
Limpiar sesion beta guardada
```

### CORS error

Confirma que `.env` incluya:

```text
CORS_ALLOWED_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
CORS_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
```

Reinicia FastAPI despues de cambiar `.env`.

### Frontend no actualizado

Si `.env.local` cambio, reinicia Next:

```powershell
cd R:\worldcup_analytics_pro\frontend\react_app
npm run dev
```

### Backend publico OK pero endpoints privados fallan

Revisa:

- El usuario hizo login beta.
- `Authorization: Bearer <token>` se envia en requests.
- El token no expiro.
- `BETA_AUTH_ENABLED=true`.
- No hay CORS preflight bloqueado.

## Limitaciones

Esta configuracion es para beta temporal con maquina local + Cloudflare Tunnel.
No reemplaza deploy definitivo, base de datos de usuarios, pagos ni infraestructura productiva.
