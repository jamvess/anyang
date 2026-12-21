# Feature: ทบทวนตามรอบ · ตั้งรอบทวนของหัวข้อที่ผ่านแล้ว

| | |
|---|---|
| Area | planner |
| Requirements | TM-17 (หัวข้อที่ผ่านแล้วต้องกลับมาทวนตามรอบที่คำนวณจากวันที่เหลือก่อนสอบ · ทวนผิดให้ลดระดับ) |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลังหลังเปิดเทอม (การเขียน `topic_progress`) |
| Status | approved 2026-12-21 (Jam · §10 ข้อ 1–5 ตามข้อเสนอ · ช่วงปิดเทอม) |
| Related system spec | `learning-model.md` §3 (สูตรและตัวอย่าง), §4 (ระดับ) · `ai-orchestration.md` §2.5.3 ข้อ 1, §2.5.5 · `topic-progress-db.md` §2 (BKT ทีละ attempt) · `room-answers-db.md` §2.2 ข้อ 4 (`record_check`) · `planner.md` §9 (TM-17 อยู่นอก PR นั้น) · `data-model.md` `topic_progress` · `config/learning.yaml` `spacing:` |

## 1. Context

หัวข้อที่ผ่านแล้ว (`level = passed`) ตอนนี้ไม่มีใครนำกลับมาทวน ผู้เรียนจึงลืมก่อนวันสอบได้ TM-17 ให้ตั้งรอบทวนจากวันที่เหลือก่อนสอบ (`learning-model.md` §3) feature นี้เป็นครึ่งแรก: **คำนวณและบันทึกรอบ** ลง `topic_progress.review_step` / `next_review_at` ทุกครั้งที่หัวข้อผ่าน และทุกครั้งที่ตอบโจทย์ทวน · ครึ่งหลัง (PR ถัดไป) ให้ planner หยิบหัวข้อที่ถึงรอบตอนต้น session และห้องติวออกโจทย์ `purpose = review` · ตั้งรอบไว้โดยยังไม่มีใครอ่านไม่ทำให้อะไรเปลี่ยนในห้องติว

## 2. Behavior

### 2.1 สูตร (`app/domain/spacing.py` · ฟังก์ชันล้วน ไม่มี I/O)

ค่าทุกตัวอ่านจาก `config/learning.yaml` `spacing:` (`SpacingConfig` ใน `settings.py`) ห้ามมีตัวเลขในโค้ด

1. `gap(k) = round_half_up(first_gap_days × growth_factor^(k−1))` วัน สำหรับ k ≥ 1 · `round_half_up(x) = floor(x + 0.5)` (ห้ามใช้ `round()` ของ Python · learning-model §3) · ค่าปัจจุบันให้ 1, 3, 6, 16, …
2. `limit(days_left) = max(min_gap_days, max_gap_ratio_of_days_left × days_left)`
3. `next_round(k, today, exam_date)` → วันที่ของรอบที่ k หรือ None:
   - `days_left = exam_date − today` (นับ ณ วันที่ตั้งรอบ ไม่ใช่วันที่ผ่าน · learning-model §3)
   - `gap(k) > limit(days_left)` → None (หยุดตั้งรอบ · หัวข้อนี้ถูกทวนอีกครั้งใน Final mode ของ planner)
   - `today + gap(k) ≥ exam_date` → None (รอบที่เลยวันสอบถูกตัดทิ้ง · ai-orchestration §2.5.5 · ดู §10 ข้อ 3)
   - อื่นๆ → `today + gap(k)`
4. ผลลัพธ์เป็น `ReviewSchedule(step, next_review_at)`: `step` = k ของรอบที่นัดไว้ · ไม่มีรอบ → `ReviewSchedule(0, None)`

### 2.2 เมื่อไรตั้งหรือเปลี่ยนรอบ (`DbRoomState._progress_step` · ต่อจาก BKT ของ `topic-progress-db.md` §2)

