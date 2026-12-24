# Feature: stage machine ในห้องติว (Probe → Teach → Verify → Practice → Done · Park)

| | |
|---|---|
| Area | tutor |
| Requirements | TM-03 (probe ก่อนสอน) · TM-04 (สลับ explain กับ practice ทีละหัวข้อ) · AM-08 (Verify ด้วยโจทย์แบบเดียวกัน) · AM-09 (มุมใหม่ · ดู §10 ข้อ 3) · TM-16 (ผ่านตาม skill) · SM-12 (skills ของหัวข้อ) · TM-19 (เข้า Park เท่านั้น) |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (`app/db/room_problems.py` เป็นของ Junior) |
| Status | approved 2026-12-22 (Jam · §10 ทุกข้อตามข้อเสนอ) · implemented 2026-12-22 |
| Related system spec | ai-orchestration.md §2.2.3–2.2.4, §2.2.10, §2.5.4 · learning-model.md §4, §7 · `tutor/stage-machine.md` (pure function `next_step` · #168) · `planner/planner-db.md` §2.4–2.6 (`save_session_stage`, `topic_stage`, `save_topic_stage`, `skill_counts`) · `planner/planner-room.md` §2.2–2.3 · `planner/review-due.md` · `tutor/room-problems-db.md` §2.3 · `tutor/room-answers-db.md` §2.2 · `planner/topic-progress-db.md` §2 · `config/learning.yaml` → `stages.*`, `park.*`, `done.*` |

## 1. Context

`next_step()` ใน `app/domain/stage_machine.py` เสร็จตั้งแต่ #168 แต่ยังไม่มีใครเรียก ห้องติวบน DB ตอนนี้ให้โจทย์ของหัวข้อที่ planner เลือก ด้วยความยาก = ระดับเป้าของหัวข้อ (`session_target`) ให้ `generate_problem` เลือก skill เอง และตอบผิดครั้งเดียวก็เฉลยแล้วไปข้อต่อ (ไม่มี hint ladder นอกเดโม่) จึงยังไม่มี Probe ก่อนสอน, ไม่ Verify ด้วยโจทย์ skill เดิม, ไม่ไล่ skill และ `topic_progress.skill_coverage` ไม่เคยถูกเขียน (`topic_level` ถือว่าทุก skill ครอบคลุมแล้ว · TM-16 ยังไม่ทำงานจริง) · feature นี้ต่อ stage machine เข้าห้องติวบน DB ทั้งตอนเปิดห้องและหลังตอบจบข้อ · เดโม่ในเครื่อง (`demo_room.py`) ไม่เปลี่ยน

## 2. Behavior

ทุกค่าอ่านจาก `LearningConfig` · ไม่มีตัวเลขในโค้ด · ใช้เฉพาะทางที่มี token (DB)

### 2.1 สถานะของหัวข้อ (input ของ `next_step` · stage-machine §2.1)

ต่อหัวข้อ T อ่านด้วย JWT ของผู้ใช้:

1. `stage`, `fail_streak`, `skill_coverage` จาก `topic_stage(T)` (planner-db §2.5 · ไม่มีแถว → `stage` null, `fail_streak` 0, coverage ว่าง)
2. `skills` = `list_skills(T)` (ไม่ `excluded` · เรียงตามที่อ่านอยู่แล้ว = `name`) **เพิ่ม `exam_freq`** ต่อ skill (§5 · ไฟล์ของ Junior) · `independent_correct` = `skill_coverage[skill]` (ไม่มี → 0) · `problems_today` = `skill_counts(T, now)[skill]` (ไม่มี → 0 · planner-db §2.6 · นับโจทย์ที่ให้ไปแล้ววันนี้ รวมข้อที่เพิ่งตอบ)
3. `level` = ระดับหลัง BKT ของ attempt นี้ใน mode ของ session (`topic_level` · planner-room §2.5) · ตอน Start = ระดับจากแถวที่อ่าน
4. `stars` = `importance` ของหัวข้อ · `mode` = mode ของ session (planner-room §2.5)
5. `current_skill_id`, `difficulty`: ตอน Answer = ของโจทย์ที่เพิ่งตอบ · ตอน Start = ของโจทย์ล่าสุดของหัวข้อใน prep (`recent_problems(prep, T, 1)` · ไม่มี → null ทั้งคู่)

### 2.2 skill coverage และระดับ (TM-16 · SM-12)

1. **เขียน:** คำตอบที่นับใน BKT ที่ `correct` และ `independent` ของโจทย์ที่มี `skill_id` → `skill_coverage[skill_id] + 1` ในการเขียน `topic_progress` ครั้งเดียวกับ BKT (topic-progress-db §2 · ตัวป้องกัน self-rating `0015` เดิม: อ่านใหม่แล้วคำนวณใหม่ 1 ครั้ง) · โจทย์ที่ `skill_id` null ไม่เพิ่ม
2. **ระดับ:** `topic_level` ใช้ coverage จริงแทน "ครอบคลุมเสมอ": `skills_covered` = ทุก skill ที่ต้องครอบคลุม (stage-machine §2.2 ข้อ 1) มี `independent_correct ≥ done.min_independent_correct_per_skill` · หัวข้อที่ไม่มี skill (ไม่ `excluded`) = ครอบคลุม · ใช้ทั้งระดับที่เขียนลง `topic_progress.level`, card และ `PlanTopic.level` ของ planner · **อ่าน skills ไม่ได้** → ถือว่ายังไม่ครอบคลุม: ตอนตอบ ไม่เขียนแถว `topic_progress` (เหมือนอ่าน progress ไม่ได้ · §2.4 ข้อ 5) · ตอนให้ planner ระดับไม่เป็น `passed` · ความผิดพลาดของ DB จึงไม่ทำให้หัวข้อผ่าน (self-review · Jam 2026-12-22 · AC-26)
3. ระดับที่บันทึกไว้แล้วก่อน feature นี้ (coverage ว่าง) คำนวณใหม่ตอนเขียนครั้งถัดไปและตอนแสดง card · ไม่มี backfill (§10 ข้อ 5)

### 2.3 เปิดห้อง (room-problems-db §2.2 · planner-room §2.2)

1. planner เลือกหัวข้อเหมือนเดิม (`choose` · `review_due` ก่อน · planner-room §2.2)
2. `review_due` → เหมือน review-due §2.3 ทุกอย่าง (ไม่เรียก stage machine · ความยาก `session_target` · `purpose = review`)
3. หัวข้ออื่น: หัวข้อมีโจทย์ค้าง (`open_problem`) → แสดงข้อนั้นเหมือนเดิม · ไม่เรียก stage machine · ไม่เขียน stage
3a. **หัวข้อที่ผ่านแล้วที่ planner เลือก** (ระดับใน mode ที่ planner เพิ่งตัดสิน = `passed` · input ของ planner ใช้ mode ก่อนหน้า mode ใหม่จึงอาจเปลี่ยนระดับ · self-review · AC-27 · `all_passed`, `final_review` · planner.md §2.3 ข้อ 3, 6) → โจทย์ตามกฎเดิม (`session_target`, ทุก skill, `practice` · room-problems-db §2.3) · ไม่เรียก `Start` (Start ของหัวข้อที่ผ่านแล้วให้ Done ไม่มีโจทย์ · self-review ตอน implement · Jam 2026-12-22 · AC-24)
4. ไม่มีโจทย์ค้าง → `next_step(state, Start(user_new=false), mode)` (§10 ข้อ 4):
   - ได้ `problem` → สร้างโจทย์ตาม §2.5 · เขียน stage ตาม §2.6
   - ไม่ได้ (`park` · `too_many_today` · หรือ `done` เมื่อระดับที่อ่านตอน Start ต่างจาก input ของ planner) → เขียน stage ตาม §2.6 แล้วถาม planner ใหม่โดยตัดหัวข้อนั้นออก (§2.7) · ไม่มีหัวข้อเหลือ → เปิดห้องแบบไม่มีโจทย์เหมือนเดิม (`no_topic`)
5. `focus` และคำทักเหมือนเดิม (planner-room §2.4) · ไม่บอก stage

### 2.4 หลังตอบจบข้อ (room-answers-db §2.2 ข้อ 4–5)

"จบข้อ" = จุดที่ห้องเรียก `record_check` อยู่แล้ว (ถูก, ผิด, ขอเฉลย) · ข้อความที่ไม่จบข้อ (`ask_working`, `continue`) ไม่เรียก stage machine

1. หลังเขียน attempt + BKT (+ coverage §2.2) แล้ว**ทันที ก่อนคำอธิบาย** (คำอธิบายล้มหรือ client ออกไปก็ยังเขียน stage · self-review · AC-25) → `next_step(state, Answer(correct, error_type, independent), mode)`:
   - `correct` = `verdict == "correct"` (เหมือน BKT) · `error_type` จากผลตรวจ · ขอเฉลย → `correct = false`, `error_type = no_answer` (§10 ข้อ 6)
   - `independent` = ค่าที่ห้องส่งให้ BKT (บน DB ไม่มี ladder จึงเป็น true ทุกข้อ · room-answers-db §2.2)
2. เขียน stage ตาม §2.6
3. **โจทย์ถัดไป:** ถาม planner เหมือนเดิมทุกครั้ง (บันทึก `planner_decisions` · planner-room §2.3 · §10 ข้อ 1):
   - planner เลือก**หัวข้อเดิม**และ Step มี `problem` → สร้างโจทย์ตาม Step (§2.5)
   - planner เลือกหัวข้อเดิมที่ผ่านแล้ว (Step `done` · `all_passed` / `final_review`) → §2.3 ข้อ 3a
   - planner เลือก**หัวข้ออื่น** (Done, `review_due`, prerequisite …) → หัวข้อนั้นตาม §2.3 ข้อ 2–4 (ใช้โจทย์ค้าง หรือ `Start`) · stage ของหัวข้อเดิมคงอยู่ กลับมาเมื่อไหร่ `Start` ให้ทำต่อจาก stage นั้น (stage-machine §2.3 ข้อ 4)
   - Step เป็น `park` → หัวข้อนั้นถูกตัดออกจาก planner ตาม §2.7 ก่อนถาม
4. คำอธิบายหลังตรวจ (`explain_check`) เหมือนเดิม: ผิด → `reveal` (อธิบายตาม `error_type` แล้วเฉลยเต็ม) · ถูก → `praise_and_show` (§10 ข้อ 3)
5. stage machine อ่านหรือคำนวณไม่ได้ (อ่าน `topic_stage`, skills หรือ `skill_counts` ไม่ได้ · BKT ไม่ถูกเขียนเพราะอ่าน progress ไม่ได้) → ไม่เขียน stage · โจทย์ถัดไปตามกฎเดิม (`session_target`, ทุก skill, `practice`/`probe` · room-problems-db §2.3) · log

### 2.5 สร้างโจทย์ตาม `ProblemSpec(skill_id, difficulty, purpose)`

1. `generate_problem` + SymPy verify เหมือนเดิม (room-problems-db §2.3) ต่างแค่:
   - `skills` ส่ง**เฉพาะ skill ของ Spec** (`s1: <ชื่อ>`) · `skill_id` null → ส่ง `none` เหมือนหัวข้อไม่มี skill
   - `difficulty` = ของ Spec (ไม่ใช่ `session_target`)
2. บันทึก `problems`: `skill_id` = skill ของ Spec (ไม่ใช่ที่ model ตอบ · model ได้ skill เดียวอยู่แล้ว) · `difficulty` = ของ Spec · `purpose` = ของ Spec (`probe` · `verify` · `practice`)
3. สร้างไม่ได้ → ไม่มีโจทย์เหมือนเดิม (`no_problem` ตอนเปิด · ไม่มีโจทย์ถัดไปกลาง session) · stage ที่เขียนไปแล้วคงไว้ (เปิดครั้งหน้า `Start` ให้โจทย์ของ stage นั้นอีก)

### 2.6 เขียน stage

1. `save_topic_stage(prep, T, step.stage, step.fail_streak, step.park_reason)` ทุกครั้งที่เรียก `next_step` (planner-db §2.5 ข้อ 2–3: `park` เขียน `parked_reason`, `parked_at` · ออกจาก park ล้าง)
2. `save_session_stage(session, step.stage, mode, T)` (planner-db §2.4) · Teach ไม่เป็น stage ที่เก็บ (stage-machine §2.4)
3. เขียนไม่ได้ → log แล้วไปต่อ (โจทย์ยังให้ได้)

### 2.7 Park ก่อน TM-19 (§10 ข้อ 2)

**แทนแล้ว 24 ธ.ค. ด้วย `park-return.md` §2.2–2.4:** ห้องไม่ตัดหัวข้อเอง (ลบ `parked_here`) · planner ได้ `parked_sessions` แล้วตัดหัวข้อที่รอเอง · หัวข้อที่ Park ใน session นี้ได้ 0 session จึงรอเหมือนข้อ 1 · ข้อ 2–3 ด้านล่างเป็นบันทึกของเดิม

1. หัวข้อที่ `stage = park` และ `parked_at ≥ started_at` ของ session นี้ ถูกตัดออกจากหัวข้อที่ส่งให้ planner (`plan_topics`) ตลอด session นี้ · ตัดแล้วไม่เหลือหัวข้อ → `no_topic`
2. session ถัดไป หัวข้อกลับมาเป็นตัวเลือก · planner เลือกแล้ว `Start` กับ `park` → Probe ใหม่ (`fail_streak = 0` · stage-machine §10 ข้อ 6) · ถ้ายังเกินโจทย์ต่อวัน (`too_many_today` วันเดียวกัน) → Park อีกแล้วตัดออกตามข้อ 1
3. ไม่ทำ: กลับเข้า queue หลัง `park.return_after_sessions` session, push หัวข้อพื้นฐานเมื่อ error เป็น `prerequisite` (TM-19 · §9)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (Answer) | `PendingProblem` ที่จบ (topic, `skill_id`, `difficulty`, `purpose`) · `CheckResult` (`verdict`, `error_type`) · `independent` · `TopicStageFacts` · skills + `exam_freq` · `skill_counts` · mode | ลิมิต ★★★ normal · skill A (`exam_freq` 2), B (1) · โจทย์ probe skill A ยาก 2 · ผิด `sign` |
| Output | แถว `topic_progress` (`stage`, `fail_streak`, `parked_*`, `skill_coverage`) · `tutor_sessions.stage` · โจทย์ถัดไป `problems` (`skill_id`, `difficulty`, `purpose`) | `stage = verify`, `fail_streak = 1` · โจทย์ skill A ยาก 2 `purpose = verify` |

## 4. Acceptance criteria

unit ใช้ fake repository + fake AI ของ `test_planner_room.py` / `test_review_due_room.py` · SymPy จริง · ค่าขอบอ่านจาก config ของ test

**เปิดห้อง**

- **AC-1 (TM-03, SM-12)** happy path: Given หัวข้อ ลิมิต ★★★ ไม่มีแถว progress · skills A (`exam_freq` 1), B (`exam_freq` 2) When เปิดห้อง Then `generate_problem` ได้ `skills` มีแค่ B · โจทย์ `purpose = probe`, `skill_id = B`, `difficulty = min(stages.probe_difficulty, cap)` · `save_topic_stage(probe, fail_streak 0, park null)` · `save_session_stage(probe, normal, ลิมิต)`
- **AC-2 (TM-04)** กลับมาทำต่อ: Given `stage = verify`, `fail_streak = 1` · โจทย์ล่าสุดของหัวข้อ (จบแล้ว) skill A ยาก d When เปิดห้อง Then โจทย์ `purpose = verify` skill A ยาก `min(d, cap)` · `stage = practice` → `purpose = practice` skill ถัดไป
- **AC-3 (TM-04)** โจทย์ค้าง: Given หัวข้อมีโจทย์ค้าง When เปิดห้อง Then แสดงข้อนั้น · ไม่เรียก `generate_problem` · ไม่เขียน stage
- **AC-4 (SM-12)** หัวข้อไม่มี skill: Then `skills` ของ `generate_problem` = `none` · `skill_id` null · ยังเป็น Probe
- **AC-5 (TM-19)** boundary โจทย์ต่อวันตอน Start: Given `skill_counts` ของ skill ถัดไป = `park.max_problems_per_skill_per_day − 1` → ได้ Probe · = ค่านั้น → `save_topic_stage(park, …, too_many_today)` แล้ว planner เลือกหัวข้ออื่น (หัวข้อถัดไปตามลำดับได้โจทย์) · ไม่มีหัวข้ออื่น → ไม่มีโจทย์ (`no_topic`)

**หลังตอบ**

- **AC-6 (TM-03, TM-16)** Probe ถูก: Given โจทย์ probe skill B ยาก 2 When ตอบถูก (มี working) Then `skill_coverage[B] = 1` ในแถวเดียวกับ BKT · โจทย์ถัดไป `purpose = practice` skill A (ยังไม่ครอบคลุม) ยาก `stages.practice_start_difficulty` · stage `practice`, `fail_streak = 0`
- **AC-7 (AM-08)** ผิด → Verify: Given โจทย์ skill A ยาก d When ตอบผิด `error_type = sign` Then คำอธิบาย directive `reveal` (เดิม) · โจทย์ถัดไป `purpose = verify` skill A ยาก `max(d − stages.verify_difficulty_drop, 1)` ไม่เกิน cap · `fail_streak = 1` · coverage ไม่เปลี่ยน
- **AC-8 (TM-04)** Verify ถูก → Practice: `fail_streak = 0` · `purpose = practice`
- **AC-9 (TM-19)** boundary fail streak: Given `fail_streak` ก่อนตอบ = `park.max_fail_streak_per_skill − 2` When ผิด → Verify (`fail_streak` = max − 1) · Given = max − 1 When ผิด → `save_topic_stage(park, max, fail_streak)` · ไม่มีโจทย์ของหัวข้อนี้อีกใน session · โจทย์ถัดไปเป็นของหัวข้ออื่น (Start)
- **AC-10 (TM-19)** boundary โจทย์ต่อวันหลังตอบ: `skill_counts` ของ skill ของโจทย์ถัดไป = max − 1 → ได้โจทย์ · = max → `park` `too_many_today` · ทั้งหลังตอบถูกและผิด
- **AC-11 (TM-16)** Done: Given คำตอบที่ทำให้ทุก skill ที่ต้องครอบคลุมครบและ mastery/d_max ถึง → `level = passed` Then `save_topic_stage(done, 0)` · planner เลือกหัวข้อถัดไป (`next_in_order`) → Start ของหัวข้อนั้น (Probe)
- **AC-12 (TM-16) boundary coverage:** Given mastery ≥ `bkt.mastery_threshold` และ `d_max` ถึงเป้า แต่ skill ที่ต้องครอบคลุม 1 ตัวมี `independent_correct` = `done.min_independent_correct_per_skill − 1` Then `level ≠ passed` (เขียนลงแถวและ card) · โจทย์ถัดไปเป็น skill นั้น · = ค่านั้น → `passed` · skill ที่ `exam_freq = 0` ไม่ต้องครอบคลุมเมื่อมี skill ที่เคยออกสอบ · หัวข้อไม่มี skill → ผ่านได้โดยไม่ดู coverage
- **AC-13 (TM-04)** ไม่จบข้อ: `ask_working` หรือ `continue` → ไม่เรียก stage machine · ไม่เขียน stage · ไม่เพิ่ม coverage
- **AC-14 (AM-08)** ขอเฉลย: → `Answer(false, no_answer)` → Verify skill เดิม · `fail_streak + 1`
- **AC-15 (TM-17, TM-04)** review: Given โจทย์ `review` (review-due) When ตอบถูก Then stage `done` · When ตอบผิด (A ลดจาก passed) Then โจทย์ถัดไปของ A `purpose = verify` (review-due AC-14 · `continue_topic`) · `skill_id` ของโจทย์ review null → Verify ใช้ skill ถัดไป
- **AC-16 (TM-04)** planner เลือกหัวข้ออื่นกลาง Verify (เช่น `review_due`): Then โจทย์ของหัวข้อใหม่ · stage ของหัวข้อเดิมยังเป็น `verify` · เมื่อ planner กลับมาเลือกหัวข้อเดิม → Verify ตาม AC-2
- **AC-17 (TM-18)** mode: Given ★★ ใน tight (`cap = done.tight_mode_two_star_difficulty`) When Practice หลังตอบถูกที่ cap Then ความยากโจทย์ถัดไป = cap

**Park และ session**

- **AC-18 (TM-19)** Given หัวข้อ Park ใน session นี้ (`parked_at ≥ started_at`) When โจทย์ถัดไป Then planner ไม่เห็นหัวข้อนั้น · Given Park ใน session ก่อน When เปิดห้องใหม่ Then เลือกได้ · Start → Probe `fail_streak = 0` และล้าง `parked_*`

**ล้มเหลว**

- **AC-19 (TM-04)** อ่าน `topic_stage` / skills / `skill_counts` ไม่ได้ → ไม่เขียน stage · โจทย์ตามกฎเดิม (`session_target`, ทุก skill) · stream จบปกติ
- **AC-20 (TM-04)** `save_topic_stage` หรือ `save_session_stage` ล้ม → log · ยังได้โจทย์ตาม Step
- **AC-21 (TM-03)** สร้างโจทย์ตาม Step ไม่ได้ → `no_problem` (เปิด) / ไม่มีโจทย์ถัดไป · stage ที่เขียนแล้วคงไว้
- **AC-24 (TM-01, TM-18)** หัวข้อที่ผ่านแล้วที่ planner เลือก: Given ทุกหัวข้อ `passed` (normal · `all_passed`) When เปิดห้อง Then ได้โจทย์ของหัวข้อที่ `mastery_eff` ต่ำสุด `purpose = practice` ความยาก `session_target` · ไม่เขียน stage · Given ตอบโจทย์นั้นถูก When โจทย์ถัดไป Then stage `done` ถูกเขียน และยังได้โจทย์ (`all_passed`) · Given mode final (★★★ ผ่านแล้ว · `final_review`) When เปิดห้อง Then ได้โจทย์เหมือนกัน (self-review ตอน implement · Jam 2026-12-22)
- **AC-25 (TM-19)** Given ตอบผิด (Verify ล้ม) When `explain_check` ล้มทุกครั้ง Then stage ของหัวข้อยังถูกเขียน (`verify`, `fail_streak` + 1) (self-review · Jam 2026-12-22)
- **AC-26 (TM-16)** อ่าน skills ไม่ได้: Given แถวที่ mastery สูงและ `d_max` ถึงเป้า When ตอบถูก Then แถว `topic_progress` ไม่ถูกเขียน (ระดับเดิมคงอยู่) · Given เปิดห้อง When อ่าน skills ไม่ได้ Then ระดับใน input ของ planner ไม่เป็น `passed` (self-review · Jam 2026-12-22)
- **AC-27 (TM-18)** Given หัวข้อ ★★ ที่ผ่านใน mode tight แต่ไม่ผ่านใน mode ก่อนหน้า (ไม่มี = normal) When เปิดห้องแล้ว planner ตัดสิน tight เลือกหัวข้อนั้น Then ได้โจทย์ตามกฎเดิม ไม่เรียก `Start` · ไม่เขียน stage (§2.3 ข้อ 3a · self-review · Jam 2026-12-22)

**DB และ tenant (integration · Supabase ในเครื่อง)**

- **AC-22 (SM-12)** `list_skills(T)` คืน `exam_freq` ของแต่ละ skill · skill ที่ `excluded` ไม่อยู่
- **AC-23 (TM-16)** `save_topic_progress` กับ `skill_coverage` เขียน jsonb `{skill_id: n}` ลงแถวของผู้ใช้ · ไม่ส่ง → ไม่แตะค่าเดิม
- **AC-tenant (SA-06)** B (tenant อื่น) เรียก `list_skills` ของหัวข้อของ A → ว่าง · A เขียน coverage → แถวของ B ไม่เปลี่ยน · stage และ `skill_counts` ใช้การทดสอบ tenant ของ planner-db ที่มีแล้ว

## 5. Data changes

ไม่มี migration · ใช้คอลัมน์ที่มีแล้ว: `topic_progress.stage`, `fail_streak`, `skill_coverage`, `parked_reason`, `parked_at` (`0001`) · `tutor_sessions.stage`, `mode`, `current_topic_id` · `topic_skills.exam_freq` · `problems.skill_id`, `difficulty`, `purpose`

โค้ดของ Junior (`app/db/room_problems.py`): `SkillFacts.exam_freq` (select เพิ่ม `exam_freq`) · `save_topic_progress` รับ `skill_coverage` · บอกในแชทกลุ่มตอนเปิดเทอม

## 6. API / SSE changes

ไม่มี · event `problem` ส่ง `purpose` (`probe` · `verify` · `practice` · `review`) อยู่แล้ว (api.md)

## 7. AI calls

| Purpose | Tier | Output schema | Prompt file |
|---|---|---|---|
| `generate_problem` | mid | `GenerateProblemResult` (เดิม) | `prompts/generate_problem/v2.md` (ไม่แก้ · ส่ง `skills` แค่ 1 ตัว) |
| `explain_check` | main | free text (เดิม) | `prompts/explain_check/v3.md` (ไม่แก้ ถ้า §10 ข้อ 3 เลือก (ก)) |

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_stage_room.py` (ใหม่ · fake ของ `test_planner_room.py` + stage ของ fake planner repo · `now` ตรึง) | unit | AC-1 ถึง AC-21, AC-24 ถึง AC-27 |
| `tests/unit/test_room_progress.py` หรือไฟล์ของ `topic_level` เดิม | unit | AC-12 (ระดับ + coverage) |
| `tests/integration/test_stage_room_db.py` (ใหม่) | integration | AC-22, AC-23, AC-tenant |

## 9. Out of scope

- TM-19 ส่วนที่เหลือ: กลับเข้า queue หลัง `park.return_after_sessions`, push หัวข้อพื้นฐานเมื่อ error เป็น `prerequisite`, ข้อความ Park ของ tutor
- Teach ใน prompt (`teach.kind`, `teach.angle` · AM-09 มุมใหม่ · `introduce`) ถ้า §10 ข้อ 3 เลือก (ก) → PR ถัดไปพร้อม golden set ของ `explain_check`
- `user_new` จากข้อความผู้ใช้ (intent router) · hint ladder (เดโม่) · interleaving · โจทย์จากข้อสอบเก่า
- โจทย์เช็ค self-rating (planner §2.3a · `self_checked_at`) · นาทีต่อข้อจาก attempt

## 10. Open questions

ตัดสินแล้ว (Jam 2026-12-22): ทุกข้อตามข้อเสนอ · ข้อ 1 (ก) · 2 (ก) · 3 (ก) · 4 false เสมอ · 5 (ก) · 6 `no_answer` · 7 Jam เขียนช่วง solo · ข้อ 8 (เจอตอน implement · Jam 2026-12-22) (ก)

8. **หัวข้อที่ผ่านแล้วที่ planner ตั้งใจเลือก** (`all_passed`, `final_review`): Start ให้ Done ไม่มีโจทย์ แล้ว §2.3 ข้อ 4 ตัดออกจนไม่มีโจทย์เลย (final ไม่มีโจทย์ทั้ง mode) · (ก) **ข้อเสนอ:** โจทย์ตามกฎเดิม ไม่เรียก Start (§2.3 ข้อ 3a · AC-24) · (ข) ให้ stage machine มีโจทย์ฝึกของหัวข้อที่ผ่านแล้ว (แก้ stage-machine.md)

1. **ลำดับกับ planner หลังตอบ:** Step ของหัวข้อเดิมมีโจทย์ (เช่น Verify) แต่ planner ทุกครั้งอาจเลือกหัวข้ออื่น (`review_due` ข้ามเที่ยงคืน, prerequisite)
   - (ก) **ข้อเสนอ:** ถาม planner ทุกครั้งเหมือนเดิม (บันทึก decision ทุกข้อ · review-due AC-14 ยังจริง) · หัวข้อเดิม → โจทย์ตาม Step · หัวข้ออื่น → Start ของหัวข้อนั้น · stage เดิมรอไว้ (§2.4 ข้อ 3) · Verify ถูกแทรกได้แค่กรณีที่ planner มีเหตุผลก่อน "หัวข้อค้าง" (ทวนตามรอบตั้งแต่เปิดห้องมาก่อนอยู่แล้ว จึงแทรกกลางหัวข้อได้แค่ตอนข้ามเที่ยงคืน)
   - (ข) Step มีโจทย์ → ไม่ถาม planner · ถามเฉพาะ Done/Park (ไม่บันทึก decision ระหว่างหัวข้อ · ต้องแก้ planner-room §2.3 และ test ที่ review แล้วของ review-due AC-14)
2. **Park ก่อน TM-19:** planner ยังไม่รู้จัก Park จึงเลือกหัวข้อที่ Park ซ้ำทันที (`continue_topic`) แล้ว Start ให้ Probe ใหม่ Park จึงไม่มีผล
   - (ก) **ข้อเสนอ:** ตัดหัวข้อที่ Park ใน session นี้ (`parked_at ≥ started_at`) ออกจาก input ของ planner จนจบ session (§2.7) · session ถัดไปกลับมา (= `return_after_sessions: 1` ของ config ปัจจุบัน แต่ไม่อ่านค่านั้น · TM-19 ทำกฎเต็ม)
   - (ข) ไม่ตัด · Park ไม่มีผลจนถึง TM-19
3. **Teach เข้า `explain_check`:**
   - (ก) **ข้อเสนอ:** PR นี้ไม่แก้ prompt · ผิด → `reveal` เดิม (อธิบายตาม `error_type` แล้วเฉลยเต็ม ใกล้กับตาราง "การสอนตาม error type" ของ §2.2.4 อยู่แล้ว) · มุมใหม่ (AM-09) และ `introduce` ไป PR ถัดไปพร้อม `explain_check` v4 + golden set (`explain_check` ยังไม่มี golden set · checklist S6 ของ Jam) · AM-09 ใน PR นี้ = นับ `fail_streak` ถูกต้องเท่านั้น
   - (ข) `explain_check` v4 ใน PR นี้: input ใหม่ `teach` (`kind`, `angle`) + golden set ใหม่ (PR ใหญ่ขึ้นมาก)
4. **`user_new`:** ยังไม่มี intent router ที่จับ "ยังไม่เคยเรียน" · ข้อเสนอ: `false` เสมอ (Probe ทุกหัวข้อใหม่ · ผู้ใช้ที่ไม่เคยเรียนตอบผิดหรือขอเฉลยแล้วได้คำอธิบาย + Verify) · ทางเลือก: ปุ่ม/ข้อความในหน้าห้อง (ต้องมีงาน frontend ของ May)
5. **coverage ของข้อมูลเดิม:** แถว `topic_progress` เดิมมี `skill_coverage` ว่าง เมื่อระดับใช้ coverage จริง หัวข้อที่ `passed` แล้วจะกลับเป็น `developing` (บน staging · ยังไม่มีผู้ใช้จริง)
   - (ก) **ข้อเสนอ:** ไม่ backfill · นับใหม่ตั้งแต่ feature นี้
   - (ข) migration backfill จาก `attempts` (`independent` และ `is_correct` ต่อ `skill_id`) · ต้องให้ Junior `db push`
6. **ขอเฉลย:** ข้อเสนอ: `Answer(correct=false, error_type=no_answer)` (stage-machine ตาราง → `show_first_step` · นับ `fail_streak`) · ทางเลือก: ไม่นับเข้า `fail_streak`
7. **ไฟล์ของ Junior:** `list_skills` เพิ่ม `exam_freq` และ `save_topic_progress` รับ `skill_coverage` ใน `app/db/room_problems.py` · ข้อเสนอ: Jam เขียนช่วง solo · บอก Junior ในแชทกลุ่มตอนเปิดเทอม

## 11. Spec changes needed

- `tutor/stage-machine.md` §9: "ต่อเข้าห้องติว" ชี้มาที่ spec นี้
- `planner/topic-progress-db.md` §2 ข้อ 1: เขียน `skill_coverage` แล้ว (ไม่ใช่ "ไม่แตะ") · §9 ตัด skill coverage ออก
- `planner/planner-room.md` §2.1 ข้อ 1 (ระดับใช้ coverage จริง) · §2.3 (โจทย์ของหัวข้อเดิมตาม Step · หัวข้อที่ Park ใน session นี้ไม่ส่งให้ planner)
- `tutor/room-problems-db.md` §2.3: ความยาก, skill และ `purpose` มาจาก stage machine เมื่อมี Step · `session_target` เหลือสำหรับ `review` และ fallback
- `room_problems.py` docstring `topic_level` ("every skill counts as covered until skill coverage exists") เปลี่ยนตาม §2.2
- ไม่แก้ไฟล์กลาง (`config/*.yaml`, `api.md`, `requirements.md`) · ถ้า §10 ข้อ 3 เลือก (ข) → prompt ใหม่ + eval
