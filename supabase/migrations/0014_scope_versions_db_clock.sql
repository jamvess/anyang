-- 0014 · scope_versions.confirmed_at comes from the database clock
-- (specs/features/scope/scope-edit-chat.md §2.8 · scope-db.md §2.3 · SM-08, SM-09)
--
-- Scope.status and the change log compare scope_changes.created_at (default now(), the database
-- clock) with scope_versions.confirmed_at, which the API wrote from its own clock. On 2026-12-01
-- the database clock of anyang-dev was 0.6-0.8 s ahead of a developer machine, so changes made just
-- before a confirm looked newer than it (integration test_SM08_change_log_follows_the_last_confirm).
-- Cloud Run is closer to the database, but any difference can still flip the order of an edit and a
-- confirm a few milliseconds apart. One clock for both sides: the database's.
--
-- The trigger overwrites whatever the caller sent, so the API keeps sending a value (scope-db.md
-- tests) and nothing else changes. now() is the start of the transaction, the same clock and the
-- same meaning as the default of scope_changes.created_at.

create or replace function public.scope_versions_confirmed_at()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if new.status = 'confirmed'
     and (tg_op = 'INSERT' or old.status is distinct from 'confirmed') then
    new.confirmed_at := now();
  elsif tg_op = 'UPDATE' then
    new.confirmed_at := old.confirmed_at;  -- the time of a confirm is never rewritten
  end if;
  return new;
end;
$$;

drop trigger if exists scope_versions_confirmed_at on public.scope_versions;
create trigger scope_versions_confirmed_at
  before insert or update on public.scope_versions
  for each row execute function public.scope_versions_confirmed_at();
