# Feature: ห้องติวเลือกหัวข้อด้วย planner · mode และเหตุผลในคำทัก

| | |
|---|---|
| Area | planner |
| Requirements | TM-01 (ระบบเลือกหัวข้อเองจาก importance, mastery และวันที่เหลือ) · TM-02 (เหตุผลสั้นๆ ไม่บอกแผนทั้งหมด) · TM-18 (mode จากเวลาที่ต้องใช้เทียบเวลาที่เหลือ · บอกเมื่อ mode เปลี่ยน) · SM-02 (ลำดับตาม prerequisite) |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (เพิ่มเมธอดใน `app/db/planner.py` และ `app/db/room.py` ของ Junior · §11) |
| Status | approved 2026-12-21 (Jam · §10 ข้อ 1–7 ตามข้อเสนอ: ข้อ 1 (ก), ข้อ 4 อ่านตามจริง) |
| Related system spec | ai-orchestration.md §2.5.1–2.5.3, §2.5.7 · learning-model.md §4, §6 · `specs/features/planner/planner.md` (pure function `plan()` · §11 "PR ต่อห้องติว") · `planner-db.md` (`planner_decisions`, `previous_mode`) · `self-rating-stars.md` §2.6 · `tutor/room-problems-db.md` §2.2–2.3 (เปิดห้อง, `focus`) · `tutor/room-answers-db.md` §2.2 ข้อ 5 (โจทย์ถัดไป) · `topic-progress-db.md` §2.2 (เขียน `level`) |

## 1. Context

`plan()` ใน `app/domain/planner.py` เสร็จตั้งแต่ #166 (mode + หัวข้อถัดไป + `reason_code` + prerequisite + self-rating) และตาราง `planner_decisions` เสร็จใน #183 แต่ห้องติวยังเลือกหัวข้อด้วยกฎของ demo (`choose_topic`: ความสำคัญมากสุด → mastery ต่ำสุด → `order_index`) และล็อก mode เป็นค่าคงที่ `MODE = "normal"` (`app/services/room_problems.py`) · feature นี้ต่อ planner เข้าห้องติวทั้งตอนเปิดห้องและตอนให้โจทย์ถัดไป อ่าน input จาก DB ใช้ mode ที่ planner เลือกแทนค่าคงที่ ส่งเหตุผลเข้าคำทัก และบันทึกทุกการตัดสินใจ · ทำงานเฉพาะทางที่มี token (DB) · ทางเดโม่ในเครื่อง (`demo_room.py`) ไม่เปลี่ยน

## 2. Behavior

ทุกค่าอ่านจาก `LearningConfig` · ไม่มีตัวเลขในโค้ด · planner เป็น code ล้วน LLM แค่พูด (CLAUDE.md ข้อ 1)

### 2.1 input ของ `plan()` จาก DB (planner.md §2.1)

อ่านครั้งเดียวต่อการเรียก planner · ทุกการอ่านผ่าน JWT ของผู้ใช้ (RLS)

1. **หัวข้อ** = `usable_topics` เดิม (ไม่ `excluded` · ถ้ายังไม่มีหัวข้อไหนมีความสำคัญ ≥ 1 → ไม่เรียก planner ห้องเปิดแบบเดิม · room-problems-db §2.2 ข้อ 3) ต่อหัวข้อ:
   - `id`, `name`, `order_index`, `stars` = `topics.importance` (null → 0)
   - `prereq_ids` = `topics.prereq_ids` (null → ว่าง) · `TopicFacts` เพิ่ม field นี้
   - `skills_total` = จำนวนแถว `topic_skills` ของหัวข้อที่ไม่ `excluded` (เหมือน `list_skills` ที่ให้โจทย์) · อ่านทั้ง prep ครั้งเดียว (หัวข้อของ prep แล้ว skill ของหัวข้อเหล่านั้น) ไม่ใช่ query ต่อหัวข้อ
   - `skills_covered` = จำนวน skill ใน `topic_progress.skill_coverage` ที่ค่า ≥ `done.min_independent_correct_per_skill` (ไม่มีแถว → 0 · ตอนนี้ยังไม่มีใครเขียน `skill_coverage` จึงเป็น 0 ทุกหัวข้อ · §10 ข้อ 4)
   - `level`, `mastery_eff` = ค่าเดียวกับการ์ด (`_card`: `stored_progress` · `topic_level` · `mastery_eff`) คำนวณด้วย **mode ก่อนหน้า** (`previous_mode`, null → `normal`) เพราะระดับเป้าขึ้นกับ mode (planner.md §11 ข้อ 1) · ผ่านได้เมื่อ skill ที่ต้องครอบคลุมครบ (`tutor/stage-room.md` §2.2 ข้อ 2 · 22 ธ.ค.)
   - `self_rating_pending` = `self_rating` ถ้า `is_pending(self_rated_at, last_seen_at)` · ไม่งั้น null · `self_checked` = `self_checked_at` ไม่ null และ `≥ last_seen_at` (self-rating-stars §2.6 ข้อ 1)
   - `parked_sessions`, `parked_for_prerequisite` = session หลัง Park และเหตุผล `prerequisite` ของหัวข้อที่ยัง Park (`tutor/park-return.md` §2.2 · 2026-12-24)
