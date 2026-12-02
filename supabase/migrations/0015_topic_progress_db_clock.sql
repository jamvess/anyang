-- 0015 · the times of topic_progress come from the database clock, and a practice write cannot
-- swallow a rating saved after its read (specs/features/planner/self-rating-stars.md §2.2 ·
-- PM-08 · Junior 2026-12-01, option 1+2)
--
-- is_pending compares self_rated_at with last_seen_at. Both were written by the API from its own
-- clock, and api-staging runs up to 2 instances (infra/cloudbuild.yaml): a rating and an answer a
-- few milliseconds apart could compare in the wrong order. Same class of bug as 0014 (anyang-dev
-- was 0.6-0.8 s ahead of a developer machine). One clock: the database's.
--
-- 1. self_rated_at, self_checked_at and last_seen_at take now() when a user writes them.
--    last_seen_at moves only with attempts_n (a counted attempt).
-- 2. A practice write (attempts_n changes) sends the self_rated_at it read. If a rating came in
--    after that read, the values differ and the write is refused with 40001; the room reads the
--    row again and takes its BKT step from the new rating (instead of comparing times).
--
-- Numbered after 0013-0014 of #188, which are already on anyang-dev. Only the authenticated role
-- is checked, like 0009-0011: the service role (seed, tests, ingestion) writes times as given.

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
    -- self_rated_at it read (item 2): only a rating's own row (no attempt yet) gets now().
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
        using errcode = '40001';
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

drop trigger if exists topic_progress_db_clock on public.topic_progress;
create trigger topic_progress_db_clock
  before insert or update on public.topic_progress
  for each row execute function public.topic_progress_db_clock();