ตั้งรอบเฉพาะ attempt ที่ BKT นับ (`after is not before` · `bkt.count_only_independent`) ตัวที่ไม่นับไม่แตะรอบ · `today = bangkok_today(now)` (api.md: วันนับตาม Asia/Bangkok) · `exam_date` ของ prep ของ session

ให้ `was` = `level` ในแถวก่อนหน้า (ไม่มีแถว → `not_started`) และ `now_level` = ระดับที่คำนวณได้หลัง attempt นี้ (`topic_level`)

1. **เพิ่งผ่าน** (`was ≠ passed` และ `now_level = passed`) → `next_round(1, today, exam_date)`
2. **ตอบโจทย์ทวน** (`problems.purpose = 'review'` และ `was = passed`):
   - ถูก → `next_round(review_step + 1, today, exam_date)` (ไม่มีรอบเดิม คือ `review_step = 0` → นับเป็นรอบที่ 1)
   - ผิด และ `reset_on_wrong = true` → ลด mastery: `mastery = min(ค่าหลัง BKT, unproven_cap)` โดย `unproven_cap = (weak_below + mastery_threshold) / 2` (`bkt.unproven_cap` · เพดานเดียวกับ learning-model §4 "1 below" · ไม่มีค่าใหม่ใน config) แล้ว `level` คำนวณจาก mastery ใหม่ (`topic_level` · ได้ `developing` หรือ `weak` ถ้าต่ำกว่าอยู่แล้ว · ไม่ยกระดับ) · TM-17 "ทวนผิดให้ลดระดับ" · รอบหายด้วยข้อ 3 · หัวข้อกลับเข้า queue ในฐานะหัวข้อค้าง (ai-orchestration §2.5.5) · ผ่านอีกครั้งด้วยข้อ 1 เมื่อระดับคำนวณได้ `passed` อีก (ค่าปัจจุบัน: ตอบถูก 2 ข้อ · AC-11)
   - ผิด และ `reset_on_wrong = false` → ไม่ลด mastery · ระดับคำนวณได้ยัง `passed` → นัดรอบ k เดิมซ้ำจากวันนี้: `next_round(max(review_step, 1), today, exam_date)` (§10 ข้อ 2) · หลุดจาก passed → ข้อ 3
3. **ระดับหลุดจาก passed** (`was = passed` และ `now_level ≠ passed` · โจทย์ review หรือไม่ใช่ก็ได้) → `review_step = 0`, `next_review_at = null` (มีรอบได้เฉพาะหัวข้อที่ผ่าน)
4. **อื่นๆ** (ยังไม่ผ่าน · ผ่านอยู่แล้วและตอบโจทย์ที่ไม่ใช่ review เช่น Final mode) → ไม่แตะ `review_step` / `next_review_at` (ส่งค่าเดิมกลับไปใน upsert)

ข้อ 2 "ผิด" ใช้ `is_correct` ตัวเดียวกับ BKT (`record_check`) · ยอมแพ้และดูเฉลยเป็นผิด

ลดระดับด้วย mastery ไม่ใช่เขียน `level` ทับ เพราะทุกที่ที่อ่านระดับ (progress card, planner) คำนวณระดับจาก mastery ใหม่ (`topic_level`) (§10 ข้อ 1)

### 2.3 การเขียนและการอ่าน

