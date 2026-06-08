# Compartir beta temporal con túnel público

Esta guía sirve para compartir WC2026 Analytics Pro con amigos sin hacer deploy definitivo.

## Idea clave

`http://localhost:3000/login` solo funciona en tu propia PC.

Para otra persona, `localhost` significa la computadora de esa persona, no la tuya. Por eso tus amigos no pueden entrar a tu app con una URL localhost.

Para compartir la beta necesitas una URL pública temporal que apunte a tu app local.

Servicios recomendados:

- Cloudflare Tunnel
- ngrok

La app local usa:

```text
React:   http://localhost:3000
FastAPI: http://localhost:8000
```

Si expones React con un túnel, el navegador de tus amigos también necesita llegar al backend FastAPI. Por eso normalmente necesitas dos URLs públicas:

- una URL pública para React;
- una URL pública para FastAPI.

## Variables necesarias

Frontend React:

```text
NEXT_PUBLIC_API_BASE_URL=https://TU-BACKEND-PUBLICO
```

Backend FastAPI:

```text
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=un-secreto-largo-y-privado
CORS_ALLOWED_ORIGINS=https://TU-FRONTEND-PUBLICO
```

Para desarrollo local:

```text
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

No uses `CORS_ALLOWED_ORIGINS=*` para beta o producción.

## Antes de compartir

Crear usuario beta:

```bash
python scripts/create_beta_user.py --username beta1 --display-name "Usuario Beta 1" --role beta
```

Levantar backend:

```bash
uvicorn backend.api.main:app --reload
```

Levantar React:

```bash
cd frontend/react_app
npm run dev
```

Verificar readiness:

```bash
python scripts/check_beta_ready.py
```

## Opción A: Cloudflare Tunnel

### 1. Crear túnel para React

```bash
cloudflared tunnel --url http://localhost:3000
```

Cloudflare imprimirá una URL parecida a:

```text
https://<frontend-public-url>
```

Esa será la URL pública del frontend.

### 2. Crear túnel para FastAPI

En otra terminal:

```bash
cloudflared tunnel --url http://localhost:8000
```

Cloudflare imprimirá otra URL parecida a:

```text
https://<backend-public-url>
```

Esa será la URL pública del backend.

### 3. Configurar React

En `frontend/react_app/.env.local`:

```text
NEXT_PUBLIC_API_BASE_URL=https://<backend-public-url>
```

Reinicia React:

```bash
npm run dev
```

### 4. Configurar CORS del backend

En el entorno donde corres FastAPI:

```text
CORS_ALLOWED_ORIGINS=https://<frontend-public-url>
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=un-secreto-largo-y-privado
```

Reinicia FastAPI.

### 5. Compartir link

Comparte con tus amigos:

```text
https://<frontend-public-url>/login
```

También pásales usuario y contraseña beta.

No compartas la URL del backend como app; esa solo la usa React.

## Opción B: ngrok

### 1. Crear túnel para React

```bash
ngrok http 3000
```

ngrok imprimirá una URL parecida a:

```text
https://frontend-demo.ngrok-free.app
```

### 2. Crear túnel para FastAPI

En otra terminal:

```bash
ngrok http 8000
```

ngrok imprimirá otra URL parecida a:

```text
https://backend-demo.ngrok-free.app
```

### 3. Configurar React

En `frontend/react_app/.env.local`:

```text
NEXT_PUBLIC_API_BASE_URL=https://backend-demo.ngrok-free.app
```

Reinicia React:

```bash
npm run dev
```

### 4. Configurar CORS del backend

En el entorno donde corres FastAPI:

```text
CORS_ALLOWED_ORIGINS=https://frontend-demo.ngrok-free.app
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=un-secreto-largo-y-privado
```

Reinicia FastAPI.

### 5. Compartir link

Comparte:

```text
https://frontend-demo.ngrok-free.app/login
```

## Checklist de solución de problemas

Si tus amigos ven login pero no pueden entrar:

- revisa que `NEXT_PUBLIC_API_BASE_URL` apunte al túnel público del backend;
- reinicia React después de cambiar `.env.local`;
- revisa que `CORS_ALLOWED_ORIGINS` incluya la URL pública del frontend;
- revisa que `BETA_AUTH_ENABLED=true`;
- revisa que exista `data/beta_users.json`;
- revisa `/auth/beta-status` en la URL pública del backend.

Si el simulador falla después de login:

- revisa que el token se esté enviando desde React;
- revisa que el backend público sea accesible;
- revisa logs de FastAPI;
- revisa que la URL del backend no sea `localhost` para usuarios externos.

## Importante

Esta es una beta temporal:

- tu PC debe estar prendida;
- React y FastAPI deben estar corriendo;
- los túneles deben seguir activos;
- no es un deploy definitivo;
- no hay pagos reales;
- no hay registro público.
