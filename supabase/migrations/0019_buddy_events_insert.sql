-- 0019 · buddy_events becomes a private log the room writes with the user's JWT
-- (specs/features/tutor/buddy-room.md §5 · TM-05 · SA-06)
--
-- Until now no code wrote buddy_events: its only policy was tenant_rows (select), so anyone in the
-- tenant could read which traps and mistakes another user was shown. The table is empty in every
-- environment. The row has no user_id: the owner is the session's user.
--
-- A foreign key ignores RLS (issue #148), so the insert check also looks up the topic and the
-- message with the caller's rights: a row RLS hides (another tenant's topic, a message of another
-- session) is "not ours". No update or delete policy: the log is append-only.

drop policy if exists tenant_rows on public.buddy_events;

create policy owner_select on public.buddy_events
  for select using (
    tenant_id = public.current_tenant_id()
    and exists (
      select 1 from public.tutor_sessions s
      where s.id = buddy_events.session_id
        and s.tenant_id = buddy_events.tenant_id
        and s.user_id = auth.uid()
    )
  );

create policy owner_insert on public.buddy_events
  for insert with check (
    tenant_id = public.current_tenant_id()
    and exists (
      select 1 from public.tutor_sessions s
      where s.id = buddy_events.session_id
        and s.tenant_id = buddy_events.tenant_id
        and s.user_id = auth.uid()
    )
    and (
      topic_id is null
      or exists (
        select 1 from public.topics t
        where t.id = buddy_events.topic_id and t.tenant_id = buddy_events.tenant_id
      )
    )
    and (
      message_id is null
      or exists (
        select 1 from public.messages m
        where m.id = buddy_events.message_id and m.session_id = buddy_events.session_id
      )
    )
  );

-- the quota and teach_back of one session (spec §2.2), and the cascade from tutor_sessions
create index if not exists buddy_events_session on public.buddy_events (session_id);
