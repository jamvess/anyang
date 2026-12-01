-- 0011 · close two gaps of 0010 found in the self-review of #183
-- (specs/features/planner/planner-db.md §2.2 item 5, §2.4 item 4 · TM-18 · SA-06)
--
-- 1. tutor_sessions_topic_guard ran only on `update of current_topic_id`. owner_rows of
--    tutor_sessions is `for all`, so a user could insert a session through PostgREST with another
--    tenant's topic in current_topic_id (a foreign key ignores RLS · issue #148), or move the
--    session to another prep and keep the old prep's topic. The guard now runs on insert and on
--    an update of current_topic_id or exam_prep_id.
-- 2. owner_insert lets a user write planner_decisions directly, and mode was free text, so a row
--    with any mode would come back from previous_mode. mode now has the check of Mode
--    (app/domain/bkt.py), like tutor_sessions.mode in 0001.

create or replace function public.tutor_sessions_topic_guard()
returns trigger
language plpgsql
security invoker  -- the caller's rights: tenant_rows of topics hides other tenants' topics
set search_path = ''
as $$
begin
  if current_user = 'authenticated' and new.current_topic_id is not null then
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
  before insert or update of current_topic_id, exam_prep_id on public.tutor_sessions
  for each row execute function public.tutor_sessions_topic_guard();

alter table public.planner_decisions
  add constraint planner_decisions_mode_check
  check (mode in ('normal', 'tight', 'triage', 'final'));
