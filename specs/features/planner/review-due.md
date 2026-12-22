# Feature: planner หยิบหัวข้อที่ถึงรอบทบทวน · ห้องติวให้โจทย์ review

| | |
|---|---|
| Area | planner |
| Requirements | TM-17 (หัวข้อที่ผ่านแล้วต้องกลับมาทวนตามรอบ · ครึ่งหลัง: หยิบหัวข้อที่ถึงรอบและให้โจทย์ทวน) · TM-01 (ระบบเลือกหัวข้อเอง) · TM-02 (เหตุผลสั้นๆ) |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (เพิ่มเมธอดใน `app/db/room_problems.py` ของ Junior · §11) |
| Status | approved 2026-12-21 (Jam · §10 ข้อ 1–6 ตามข้อเสนอ: ข้อ 1 (ก)) · implemented 2026-12-21 |
| Related system spec | ai-orchestration.md §2.5.3 ข้อ 1, §2.5.5 · learning-model.md §3 · `specs/features/planner/spaced-review.md` (ครึ่งแรก: ตั้งรอบ · §9 บอกว่าครึ่งนี้เป็น PR ถัดไป) · `planner.md` §2.1, §2.3, §2.3a, §2.4 · `planner-room.md` §2.1–2.4 · `tutor/room-problems-db.md` §2.3 (สร้างโจทย์) · `config/learning.yaml` `spacing.review_slots_at_session_start` |

## 1. Context

#201 (`spaced-review.md`) ตั้งรอบทวนของหัวข้อที่ผ่านแล้วลง `topic_progress.review_step` / `next_review_at` และอ่าน `problems.purpose = 'review'` ตอนตอบ แต่ยังไม่มีใครอ่าน `next_review_at` และไม่มีใครสร้างโจทย์ `review` รอบที่ตั้งไว้จึงไม่มีผล · #202 (`planner-room.md`) ให้ห้องติวเลือกหัวข้อด้วย planner แล้ว · feature นี้เพิ่มกฎข้อแรกของ topic queue (ai-orchestration §2.5.3 ข้อ 1 "Review due: สูงสุด 2 ข้อตอนต้น session หัวข้อละ 1 โจทย์") ให้ planner และให้ห้องติวสร้างโจทย์ `purpose = review` ของหัวข้อนั้น · การตั้งรอบถัดไปหลังตอบใช้โค้ดของ #201 ตามเดิม ไม่แก้

## 2. Behavior

ทุกค่าอ่านจาก `LearningConfig` · ไม่มีตัวเลขในโค้ด · planner เป็น code ล้วน (CLAUDE.md ข้อ 1)

### 2.1 input ใหม่ของ planner (planner.md §2.1)

