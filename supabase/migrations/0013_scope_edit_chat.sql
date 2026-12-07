-- 0013 · scope edit by chat: the chat history of S13, and one transaction for every edit
-- (specs/features/scope/scope-edit-chat.md §2.4, §2.5, §5 · SM-06, SM-07, SM-08, SM-12 · SA-06)
--
-- scope_messages is owner-only, like planner_decisions (0010): the history of a prep is its
-- owner's, even inside a shared tenant. A foreign key ignores RLS (issue #148), so a guard looks
-- the prep up with the caller's rights before a row may point at it.
--
-- apply_scope_edit runs with the caller's rights (security invoker; never definer), so RLS still
-- decides every row. topics, topic_skills and scope_changes are tenant_rows, so the function
-- first checks that the prep is the caller's (exam_preps is owner_rows) and that every row it
-- touches belongs to that prep. It writes nothing on any error.

-- --- scope_messages ----------------------------------------------------------------------------

create table public.scope_messages (
  id           uuid primary key default gen_random_uuid(),
  tenant_id    uuid not null references public.tenants(id) on delete cascade,
  user_id      uuid not null references auth.users(id) on delete cascade,
  exam_prep_id uuid not null references public.exam_preps(id) on delete cascade,
  role         text not null check (role in ('user', 'tutor')),
  content      text not null,
  created_at   timestamptz not null default now()
);

create index on public.scope_messages (exam_prep_id, created_at);

alter table public.scope_messages enable row level security;

-- no update or delete: a log of what was said
create policy owner_read on public.scope_messages
  for select using (tenant_id = public.current_tenant_id() and user_id = auth.uid());

create policy owner_insert on public.scope_messages
  for insert with check (tenant_id = public.current_tenant_id() and user_id = auth.uid());

create or replace function public.scope_messages_guard()
returns trigger
language plpgsql
security invoker  -- the caller's rights: owner_rows of exam_preps hides other users' preps
set search_path = ''
as $$
begin
  if current_user = 'authenticated' then
    if not exists (
      select 1 from public.exam_preps p
      where p.id = new.exam_prep_id
        and p.tenant_id = new.tenant_id
        and p.user_id = new.user_id
    ) then
      raise exception 'scope_messages.exam_prep_id is not an exam prep of this user'
        using errcode = '42501';
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists scope_messages_guard on public.scope_messages;
create trigger scope_messages_guard
  before insert on public.scope_messages
  for each row execute function public.scope_messages_guard();

-- --- apply_scope_edit ----------------------------------------------------------------------------
-- p_topics:  the full state of every changed or new topic
--            [{id, name, order_index, importance, importance_reason, importance_source, signal_r,
--              status, origin, prereq_ids}]
-- p_skills:  [{id, excluded}]
-- p_changes: [{topic_id, op, before, after, reason, actor}]

create or replace function public.apply_scope_edit(
  p_exam_prep_id uuid,
  p_topics jsonb,
  p_skills jsonb,
  p_changes jsonb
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
  -- the prep must be the caller's: exam_preps is owner_rows, so another user's prep is not seen
  if not exists (select 1 from public.exam_preps p where p.id = p_exam_prep_id) then
    raise exception 'apply_scope_edit: not an exam prep of this user' using errcode = '42501';
  end if;

  for t in
    select * from jsonb_to_recordset(coalesce(p_topics, '[]'::jsonb)) as x(
      id uuid, name text, order_index integer, importance smallint, importance_reason text,
      importance_source text, signal_r numeric, status text, origin text, prereq_ids uuid[]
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
    else
      -- a new topic (add_topic); an id that exists but RLS hides fails on the primary key
      insert into public.topics (
        id, tenant_id, exam_prep_id, name, order_index, importance, importance_reason,
        importance_source, signal_r, status, origin, prereq_ids
      ) values (
        t.id, v_tenant, p_exam_prep_id, t.name, t.order_index, t.importance,
        t.importance_reason, t.importance_source, t.signal_r, t.status, t.origin,
        coalesce(t.prereq_ids, '{}')
      );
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

revoke execute on function public.apply_scope_edit(uuid, jsonb, jsonb, jsonb) from public, anon;
grant execute on function public.apply_scope_edit(uuid, jsonb, jsonb, jsonb) to authenticated;
