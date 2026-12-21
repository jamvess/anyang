-- 0019 · past exams have no weight (specs/features/scope/compute-importance.md §10 item 12 ·
-- ingestion.md §5 · SM-03 · Jam 2026-12-08)
--
-- Every past exam counts the same in the stars formula: r = exams the topic is seen in ÷ all past
-- exams. classify_material/v2 no longer returns other_instructor, so nothing writes this column and
-- nothing reads it (app/domain/stars.py, app/db/ingestion.py, app/db/scope_edit.py). No view,
-- function or policy refers to it (only 0001 created it).

alter table public.materials
  drop column relevance_weight;
