# Feature: DB ของ planner · `planner_decisions` + stage ของ session และหัวข้อ

| | |
|---|---|
| Area | planner |
| Requirements | TM-18 (mode + บอกผู้ใช้เมื่อ mode เปลี่ยน → ต้องรู้ mode ครั้งก่อน) · TM-04 (ติวทีละหัวข้อตามลำดับ → เก็บ stage ของ session และหัวข้อ) · TM-19 (นับโจทย์ต่อ skill ต่อวันให้ Park) · SA-06 |
| Owner | Junior |
| Reviewer | Junior · Jam (รูปร่าง repository ที่ห้องติวเรียก) |
| Status | approved (Junior 2026-11-30 · §10 ตัดสินแล้ว) |
| Related system spec | ai-orchestration.md §2.5.7 (`planner_decisions`), §2.5.2 (บอกเมื่อ mode เปลี่ยน), §2.2.4 (Park) · `specs/features/planner/planner.md` §2, AC-4, §11 · `specs/features/tutor/stage-machine.md` §2.1, §3, §5, §11 · `data-model.md` (Logs) · `0001_init.sql` `planner_decisions`, `tutor_sessions`, `topic_progress`, `attempts`, policy `tenant_rows` / `owner_rows` · `0009_materials_path_guard.sql` + issue #148 (FK ข้าม tenant) · `app/db/room.py`, `app/db/room_problems.py` (รูปแบบ repository ผ่าน JWT ผู้ใช้) · `app/domain/exam_prep.py` `bangkok_today` |

## 1. Context