1. upsert แถวเดิมของ `topic_progress` (`topic-progress-db.md` §2.2) เพิ่ม `review_step`, `next_review_at` ใน fields เดียวกัน ไม่มี write ที่สอง · ส่วนที่เหลือของ §2.2 (กันเรตติ้งใหม่ด้วย 0015, ลองซ้ำ 1 ครั้ง) เหมือนเดิม
2. `ProgressFacts` ได้ `review_step: int = 0` และ `next_review_at: date | None = None` · `get_topic_progress` select 2 คอลัมน์นี้เพิ่ม
3. อ่าน `exam_date` ไม่ได้ (DB ล่ม) หรือไม่มี prep → BKT เขียนตามเดิม (รวมการลด mastery ของทวนผิด) · การล้างรอบ (ทวนผิด, หลุดจาก passed) ยังทำเพราะไม่ต้องใช้วันสอบ · เฉพาะการนัดรอบใหม่ (เพิ่งผ่าน, ทวนถูก, ทวนผิดแบบ `reset_on_wrong = false`) ที่ไม่ทำ และส่งรอบเดิม · log เหมือนการอ่านอื่นใน `_progress_step` (ไม่ทำให้ stream ล้ม · room-answers-db AC-13)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input `next_round` | `k: int ≥ 1`, `today: date`, `exam_date: date`, `cfg: SpacingConfig` | `k=2, today=2027-01-02, exam_date=2027-01-31` |
| Output `next_round` | `date \| None` | `2027-01-05` (gap 3 ≤ limit 5.8) |
| Input การตั้งรอบ | `was: Level`, `now_level: Level`, `purpose: str`, `is_correct: bool`, `review_step: int`, `today`, `exam_date` | `passed, passed, "review", True, 1, …` |
| Output การตั้งรอบ | `ReviewSchedule(step: int, next_review_at: date \| None)` และ `level` ที่จะเขียน | `ReviewSchedule(2, 2027-01-05)`, `passed` |

ตัวอย่างใน learning-model §3 (นับวันจากวันที่ผ่าน · ทวนถูกทุกรอบ):

| วันที่เหลือตอนผ่าน | รอบที่นัด | หยุดที่ |
|---|---|---|
| 7 | วันที่ 1 | รอบ 2 (gap 3 > limit 1.2) |
| 12 | วันที่ 1 | รอบ 2 (gap 3 > 2.2) |
| 30 | วันที่ 1, 4 | รอบ 3 (gap 6 > 5.2) |
| 60 | วันที่ 1, 4, 10 | รอบ 4 (gap 16 > 10.0) |

## 4. Acceptance criteria

ทุกข้ออ่านค่าจาก config (`get_settings().learning.spacing`) ไม่ใช่ตัวเลขใน test

**สูตร (domain)**

- **AC-1 (TM-17)** `gap(k)` สำหรับ k = 1..4 = 1, 3, 6, 16 · k = 2 ใช้ปัดครึ่งขึ้น (2.5 → 3)
- **AC-2 (TM-17)** ตัวอย่าง 4 แถวในตาราง §3: เริ่ม `next_round(1, ผ่าน, exam)` แล้วทวนถูกในวันที่นัดทุกรอบ Then วันที่นัด (นับจากวันที่ผ่าน) ตรงกับคอลัมน์ "รอบที่นัด" และรอบถัดไปเป็น None
- **AC-3 (TM-17 · boundary limit)** k = 2 (gap 3): `days_left` = 15 (limit = 3.0 = gap) → นัด · 14 (limit 2.8 = gap − ε) → None · 16 (limit 3.2) → นัด
- **AC-4 (TM-17 · boundary min_gap)** k = 1 (gap 1): `days_left` = 5 (0.2 × 5 = 1 = min_gap) → นัด · 4 (0.2 × 4 = 0.8 < min_gap → limit = 1) → นัด · 2 → นัด (วันที่ = exam − 1)
- **AC-5 (TM-17 · boundary วันสอบ)** k = 1: `days_left` = 1 (today + 1 = exam_date) → None · 0 และ −1 (สอบแล้ว) → None
- **AC-6 (TM-17)** `next_round` ไม่อ่านค่าอื่นนอกจาก `cfg`: Given `growth_factor` เปลี่ยนใน config ทดสอบ When `gap(2)` Then ตามค่าใหม่ (ไม่มีตัวเลขฝังในโค้ด)

**การตั้งรอบ (room state บน DB)**