2. **facts:**
   - `days_left` = วันที่เหลือแบบเดียวกับการ์ด (`exam_date − bangkok_today(now)`)
   - `daily_minutes` = `exam_preps.daily_minutes` (null ได้ · `PrepRecord` เพิ่ม field นี้)
   - `minutes_per_problem` = null เสมอใน PR นี้ → planner ใช้ `planner.default_minutes_per_problem` (`attempts.seconds_to_answer` ยังไม่มีใครเขียน · §10 ข้อ 3)
   - `current_topic_id` = `topic_id` ใน `decision` ของแถวล่าสุดของ prep ใน `planner_decisions` (หัวข้อที่ planner เลือกครั้งก่อน · §10 ข้อ 1) · แถว `review_due` ใช้ `reason_topic_id` แทน (หัวข้อค้างที่การทวนแทรก · โจทย์ทวนไม่ใช่หัวข้อค้าง · `review-due.md` AC-19) ยกเว้นหัวข้อที่ทวน (`topic_id` ของแถวนั้น) ไม่ `passed` แล้ว (ทวนผิด) → หัวข้อที่ทวน (`review-due.md` AC-14)
3. **`previous_mode`** = `mode` ของแถวล่าสุดเดียวกัน (planner-db §2.3) · อ่าน mode และหัวข้อจากแถวเดียวกันใน query เดียว (`latest_decision(prep_id)` ใหม่ · §11) · ข้อ 2–3 นี้ใช้ตอน**เปิดห้อง** · กลาง session อ่านแถวของ session นี้เท่านั้น (§2.3 ข้อ 2)

### 2.2 เปิดห้อง (room-problems-db §2.2 · แทน `choose_topic`)

1. อ่าน input ตาม §2.1 แล้วเรียก `plan()` **ก่อน** ส่งการ์ด
2. **mode ของ session** = `decision.mode` · ใช้แทน `MODE` ทุกที่ในห้อง: ระดับและ `mastery_eff` ของการ์ด, readiness, ความยากของโจทย์ (`target_difficulty(stars, mode)`) · การ์ดจึงตรงกับโจทย์ที่ให้ · หัวข้อที่ mode นี้ข้าม (★ ใน triage · `target_difficulty` = null) แต่ถูกเลือกเพราะ mode ตัดทุกหัวข้อแล้ว planner ใช้คิวของ `normal` (planner.md §2.3 ข้อ 1) → ใช้ความยากเป้าหมายของ `normal` แทน (self-review รอบ 2)
3. หัวข้อ = `decision.topic_id` · ไม่มีหัวข้อ (`no_topic`) → เปิดห้องแบบไม่มีโจทย์เหมือนเดิม
4. **บันทึก** `record_decision(session_id, prep_id, decision, inputs)` 1 แถวต่อการเรียก planner (ai-orchestration §2.5.7) · **หลังคำทักส่งจบ** ก่อน event `problem` · ผู้ใช้ออกก่อนคำทักจบ → ไม่มีแถว ครั้งหน้ายังบอก mode ใหม่ (ไม่ให้การบอก mode หายเพราะแถวถูกบันทึกก่อนผู้ใช้เห็น · self-review รอบ 2 · TM-18)
5. **`focus`** ของ `open_session` (§2.4) แทนข้อความเดิมของ room-problems-db §2.2 ข้อ 4 · ถ้า `open_session` ล้มก่อน token แรก คำทัก template ต่อท้ายด้วย `" " + ข้อความ mode` (ตาราง §2.4) เมื่อ `mode_changed` · ไม่งั้นการบอก mode หายไปทั้งที่แถวถูกบันทึกแล้ว (self-review · TM-18)
5a. **ข้อมูลไม่ครบ** (อ่าน `topic_progress` หรือ `topic_skills` ไม่ได้ · §2.6): ไม่ให้ DB ล่มชั่วคราวเปลี่ยน mode · ใช้ mode ก่อนหน้า (`previous_mode`, null → `normal`) ด้วย `plan_in_mode` · `mode_changed = false` (ไม่บอกผู้ใช้) · ยังบันทึกแถว (inputs บอกว่าข้อมูลขาด) (self-review)
6. ลำดับ event เท่าเดิม: `session` → `progress_card` → คำทัก → `problem` → `done`