1. `PlanTopic.next_review_at: date | None` = `topic_progress.next_review_at` (ไม่มีแถว → null)
2. `PlanFacts.today: date` = วันนี้ตามเวลา Bangkok (`bangkok_today(now)` · ตัวเดียวกับที่ใช้นับ `days_left` และตั้งรอบใน #201)
3. `PlanFacts.review_problems_used: int` = จำนวนโจทย์ `purpose = 'review'` ของ session นี้ (ทุกโจทย์ ทั้งที่จบและยังไม่จบ · §10 ข้อ 5) · ตอนเปิดห้อง session ใหม่ = 0 โดยไม่ต้องอ่าน
4. ค่าเริ่มต้นของ 1–3 (`None`, ไม่บังคับ, `0`) ทำให้ผลของ `plan()` เท่าเดิมทุกกรณีเมื่อไม่มีรอบ (test เดิมของ planner ไม่ต้องแก้)

### 2.2 กฎใหม่ของ planner · ถึงรอบทบทวน (planner.md §2.3 ข้อ 0 ใหม่ · ai-orchestration §2.5.3 ข้อ 1)

1. **หัวข้อที่ถึงรอบ** = หัวข้อที่ `stars ≥ 1`, `level = passed`, `next_review_at` ไม่ null และ `next_review_at ≤ today` (เลยกำหนดก็นับ · §10 ข้อ 4) · หัวข้อที่ไม่ `passed` ไม่นับแม้มีวันที่ (กันข้อมูลค้าง · #201 ล้างรอบเมื่อหลุดจาก passed อยู่แล้ว)
2. **กรองตาม mode** (§10 ข้อ 1): `normal` และ `tight` → ทุกหัวข้อที่ถึงรอบ · `triage` → เฉพาะ ★★★ · `final` → ไม่มี (Final ทวนทุก ★★★ ด้วย `final_review` อยู่แล้ว · ai-orchestration §2.5.5)
3. **slot:** มีหัวข้อที่ถึงรอบหลังข้อ 2 และ `review_problems_used < spacing.review_slots_at_session_start` → เลือกหัวข้อที่ `next_review_at` เก่าสุด (เท่ากัน → `order_index`) · `reason_code = review_due` · `reason_topic_id` = `current_topic_id` (หัวข้อค้างที่การทวนแทรก · null ได้ · AC-19)
4. ข้อนี้มาก่อนทุกข้อของ §2.3 (หัวข้อค้าง, final, prerequisite) และ §2.3a (self-rating) · ยกเว้น `no_topic` (ไม่มีหัวข้อ ★ ≥ 1 ก็ไม่มีหัวข้อที่ถึงรอบ)
5. **หัวข้อละ 1 โจทย์** ไม่ต้องนับเพิ่ม: ตอบโจทย์ review ที่นับใน BKT แล้ว #201 ย้าย `next_review_at` ไปวันหลัง (ถูก) หรือล้างรอบ (ผิด) หัวข้อจึงไม่ถึงรอบอีกในวันเดียวกัน · ตอบแบบไม่ independent (ใช้ hint) ไม่มี write → หัวข้อยังถึงรอบ แต่ใช้ slot ไปแล้ว 1 (ข้อ 3)
6. **mode ไม่เปลี่ยน:** `need` ของ §2.2 ใน planner.md ไม่นับโจทย์ทวน (หัวข้อที่ผ่านแล้วไม่อยู่ใน need · §9)
7. `plan_in_mode` (planner-room §2.3) ใช้กฎเดียวกัน · `next_topic` ได้ `today` และ `review_problems_used` ผ่าน `PlanFacts` (หรือ argument ใหม่ · ตัดสินตอน implement โดยไม่เปลี่ยนผล)

### 2.3 ห้องติว (planner-room.md §2.1–2.3)

1. **input:** ส่ง `next_review_at` ของแต่ละหัวข้อ (`ProgressFacts.next_review_at` · อ่านอยู่แล้วใน `list_progress`) · `today` จาก `now` ของ request · `review_problems_used`: เปิดห้อง = 0 · โจทย์ถัดไป = `ProblemRepository.review_problems(session_id)` ใหม่ (นับแถว `problems` ของ session ที่ `purpose = 'review'` · ผ่าน JWT ของผู้ใช้ · §11)
2. **นับไม่ได้ (DB ล่ม)** → `review_problems_used = spacing.review_slots_at_session_start` (ถือว่าใช้ slot หมด ไม่ให้เกินจำนวน · §10 ข้อ 5) · log แล้วไปต่อ · **ข้อจำกัดที่รู้แล้ว (self-review · Jam 2026-12-22):** โจทย์ review ที่ใช้ซ้ำจาก session ก่อน (ข้อ 3 ทางแรก) ยังผูกกับ `session_id` เดิม จึงไม่ถูกนับใน session นี้ · session นั้นได้ทวนได้ถึง S + 1 ข้อ (เกินได้ไม่เกิน 1 ข้อ: แต่ละ session เหลือโจทย์ค้างได้ข้อเดียว) · ไม่แก้เพราะเกิดน้อยและทวนเกินไม่เสียหาย · ถ้าต้องแก้ทีหลัง: นับการ์ดโจทย์ `purpose = review` ใน `messages` ของ session
3. **โจทย์ของ `review_due`:**
   - หัวข้อมีโจทย์ `review` ที่ยังไม่จบ (`open_problem` ของหัวข้อ เป็น `purpose = 'review'`) → ใช้ข้อนั้น (ผู้ใช้ออกกลางข้อทวน)
   - หัวข้อมีโจทย์ที่ยังไม่จบแต่ไม่ใช่ `review` → ไม่ใช้ข้อนั้น สร้างโจทย์ใหม่ (§10 ข้อ 2) · **หลังบันทึกโจทย์ review สำเร็จ ปิดข้อเดิม** (`end_problem` · ไม่มี attempt · BKT ไม่เปลี่ยน) เพราะห้องหาโจทย์ที่รอคำตอบจากโจทย์ค้างล่าสุดของ prep (`session_problem`) ข้อเดิมที่ไม่ได้แสดงใน session นี้จะถูกตรวจแทนได้เมื่อไม่มีโจทย์ถัดไป (self-review · Jam 2026-12-22) · ปิดไม่ได้ → log แล้วไปต่อ · สร้างโจทย์ review ไม่ได้ → ปิดข้อเดิมเหมือนกัน (ห้องส่ง `no_problem` จึงไม่ได้แสดงข้อเดิม ถ้าไม่ปิด ข้อความถัดไปจะถูกตรวจกับข้อที่ผู้ใช้ไม่เห็น · self-review รอบ 2 · Jam 2026-12-22 · AC-21) · ครั้งถัดไปหัวข้อยังถึงรอบ จึงลองสร้างโจทย์ review ใหม่
   - ไม่มี → สร้างโจทย์ใหม่แบบเดิม (`generate_problem` + SymPy verify · room-problems-db §2.3) ด้วย `purpose = 'review'` และความยาก = `session_target(stars, mode)` (ความยากเป้าหมายที่หัวข้อผ่าน · planner-room §2.2 ข้อ 2 · §10 ข้อ 3)
   - สร้างไม่ได้ → เหมือนเดิม (ไม่มีโจทย์ · `no_problem` ตอนเปิดห้อง · ไม่มีโจทย์ถัดไปกลาง session)
4. **reason อื่น:** เหมือนเดิมทุกอย่าง (`purpose` = `practice` ถ้าหัวข้อเคยมีโจทย์ ไม่งั้น `probe` · ใช้โจทย์ค้างทุกแบบ)
5. **บันทึก** `planner_decisions` เหมือน planner-room §2.2 ข้อ 4 และ §2.3 ข้อ 3 (`reason_code = review_due` · `inputs` มี `next_review_at`, `today`, `review_problems_used`)
6. **ตอบโจทย์ review:** ไม่แก้ · `record_check` เห็น `purpose = 'review'` แล้วตั้งรอบตาม spaced-review §2.2 ข้อ 2 (ถูก → รอบ k+1 · ผิด → ลด mastery ล้างรอบ หัวข้อเป็นหัวข้อค้างของ session · ai-orchestration §2.5.5 "กลับเข้า queue ในลำดับที่ 2")

### 2.4 `focus` (planner-room §2.4)

| `reason_code` | เหตุผล |
|---|---|
| `review_due` | ถึงรอบทบทวน |

ระดับในส่วนที่ 3 ของ `focus` เป็น "ผ่าน" (`LEVEL_NAMES` เดิม) · ไม่บอกรอบที่เท่าไหร่หรือวันที่นัด (TM-02 · ไม่บอกแผน)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (domain) | `PlanTopic.next_review_at: date \| None` · `PlanFacts.today: date` · `PlanFacts.review_problems_used: int` | `2027-01-05`, `2027-01-05`, `0` |
| Output (domain) | `PlannerDecision.reason_code = "review_due"`, `topic_id` = หัวข้อที่ถึงรอบ | `review_due`, `<uuid>` |
| Input (repo) | `review_problems(session_id: UUID) -> int` | `1` |
| Output (ห้อง) | โจทย์ใน `problems` ที่ `purpose = 'review'` · event `problem` ที่ `purpose = "review"` | `{problem_id, text_latex, difficulty: 3, purpose: "review"}` |

## 4. Acceptance criteria

ค่า slot = `spacing.review_slots_at_session_start` (S) · วันที่ตาม Bangkok · ทุก mode ที่ไม่ได้ระบุคือ `normal`

**Planner (domain · pure)**

- **AC-1 (TM-17)** happy path: Given หัวข้อ A `passed`, `next_review_at = today` และหัวข้อ B `not_started` ลำดับก่อน A When `plan` (`review_problems_used = 0`) Then `topic_id = A`, `reason_code = review_due`, `reason_topic_id = null`
- **AC-2 (TM-17 · boundary วันที่)** `next_review_at` = `today − 1` (เลยกำหนด) → `review_due` · `= today` → `review_due` · `= today + 1` → ไม่ใช่ (`next_in_order` ของ B)
- **AC-3 (TM-17 · boundary slot)** `review_problems_used` = S − 1 → `review_due` · = S → ไม่ใช่ · = S + 1 → ไม่ใช่
- **AC-4 (TM-17)** มาก่อนกฎอื่น: Given หัวข้อที่ถึงรอบ และ (ก) `current_topic_id` เป็นหัวข้อค้าง `developing` (ข) หัวข้อถัดไปมี prerequisite ที่ยังไม่ผ่าน (ค) หัวข้อถัดไปมี self-rating ≥ `planner.self_rating_check_from_stars` When `plan` Then `review_due` ทั้ง 3 กรณี
- **AC-5 (TM-17)** หลายหัวข้อถึงรอบ: `next_review_at` เก่าสุดก่อน · วันเท่ากัน → `order_index` น้อยกว่า
- **AC-6 (TM-17)** ไม่ `passed` แต่มี `next_review_at ≤ today` (`developing`) → ไม่ใช่ `review_due` · `stars = 0` (`level = passed`, ถึงรอบ) → ไม่ใช่
- **AC-7 (TM-17)** ตาม mode: Given หัวข้อ ★ และ ★★★ ที่ถึงรอบ (★ วันเก่ากว่า) · `tight` → ★ (`review_due`) · `triage` → ★★★ (`review_due`) · triage ที่ถึงรอบแค่ ★★ → ไม่ใช่ `review_due` · `final` → `final_review` แม้มีหัวข้อที่ถึงรอบ
- **AC-8 (TM-17)** `plan_in_mode` ใช้กฎเดียวกัน (AC-1, AC-3 ผ่าน `plan_in_mode` ด้วย mode ที่ให้)
- **AC-9 (TM-17)** ไม่มีหัวข้อไหนมี `next_review_at` → ผลเท่ากับก่อน feature นี้ (test เดิมของ `test_planner.py` ผ่านโดยไม่แก้)

**ห้องติว (unit · fake repositories)**

- **AC-10 (TM-17, TM-02)** เปิดห้อง: Given หัวข้อ `passed` ที่ `next_review_at = today` When เปิดห้อง Then มีแถวใหม่ใน `problems` ของหัวข้อนั้น `purpose = 'review'` · `difficulty = session_target(stars, mode)` · event `problem` มี `purpose = "review"` · `focus` ลงท้าย `"· ถึงรอบทบทวน"` · `planner_decisions` บันทึก `reason_code = review_due`
- **AC-11 (TM-17)** โจทย์ค้างของหัวข้อ: (ก) โจทย์ `practice` ที่ยังไม่จบของหัวข้อที่ถึงรอบ → สร้างโจทย์ `review` ใหม่ ไม่ใช้ข้อเดิม (ข) โจทย์ `review` ที่ยังไม่จบ → ใช้ข้อนั้น ไม่สร้างใหม่ · (ก) ข้อ `practice` เดิมถูกปิดหลังสร้างโจทย์ review (§2.3 ข้อ 3 · self-review)
- **AC-12 (TM-17)** ทวนถูกแล้วไปหัวข้อที่ถึงรอบถัดไป: Given หัวข้อ A และ C ถึงรอบ · session มีโจทย์ review ของ A 1 ข้อ When ตอบ A ถูก Then โจทย์ถัดไปเป็น `review` ของ C (ถ้า S ≥ 2) · `review_problems` ถูกอ่านด้วย session นี้
- **AC-13 (TM-17 · slot หมด)** Given session มีโจทย์ review แล้ว S ข้อ และยังมีหัวข้อที่ถึงรอบ When ตอบข้อล่าสุดจบ Then โจทย์ถัดไปไม่ใช่ `review` (เลือกด้วยกฎเดิม)
- **AC-14 (TM-17)** ทวนผิด: Given โจทย์ review ของ A (`review_step = 1`) และไม่มีหัวข้ออื่นถึงรอบ When ตอบผิด Then (#201) A ลดลงเป็น `developing` และล้างรอบ · โจทย์ถัดไปเป็นของ A ด้วย `continue_topic` และ `purpose` ไม่ใช่ `review` · หัวข้อค้างมาจากแถว `review_due` จริง: แถวนั้นเก็บหัวข้อที่ทวน (`decision.topic_id`) ไว้ด้วย ถ้าหัวข้อที่ทวนไม่ `passed` แล้ว (ทวนผิด) หัวข้อค้าง = หัวข้อที่ทวน ไม่งั้น = `reason_topic_id` (AC-19) (self-review รอบ 2 · Jam 2026-12-22)
- **AC-15 (TM-17)** วันตาม Bangkok: Given `now` = 2027-01-01 17:30 UTC (= 2027-01-02 00:30 Bangkok) และ `next_review_at = 2027-01-02` When เปิดห้อง Then `review_due` · `next_review_at = 2027-01-03` → ไม่ใช่
- **AC-16 (TM-17)** นับโจทย์ review ไม่ได้ (DB ล่ม) กลาง session → ไม่มี `review_due` (ถือว่า slot หมด) · ยังได้โจทย์ถัดไปตามกฎเดิม · stream จบตามปกติ
- **AC-17 (TM-17)** ตอบโจทย์ review ที่ห้องสร้าง ถูก → `topic_progress.review_step` + 1 และ `next_review_at` ตามสูตร (ยืนยันว่า `purpose` ที่สร้างตรงกับที่ #201 อ่าน · ไม่แก้โค้ดของ #201)
- **AC-18 (TM-17)** สร้างโจทย์ review ไม่ได้ (`generate_problem` ล้มครบทุกรอบ) ตอนเปิดห้อง → `no_problem` เหมือนเดิม · มีแถว `planner_decisions` (`review_due`)
- **AC-19 (TM-17, TM-01)** ทวนแล้วกลับมาทำหัวข้อค้าง: Given หัวข้อค้าง B (`developing` · ไม่ใช่หัวข้อแรกตามลำดับ) จากแถวล่าสุดของ prep และหัวข้อ A ถึงรอบ When เปิดห้อง (`review_due` A) แล้วตอบ A ถูก Then โจทย์ถัดไปเป็นของ B ด้วย `continue_topic` · planner: `review_due` เก็บหัวข้อค้างไว้ใน `reason_topic_id` · DB: `latest_decision` คืน `mode` ของแถวล่าสุด และหัวข้อค้าง = `decision.reason_topic_id` เมื่อแถวนั้นเป็น `review_due` ไม่งั้น `decision.topic_id` · แถว `review_due` คืนหัวข้อที่ทวน (`review_topic_id` = `decision.topic_id`) ด้วย ให้ห้องใช้ตาม AC-14 (แถวเดียว · ใช้ได้ทั้งแบบ prep และแบบ session ที่เปิดด้วยการทวน) (self-review · Jam 2026-12-22)
- **AC-20 (TM-17)** ไม่มีโจทย์ค้างที่ไม่ได้แสดง: Given หัวข้อที่ถึงรอบมีโจทย์ `practice` P1 ค้างจาก session ก่อน When เปิดห้อง (สร้างโจทย์ review R · ปิด P1) แล้วตอบ R ถูก และสร้างโจทย์ถัดไปไม่ได้ Then ไม่มีโจทย์ที่รอคำตอบ (`session_problem` = null · ข้อความถัดไปไม่ถูกตรวจกับ P1)
- **AC-21 (TM-17)** สร้างโจทย์ review ไม่ได้ก็ปิดข้อเดิม: Given หัวข้อที่ถึงรอบมีโจทย์ `practice` P1 ค้างจาก session ก่อน และ `generate_problem` ล้มครบทุกรอบ When เปิดห้อง Then ไม่มี event `problem` · P1 ถูกปิด · `session_problem` = null (self-review รอบ 2 · Jam 2026-12-22)

**Tenant (DB)**

- **AC-tenant (SA-06)** Given session S ของ A มีโจทย์ `review` 2 ข้อ และ `practice` 1 ข้อ When A เรียก `review_problems(S)` Then 2 · When B (tenant อื่น) เรียก `review_problems(S)` Then 0 · `latest_decision` (AC-19): แถวล่าสุดเป็น `review_due` → `mode` ของแถวนั้น และ `topic_id` = `reason_topic_id` ของแถวนั้น · `review_topic_id` = `topic_id` ของแถวนั้น (AC-14) ทั้งแบบ prep และแบบ session · แถวอื่น `review_topic_id` = null

## 5. Data changes

ไม่มี migration · ใช้ของที่มีแล้ว:

| Table | Column | ใช้ |
|---|---|---|
| `topic_progress` | `next_review_at` (`0001` · เขียนโดย #201) | อ่าน (ผ่าน `list_progress` เดิม) |
| `problems` | `purpose` (check มี `'review'` แล้วใน `0001`) | เขียน `'review'` ครั้งแรก · นับต่อ session |
| `planner_decisions` | `reason_code` (text ไม่มี check) | เขียนค่าใหม่ `review_due` |

## 6. API / SSE changes

ไม่มี · event `problem` มี `purpose: "review"` อยู่ใน api.md §2.2 และ `apps/web/lib/api-schema.ts` แล้ว · หน้าเว็บรู้จักค่า `review` แล้ว (`ChatRoom.tsx` `PURPOSES`)

## 7. AI calls

| Purpose | Tier | Output schema | Prompt file |
|---|---|---|---|
| `generate_problem` | ตามเดิม | `GenerateProblemResult` เดิม | `prompts/generate_problem/` เดิม · input เดิม (ไม่ส่ง `purpose` ให้ model) · ไม่ bump |
| `open_session` | main | free text | `prompts/open_session/v3.md` เดิม · `focus` มีเหตุผลใหม่ 1 แบบ · ไม่ bump (เหมือน planner-room §10 ข้อ 5) |

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_planner_review.py` (ใหม่ · table-driven บน `plan` / `plan_in_mode` · cfg จาก fixture) | unit | AC-1 ถึง AC-9 |
| `tests/unit/test_review_due_room.py` (ใหม่ · fake ของ `test_planner_room.py` + `review_problems` · `now` ตรึงค่า) | unit | AC-10 ถึง AC-21 |
| `tests/unit/test_room_focus.py` (เพิ่มแถว · ไม่แก้แถวเดิม) | unit | AC-10 (`focus`) |
| `tests/integration/test_review_due_db.py` (ใหม่ · local Supabase) | integration | AC-tenant |

fake `PlannerProblemRepo` และ `FakeProblemRepo` ต้องมี `review_problems` (helper · ไม่แก้ assert · จะขอ Jam อนุมัติตอน `/spec-to-tests` เหมือน #202)

## 9. Out of scope

- Final mode: ทวน ★★★ ด้วย `final_review` อยู่แล้ว · ไม่มี `review_due` ใน final (§2.2 ข้อ 2)
- Interleaving ทุก 4 ข้อใน Practice (ai-orchestration §2.5.4 · Could)
- นับเวลาทวนใน `need` ของ mode (โจทย์ทวนไม่เกิน S ข้อต่อ session · ถ้าต้องนับทีหลังให้เพิ่มใน planner.md §2.2)
- backfill หัวข้อ `passed` ที่ไม่มีรอบ (spaced-review §9 ข้อจำกัดที่รู้แล้ว)
- user override ("อยากทวนเรื่อง X"), stage machine, buddy (TM-05), Park (TM-19)
- บอกผู้ใช้ว่าเหลือกี่หัวข้อที่ถึงรอบ หรือแสดงรอบในหน้าเว็บ

## 10. Open questions

ตัดสินแล้ว (Jam 2026-12-21): ทุกข้อตามข้อเสนอ · ข้อ 1 (ก)

1. **หัวข้อที่ถึงรอบใน mode ที่ตัดหัวข้อ:** ai-orchestration §2.5.3 วาง review ไว้ข้อ 1 ก่อน "ข้ามหัวข้อที่ mode ตัด" (ข้อ 5) จึงไม่ได้บอกว่า mode ตัดหัวข้อที่ถึงรอบด้วยไหม · ข้อเสนอ (ก): normal/tight ทวนทุกหัวข้อ · triage ทวนเฉพาะ ★★★ (เวลาน้อยให้ใช้กับหัวข้อสำคัญ · ★★ ที่ผ่านแล้วไม่อยู่ในผู้สมัครของ triage อยู่แล้ว) · final ไม่มี review (Final ทวน ★★★ ทั้งหมดอยู่แล้ว) · (ข) ทวนทุกหัวข้อทุก mode ยกเว้น final · (ค) ใช้ผู้สมัครของ mode (planner.md §2.3 ข้อ 1) ตรงๆ: triage ทวนแค่ ★★★ เหมือน (ก) แต่ final ทวน ★★★ ด้วย `review_due`
2. **โจทย์ค้างของหัวข้อที่ถึงรอบ:** ห้องติวใช้โจทย์ค้าง (`open_problem`) ก่อนเสมอ ถ้าใช้ข้อ `practice` ค้างเป็นข้อทวน `purpose` จะไม่ใช่ `review` และ #201 จะไม่ตั้งรอบถัดไป · ข้อเสนอ: ใช้โจทย์ค้างเฉพาะที่เป็น `review` · ข้อค้างแบบอื่นปล่อยไว้ (ใช้ได้ตอนหัวข้อถูกเลือกด้วยเหตุผลอื่น) · ทางเลือก: ปิดข้อค้างเดิมก่อนสร้างข้อทวน (ต้องเขียน `ended_at` โดยไม่มี attempt) · **เปลี่ยนหลัง self-review (Jam 2026-12-22): ปิดข้อเดิมหลังบันทึกโจทย์ review สำเร็จ** (§2.3 ข้อ 3 · AC-20) · **รอบ 2: สร้างไม่ได้ก็ปิด** (AC-21)
3. **ความยากของโจทย์ทวน:** ai-orchestration §2.5.4 ไม่มีแถวของ review · ข้อเสนอ: `session_target(stars, mode)` = ความยากเป้าหมายที่หัวข้อผ่าน (ทวนแล้วยังทำได้ที่ระดับที่ผ่าน · ถ้าต่ำกว่าเป้า `mastery_eff` ถูกเพดาน และ `level()` อาจไม่ให้ `passed`) · ทางเลือก: ต่ำกว่าเป้า 1 ระดับ (ทวนเบาๆ)
4. **รอบที่เลยกำหนด:** ผู้ใช้ไม่ได้เข้ามาในวันที่นัด · ข้อเสนอ: นับว่าถึงรอบ (`next_review_at ≤ today`) และเรียงเก่าสุดก่อน · ตอบแล้ว #201 นัดรอบถัดไปจากวันที่ทวนจริง · ทางเลือก: ข้ามรอบที่เลยเกิน N วัน (ต้องเพิ่มค่าใน config)
5. **นับ slot จากอะไร:** ข้อเสนอ: จำนวนโจทย์ `purpose = 'review'` ใน `problems` ของ session (ข้อมูลจริงของสิ่งที่ให้ไป · ไม่ขึ้นกับว่าบันทึก decision สำเร็จไหม) · นับไม่ได้ → ถือว่า slot หมด (ไม่ทวนเกิน S) · ทางเลือก: นับแถว `planner_decisions` ที่ `reason_code = review_due` ของ session
6. **"ตอนต้น session":** ข้อเสนอ: ทวนได้ตลอด session ตราบที่ slot ยังเหลือ (หัวข้อที่ถึงรอบรู้ตั้งแต่เปิดห้อง จึงมาก่อนอยู่แล้ว · กรณีเดียวที่มาทีหลังคือข้ามเที่ยงคืนกลาง session) · ทางเลือก: ทวนเฉพาะก่อนโจทย์แรกที่ไม่ใช่ review ของ session

## 11. Spec changes needed

ทำแล้วใน PR นี้ (planner.md, planner-room.md, spaced-review.md, room-problems-db.md) · implement พบเพิ่ม: `_json` ของ `app/db/planner.py` (ของ Junior) ต้องแปลง `date` เป็น ISO text ไม่งั้น insert `planner_decisions` พังเมื่อ `inputs` มี `next_review_at` / `today` (แก้แล้ว · test `test_TM17_planner_inputs_keep_days_as_iso_text`) · `test_planner_repository.py` (ของ Junior) facts มี 2 key ใหม่ (Jam ok 2026-12-21)

| ไฟล์ | เปลี่ยน | ใคร |
|---|---|---|
| `specs/features/planner/planner.md` §2.1, §2.3 (ข้อ 0 ใหม่), §2.4 | `PlanTopic.next_review_at`, `PlanFacts.today`, `PlanFacts.review_problems_used` · กฎ `review_due` (ชี้มาที่ spec นี้) · `reason_code` ใหม่ · ข้อ 6 "spaced review มาแทนใน S6" ชี้มาที่ spec นี้ | Jam · PR นี้ |
| `specs/features/planner/planner-room.md` §2.1, §2.4, §9 | input ใหม่ · แถว `review_due` ในตาราง `focus` · ข้อ TM-17 ออกจาก out of scope | Jam · PR นี้ |
| `specs/features/planner/spaced-review.md` §9 | "PR ถัดไป" ชี้มาที่ spec นี้ | Jam · PR นี้ |
| `specs/features/tutor/room-problems-db.md` §2.3 | `purpose = review` สำหรับ `review_due` และไม่ใช้โจทย์ค้างที่ไม่ใช่ review | Jam · PR นี้ |
| `app/db/room_problems.py` (ของ Junior) | `ProblemRepository.review_problems(session_id) -> int` ใหม่ | Jam เขียน · บอก Junior ในแชทกลุ่มตอนเปิดเทอม |

ไม่แก้ `specs/system/*`, `config/*.yaml` หรือ `requirements.md`
