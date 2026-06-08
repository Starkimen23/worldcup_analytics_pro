# Supabase Auth Migration

This project uses FastAPI-issued JWTs with users stored in `public.app_users`.
Supabase Auth is not used for sessions yet; Supabase is the backend user store.

## Backend Environment

Required backend-only variables:

```bash
SUPABASE_URL=...
SUPABASE_SERVICE_ROLE_KEY=...
JWT_SECRET_KEY=...
JWT_EXPIRE_MINUTES=1440
BETA_AUTH_ENABLED=true
```

`SUPABASE_SERVICE_ROLE_KEY` must never be exposed to Next.js or any browser
bundle. `SUPABASE_ANON_KEY` may exist for future frontend usage, but the current
login flow does not require it.

## Install Dependencies

```bash
pip install -r requirements.txt
```

`bcrypt<5` is pinned because `passlib 1.7.x` is not compatible with `bcrypt 5`.

## Migrate Existing Beta Users

Run from the repository root:

```bash
python scripts/migrate_beta_users_to_supabase.py
```

The script reads `data/beta_users.json` through `backend.auth.beta_users`,
upserts into `public.app_users`, stores `password_hash`, and prints only migrated
usernames. If a source user has a plain `password`, the script writes a bcrypt
hash. If the source user only has a legacy `password_hash`, that hash is
preserved so the same password keeps working; the first successful login upgrades
the hash to bcrypt automatically.

Migrated beta defaults:

```text
plan=pro
plan_status=active
access_expires_at=2026-07-31T23:59:59+00:00
```

## Verify

1. Confirm migrated rows exist:

```sql
select username, role, plan, plan_status, access_expires_at,
       password_hash is not null as has_password_hash
from public.app_users
order by username;
```

2. Start FastAPI with `BETA_AUTH_ENABLED=true`.

3. Login through the existing frontend or:

```bash
curl -X POST "$API_BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"<username>","password":"<password>"}'
```

4. Confirm `last_login_at` changed:

```sql
select username, last_login_at
from public.app_users
where username = '<username>';
```

5. Confirm legacy hashes upgraded after login when applicable:

```sql
select username, left(password_hash, 4) as hash_prefix
from public.app_users
where username = '<username>';
```

Expected bcrypt prefixes include `$2a$`, `$2b$` or `$2y$`.

