# Automatización de emails y capacidad de beneficios

## Flujo

Draft Analytica maneja dos campañas de producto:

- `registered_welcome_worldcup_2026`: bienvenida para cuentas sin compra. No menciona beneficios futuros.
- `worldcup_pass_purchase_thank_you_2026`: agradecimiento para compradores del World Cup Pass 2026. No promete descuentos, meses gratuitos ni accesos futuros.

Registro y Stripe solo insertan filas en `email_queue`; nunca abren una conexión SMTP. Un proceso separado reclama filas atómicamente, revisa consentimiento/baja, renderiza HTML y texto, envía por Zoho y registra el resultado en `email_send_logs`. La restricción `unique(email, campaign_key)` impide que un usuario sea encolado dos veces para la misma campaña.

El proyecto conserva `plan='pro'` como nombre canónico del World Cup Pass porque es el valor ya usado por billing. El backfill también reconoce `premium` y `pro_world_cup_pass` para compatibilidad histórica.

## Variables backend

Configurar únicamente en Render o en el entorno local del backend:

```dotenv
ZOHO_SMTP_HOST=smtp.zoho.com
ZOHO_SMTP_PORT=587
ZOHO_SMTP_USER=comunidad@draftanalytica.com
ZOHO_SMTP_PASSWORD=<zoho_app_password>
EMAIL_FROM_NAME=Draft Analytica
EMAIL_FROM_ADDRESS=comunidad@draftanalytica.com
EMAIL_PUBLIC_BASE_URL=https://<api-publica>
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<backend-only>
ENABLE_FUTURE_PLATFORM_BENEFIT=false
```

No usar prefijos `NEXT_PUBLIC_` y no guardar valores reales en Git.

## Beneficio futuro desactivado

La infraestructura de `user_benefits` y el servicio idempotente permanecen disponibles, pero la creación automática de `first_month_free_next_platforms` está desactivada. El valor seguro y predeterminado es:

```dotenv
ENABLE_FUTURE_PLATFORM_BENEFIT=false
```

Con la variable ausente o en `false`, ni Stripe ni el backfill crean beneficios. Los emails actuales tampoco contienen esa promesa. Cuando el producto alcance una etapa más madura —por ejemplo, alrededor de 20 usuarios y después de una decisión explícita— se podrá activar la flag en backend y lanzar una campaña separada. Cambiar la flag no modifica el contenido de los templates actuales.

## Migración

Aplicar las migraciones `supabase/migrations/202606170001_email_benefits_r2.sql` a `202606170003_backend_service_role_grants.sql` antes de desplegar el backend. Crean:

- `user_benefits`
- `email_queue`
- `email_send_logs`
- `stripe_event_logs`
- `data_catalog`
- campos de consentimiento y token de baja en `app_users`
- RPC atómicas `claim_email_queue` y `claim_stripe_event`

Las tablas tienen RLS y no conceden acceso a `anon` o `authenticated`; el backend usa exclusivamente la service role.

## Backfill histórico

Primero ejecutar siempre un dry-run:

```powershell
python scripts/backfill_email_campaigns.py --campaign registered_welcome_worldcup_2026 --dry-run
python scripts/backfill_email_campaigns.py --campaign worldcup_pass_purchase_thank_you_2026 --dry-run
```

Cuando los conteos sean correctos:

```powershell
python scripts/backfill_email_campaigns.py --campaign registered_welcome_worldcup_2026 --enqueue
python scripts/backfill_email_campaigns.py --campaign worldcup_pass_purchase_thank_you_2026 --enqueue
```

`--limit N` permite una primera corrida controlada. Admins, bajas, opt-outs y direcciones vacías quedan fuera. Con la configuración actual, el resumen de compradores muestra `future benefit disabled; no benefits created` y no escribe en `user_benefits`. Solo con `ENABLE_FUTURE_PLATFORM_BENEFIT=true` puede crear reservas idempotentes.

## Procesar la cola

```powershell
# Ver pendientes, sin enviar
python scripts/process_email_queue.py --dry-run

# Prueba explícita fuera de la cola
python scripts/process_email_queue.py --test-to harold@draftanalytica.com --campaign worldcup_pass_purchase_thank_you_2026

# Envío gradual
python scripts/process_email_queue.py --send --limit 5

# Campaña específica
python scripts/process_email_queue.py --send --campaign worldcup_pass_purchase_thank_you_2026

# Todos los pendientes
python scripts/process_email_queue.py --send
```

En Render, crear un Cron Job o worker programado que ejecute, por ejemplo, `python scripts/process_email_queue.py --send --limit 100`. Debe compartir las variables Supabase y Zoho del web service. No ejecutar dos cron jobs con configuraciones distintas; la reclamación SQL tolera concurrencia y recupera claims abandonados después de 15 minutos.

## Logs, reintentos y baja

- `email_queue.status`: `pending`, `processing`, `sent`, `error` o `skipped`.
- Cada claim aumenta `attempts`; después del quinto fallo queda en `error`.
- `email_send_logs` conserva cada resultado sin almacenar credenciales.
- `GET /email/unsubscribe?token=...` establece `marketing_opt_in=false` y `unsubscribed_at=now()` sin cambiar acceso ni plan.
- Stripe se deduplica con `stripe_event_logs`. Zoho nunca se llama desde el webhook. El plan, acceso y correo de agradecimiento son independientes de la flag del beneficio.

Para reintentar manualmente un error corregido, revisar primero `last_error` y `email_send_logs`; después cambiar la fila a `pending` y conservar `attempts` para mantener el límite de seguridad.