Jam ทำ domain ของ planner (`app/domain/planner.py` · #166) และ stage machine (`app/domain/stage_machine.py` · #168) เสร็จแล้ว ทั้งคู่เป็น pure function ที่ "ผู้เรียกอ่านข้อมูลและเก็บผล" · ก่อนต่อเข้าห้องติว (PR ถัดไปของ Jam) ต้องมีที่เก็บและอ่าน: `previous_mode` ของ `plan()` (planner.md AC-4), บันทึกทุกการตัดสินใจลง `planner_decisions` (ai-orchestration §2.5.7: debug + ตอบว่า "ทำไมเลือกแบบนี้"), stage / `fail_streak` / Park ของหัวข้อ และ stage ของ session, และ `problems_today` ต่อ skill ของ `SkillState` · feature นี้ทำ repository `app/db/planner.py` ที่ห้องติวเรียกผ่าน JWT ของผู้ใช้ และ migration `0010` ที่ทำให้เขียน `planner_decisions` ผ่าน RLS ได้อย่างปลอดภัย · ไม่ต่อเข้าห้องติวและไม่เปลี่ยน endpoint

**สำรวจ (30 พ.ย.):** ตาราง `planner_decisions` มีตั้งแต่ `0001` แต่ (1) policy เป็น `tenant_rows` **select อย่างเดียว** (2) **ไม่มี `user_id`** จึงให้ผู้ใช้อื่นใน tenant เดียวกัน (เช่น เพื่อนในโรงเรียนเดียวกัน) อ่าน `inputs` ที่มี mastery ของเราได้ (3) **ไม่มี `exam_prep_id`** จึงหา "decision ล่าสุดของ prep" ต้อง join ผ่าน `tutor_sessions` · ยังไม่มี code ไหนเขียนตารางนี้ (`grep` ใน `apps/api` ไม่เจอ) · คอลัมน์ stage ของ `tutor_sessions` และ `topic_progress` มีครบแล้ว

## 2. Behavior

### 2.1 เขียนด้วย JWT ของผู้ใช้ (Junior 2026-11-30)

1. repository ทุกตัวใน feature นี้ใช้ `get_user_db(auth)` เหมือน `SupabaseRoomRepository` · **ไม่ใช้ service role** เพราะ planner ทำงานใน request ของห้องติวที่มี token อยู่แล้ว และให้ RLS กันการเขียนข้าม tenant (บทเรียนจาก `storage_path` · #140 / `0009`) · service role ใช้เฉพาะงานเบื้องหลัง (ingestion, `ai_calls`)
2. ไม่มี token → `get_planner_repository` คืน `None` (ห้องติวใช้ทาง stub เดิม · เหมือน `get_room_repository`)
3. error ใดๆ ของ DB (network, รูปแถวผิด, trigger ปฏิเสธ) → `DbUnavailableError` ผ่าน `unavailable()` (`app/db/errors.py`) · ไม่มี 500 เปล่า

### 2.2 `planner_decisions` (migration `0010`)

1. เพิ่มคอลัมน์ `user_id uuid not null references auth.users(id) on delete cascade` และ `exam_prep_id uuid not null references public.exam_preps(id) on delete cascade` · ตารางว่างทุก environment (ไม่มี code เขียน) จึงใส่ `not null` ได้ · ถ้ามีแถวอยู่ migration จะล้ม ซึ่งถูกต้องเพราะแถวเก่าไม่มีเจ้าของ (ตรวจก่อน `db push` · §8)
2. ลบ policy `tenant_rows` เดิม · เพิ่ม policy แบบ owner (เหมือน `tutor_sessions`): `owner_read` **select** using `tenant_id = current_tenant_id() and user_id = auth.uid()` · `owner_insert` **insert** with check เงื่อนไขเดียวกัน · **ไม่มี update / delete policy**: เป็น log ที่เขียนแล้วไม่แก้ (ai-orchestration §2.5.7 · debug ย้อนหลัง) · ลบได้ทางเดียวคือ cascade จาก session / prep / user
3. **กัน FK ข้าม tenant (#148):** trigger `planner_decisions_guard` `before insert` ตรวจเฉพาะ role `authenticated` (แบบ `0009` · `security invoker` · `search_path = ''`): ต้องมี `tutor_sessions` แถวที่ `id = new.session_id` และ `tenant_id = new.tenant_id` และ `user_id = new.user_id` และ `exam_prep_id = new.exam_prep_id` · ไม่มี → `raise ... errcode '42501'` · เพราะ RLS ของ `tutor_sessions` (`owner_rows`) ซ่อน session ของคนอื่น การ "ไม่เห็น" จึงเท่ากับ "ไม่ใช่ของเรา" · ตรวจ `exam_prep_id` ด้วยเพื่อให้ `previous_mode` ของ prep หนึ่งไม่ปนกับอีก prep
4. index: `planner_decisions (exam_prep_id, user_id, created_at desc)` สำหรับ `previous_mode` (§2.3) · `planner_decisions (session_id)` สำหรับ FK cascade และการดูย้อนหลังต่อ session
5. `mode` มี check ค่าของ `Mode` เหมือน `tutor_sessions.mode` (`0011` · self-review #183): `owner_insert` ให้ผู้ใช้ insert ตรงได้ และ `previous_mode` คืนค่า `mode` ของแถวโดยตรง

### 2.3 บันทึกและอ่าน decision

1. `record_decision(session_id, exam_prep_id, decision, inputs)` insert 1 แถว: `tenant_id`, `user_id` จาก `AuthContext` · `mode = decision.mode` · `reason_code = decision.reason_code` · `decision` jsonb = ทุก field ของ `PlannerDecision` (`mode`, `mode_changed`, `need_minutes`, `available_minutes`, `ratio`, `topic_id`, `reason_code`, `reason_topic_id`) · `inputs` jsonb = `{topics: [PlanTopic…], facts: PlanFacts, previous_mode}` · UUID เป็น string · `ratio` null ได้ · float เก็บตามค่า (ไม่ปัด) · ห้องติวเรียกทุกครั้งที่เรียก `plan()` (Jam ตัดสินจังหวะ · §9)
2. `previous_mode(exam_prep_id) -> Mode | None` = `mode` ของแถว**ล่าสุด**ของ prep นี้ของผู้ใช้ (เรียง `created_at desc`, `id desc` เมื่อเวลาเท่ากัน) · ไม่มีแถว → `None` · ข้าม session ได้ (mode ของ session ก่อนหน้าคือ "mode ที่บอกผู้ใช้ไปครั้งก่อน" · planner.md §2 ข้อ 6) · **ไม่มีคอลัมน์แยก** (Junior 2026-11-30)
3. ห้องติวต้องเรียก `previous_mode` **ก่อน** `record_decision` ของรอบนี้ (ไม่งั้นได้ mode ของตัวเอง) · เขียนไว้ใน docstring และ §9 handoff
4. `latest_decision(exam_prep_id, session_id=None) -> LatestDecision(mode, topic_id) | None` = แถวเดียวกับข้อ 2 พร้อม `decision.topic_id` (null เมื่อ `no_topic`) · ให้ `session_id` → แถวล่าสุดของ session นั้นเท่านั้น (mode ของ session กลางห้อง) · `previous_mode` อ่านผ่านเมธอดนี้ (ไม่กรอง session) · ห้องติวใช้เป็นหัวข้อค้างและ mode ของ session (`specs/features/planner/planner-room.md` §2.1 · เพิ่ม 2026-12-21 · Junior ดูย้อนหลัง)

### 2.4 stage ของ session

1. `save_session_stage(session_id, stage, mode, current_topic_id) -> bool` update `tutor_sessions` ของ session ที่ยังไม่จบ (`ended_at is null`) · คืน `True` เมื่อ update 1 แถว · session จบแล้ว / ไม่ใช่ของเรา / ไม่มี → `False` ไม่ error (เหมือน `end_session`)
2. **`mode` เป็นข้อมูลอย่างเดียว** (Junior 2026-11-30 · §10 ข้อ 1): บอกว่า session นี้ติวใน mode ไหน ไม่มี code ไหนอ่าน `tutor_sessions.mode` เพื่อตัดสินอะไร · การตัดสินทุกอย่าง (`previous_mode` · `mode_changed`) อ่านจากแถวล่าสุดของ `planner_decisions` (§2.3 ข้อ 2) เท่านั้น
3. `stage` รับค่าของ `Stage` ใน `stage_machine.py` (`probe`, `verify`, `practice`, `done`, `park`) หรือ `None` · `mode` รับ `Mode` หรือ `None` · ค่านอก check ของ `0001` → DB ปฏิเสธ → `DbUnavailableError`
4. **กัน FK ข้าม tenant ของ `current_topic_id` (#148):** คอลัมน์นี้เพิ่งมี code เขียนเป็นครั้งแรกใน feature นี้ จึงเพิ่ม trigger `tutor_sessions_topic_guard` `before update of current_topic_id` (role `authenticated` · แบบ `0009`): ค่าใหม่ไม่ null ต้องเป็น `topics` ที่ `exam_prep_id = new.exam_prep_id` และ `tenant_id = new.tenant_id` · ไม่ใช่ → `42501` · ตรวจทั้ง **insert** และ update ของ `current_topic_id` หรือ `exam_prep_id` (`0011` · self-review #183: `owner_rows` ของ `tutor_sessions` เป็น `for all` จึง insert ตรงผ่าน PostgREST พร้อม `current_topic_id` ของ tenant อื่นได้ และย้าย session ไป prep อื่นโดยหัวข้อเดิมค้างได้) · FK อื่นของ `tutor_sessions` (`exam_prep_id`, `scope_version_id`) อยู่ใน #148

### 2.5 stage ของหัวข้อ

1. `topic_stage(topic_id) -> TopicStageFacts | None` อ่าน `topic_progress` ของผู้ใช้: `stage`, `fail_streak`, `skill_coverage` (`{skill_id: independent_correct}`), `parked_reason`, `parked_at` · ไม่มีแถว → `None` (หัวข้อใหม่ · stage machine เริ่ม probe)
2. `save_topic_stage(exam_prep_id, topic_id, stage, fail_streak, park_reason)` เขียน `topic_progress` ของ `(user_id, topic_id)` · **update ก่อน** · ไม่มีแถว → insert แถวใหม่ที่ `mastery = bkt.p_init` (`config/learning.yaml` · `mastery` เป็น `not null` ไม่มี default และ comment ใน `0001` บอกว่า app ตั้งจาก `bkt.p_init`) · ห้าม upsert ทั้งแถวเพราะจะทับ `mastery` เดิม (เพิ่มตอน `/spec-to-tests` 30 พ.ย.) · เขียนแค่ `stage`, `fail_streak` และถ้า `park_reason` ไม่ null: `parked_reason = park_reason`, `parked_at = now()` · ไม่แตะ `mastery`, `level`, `skill_coverage` (BKT เขียนแยกตาม `topic-progress-db.md`)
3. **ออกจาก Park** (Junior 2026-11-30 · §10 ข้อ 2 (ก)): `park_reason` null และ `stage` ไม่ใช่ `park` → เขียน `parked_reason = null`, `parked_at = null` ด้วย · ประวัติว่าเคย Park อยู่ใน `planner_decisions` และ log ของห้องติว · `stage = park` กับ `park_reason` null → ไม่แตะ `parked_*` (Park ต่อจากเดิม)

### 2.6 `problems_today` ต่อ skill

1. `skill_counts(topic_id, now) -> dict[UUID, int]` = ต่อ `skill_id`: จำนวนแถว **`problems`** ของหัวข้อนี้ ที่ `created_at >= เที่ยงคืนกรุงเทพของ now` และอยู่ใน **session ของผู้ใช้เอง** (`problems.session_id → tutor_sessions` ที่ `user_id = auth.uid()`) · `skill_id` null ไม่นับ · skill ที่ไม่มีวันนี้ไม่อยู่ใน dict (ผู้เรียกใช้ 0)
2. **นับโจทย์ที่ให้ไป ไม่ใช่คำตอบ** (Junior 2026-11-30 · §10 ข้อ 3): โจทย์ที่ผู้ใช้ข้ามหรือไม่ตอบก็นับ ไม่งั้นผู้ใช้ที่ข้ามจะได้ skill เดิมซ้ำไม่จบ (Park `too_many_today` ไม่ทำงาน) · 1 แถว `problems` = 1 โจทย์ จึงตอบหลายครั้ง (hint ladder) ก็นับ 1 · ห้องที่เปิดใหม่แล้วแสดงโจทย์ค้างของ session ก่อน (`session_problem`) ไม่สร้างแถวใหม่ จึงไม่นับซ้ำ
3. **ทำไมต้องผ่าน `tutor_sessions`:** `problems` ไม่มี `user_id` และ RLS เป็น `tenant_rows` (เห็นโจทย์ของทุกคนใน tenant) · query ใช้ embedded inner join ของ PostgREST (`tutor_sessions!inner(user_id)`) ซึ่ง RLS `owner_rows` ของ `tutor_sessions` ซ่อน session ของคนอื่น และกรอง `tutor_sessions.user_id = user_id` ของ `AuthContext` ซ้ำอีกชั้น (ไม่พึ่ง RLS อย่างเดียว)
4. "วันนี้" = วันปฏิทิน Asia/Bangkok (`bangkok_today` · `app/domain/exam_prep.py` · api.md: ไม่มี DST) · เที่ยงคืนกรุงเทพ = `00:00:00+07:00` ของ `bangkok_today(now)`
5. `independent_correct` ของ `SkillState` อ่านจาก `topic_progress.skill_coverage` (§2.5 ข้อ 1) ไม่นับใหม่
6. index: `problems (topic_id, created_at)` ใหม่ (§5) · ตอนนี้มีแค่ `(session_id)` และ `(session_id, created_at desc) where ended_at is null` ซึ่งไม่ช่วย query ต่อหัวข้อข้ามหลาย session

### 2.7 session หลัง Park (เพิ่ม 2026-12-24 · `tutor/park-return.md` §2.2 ข้อ 2 · Jam ช่วง solo)

1. `session_starts(exam_prep_id, since) -> list[datetime]` = `started_at` ของ `tutor_sessions` ของ prep นี้ของผู้ใช้ที่ `started_at > since` (มากกว่าอย่างเดียว) เรียงตามเวลา · RLS `owner_rows` และกรอง `user_id` ซ้ำแบบ `skill_counts`
2. `parked_reason` มีค่าใหม่ `prerequisite` (stage machine · park-return §2.1) · คอลัมน์เป็น text ไม่มี check จึงไม่ต้องมี migration

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input `record_decision` | `session_id: UUID`, `exam_prep_id: UUID`, `decision: PlannerDecision`, `inputs: PlannerInputs(topics: tuple[PlanTopic, ...], facts: PlanFacts, previous_mode: Mode \| None)` | decision `tight` · `next_in_order` · topic T1 · ratio 1.05 |
| Output `previous_mode` | `Mode \| None` | `"tight"` |
| Input `save_session_stage` | `session_id`, `stage: Stage \| None`, `mode: Mode \| None`, `current_topic_id: UUID \| None` | `practice`, `tight`, T1 |
| Output `topic_stage` | `TopicStageFacts(stage, fail_streak, skill_coverage: dict[UUID, int], parked_reason, parked_at) \| None` | `verify`, 1, `{S1: 2}`, null, null |
| Input `save_topic_stage` | `exam_prep_id`, `topic_id`, `stage: Stage`, `fail_streak: int`, `park_reason: ParkReason \| None` | `park`, 0, `too_many_today` |
| Output `skill_counts` | `dict[UUID, int]` | `{S1: 3, S2: 1}` |

## 4. Acceptance criteria

ทุกข้อไม่ใช้ AI · unit ใช้ fake client · integration บน Supabase (`anyang-dev`) ด้วย JWT ของผู้ใช้ทดสอบ

- **AC-1 (TM18)** Given ผู้ใช้ A มี session S ของ prep P When `record_decision(S, P, decision, inputs)` Then มี 1 แถวใน `planner_decisions` ที่ `tenant_id`, `user_id` ของ A · `mode`, `reason_code` ตรงกับ decision · `decision` jsonb มีครบ 8 field (`ratio` null เมื่อ decision.ratio เป็น None · UUID เป็น string) · `inputs` มี `topics`, `facts`, `previous_mode`
- **AC-2 (TM18)** Given A ยังไม่มีแถวของ P When `previous_mode(P)` Then `None`
- **AC-3 (TM18)** Given A บันทึก `normal` แล้ว `tight` ใน session S1 แล้ว `triage` ใน S2 ของ P When `previous_mode(P)` Then `"triage"` · Given มีแถวของ prep P2 ที่ใหม่กว่าเป็น `final` Then `previous_mode(P)` ยัง `"triage"`
- **AC-4 (TM18)** Given 2 แถวของ P ที่ `created_at` เท่ากัน When `previous_mode(P)` Then ได้ของแถวที่ `id` มากกว่า (ผลคงที่ทุกครั้ง)
- **AC-5 (SA-06)** Given A และ B คนละ tenant · B มี session SB When A insert `planner_decisions` ตรงผ่าน PostgREST ด้วย `session_id = SB` (`tenant_id`, `user_id` ของ A) Then ถูกปฏิเสธ (42501) · และเมื่อ A ใส่ `tenant_id` ของ B → RLS ปฏิเสธ
- **AC-6 (SA-06)** Given C อยู่ tenant เดียวกับ A แต่เป็นคนละ user When C insert ด้วย `session_id` ของ A (`user_id` ของ C) Then ปฏิเสธ · When C `select` `planner_decisions` Then ไม่เห็นแถวของ A (0 แถว)
- **AC-7 (TM18)** Given session S ของ prep P When insert ด้วย `exam_prep_id` = prep P2 อีกอันของ A Then ปฏิเสธ (42501)
- **AC-8 (SA-06)** Given แถวของ A When A `update` หรือ `delete` ผ่าน PostgREST Then 0 แถวถูกแก้ / ลบ (ไม่มี policy)
- **AC-tenant (SA-06)** `test_rls_isolation.py`: B `select planner_decisions` ไม่เห็นแถวของ A
- **AC-9 (TM04)** Given session S ที่ยังไม่จบ When `save_session_stage(S, "practice", "tight", T1)` Then `True` และ `tutor_sessions` ของ S มี `stage = practice`, `mode = tight`, `current_topic_id = T1` · `stage = None`, `current_topic_id = None` → เขียน null
- **AC-10 (TM04)** Given S จบแล้ว (`ended_at` ไม่ null) / S ของคนอื่น / id ที่ไม่มี When `save_session_stage` Then `False` และไม่มีแถวเปลี่ยน
- **AC-11 (SA-06)** Given topic TB ของ prep ของ B (คนละ tenant) หรือ topic T2 ของ prep อื่นของ A When `save_session_stage(S, …, current_topic_id = TB หรือ T2)` Then `DbUnavailableError` (trigger 42501) และ S ไม่เปลี่ยน
- **AC-12 (TM04)** Given ไม่มีแถว `topic_progress` ของ T1 When `topic_stage(T1)` Then `None` · When `save_topic_stage(P, T1, "probe", 0, None)` แล้ว `topic_stage(T1)` Then `stage = probe`, `fail_streak = 0`, `parked_reason` null · แถวใหม่มี `mastery = bkt.p_init` จาก config, `level = not_started`
- **AC-13 (TM19)** Given T1 มี `mastery = 0.6`, `level = weak`, `skill_coverage = {S1: 2}` When `save_topic_stage(P, T1, "park", 0, "too_many_today")` Then `stage = park`, `parked_reason = too_many_today`, `parked_at` ไม่ null · `mastery`, `level`, `skill_coverage` ไม่เปลี่ยน
- **AC-13b (TM19)** Given T1 Park อยู่ (`parked_reason = fail_streak`) When `save_topic_stage(P, T1, "probe", 0, None)` Then `stage = probe`, `parked_reason` null, `parked_at` null · When `save_topic_stage(P, T1, "park", 0, None)` (ยัง Park) Then `parked_reason`, `parked_at` เดิม
- **AC-9b (TM18)** `tutor_sessions.mode` ไม่ถูกอ่านตอนตัดสิน: Given `tutor_sessions.mode` ของ session ล่าสุด = `final` แต่แถวล่าสุดของ `planner_decisions` = `tight` When `previous_mode(P)` Then `"tight"`
- **AC-14 (TM19)** Given วันนี้ใน session ของ A หัวข้อ T1 มีโจทย์ X (skill S1 · ตอบ 2 ครั้ง), Y (S1 · **ไม่ได้ตอบ**), Z (S2), W (skill null) และหัวข้อ T2 มีโจทย์ V (S3) · และ session ของ A เมื่อวานมีโจทย์ U (S1) When `skill_counts(T1, now)` Then `{S1: 2, S2: 1}`
- **AC-14b (TM19)** Given โจทย์ X ของ session S1 (วันนี้) ยังค้าง และ A เปิด session S2 แล้วห้องแสดง X ต่อ (ไม่มีแถวใหม่) When `skill_counts` Then X นับ 1 ครั้ง
- **AC-boundary (TM19)** `now = 2026-12-01T10:00+07:00` · โจทย์ที่ `2026-11-30T23:59:59.999+07:00` ไม่นับ · `2026-12-01T00:00:00+07:00` นับ · `2026-12-01T00:00:00.001+07:00` นับ · (unit: เที่ยงคืนกรุงเทพที่ส่งเข้า query = `2026-11-30T17:00:00Z` เมื่อ `now = 2026-12-01T00:30+07:00` และ `2026-11-30T23:30+07:00` → `2026-11-29T17:00:00Z`)
- **AC-15 (SA-06)** Given โจทย์วันนี้ของหัวข้อเดียวกันใน session ของ C (tenant เดียวกัน คนละ user · `problems` RLS เห็นได้) และของ B (tenant อื่น) When A `skill_counts` Then ไม่นับของ C และ B
- **AC-no-token** Given ไม่มี `AuthContext` When `get_planner_repository` Then `None`
- **AC-db-down (TM18)** Given client โยน exception ทุกเมธอด Then `DbUnavailableError` · ไม่มี exception อื่นหลุด

## 5. Data changes

Migration ใหม่ `supabase/migrations/0010_planner_decisions_owner.sql` และ `0011_planner_guards_insert.sql` (self-review #183 · `0010` ขึ้น `anyang-dev` ไปแล้วจึงไม่แก้ไฟล์เดิม)

| Table | Column / index / policy | เพิ่ม / แก้ |
|---|---|---|
| `planner_decisions` | `user_id uuid not null references auth.users(id) on delete cascade` | เพิ่ม |
| `planner_decisions` | `exam_prep_id uuid not null references public.exam_preps(id) on delete cascade` | เพิ่ม |
| `planner_decisions` | policy `tenant_rows` (select · tenant) | ลบ |
| `planner_decisions` | policy `owner_read` (select) + `owner_insert` (insert) · tenant + `auth.uid()` · ไม่มี update/delete | เพิ่ม |
| `planner_decisions` | trigger `planner_decisions_guard` (before insert · `authenticated`) | เพิ่ม |
| `planner_decisions` | index `(exam_prep_id, user_id, created_at desc)` · index `(session_id)` | เพิ่ม |
| `tutor_sessions` | trigger `tutor_sessions_topic_guard` (before update of `current_topic_id` · `authenticated`) | เพิ่ม |
| `problems` | index `(topic_id, created_at)` | เพิ่ม |
| `tutor_sessions` | `0011`: trigger `tutor_sessions_topic_guard` ตรวจตอน insert + update ของ `current_topic_id`, `exam_prep_id` | แก้ |
| `planner_decisions` | `0011`: `check (mode in ('normal','tight','triage','final'))` | เพิ่ม |

## 6. API / SSE changes

ไม่มี · repository ภายใน (`app/db/planner.py`) ให้ห้องติวเรียก

## 7. AI calls

ไม่มี

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_planner_repository.py` · fake client: แปลง decision/inputs เป็น jsonb, เที่ยงคืนกรุงเทพที่ส่งเข้า query, นับต่อ skill, ล้าง `parked_*`, error → `DbUnavailableError`, ไม่มี token | unit | AC-1 (รูป jsonb), AC-boundary (unit), AC-13b, AC-14 (นับ), AC-no-token, AC-db-down |
| `tests/integration/test_planner_db.py` · Supabase ด้วย JWT ผู้ใช้ 3 คน (A, C tenant เดียวกัน · B tenant อื่น) | integration | AC-1 ถึง AC-15, AC-boundary |
| `tests/integration/test_rls_isolation.py` · เพิ่มกรณี `planner_decisions` | integration | AC-tenant |
| 🙋 ก่อน `db push`: `select count(*) from planner_decisions` บน `anyang-dev` และ `anyang-staging` = 0 | manual | §2.2 ข้อ 1 |

## 9. Out of scope

- **ต่อเข้าห้องติว (Jam · PR ถัดไป):** เรียก `previous_mode` → `plan()` → `record_decision` → `save_session_stage` ตอนเปิดห้องและเมื่อหัวข้อจบ/Park · `topic_stage` + `skill_counts` → `TopicState` → `next_step` → `save_topic_stage` หลังบันทึก attempt · ตัดสิน `user_new` · บอกผู้ใช้เมื่อ `mode_changed` (TM-18) · `level` / `mastery_eff` ตาม `previous_mode` (planner.md §11 ข้อ PR ต่อห้องติว)
- แก้ FK ข้าม tenant ของตารางอื่น (`tutor_sessions.exam_prep_id`, `scope_version_id`, `topic_progress.topic_id`, `attempts` ฯลฯ) · issue #148
- endpoint ที่แสดง "ทำไมระบบเลือกแบบนี้" ให้ผู้ใช้ (TM-02 ใช้ `reason_code` ในข้อความของห้องติวแทน)
- `user_stats.avg_minutes_per_problem` (`PlanFacts.minutes_per_problem`) · `exam_preps.daily_minutes` อ่านได้จาก repository เดิม
- `return_after_sessions` (Park กลับเข้าคิว) · เป็นกฎของ planner queue · ทำแล้วใน `tutor/park-return.md` (2026-12-24 · ใช้ `session_starts` ของ §2.7)

## 10. Open questions

ตัดสินแล้วทั้งหมด (Junior 2026-11-30):

1. ~~`tutor_sessions.mode`~~ → เขียน เป็นข้อมูลอย่างเดียว · การตัดสินอ่านจาก `planner_decisions` ล่าสุด (§2.4 ข้อ 2 · AC-9b)
2. ~~ออกจาก Park~~ → (ก) ล้าง `parked_reason`, `parked_at` · ประวัติอยู่ใน `planner_decisions` (§2.5 ข้อ 3 · AC-13b)
3. ~~`problems_today` นับอะไร~~ → นับแถว `problems` ที่ให้ไปวันนี้ใน session ของผู้ใช้เอง (`problems.session_id → tutor_sessions.user_id`) โจทย์ที่ข้ามก็นับ (§2.6 · AC-14, AC-14b) · ทำได้เพราะ `problems.session_id` เป็น `not null` ตั้งแต่ `0001` · เพิ่ม index `problems (topic_id, created_at)`
4. ~~repository แยก~~ → `app/db/planner.py` แยกจาก `room_problems.py` ของ Jam

## 11. Spec changes needed

Junior อนุมัติ 2026-11-30 · ทำใน PR นี้ · `ai-orchestration.md` เป็นของ Jam (CODEOWNERS) → Junior บอก Jam ก่อน merge

1. `specs/system/data-model.md`: ER ของ `planner_decisions` เพิ่ม `user_id`, `exam_prep_id` (+ เส้น `exam_preps ||--o{ planner_decisions`) · RLS: `planner_decisions` ย้ายจาก "log ของ tenant (select)" เป็นแบบ owner (select + insert · ไม่มี update/delete) · บอกเหตุผล (inputs มี mastery ของผู้ใช้)
2. `specs/system/ai-orchestration.md` §2.5.7 และตาราง §3.2: `planner_decisions` (session_id, **exam_prep_id, user_id**, mode, decision, reason_code, inputs) · เจ้าของอ่านแถวของตัวเอง · ห้องติวเขียนด้วย JWT ผู้ใช้ · `previous_mode` = แถวล่าสุดของ prep · `tutor_sessions.mode` เป็นข้อมูลอย่างเดียว · ไฟล์ของ Jam → Junior บอก Jam ก่อน merge
3. ไม่แก้ `config/` · ไม่มี threshold ใหม่ (วันกรุงเทพมาจาก api.md)
4. `specs/features/tutor/stage-machine.md` §11 เขียนว่านับ `problems_today` "จาก `attempts` ของวันนี้" · spec นี้นับจาก `problems` ที่ให้ไปแทน (§2.6 · §10 ข้อ 3) · Jam แก้บรรทัดนั้นตอน PR ต่อห้องติว หรือ Junior แก้ใน PR นี้ถ้า Jam ok
