-- 0017 · scope edit that lost a race, and the clock of scope_messages
-- (specs/features/scope/scope-edit-chat.md §2.4, §2.5a · review of #188 (b), (c), (e) ·
--  SM-06, SM-07 · SA-06)
--
-- The room reads the topics, then waits seconds for A8, then writes the full state of every topic
-- (0013). Meanwhile another message of the same user, or ingestion rebuilding the topics, may have
-- changed them: the write overwrote that change (b), and a topic deleted by ingestion came back
-- through the insert branch meant for add_topic (c).
--
-- apply_scope_edit now:
-- 1. locks the prep row (for update), so two edits of one prep write one after the other;
-- 2. when p_expected is given (the state the plan was made from), refuses unless the prep's topics
--    and skills are exactly that state;
-- 3. inserts only topics marked is_new (add_topic), whether p_expected is given or not.
-- A refusal is PT409: PostgREST answers 409 and does not retry it (40001 looped · 0016).
-- p_expected defaults to null so the old callers keep working; it is a guard against concurrent
-- writes, not access control (ownership is checked as in 0013). Making it required is a follow-up
-- (spec §9).
--
-- scope_messages.created_at now comes from the database clock (as 0014, 0015), and seq keeps the
-- order of the rows of one insert, which all get the same now().

-- --- scope_messages: database clock + seq -------------------------------------------------------

alter table public.scope_messages
  add column seq bigint generated always as identity;

drop index if exists public.scope_messages_exam_prep_id_created_at_idx;
create index scope_messages_prep_time_seq on public.scope_messages (exam_prep_id, created_at, seq);

create or replace function public.scope_messages_db_clock()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  -- only the user's writes: the service role (seeds, repairs) keeps the time it sends
  if current_user = 'authenticated' then
    new.created_at := now();
  end if;
  return new;
end;
$$;

drop trigger if exists scope_messages_db_clock on public.scope_messages;
create trigger scope_messages_db_clock
  before insert on public.scope_messages
  for each row execute function public.scope_messages_db_clock();

-- --- apply_scope_edit ----------------------------------------------------------------------------
-- p_topics:   as 0013, plus is_new (true only for add_topic)
-- p_skills:   [{id, excluded}]
-- p_changes:  [{topic_id, op, before, after, reason, actor}]
-- p_expected: {topics: [{id, name, order_index, importance, importance_reason, importance_source,
--              status, prereq_ids}], skills: [{id, excluded}]} or null

drop function if exists public.apply_scope_edit(uuid, jsonb, jsonb, jsonb);

create function public.apply_scope_edit(
  p_exam_prep_id uuid,
  p_topics jsonb,
  p_skills jsonb,
  p_changes jsonb,
  p_expected jsonb default null
)
returns void
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_tenant uuid := public.current_tenant_id();
  t record;
  s record;
