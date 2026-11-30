-- 0010 · planner_decisions becomes a private log the room writes with the user's JWT, and the
-- planner's foreign keys stay inside the tenant
-- (specs/features/planner/planner-db.md §2.2, §2.4 item 4, §2.6 item 6 · TM-04, TM-18, TM-19 · SA-06)
--
-- Until now no code wrote planner_decisions: its only policy was tenant_rows (select), and it had
-- no user_id, so anyone in the tenant could read the inputs (with mastery) of another user. The
-- table is empty in every environment, so the new columns are not null. If a row exists, the
-- migration fails on purpose: an old row has no owner (check before db push · spec §8).
--
-- The guards check only the authenticated role, like 0009. The service role (ingestion, seed,
-- tests) and migrations are not checked. A foreign key ignores RLS (issue #148), so the guards
-- look the parent row up with the caller's rights: a row RLS hides is "not ours".

-- --- planner_decisions: owner columns --------------------------------------------------------------

alter table public.planner_decisions
  add column user_id      uuid not null references auth.users(id) on delete cascade,
  add column exam_prep_id uuid not null references public.exam_preps(id) on delete cascade;

-- --- planner_decisions: owner policies, no update or delete (a log · ai-orchestration §2.5.7) ----

drop policy if exists tenant_rows on public.planner_decisions;

create policy owner_read on public.planner_decisions
  for select using (tenant_id = public.current_tenant_id() and user_id = auth.uid());

create policy owner_insert on public.planner_decisions
  for insert with check (tenant_id = public.current_tenant_id() and user_id = auth.uid());

-- --- planner_decisions: the session must be the user's, of this tenant and of this prep ---------

create or replace function public.planner_decisions_guard()
returns trigger
language plpgsql
security invoker  -- the caller's rights: owner_rows of tutor_sessions hides other users' sessions
set search_path = ''
as $$
begin
  if current_user = 'authenticated' then
    if not exists (
      select 1 from public.tutor_sessions s
      where s.id = new.session_id
        and s.tenant_id = new.tenant_id
        and s.user_id = new.user_id
        and s.exam_prep_id = new.exam_prep_id
    ) then
      raise exception 'planner_decisions.session_id is not a session of this user and exam prep'
        using errcode = '42501';
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists planner_decisions_guard on public.planner_decisions;
create trigger planner_decisions_guard
  before insert on public.planner_decisions
  for each row execute function public.planner_decisions_guard();

-- --- tutor_sessions.current_topic_id: a topic of the session's prep and tenant -------------------

create or replace function public.tutor_sessions_topic_guard()
returns trigger
language plpgsql
security invoker  -- the caller's rights: tenant_rows of topics hides other tenants' topics
set search_path = ''
as $$
begin
  if current_user = 'authenticated'
     and new.current_topic_id is not null
     and new.current_topic_id is distinct from old.current_topic_id then
    if not exists (
      select 1 from public.topics t
      where t.id = new.current_topic_id
        and t.exam_prep_id = new.exam_prep_id
        and t.tenant_id = new.tenant_id
    ) then
      raise exception 'tutor_sessions.current_topic_id is not a topic of this exam prep'
        using errcode = '42501';
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists tutor_sessions_topic_guard on public.tutor_sessions;
create trigger tutor_sessions_topic_guard
  before update of current_topic_id on public.tutor_sessions
  for each row execute function public.tutor_sessions_topic_guard();

-- --- indexes of the hot paths ------------------------------------------------------------------

-- previous_mode: the latest decision of a prep (spec §2.3 item 2)
create index if not exists planner_decisions_prep_latest
  on public.planner_decisions (exam_prep_id, user_id, created_at desc);
-- the cascade from tutor_sessions and the history of one session
create index if not exists planner_decisions_session
  on public.planner_decisions (session_id);
-- skill_counts: problems of a topic served today (spec §2.6 item 6)
create index if not exists problems_topic_created
  on public.problems (topic_id, created_at);