- **AC-7 (TM-17)** เพิ่งผ่าน: Given หัวข้อ `developing` และ exam อีก 30 วัน When ตอบถูกจนระดับคำนวณได้ `passed` Then แถว `topic_progress` มี `level = passed`, `review_step = 1`, `next_review_at = today + 1`
- **AC-8 (TM-17)** ทวนถูก: Given `passed`, `review_step = 1`, exam อีก 29 วัน, โจทย์ `purpose = review` When ตอบถูก Then `review_step = 2`, `next_review_at = today + 3`, `level = passed`
- **AC-9 (TM-17)** ทวนถูกแต่รอบถัดไปเกิน limit: Given `review_step = 2`, exam อีก 26 วัน When ตอบโจทย์ review ถูก Then `review_step = 0`, `next_review_at = null`, `level = passed`
- **AC-10 (TM-17)** ทวนผิด: Given `passed`, `review_step = 2`, mastery สูงพอที่ระดับคำนวณได้ยัง `passed` หลังผิด 1 ครั้งตาม BKT When ตอบโจทย์ review ผิด Then `mastery = min(ค่าหลัง BKT, unproven_cap)`, `level = developing` (ตามสูตร), `review_step = 0`, `next_review_at = null` · domain: `spacing.reset_mastery(m) = min(m, unproven_cap)` (ค่าที่ต่ำกว่าเพดานไม่เปลี่ยน)
- **AC-11 (TM-17)** ผ่านอีกครั้งหลังทวนผิด: Given แถวหลัง AC-10 ที่ตอบถูกไปแล้ว 1 ข้อ (`mastery` = BKT ถูก 1 ครั้งจาก `unproven_cap`, ยัง `developing`: ถูกข้อแรกข้อเดียวยังไม่ผ่าน) When ตอบถูกอีก 1 ข้อ (โจทย์ไม่ใช่ review) และระดับคำนวณได้ `passed` Then `review_step = 1`, `next_review_at = today + 1`
- **AC-12 (TM-17)** ยอมแพ้ในโจทย์ review → เหมือน AC-10 (ผิด)
- **AC-13 (TM-17)** passed แล้วตอบโจทย์ที่ไม่ใช่ review (เช่น `practice` ใน Final mode) ถูก Then `review_step`, `next_review_at` เท่าเดิม
- **AC-14 (TM-17)** ระดับหลุดจาก passed ด้วยโจทย์ที่ไม่ใช่ review → `review_step = 0`, `next_review_at = null` · `level` ตามที่คำนวณได้
- **AC-15 (TM-17)** ยังไม่ผ่าน และตอบแล้วยังไม่ผ่าน → `review_step = 0`, `next_review_at = null` (ค่าเดิมของแถวใหม่)
- **AC-16 (TM-17)** attempt ที่ BKT ไม่นับ (ไม่ independent) → ไม่มี write (เหมือนเดิม) รอบไม่เปลี่ยน
- **AC-17 (TM-17)** อ่าน prep ไม่ได้ (DB ล่ม) หรือไม่มี prep และหัวข้อเพิ่งผ่าน → แถวถูกเขียนด้วย BKT ใหม่ และ `review_step` / `next_review_at` เท่าเดิม (ไม่นัดรอบใหม่) · stream จบตามปกติ
- **AC-19 (TM-17 · `reset_on_wrong = false`)** Given config ทดสอบที่ `reset_on_wrong = false`, `passed`, `review_step = 2`, exam อีก 29 วัน When ตอบโจทย์ review ผิด และระดับคำนวณได้ยัง `passed` Then `level = passed`, `review_step = 2`, `next_review_at = today + 3`
- **AC-20 (TM-17)** ทวนผิดไม่ยกระดับ: Given แถว `passed` (`review_step = 1`) ที่ mastery ต่ำจนสูตรให้ `weak` หลังผิด When ตอบโจทย์ review ผิด Then `level = weak` (ไม่ใช่ `developing`), `review_step = 0`, `next_review_at = null`
- **AC-21 (TM-17 · `reset_on_wrong = false`)** Given config ทดสอบที่ `reset_on_wrong = false`, `passed`, `review_step = 1`, mastery ที่สูตรให้หลุดจาก passed หลังผิด When ตอบโจทย์ review ผิด Then `level` ตามสูตร, `review_step = 0`, `next_review_at = null`
- **AC-22 (TM-17)** อ่าน prep ไม่ได้ (DB ล่ม) หรือไม่มี prep · Given `passed`, `review_step = 1` When ตอบโจทย์ review ผิด หรือระดับหลุดจาก passed ด้วยโจทย์ที่ไม่ใช่ review Then `review_step = 0`, `next_review_at = null` (ล้างรอบโดยไม่ต้องใช้วันสอบ) · stream จบตามปกติ
- **AC-18 (TM-17 · วันตาม Bangkok)** Given `now` = 2027-01-01 17:30 UTC (= 2027-01-02 00:30 Bangkok) When เพิ่งผ่าน Then `next_review_at` = 2027-01-03
- **AC-tenant (SA-06 · DB)** A ผ่านหัวข้อ → แถวของ A มี `tenant_id`, `user_id` ของ A และ `next_review_at` · B (tenant อื่น) อ่าน `topic_progress` ไม่เห็นแถวนี้