### 2.3 โจทย์ถัดไปใน session เดียวกัน (room-answers-db §2.2 ข้อ 5 · `next_problem`)

1. อ่าน input ตาม §2.1 (`days_left` จาก `exam_date` ของ prep และ `now` ของ request)
2. **mode คงที่ทั้ง session:** ใช้ mode และหัวข้อของ**แถวล่าสุดของ session นี้** (`latest_decision(prep_id, session_id)` · = mode ที่เปิดห้อง) ไม่ใช่แถวล่าสุดของ prep (session อื่นหรือแท็บอื่นของ prep เดียวกันอาจเขียนแถวที่ใหม่กว่า · self-review) · ไม่คำนวณ mode ใหม่กลาง session · planner เลือกหัวข้อด้วย mode นี้ (`plan_in_mode`) · `mode_changed = false` · `need`, `available`, `ratio` คำนวณตามปกติเพื่อบันทึก (§10 ข้อ 2)
3. บันทึก 1 แถวเหมือน §2.2 ข้อ 4 · ไม่มีคำทัก จึงไม่ใช้ `focus`
3a. **โจทย์ของหัวข้อที่เลือก** มาจาก stage machine (`tutor/stage-room.md` §2.3–2.5 · 22 ธ.ค.): หัวข้อที่เพิ่งตอบ → โจทย์ตาม Step ของคำตอบ · หัวข้ออื่น → `Start` · หัวข้อที่ Park ใน session นี้ไม่ส่งให้ planner (stage-room §2.7)
4. อ่านแถวของ session นี้ไม่ได้ (DB ล่ม) หรือไม่มี (บันทึกตอนเปิดห้องไม่สำเร็จ) → เรียก `plan()` เต็มด้วย `previous_mode = null`, `current_topic_id = null` · ไม่ใช้แถวของ session อื่น · **อ่านไม่ได้ → ไม่บันทึกแถว** (log แทน) เพื่อไม่ให้ DB ล่มชั่วคราวทับ mode ของ session ที่บอกผู้ใช้ไปแล้ว · ไม่มีแถว → บันทึกตามข้อ 3 (self-review รอบ 2)

### 2.4 `focus` (TM-02, TM-18 · ข้อความสั้นจาก code · ไม่แก้ prompt `open_session/v3` · §10 ข้อ 5)

`"{ชื่อ} · ความสำคัญ n/3 · {ระดับ} · {เหตุผล}"` (3 ส่วนแรกเหมือนเดิม) และต่อท้าย `" · {ข้อความ mode}"` เฉพาะเมื่อ `mode_changed`

| `reason_code` | เหตุผล |
|---|---|
| `next_in_order` | หัวข้อถัดไปตามลำดับ |
| `continue_topic` | ทำต่อจากครั้งก่อนให้จบ |
| `prerequisite_first` | ต้องใช้ก่อนเรียน {ชื่อของ `reason_topic_id`} |
| `triage_focus` | เวลาเหลือน้อย เน้นหัวข้อสำคัญ |
| `final_review` | ทวนก่อนสอบ |
| `all_passed` | ผ่านครบแล้ว ทวนหัวข้อที่ยังแม่นน้อยที่สุด |
| `self_rating_check` | เช็คดาวที่ให้ตัวเอง |
| `park_return` | กลับมาทำเรื่องที่พักไว้ (`park-return.md` §2.5) |
| `park_prerequisite` | ทวนพื้นฐานก่อนกลับไปทำ {ชื่อของ `reason_topic_id`} (`park-return.md` §2.5) |
| `review_due` | ถึงรอบทบทวน (`review-due.md` §2.4) |

| mode ใหม่ (เมื่อ `mode_changed`) | ข้อความ mode |
|---|---|
| `normal` | เวลาพอแล้ว กลับมาทำตามลำดับครบทุกหัวข้อ |
| `tight` | เวลาเริ่มน้อย ขอย้ายหัวข้อสำคัญน้อยไปท้าย |
| `triage` | เวลาเหลือน้อย ทำเฉพาะหัวข้อสำคัญ ข้ามหัวข้อสำคัญน้อยไปก่อน |
| `final` | ใกล้สอบแล้ว ไม่เปิดหัวข้อใหม่ ทวนหัวข้อสำคัญมาก |

