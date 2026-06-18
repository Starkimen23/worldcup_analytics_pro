create index if not exists email_queue_user_id_idx
    on public.email_queue (user_id)
    where user_id is not null;

create index if not exists email_send_logs_queue_id_idx
    on public.email_send_logs (email_queue_id)
    where email_queue_id is not null;

create index if not exists email_send_logs_user_id_idx
    on public.email_send_logs (user_id)
    where user_id is not null;

alter function public.set_updated_at() set search_path = public, pg_temp;

revoke execute on function public.rls_auto_enable() from public, anon, authenticated;