## 5. Data changes

ไม่มี migration · ใช้คอลัมน์ที่มีตั้งแต่ `0001`

| Table | Column / index / policy | เพิ่ม / แก้ |
|---|---|---|
| `topic_progress` | `review_step integer not null default 0`, `next_review_at date`, index `(exam_prep_id, next_review_at)` | ไม่แก้ · เริ่มเขียนครั้งแรกใน feature นี้ |

## 6. API / SSE changes

ไม่มี (planner และ progress card ยังไม่อ่านรอบ · PR ถัดไป)

## 7. AI calls

ไม่มี

## 8. Test plan

| Test | ระดับ (unit / integration / e2e / eval) | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_spacing.py` (ใหม่ · table-driven ตาม §3 และ boundary) | unit | AC-1 ถึง AC-6, `reset_mastery` ของ AC-10 |
| `tests/unit/test_spaced_review_progress.py` (ใหม่ · fake repositories ของ `test_room_answers_db.py` + แถว `topic_progress` ที่มี 2 คอลัมน์ · `now` ตรึงค่า) | unit | AC-7 ถึง AC-22 |
| `tests/integration/test_topic_progress_db.py` (เพิ่ม test ใหม่ 1 ตัว · ไม่แก้ตัวเดิม) | integration | AC-tenant, `get_topic_progress` อ่าน 2 คอลัมน์กลับมาได้ |

## 9. Out of scope

- planner หยิบหัวข้อที่ถึงรอบ (สูงสุด `review_slots_at_session_start` ข้อตอนต้น session · ai-orchestration §2.5.3 ข้อ 1) และห้องติวสร้างโจทย์ `purpose = review` · ทำแล้วใน `specs/features/planner/review-due.md`
- progress card หรือหน้าเว็บแสดงรอบทวน
- Final mode ทวน ★★★ ทั้งหมด (มีแล้วใน `planner.md` §2 ข้อ 3)
- Park (TM-19) และ skill coverage
- **ข้อจำกัดที่รู้แล้ว (Jam 2026-12-21 · code review high):** รอบ 1 นัดเฉพาะ attempt ที่หัวข้อเพิ่งผ่าน (§2.2 ข้อ 1) หัวข้อที่ `passed` อยู่แล้วแต่ `review_step = 0`, `next_review_at = null` จึงไม่ได้รอบอีก เกิดกับ (ก) แถวที่ passed ก่อน feature นี้ deploy (ไม่มี backfill · ตอนนี้มีแค่ข้อมูลทดสอบบน staging) และ (ข) หัวข้อที่เพิ่งผ่านใน request ที่อ่าน prep ไม่ได้ (§2.3 ข้อ 3) · ไม่แก้เพราะ `(0, null)` แยกไม่ได้จาก "ทวนครบแล้ว รอบถัดไปเกิน limit" (AC-9) · หัวข้อเหล่านี้ยังได้ทวนใน Final mode (★★★) · ถ้าต้องแก้ทีหลัง: AC-9 เก็บ `review_step = k` ล่าสุดไว้กับ `next_review_at = null` เพื่อแยกสองกรณี แล้วนัดรอบ 1 ให้ `(0, null)` ที่ passed

## 10. Open questions

1. **ตัดสินแล้ว (Jam 2026-12-21) · เปลี่ยนหลัง code review วันเดียวกัน: ลด mastery เหลือ `unproven_cap`** · **ทวนผิดแล้วลดระดับอย่างไร:** หลังผิด 1 ครั้ง mastery ยังเกิน `mastery_threshold` ได้ (0.9995 → ประมาณ 0.996) · ครั้งแรกตัดสินว่าเขียน `developing` ทับครั้งเดียว ไม่ลด mastery · code review พบว่า progress card และ planner คำนวณระดับจาก mastery ใหม่ทุกครั้ง (`topic_level`) การเขียนทับจึงไม่มีผล และอาจยก `weak` ขึ้นเป็น `developing` · ตอนนี้: `mastery = min(ค่าหลัง BKT, unproven_cap)` = (`weak_below` + `mastery_threshold`) / 2 ใช้เพดานที่มีอยู่แล้วของ learning-model §4 (ไม่มีค่าใหม่ใน config) ระดับมาจากสูตร · ด้วยค่าปัจจุบันต้องตอบถูก 2 ข้อจึงผ่านอีกครั้ง (AC-10, AC-11, AC-20)
2. **ตัดสินแล้ว (Jam 2026-12-21): ตามข้อเสนอ (AC-19)** · **`reset_on_wrong = false` ทำอะไร:** ระบบไม่ได้บอก ข้อเสนอ: ไม่ลดระดับ และนัดรอบ k เดิมซ้ำจากวันนี้ (`next_round(review_step, today, exam)`) · หรือ ตัด key นี้ทิ้ง (ทวนผิด reset เสมอ ตาม TM-17)
3. **ตัดสินแล้ว (Jam 2026-12-21): ตามข้อเสนอ** · **นัดตรงวันสอบได้ไหม:** ai-orchestration บอก "รอบที่เลยวันสอบถูกตัดทิ้ง" ข้อเสนอ: ตัดตั้งแต่ `≥ exam_date` (วันสอบไม่ทวนใหม่) · ด้วยสูตร 20% รอบปกติไม่ถึงวันสอบอยู่แล้ว เคสนี้เกิดเฉพาะ `days_left ≤ 1` (AC-5)
4. **ตัดสินแล้ว (Jam 2026-12-21): ตามข้อเสนอ** · **โจทย์ทวนรู้ได้อย่างไร:** ข้อเสนอ: `problems.purpose = 'review'` (check constraint ของ `0001` มีค่านี้แล้ว) · PR นี้ยังไม่มีใครสร้างโจทย์ review จึงทดสอบด้วย fake
5. **ตัดสินแล้ว (Jam 2026-12-21): ตามข้อเสนอ** · **Final mode ไม่ตั้งรอบ:** ข้อเสนอ: ตอบโจทย์ที่ไม่ใช่ review ใน Final mode ไม่แตะรอบ (AC-13) เพราะ `next_round` คืน None อยู่แล้วเมื่อเหลือ ≤ 1 วัน (AC-5)

## 11. Spec changes needed

| ไฟล์ | แก้อะไร | ใคร |
|---|---|---|
| `specs/features/planner/topic-progress-db.md` §2.2 | upsert มี `review_step`, `next_review_at` (ชี้มาที่ spec นี้) · §9 "spaced review" ออกจาก out of scope | Jam · PR นี้ |
| `specs/system/data-model.md` | หมายเหตุว่า `review_step` = k ของรอบที่นัด (0 = ไม่มีรอบ) | Jam · PR นี้ |
| `specs/system/learning-model.md` §3 | หมายเหตุ 1 บรรทัด: ทวนผิดลด mastery เหลือไม่เกิน `unproven_cap` (ระดับมาจากสูตร) · รอบที่ตรงหรือเลยวันสอบถูกตัด · ชี้มาที่ spec นี้ | Jam · PR นี้ |