ไม่ส่ง queue หรือหัวข้ออื่นใน `focus` (TM-02 · planner ไม่คืน queue อยู่แล้ว) · ข้อความอยู่ใน `app/domain/room.py` คู่กับ `LEVEL_NAMES` (ส่งให้ LLM ไม่ใช่ข้อความที่ส่งถึงผู้ใช้ตรงๆ)

### 2.5 ระดับที่เขียนตอนตอบ (topic-progress-db §2.2 ข้อ 3)

`topic_progress.level` และระดับที่ spaced review ใช้ (spaced-review §2.2) คำนวณด้วย **mode ของ session** = mode ของแถวล่าสุดของ session นี้ (§2.3 ข้อ 2) แทน `normal` · อ่านไม่ได้หรือไม่มีแถว → `normal` · การ์ดกลาง session (`DbRoomState.progress_card`) ใช้ mode เดียวกัน · หัวข้อที่ mode ของ session ข้าม (`target_difficulty` = null) → วัดด้วยความยากเป้าหมายของ `normal` (เหมือน §2.2 ข้อ 2) · ไม่งั้นหัวข้อ ★ ที่ผ่านแล้วถูกเขียนลงเป็น `developing` ใน triage และรอบทบทวน (TM-17) ถูกรีเซ็ต (self-review รอบ 2)

### 2.6 DB ล่ม (เหมือนการอ่านอื่นของห้อง · ไม่ทำให้ stream ล้ม)

1. อ่านแถวล่าสุดไม่ได้ → `previous_mode = null`, `current_topic_id = null` (ไม่บอก mode เปลี่ยน) · กลาง session ไม่บันทึกแถว (§2.3 ข้อ 4)
2. อ่าน `topic_skills` ไม่ได้ → `skills_total = 0` ทุกหัวข้อ (planner นับเป็น 1 skill อยู่แล้ว) · ตอนเปิดห้อง mode ไม่เปลี่ยน (§2.2 ข้อ 5a)
3. บันทึก `planner_decisions` ไม่ได้ → log แล้วเปิดห้องต่อ
4. อ่านหัวข้อหรือ `topic_progress` ไม่ได้ → เหมือนเดิม (เปิดห้องไม่มีความคืบหน้า / ไม่มีโจทย์ถัดไป) · ตอนเปิดห้อง mode ไม่เปลี่ยน (§2.2 ข้อ 5a) · โจทย์ถัดไปอ่าน prep ไม่ได้ (ไม่มี `exam_date` ให้นับ `days_left`) → ไม่มีโจทย์ถัดไปเหมือนกัน

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (DB) | `topics` (+`prereq_ids`), `topic_skills` (นับ), `topic_progress` (+`skill_coverage`), `exam_preps.daily_minutes`, `planner_decisions` แถวล่าสุดของ prep | ลิมิต (ลำดับ 1, ★★★, ไม่มีแถว), อนุพันธ์ (ลำดับ 2, ★★, prereq ลิมิต) · `daily_minutes` null · ยังไม่มี decision |
| Output (ห้อง) | หัวข้อและโจทย์ · การ์ดที่คำนวณด้วย mode ของ session · `focus` · 1 แถว `planner_decisions` | ลิมิต · `focus = "ลิมิต · ความสำคัญ 3/3 · ยังไม่เริ่ม · หัวข้อถัดไปตามลำดับ"` · แถว `mode = normal`, `reason_code = next_in_order` |

## 4. Acceptance criteria

ทุกข้อใช้ fake repositories + fake AI · ค่าจาก config ของ test · input ของ `open_session` อ่านจาก fake gateway

**เปิดห้อง**

