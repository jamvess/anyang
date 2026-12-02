-- 0012 · the learner's own rating of a topic (specs/features/planner/self-rating-stars.md §5 ·
-- PM-08 proposed · learning-model.md v1.9)
--
-- self_rating      1-5, "how ready I feel before the tutor room"; null = never rated.
--                  The 5 is config/learning.yaml self_rating.max_stars: the range is structure,
--                  like the mode check of planner_decisions in 0011 (spec §10 item 11), so a new
--                  max_stars needs a new migration (tests/unit/test_self_rating_config.py).
-- self_rated_at    when it was set; kept with the rating to compare self-assessment with
--                  practice later. Both null or both set.
-- self_checked_at  when the check problem of a high rating was answered right (spec §2.6);
--                  a new rating clears it.
--
-- The rating does not touch mastery, level, d_max or attempts_n (spec §2.2). owner_rows of
-- topic_progress (0001) already limits every row to its tenant and user (SA-06).

alter table public.topic_progress
  add column self_rating smallint check (self_rating between 1 and 5),
  add column self_rated_at timestamptz,
  add column self_checked_at timestamptz,
  add constraint topic_progress_self_rating_with_time
    check ((self_rating is null) = (self_rated_at is null));
