-- 0016 · the refusal of 0015 uses an error code PostgREST does not retry
-- (specs/features/planner/self-rating-stars.md §2.2 · PM-08)
--
-- 0015 refused a practice write with 40001 (serialization_failure). PostgREST retries a
-- transaction that fails with 40001, so the request looped until the client timed out instead of
-- returning the refusal (integration test_progress_db_clock.py on anyang-dev, 2026-12-01).
-- PT409 is PostgREST's own form for "this status": HTTP 409 with code PT409, never retried.
-- The function is the same as 0015 apart from the error code.

create or replace function public.topic_progress_db_clock()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if current_user <> 'authenticated' then
    return new;
  end if;

  if tg_op = 'INSERT' then
    -- An upsert runs this before its conflict check, and a practice upsert carries the
    -- self_rated_at it read: only a rating's own row (no attempt yet) gets now().
    if new.self_rated_at is not null and new.attempts_n = 0 then
      new.self_rated_at := now();
    end if;
    if new.self_checked_at is not null then new.self_checked_at := now(); end if;
    if new.last_seen_at is not null then new.last_seen_at := now(); end if;
    return new;
  end if;

  if new.attempts_n is distinct from old.attempts_n then
    -- a counted attempt, from a read of the row: a rating saved since then wins
    if new.self_rated_at is distinct from old.self_rated_at then
      raise exception 'topic_progress: rated after the read, read again'
        using errcode = 'PT409';
    end if;
    new.last_seen_at := now();
  else
    new.last_seen_at := old.last_seen_at;
    if new.self_rated_at is distinct from old.self_rated_at and new.self_rated_at is not null then
      new.self_rated_at := now();
    end if;
  end if;

  if new.self_checked_at is distinct from old.self_checked_at and new.self_checked_at is not null then
    new.self_checked_at := now();
  end if;
  return new;
end;
$$;