- **AC-1 (TM-01, TM-18)** happy path: Given prep ที่มีลิมิต (ลำดับ 1, ★★★) และอนุพันธ์ (ลำดับ 2, ★★, ไม่มี prereq) ไม่มีแถว progress ไม่มี decision เดิม exam อีก 20 วัน When เปิดห้อง Then โจทย์เป็นของลิมิต · มี 1 แถว `planner_decisions` ที่ `mode = normal`, `reason_code = next_in_order`, `topic_id` = ลิมิต · `inputs` มีทั้ง 2 หัวข้อ, `facts.days_left = 20`, `previous_mode = null`
- **AC-2 (TM-01)** ลำดับไม่ใช่ความสำคัญ: Given ลำดับ 1 ★ และลำดับ 2 ★★★ ทั้งคู่ยังไม่เริ่ม mode normal When เปิดห้อง Then เลือกลำดับ 1 (กฎ demo เดิมเลือก ★★★ · planner.md §10 ข้อ 4)
- **AC-3 (SM-02)** prerequisite: Given อนุพันธ์ (ลำดับ 1, ★★★, prereq = ลิมิต) และลิมิต (ลำดับ 2, ★★, ยังไม่ผ่าน) When เปิดห้อง Then เลือกลิมิต · `reason_code = prerequisite_first` · `focus` ลงท้ายด้วย "ต้องใช้ก่อนเรียน อนุพันธ์"
- **AC-4 (TM-01)** หัวข้อค้าง: Given แถวล่าสุดของ prep เลือกหัวข้อลำดับ 2 ที่ยัง `developing` When เปิดห้อง session ใหม่ Then เลือกหัวข้อลำดับ 2 · `reason_code = continue_topic` · Given หัวข้อนั้น `passed` แล้ว Then เลือกตามลำดับ (`next_in_order`)
- **AC-5 (TM-18)** `daily_minutes` จาก DB: Given `daily_minutes = 30`, exam อีก 10 วัน When เปิดห้อง Then `decision.available_minutes = 300` ในแถวที่บันทึก · Given `daily_minutes` null Then `= 10 × planner.default_daily_minutes`
- **AC-6 (TM-18 · boundary `tight_ratio`)** Given หัวข้อและ `daily_minutes` ที่ทำให้ `ratio` = `tight_ratio` − ε, = `tight_ratio`, + ε (คำนวณจาก `problems_per_skill(cfg)` และ default นาทีต่อข้อ) When เปิดห้อง Then mode = `normal`, `normal`, `tight`
- **AC-7 (TM-18)** mode ใช้ทั้งห้อง: Given ratio ที่ได้ `tight` และหัวข้อ ★★ When เปิดห้อง Then ความยากของโจทย์ = `target_difficulty(2, "tight")` · ระดับและ `mastery_stars` ของการ์ดคำนวณด้วย `tight`
- **AC-8 (TM-18)** level ของ input ใช้ mode ก่อนหน้า: Given แถวล่าสุด `mode = tight` และหัวข้อ ★★ ที่ระดับ `passed` ด้วย tight แต่ไม่ผ่านด้วย normal When เปิดห้อง Then `inputs.topics[*].level` = `passed`
- **AC-9 (TM-18)** บอกเมื่อ mode เปลี่ยน: Given แถวล่าสุด `mode = normal` และวันนี้ planner ได้ `tight` When เปิดห้อง Then `focus` ลงท้ายด้วย " · เวลาเริ่มน้อย ขอย้ายหัวข้อสำคัญน้อยไปท้าย" · Given mode เท่าเดิม หรือไม่มีแถวเดิม Then `focus` ไม่มีข้อความ mode
- **AC-10 (TM-02)** `focus` ตาม `reason_code`: ตาราง §2.4 ทุกแถว (unit ของฟังก์ชันสร้างข้อความ) · `focus` ไม่มีชื่อหัวข้ออื่นนอกจากหัวข้อที่เลือก (และหัวข้อของ `prerequisite_first`)
- **AC-11 (TM-01 · self-rating)** Given หัวข้อที่ให้ดาว 5 ยังไม่มี attempt หลังให้ดาว When เปิดห้อง Then `inputs` มี `self_rating_pending = 5` · `reason_code = self_rating_check` · ห้องให้โจทย์ของหัวข้อนั้นตามปกติ
- **AC-12 (TM-18)** skill: Given หัวข้อมี 3 แถว `topic_skills` และ `skill_coverage` มี skill หนึ่งที่ค่า = `done.min_independent_correct_per_skill` และอีก skill ที่ค่า = ค่านั้น − 1 When เปิดห้อง Then `skills_total = 3`, `skills_covered = 1` ใน `inputs`

**โจทย์ถัดไป**

- **AC-13 (TM-01, TM-18)** Given session เปิดด้วย `tight` แล้วโจทย์จบ และข้อมูลวันนี้ทำให้ `plan()` เต็มได้ `normal` When ขอโจทย์ถัดไป Then หัวข้อเลือกด้วย `tight` · แถวใหม่ `mode = tight`, `mode_changed = false`
- **AC-14 (TM-01)** หัวข้อเดิมต่อ: Given โจทย์ของหัวข้อลำดับ 1 จบ และหัวข้อยังไม่ผ่าน When ขอโจทย์ถัดไป Then หัวข้อเดิม (`continue_topic`) · Given หัวข้อผ่านแล้ว Then หัวข้อถัดไปตามลำดับ
- **AC-15 (TM-18)** อ่านแถวล่าสุดไม่ได้: Given `latest_decision` โยน `DbUnavailableError` When ขอโจทย์ถัดไป Then ยังได้โจทย์ (planner เต็ม `previous_mode = null`)

