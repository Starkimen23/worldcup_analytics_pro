# Billing: Stripe Checkout + Supabase

Copa del Mundo 2026 by Draft Analytica sells one product:

```text
Product: Copa del Mundo 2026 World Cup Pass by Draft Analytica
Price: 149 MXN
Payment type: one-time payment
Plan granted: pro_world_cup_pass
Access until: 2026-07-20
```

## Required Variables

Backend:

```bash
STRIPE_SECRET_KEY=...
STRIPE_WEBHOOK_SECRET=...
STRIPE_PRICE_PRO=...
BILLING_ENABLED=true
APP_BASE_URL=https://wc2026.draftanalytica.com
TOURNAMENT_PASS_END_DATE=2026-07-20
SUPABASE_URL=...
SUPABASE_SERVICE_ROLE_KEY=...
JWT_SECRET_KEY=...
```

The current `.env` uses `STRIPE_PRICE_PRO` as the existing Price ID variable.
The backend also accepts `STRIPE_PRICE_WORLD_CUP_PASS`,
`STRIPE_PRICE_WORLD_CUP_PASS_ID`, or `STRIPE_PRICE_ID` if a future environment
renames it.

Frontend:

```bash
NEXT_PUBLIC_API_BASE_URL=...
NEXT_PUBLIC_APP_BASE_URL=https://wc2026.draftanalytica.com
```

Never expose `SUPABASE_SERVICE_ROLE_KEY`, `STRIPE_SECRET_KEY`, or
`STRIPE_WEBHOOK_SECRET` in the frontend.

## Stripe CLI

Install and login:

```bash
stripe login
```

Forward local webhooks:

```bash
stripe listen --forward-to localhost:8000/billing/webhook
```

Copy the generated `whsec_...` value to backend `.env` as:

```bash
STRIPE_WEBHOOK_SECRET=whsec_...
```

## Test Checkout

Use Stripe test card:

```text
4242 4242 4242 4242
Any future expiry
Any CVC
Any ZIP
```

Expected flow:

1. User logs in.
2. User opens `/pricing`.
3. User buys World Cup Pass.
4. Stripe redirects to `/billing/success`.
5. `/billing/success` only polls `/billing/status`; it does not grant access.
6. Stripe webhook sends `checkout.session.completed`.
7. Backend verifies `Stripe-Signature`.
8. Backend updates `public.app_users`.
9. `/auth/me` and `/billing/status` show active Pro access.
10. `/account` shows access until `2026-07-20`.

## Supabase Fields Used

The grant updates `public.app_users`:

```text
plan = pro_world_cup_pass
plan_status = active
access_expires_at = 2026-07-20T23:59:59+00:00
stripe_customer_id = Stripe customer id when available
stripe_session_id = Checkout Session id
updated_at = now
```

Admin users are not downgraded. Beta users keep their `role`; the pass updates
their plan/status only when needed. Duplicate webhook deliveries with the same
`stripe_session_id` are treated as idempotent.

## Verification

Check backend config without printing secrets:

```bash
python scripts/check_stripe_config.py
```

Dry-run a pass grant:

```bash
python scripts/test_grant_world_cup_pass.py --email user@example.com
```

Confirm webhook grant in Supabase:

```sql
select username, email, plan, plan_status, access_expires_at,
       stripe_customer_id is not null as has_stripe_customer,
       stripe_session_id is not null as has_stripe_session
from public.app_users
where email = 'user@example.com';
```

Confirm active access through API:

```bash
curl "$API_BASE_URL/billing/status" \
  -H "Authorization: Bearer <jwt>"
```