begin
  -- the prep must be the caller's (exam_preps is owner_rows); the lock orders edits of one prep
  perform 1 from public.exam_preps p where p.id = p_exam_prep_id for update;
  if not found then
    raise exception 'apply_scope_edit: not an exam prep of this user' using errcode = '42501';
  end if;

  if p_expected is not null then
    if exists (
      select 1
      from (
        select * from jsonb_to_recordset(coalesce(p_expected -> 'topics', '[]'::jsonb)) as x(
          id uuid, name text, order_index integer, importance smallint, importance_reason text,
          importance_source text, status text, prereq_ids uuid[]
        )
      ) e
      full join (
        select * from public.topics tp where tp.exam_prep_id = p_exam_prep_id
      ) d on d.id = e.id
      where e.id is null
         or d.id is null
         or (d.name, d.order_index, d.importance, d.importance_reason, d.importance_source,
             d.status, d.prereq_ids)
            is distinct from
            (e.name, e.order_index, e.importance, e.importance_reason, e.importance_source,
             e.status, coalesce(e.prereq_ids, '{}'))
    ) then
      raise exception 'apply_scope_edit: the topics changed since they were read'
        using errcode = 'PT409';
    end if;

    if exists (
      select 1
      from (
        select * from jsonb_to_recordset(coalesce(p_expected -> 'skills', '[]'::jsonb))
          as x(id uuid, excluded boolean)
      ) e
      full join (
        select sk.id, sk.excluded
        from public.topic_skills sk
        join public.topics tp on tp.id = sk.topic_id
        where tp.exam_prep_id = p_exam_prep_id
      ) d on d.id = e.id
      where e.id is null or d.id is null or d.excluded is distinct from e.excluded
    ) then
      raise exception 'apply_scope_edit: the skills changed since they were read'
        using errcode = 'PT409';
    end if;
  end if;

  for t in
    select * from jsonb_to_recordset(coalesce(p_topics, '[]'::jsonb)) as x(
      id uuid, name text, order_index integer, importance smallint, importance_reason text,
      importance_source text, signal_r numeric, status text, origin text, prereq_ids uuid[],
      is_new boolean
    )
  loop
    if exists (select 1 from public.topics tp where tp.id = t.id) then
      update public.topics tp
      set name = t.name,
          order_index = t.order_index,
          importance = t.importance,
          importance_reason = t.importance_reason,
          importance_source = t.importance_source,
          signal_r = t.signal_r,
          status = t.status,
          prereq_ids = coalesce(t.prereq_ids, '{}')
      where tp.id = t.id and tp.exam_prep_id = p_exam_prep_id;
      if not found then
        raise exception 'apply_scope_edit: topic % is not in this exam prep', t.id
          using errcode = '42501';
      end if;
    elsif coalesce(t.is_new, false) then
      -- add_topic; an id that exists but RLS hides fails on the primary key
      insert into public.topics (
        id, tenant_id, exam_prep_id, name, order_index, importance, importance_reason,
        importance_source, signal_r, status, origin, prereq_ids
      ) values (
        t.id, v_tenant, p_exam_prep_id, t.name, t.order_index, t.importance,
        t.importance_reason, t.importance_source, t.signal_r, t.status, t.origin,
        coalesce(t.prereq_ids, '{}')
      );
    else
      -- gone since it was read (ingestion rebuilt the topics), or never visible: never re-insert
      raise exception 'apply_scope_edit: topic % no longer exists', t.id
        using errcode = 'PT409';
    end if;
  end loop;

  for s in
    select * from jsonb_to_recordset(coalesce(p_skills, '[]'::jsonb)) as x(id uuid, excluded boolean)
  loop
    update public.topic_skills sk
    set excluded = s.excluded
    where sk.id = s.id
      and exists (
        select 1 from public.topics tp
        where tp.id = sk.topic_id and tp.exam_prep_id = p_exam_prep_id
      );
    if not found then
      raise exception 'apply_scope_edit: skill % is not in this exam prep', s.id
        using errcode = '42501';
    end if;
  end loop;

  if exists (
    select 1
    from jsonb_to_recordset(coalesce(p_changes, '[]'::jsonb)) as c(topic_id uuid)
    where c.topic_id is not null
      and not exists (
        select 1 from public.topics tp
        where tp.id = c.topic_id and tp.exam_prep_id = p_exam_prep_id
      )
  ) then
    raise exception 'apply_scope_edit: a change names a topic outside this exam prep'
      using errcode = '42501';
  end if;

  insert into public.scope_changes (
    tenant_id, exam_prep_id, topic_id, op, before, after, reason, actor
  )
  select v_tenant, p_exam_prep_id, c.topic_id, c.op, c.before, c.after, c.reason, c.actor
  from jsonb_to_recordset(coalesce(p_changes, '[]'::jsonb)) as c(
    topic_id uuid, op text, before jsonb, after jsonb, reason text, actor text
  );
end;
$$;

revoke execute on function public.apply_scope_edit(uuid, jsonb, jsonb, jsonb, jsonb)
  from public, anon;
grant execute on function public.apply_scope_edit(uuid, jsonb, jsonb, jsonb, jsonb) to authenticated;
