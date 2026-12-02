-- 0018 · rows of one scope edit keep their order (specs/features/scope/scope-edit-chat.md §2.8 item 2
-- · AC-41 · SM-08 · self-review of #188 item 3 · Junior 2026-12-02)
--
-- apply_scope_edit writes every scope_changes row of a message in one statement, so they all get
-- the same now(). GET /scope/changes ordered by created_at alone, so a `system` row could come
-- before the user's row that caused it (seen on anyang-dev once a row was updated and moved on
-- disk). seq keeps the order of p_changes, as scope_messages.seq does since 0017.
--
-- apply_scope_edit is the function of 0017 with one change: the insert of scope_changes reads
-- p_changes with ordinality and inserts in that order, so the identity follows the plan. The
-- signature, security invoker, the lock, the PT409 guard and the grants (restated at the end) stay
-- as in 0017.

alter table public.scope_changes
  add column seq bigint generated always as identity;

create index scope_changes_prep_time_seq on public.scope_changes (exam_prep_id, created_at, seq);

create or replace function public.apply_scope_edit(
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

  -- seq follows p_changes: the user's rows, then the system rows they caused (0018)
  insert into public.scope_changes (
    tenant_id, exam_prep_id, topic_id, op, before, after, reason, actor
  )
  select v_tenant, p_exam_prep_id, c.topic_id, c.op, c.before, c.after, c.reason, c.actor
  from jsonb_array_elements(coalesce(p_changes, '[]'::jsonb)) with ordinality as e(item, n)
  cross join lateral jsonb_to_record(e.item) as c(
    topic_id uuid, op text, before jsonb, after jsonb, reason text, actor text
  )
  order by e.n;
end;
$$;

-- the same grants as 0017 (create or replace keeps them; stated again so this file reads whole)
revoke execute on function public.apply_scope_edit(uuid, jsonb, jsonb, jsonb, jsonb)
  from public, anon;
grant execute on function public.apply_scope_edit(uuid, jsonb, jsonb, jsonb, jsonb) to authenticated;