**ระดับที่เขียนตอนตอบ**

- **AC-16 (TM-18)** Given session `tight` และหัวข้อ ★★ ที่ตอบถูกจนผ่านที่ความยากของ tight แต่ไม่ผ่านที่ของ normal When ตอบถูก Then `topic_progress.level = passed` · Given อ่าน mode ไม่ได้ Then ระดับคำนวณด้วย `normal`

**DB ล่ม**

- **AC-17** `record_decision` โยน `DbUnavailableError` → ห้องเปิดครบ (`progress_card`, คำทัก, `problem`, `done`)
- **AC-18** `topic_skills` อ่านไม่ได้ → `skills_total = 0` ทุกหัวข้อ · ห้องเปิดครบ
- **AC-19** ไม่มีหัวข้อที่ความสำคัญ ≥ 1 → ไม่เรียก planner ไม่มีแถว `planner_decisions` (ห้องเปิดแบบเดิม)

**จาก self-review (Jam 2026-12-21 · ตามข้อเสนอทั้งหมด)**

- **AC-20 (TM-18)** session อื่นของ prep เดียวกัน: Given session S เปิดด้วย `normal` (แถวของ S) แล้ว session อื่นของ prep เดียวกันเขียนแถวที่ใหม่กว่าเป็น `tight` กับหัวข้ออื่น When โจทย์ของ S จบ Then หัวข้อถัดไปเลือกด้วย `normal` และหัวข้อค้างของ S · `level` ที่เขียนคำนวณด้วย `normal`
- **AC-21 (TM-18)** ไม่มีแถวของ session: Given แถวของ prep มีแต่ของ session อื่น (`tight`) When โจทย์ของ S จบ Then planner เต็ม (`previous_mode = null`, `current_topic_id = null`) · `level` ด้วย `normal`
- **AC-22 (TM-18)** ข้อมูลไม่ครบตอนเปิดห้อง: Given แถวล่าสุด `tight` และวันนี้ข้อมูลครบจะได้ mode อื่น When อ่าน `topic_progress` ไม่ได้ หรืออ่าน `topic_skills` ไม่ได้ Then `decision.mode = tight`, `mode_changed = false`, `focus` ไม่มีข้อความ mode · มีแถวบันทึก
- **AC-23 (TM-18)** คำทัก template บอก mode: Given mode เปลี่ยนจาก `normal` เป็น `tight` When `open_session` ล้มก่อน token แรก Then token คำทัก = คำทัก template + `" "` + ข้อความ mode ของ `tight` · mode ไม่เปลี่ยน → คำทัก template เดิม
- **AC-24 (TM-01, TM-18)** หัวข้อที่ mode ข้าม: Given triage (เหลือ ≤ `triage_days_left` วัน) หัวข้อ ★★ ระดับ `developing` กับหัวข้อ ★ ที่ยังไม่เริ่ม (ไม่มี ★★★) When เปิดห้อง Then planner เลือกหัวข้อ ★ (คิวของ `normal`) และได้โจทย์ที่ความยาก `one_star_final_difficulty`
- **AC-25 (TM-18)** ระดับของหัวข้อที่ mode ข้าม: Given session เป็น triage และหัวข้อ ★ ที่ผ่านแล้ว (`d_max` ถึงเป้าของ `normal`, mastery ≥ `mastery_threshold`) When โจทย์ของหัวข้อนี้จบด้วยคำตอบถูก Then `level` ที่เขียน = `passed` (ไม่ใช่ `developing`)
- **AC-26 (TM-18)** อ่านแถวของ session ไม่ได้: Given session เปิดด้วย `normal` When โจทย์จบแต่อ่าน `latest_decision` ไม่ได้ Then ยังได้โจทย์ถัดไป · ไม่มีแถวใหม่ใน `planner_decisions`
- **AC-27 (TM-18)** บันทึกหลังคำทัก: Given เปิดห้อง When ดู stream Then แถวถูกบันทึกหลัง token สุดท้ายของคำทักและก่อน event `problem` · Given ผู้ใช้ออกระหว่างคำทัก (ปิด stream) Then ไม่มีแถว

**Tenant (DB)**

- **AC-tenant (SA-06)** Given A มีแถว `planner_decisions` ของ prep P When B (tenant อื่น) เรียก `latest_decision(P)` Then `None` · Given topic_skills ของหัวข้อของ A When B นับ skill ของ prep P Then 0 · `latest_decision` คืนแถวที่ใหม่สุดของ P (`created_at`, `id` เหมือน `previous_mode` · planner-db AC-3, AC-4) และอ่าน `topic_id` จาก `decision` ได้ (null เมื่อ `no_topic`) · `latest_decision(P, session_id=S)` คืนแถวที่ใหม่สุดของ S เท่านั้น (แถวที่ใหม่กว่าของ session อื่นไม่นับ · ไม่มีแถวของ S → None)

