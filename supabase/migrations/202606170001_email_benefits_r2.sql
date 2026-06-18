create extension if not exists pgcrypto;

alter table public.app_users
    add column if not exists marketing_opt_in boolean default true,
    add column if not exists unsubscribed_at timestamptz,
    add column if not exists email_unsubscribe_token text;

alter table public.app_users
    alter column marketing_opt_in set default true,
    alter column email_unsubscribe_token set default replace(gen_random_uuid()::text, '-', '');

update public.app_users
set marketing_opt_in = true
where marketing_opt_in is null;

update public.app_users
set email_unsubscribe_token = replace(gen_random_uuid()::text, '-', '')
where email_unsubscribe_token is null or btrim(email_unsubscribe_token) = '';

create unique index if not exists app_users_email_unsubscribe_token_uidx
    on public.app_users (email_unsubscribe_token)
    where email_unsubscribe_token is not null;

alter table public.app_users drop constraint if exists app_users_plan_check;
alter table public.app_users
    add constraint app_users_plan_check
    check (plan in ('free', 'premium', 'pro', 'pro_world_cup_pass', 'admin'));

create table if not exists public.user_benefits (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.app_users(id) on delete cascade,
    benefit_key text not null,
    source text not null,
    status text not null default 'reserved',
    starts_when text,
    duration_months int,
    created_at timestamptz not null default now(),
    redeemed_at timestamptz,
    metadata jsonb not null default '{}'::jsonb,
    constraint user_benefits_user_benefit_key_unique unique (user_id, benefit_key),
    constraint user_benefits_status_check check (status in ('reserved', 'active', 'redeemed', 'expired', 'cancelled')),
    constraint user_benefits_duration_months_check check (duration_months is null or duration_months > 0)
);

create table if not exists public.email_queue (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.app_users(id) on delete set null,
    email text not null,
    campaign_key text not null,
    template_key text not null,
    payload jsonb not null default '{}'::jsonb,
    status text not null default 'pending',
    attempts int not null default 0,
    last_error text,
    created_at timestamptz not null default now(),
    processing_started_at timestamptz,
    sent_at timestamptz,
    constraint email_queue_email_campaign_unique unique (email, campaign_key),
    constraint email_queue_status_check check (status in ('pending', 'processing', 'sent', 'error', 'skipped')),
    constraint email_queue_attempts_check check (attempts >= 0)
);

create index if not exists email_queue_pending_idx
    on public.email_queue (status, attempts, created_at)
    where status in ('pending', 'processing');

create table if not exists public.email_send_logs (
    id uuid primary key default gen_random_uuid(),
    email_queue_id uuid references public.email_queue(id) on delete set null,
    user_id uuid references public.app_users(id) on delete set null,
    email text not null,
    campaign_key text not null,
    status text not null,
    error text,
    provider text not null default 'zoho',
    created_at timestamptz not null default now()
);

create index if not exists email_send_logs_email_campaign_idx
    on public.email_send_logs (email, campaign_key, created_at desc);

create table if not exists public.stripe_event_logs (
    id uuid primary key default gen_random_uuid(),
    stripe_event_id text unique not null,
    event_type text not null,
    processed_at timestamptz not null default now(),
    status text not null,
    error text,
    constraint stripe_event_logs_status_check check (status in ('processing', 'processed', 'error'))
);

create table if not exists public.data_catalog (
    id uuid primary key default gen_random_uuid(),
    dataset_key text unique not null,
    storage_provider text not null,
    bucket text not null,
    object_key text not null,
    format text,
    version text,
    checksum text,
    row_count int,
    updated_at timestamptz not null default now(),
    metadata jsonb not null default '{}'::jsonb,
    constraint data_catalog_row_count_check check (row_count is null or row_count >= 0)
);

alter table public.user_benefits enable row level security;
alter table public.email_queue enable row level security;
alter table public.email_send_logs enable row level security;
alter table public.stripe_event_logs enable row level security;
alter table public.data_catalog enable row level security;

revoke all on table public.user_benefits from anon, authenticated;
revoke all on table public.email_queue from anon, authenticated;
revoke all on table public.email_send_logs from anon, authenticated;
revoke all on table public.stripe_event_logs from anon, authenticated;
revoke all on table public.data_catalog from anon, authenticated;

create or replace function public.claim_email_queue(
    batch_size int default 20,
    campaign_filter text default null
)
returns setof public.email_queue
language plpgsql
security invoker
set search_path = public
as $$
begin
    return query
    with picked as (
        select id
        from public.email_queue
        where (
                status = 'pending'
                or (
                    status = 'processing'
                    and processing_started_at < now() - interval '15 minutes'
                )
              )
          and attempts < 5
          and (campaign_filter is null or campaign_key = campaign_filter)
        order by created_at
        for update skip locked
        limit greatest(1, least(coalesce(batch_size, 20), 500))
    )
    update public.email_queue as queue
       set status = 'processing',
           attempts = queue.attempts + 1,
           processing_started_at = now(),
           last_error = null
      from picked
     where queue.id = picked.id
    returning queue.*;
end;
$$;

revoke all on function public.claim_email_queue(int, text) from public;
grant execute on function public.claim_email_queue(int, text) to service_role;

create or replace function public.claim_stripe_event(
    event_id_input text,
    event_type_input text
)
returns boolean
language plpgsql
security invoker
set search_path = public
as $$
declare
    claimed_id uuid;
begin
    insert into public.stripe_event_logs (
        stripe_event_id,
        event_type,
        status,
        processed_at
    )
    values (
        event_id_input,
        event_type_input,
        'processing',
        now()
    )
    on conflict (stripe_event_id) do nothing
    returning id into claimed_id;

    if claimed_id is not null then
        return true;
    end if;

    update public.stripe_event_logs
       set event_type = event_type_input,
           status = 'processing',
           error = null,
           processed_at = now()
     where stripe_event_id = event_id_input
       and (
            status = 'error'
            or (status = 'processing' and processed_at < now() - interval '15 minutes')
       )
    returning id into claimed_id;

    return claimed_id is not null;
end;
$$;

revoke all on function public.claim_stripe_event(text, text) from public;
grant execute on function public.claim_stripe_event(text, text) to service_role;
