# Beta privada de WC2026 Analytics Pro

Esta guia prepara una beta privada sin pagos reales, sin registro publico y sin OAuth.

## Variables principales

```text
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=change-me-to-a-long-random-secret
JWT_EXPIRE_MINUTES=1440
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

En desarrollo local puedes usar:

```text
BETA_AUTH_ENABLED=false
```

Con beta desactivada, FastAPI permite usar la app sin token para no romper el flujo local.

## Crear usuarios beta

```bash
python scripts/create_beta_user.py --username beta1 --display-name "Usuario Beta 1" --role beta
python scripts/create_beta_user.py --username harold --display-name "Harold" --role admin
```

El script pide password por consola segura y guarda hashes en:

```text
data/beta_users.json
```

Ese archivo esta ignorado por git.

## Feedback

Los usuarios beta pueden enviar comentarios desde el boton flotante "Enviar sugerencia".

El backend guarda eventos en:

```text
data/feedback/beta_feedback.jsonl
```

Los admins pueden ver comentarios en:

```text
/admin/feedback
```

## Opcion A: beta temporal local con tunel

Puedes usar Cloudflare Tunnel o ngrok para exponer temporalmente React y FastAPI.

Guia paso a paso:

```text
docs/beta_tunnel.md
```

Ventajas:

- Rapido para pruebas cortas.
- No requiere deploy completo.

Limitaciones:

- Tu PC debe estar encendida.
- No es produccion.
- Debes configurar CORS con la URL publica del tunel.

No compartas `localhost:3000`; solo funciona en tu PC.

## Opcion B: beta en hosting

Arquitectura sugerida:

- Frontend React en Vercel o Netlify.
- Backend FastAPI en Render, Railway, Fly.io, DigitalOcean App Platform o VPS.

Configurar en frontend:

```text
NEXT_PUBLIC_API_BASE_URL=https://tu-backend-beta.com
```

Configurar en backend:

```text
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=<secreto-largo>
CORS_ALLOWED_ORIGINS=https://tu-frontend-beta.com
```

Ejemplo de URL para compartir:

```text
https://wc2026-analytics-pro.vercel.app
```

No hardcodees ese dominio en el codigo; usalo solo como ejemplo.

## Limitaciones actuales

- No hay pagos reales.
- No hay registro publico.
- No hay recuperacion de contrasena.
- No hay OAuth.
- No hay base de datos de usuarios.
- Los usuarios beta viven en JSON local.