## 5. Data changes

ไม่มี migration · ใช้ของที่มีแล้ว:

| Table | Column | ใช้ |
|---|---|---|
| `topics` | `prereq_ids` | อ่าน (ใหม่ในห้องติว) |
| `topic_skills` | นับต่อ `topic_id` | อ่าน |
| `topic_progress` | `skill_coverage` | อ่าน |
| `exam_preps` | `daily_minutes` | อ่าน |
| `planner_decisions` | ทั้งแถว (`0010`) | เขียน 1 แถวต่อการเรียก planner · อ่านแถวล่าสุด (`mode`, `decision->>topic_id`) |

## 6. API / SSE changes

ไม่มี · การ์ดและคำทักใช้ช่องเดิม (ไม่ส่ง mode ไปหน้าเว็บ)

## 7. AI calls

| Purpose | Tier | Output schema | Prompt file |
|---|---|---|---|
| `open_session` | main | free text | `prompts/open_session/v3.md` เดิม · เนื้อหาของ `focus` ยาวขึ้น (เหตุผล + mode) · ไม่ bump version (§10 ข้อ 5) |

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_planner_room.py` (ใหม่ · fake repositories ของห้องติว + fake `PlannerRepository` · `now` ตรึงค่า) | unit | AC-1 ถึง AC-9, AC-11 ถึง AC-27 |
| `tests/unit/test_room_focus.py` (ใหม่ · table-driven) | unit | AC-10 |
| `tests/integration/test_planner_db.py` (เพิ่ม test · ไม่แก้ตัวเดิม) | integration | AC-tenant, `latest_decision` |
| `tests/integration/test_room_problems_db.py` หรือไฟล์ใหม่ (นับ `topic_skills` ของ prep · `prereq_ids`, `daily_minutes`, `skill_coverage` อ่านกลับได้) | integration | AC-tenant |

test เดิมของห้องที่ assert หัวข้อจากกฎ demo (ความสำคัญมากสุดก่อน) อาจต้องแก้ input ให้ลำดับตรงกับ planner · จะแยกรายการให้ Jam อนุมัติตอน `/spec-to-tests` (§10 ข้อ 6)

## 9. Out of scope

- TM-17 หัวข้อที่ถึงรอบทวน (`review_due`) และโจทย์ `purpose = review` · ทำแล้วใน `review-due.md` (input `next_review_at`, `today`, `review_problems_used` เพิ่มจาก §2.1)
- stage machine (probe → teach → verify → practice · TM-03, TM-04) · `save_session_stage` / `tutor_sessions.current_topic_id`
- Park และ prerequisite จาก Park (TM-19) · ทำแล้วใน `tutor/park-return.md` (2026-12-24)
- ห้องติวเขียน `self_checked_at` หลังตอบโจทย์เช็คถูกครบ และจำนวนข้อของการเช็ค (`planner.self_rating_check_problems`) (§10 ข้อ 7)
- โจทย์คละแนวข้อสอบเก่าใน Final mode (ai-orchestration §2.5.4) · Final เลือกหัวข้อ ★★★ แล้วสร้างโจทย์แบบเดิม
- คำนวณนาทีต่อข้อจาก `attempts` และ `user_stats` (§10 ข้อ 3) · แผนวันนี้ (`plan_today`) · user override
- ส่ง mode ไปแสดงในหน้าเว็บ

## 10. Open questions

ตัดสินแล้ว (Jam 2026-12-21): ทุกข้อตามข้อเสนอ · ข้อ 1 (ก) · ข้อ 4 อ่าน `skill_coverage` ตามจริง

1. **หัวข้อค้าง (`current_topic_id`) มาจากไหน:** ไม่มีใครเขียน `tutor_sessions.current_topic_id` (เป็นของ stage machine) · ข้อเสนอ (ก): หัวข้อใน `decision` ของแถวล่าสุดของ `planner_decisions` (หัวข้อที่ planner เลือกครั้งก่อน · อ่านพร้อม `previous_mode` ในแถวเดียว) · (ข) หัวข้อของโจทย์ล่าสุดที่ยังไม่จบ · (ค) เขียน `current_topic_id` ด้วย `save_session_stage` ตอนนี้เลย (stage = null)
2. **mode กลาง session:** ai-orchestration §2.5.2 บอก mode ครั้งเดียวตอนเปิดห้อง · ถ้าโจทย์ถัดไปคำนวณ mode ใหม่ mode อาจเปลี่ยนกลาง session (หัวข้อผ่าน → need ลด) โดยไม่มีใครบอก และ `previous_mode` (แถวล่าสุด) จะกลืนการเปลี่ยนนั้น · ข้อเสนอ: mode คงที่ทั้ง session (§2.3 ข้อ 2) · เปลี่ยนได้ตอนเปิดห้องครั้งถัดไปและบอกตอนนั้น · ต้องเพิ่มฟังก์ชันใน `planner.py` ที่เลือกหัวข้อด้วย mode ที่ให้มา (หรือใช้ `next_topic` ตรง + คำนวณ need/available ด้วยฟังก์ชันเดิม)
3. **นาทีต่อข้อ:** `attempts.seconds_to_answer` และ `user_stats` ยังไม่มีใครเขียน · ข้อเสนอ: ส่ง null (ใช้ `planner.default_minutes_per_problem`) ใน PR นี้ · เขียน `seconds_to_answer` เป็นงานแยก
4. **`skills_covered` เป็น 0 ทุกหัวข้อ** เพราะ `skill_coverage` ยังไม่มีใครเขียน · need จึงนับทุก skill ของหัวข้อที่ยังไม่ผ่าน (ประเมินสูงสำหรับหัวข้อ `developing` · mode อาจเป็น tight เร็วกว่าที่ควร) · ข้อเสนอ: อ่านตามจริง (ซื่อตรงกับ spec planner) และจดไว้ · หรือ นับ `skills_covered = 0` แต่ใช้ `skills_total = 1` จนกว่าจะมี coverage (need เท่ากับ "หัวข้อละ 1 skill")
5. **เหตุผลและ mode ใน `focus` โดยไม่แก้ prompt:** `open_session/v3` บอกให้ใช้ "its reason (its importance and level)" · ข้อเสนอ: ต่อท้ายเหตุผลและข้อความ mode ใน `focus` (§2.4) ไม่ bump prompt (golden set ของ `open_session` ยังไม่มี · อยู่ในงาน "golden set ของ prompt ในห้องติว") · ทางเลือก: `open_session/v4` แยก input `reason` และ `mode_change` + eval
6. **test เดิมของห้องติว** ที่เลือกหัวข้อด้วยกฎ demo อาจเลือกต่างไปเมื่อใช้ planner (AC-2) · ข้อเสนอ: แก้เฉพาะ input (ลำดับ/ความสำคัญ) ให้ผลเท่าเดิม ไม่แก้สิ่งที่ assert · ส่งรายการให้ Jam อนุมัติก่อนแก้
7. **โจทย์เช็ค self-rating:** self-rating-stars §2.6 ข้อ 6 ให้ห้องติวเขียน `self_checked_at` "พร้อม planner" · ข้อเสนอ: PR นี้แค่ส่ง `reason_code = self_rating_check` และให้โจทย์ตามปกติ · การนับข้อเช็คและเขียน `self_checked_at` ไปพร้อม stage machine (ต้องรู้ว่าอยู่ในช่วงเช็ค)

## 11. Spec changes needed

| ไฟล์ | แก้อะไร | ใคร |
|---|---|---|
| `specs/features/planner/planner.md` §9, §11 | การต่อเข้าห้องติวไม่ใช่ out of scope แล้ว (ชี้มาที่ spec นี้) | Jam · PR นี้ |
| `specs/features/planner/planner-db.md` | เพิ่ม `latest_decision(prep_id, session_id=None) -> (mode, topic_id) \| None` (แถวเดียวกับ `previous_mode` · กรองด้วย session เมื่อให้มา) | Jam · PR นี้ · Junior ดูย้อนหลัง |
| `specs/features/tutor/room-problems-db.md` §2.2 ข้อ 3–4 | หัวข้อมาจาก planner · `focus` ตาม §2.4 ของ spec นี้ · mode ของ session แทน `normal` | Jam · PR นี้ |
| `specs/features/planner/topic-progress-db.md` §2.2 ข้อ 3 | `level` คำนวณด้วย mode ของ session (§2.5) | Jam · PR นี้ |
| `specs/features/planner/self-rating-stars.md` §2.6 ข้อ 6 | ส่วนเขียน `self_checked_at` เลื่อนไปพร้อม stage machine (ถ้า §10 ข้อ 7 ตามข้อเสนอ) | Jam · PR นี้ |
| ไฟล์กลาง (`api.md`, `config/*.yaml`, `requirements.md`) | ไม่แตะ | — |
