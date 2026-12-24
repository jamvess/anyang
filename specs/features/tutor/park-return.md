# Feature: Park ในห้องติว · กลับเข้าคิวหลัง N session และ push หัวข้อพื้นฐาน

| | |
|---|---|
| Area | tutor · planner |
| Requirements | TM-19 (Park แล้วพาไปทวน prerequisite หรือกลับมาทีหลัง) · TM-01 (เลือกหัวข้อตามแผน) · SM-02 (ลำดับ prerequisite) · SA-06 |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (`app/db/room_problems.py`, `app/db/planner.py` เป็นของ Junior) |
| Status | approved 2026-12-24 (Jam · §10 ทุกข้อตามข้อเสนอ (ก)) · implemented 2026-12-24 |
| Related system spec | ai-orchestration.md §2.2.4 (Park, การสอนตาม error type `prerequisite`), §2.5.3 ข้อ 2–5 · learning-model.md §7 · `config/learning.yaml` → `park.return_after_sessions`, `park.max_fail_streak_per_skill`, `park.max_problems_per_skill_per_day` · `planner/planner.md` §2.3–2.4 · `tutor/stage-machine.md` §2.3 ข้อ 8–9 · `tutor/stage-room.md` §2.3–2.4, §2.7 · `planner/planner-room.md` §2.1, §2.4 · `planner/planner-db.md` §2.5 · `tutor/room-sessions-db.md` (1 การเปิดห้อง = 1 แถว `tutor_sessions`) |

## 1. Context

หลัง #204 stage machine ตัดสินเข้า Park ได้แล้ว (ผิดครบ `park.max_fail_streak_per_skill` ครั้งใน skill เดียว หรือ skill เดียวเกิน `park.max_problems_per_skill_per_day` ข้อต่อวัน) และเขียน `topic_progress.stage = park`, `parked_reason`, `parked_at` · แต่ห้องติวแค่ตัดหัวข้อนั้นออกจนจบ session (stage-room §2.7) · planner ยังไม่รู้จัก Park: session ถัดไปเลือกหัวข้อที่ Park ซ้ำได้ทุกกฎ (`continue_topic` ด้วย) และไม่เคยพาไปทวนหัวข้อพื้นฐานเมื่อผิดเพราะพื้นฐานขาด (ai-orchestration §2.2.4: "ถ้า error_type ล่าสุดคือ prerequisite ให้ push หัวข้อพื้นฐานขึ้นมาก่อน นอกนั้นให้กลับมาทำใน session ถัดไป") · feature นี้ให้ planner รู้จัก Park ตาม ai-orchestration §2.5.3 ข้อ 3–4 และให้ห้องติวส่งข้อมูล Park ให้ planner · ใช้เฉพาะทางที่มี token (DB) · เดโม่ในเครื่องไม่เปลี่ยน

## 2. Behavior

ทุกค่าอ่านจาก `LearningConfig` · ไม่มีตัวเลขในโค้ด · `N` = `park.return_after_sessions`

### 2.1 Park ที่มาจาก error `prerequisite` (stage machine · §10 ข้อ 2)

1. `ParkReason` เพิ่มค่า `prerequisite` · Step ที่เป็น Park จาก `Answer` ที่ `error_type = prerequisite` → `park_reason = prerequisite` แทน `fail_streak` หรือ `too_many_today` (ai-orchestration §2.2.4 ดู error ล่าสุด ไม่ดูว่า Park เพราะอะไร)
2. Park จาก `Start` (ไม่มีคำตอบ) หรือจาก `Answer` ที่ error อื่น → เหมือนเดิม (`fail_streak` · `too_many_today`)
3. `save_topic_stage` เขียน `parked_reason = prerequisite` ได้โดยไม่แก้ DB (`parked_reason` เป็น text ไม่มี check · `0001`)

### 2.2 ข้อมูล Park ที่ planner ได้ (planner-room §2.1 ข้อ 1)

1. `list_progress(prep)` อ่านเพิ่ม `stage`, `parked_reason`, `parked_at` (`ProgressFacts` · ไฟล์ของ Junior · §5) · หัวข้อที่ **ยัง Park** = แถวที่ `stage = park` และ `parked_at` ไม่ null
2. **นับ session หลัง Park** (§10 ข้อ 1): `sessions_since_park(T)` = จำนวนแถว `tutor_sessions` ของ prep นี้ของผู้ใช้ที่ `started_at > parked_at(T)` (นับ session ปัจจุบันด้วย) · อ่านครั้งเดียวด้วย method ใหม่ `session_starts(exam_prep_id, since)` → `started_at` ของ session ของ prep ที่ `started_at > since` (`since` = `parked_at` ที่เก่าที่สุดของหัวข้อที่ยัง Park) แล้วนับต่อหัวข้อใน code · ไม่มีหัวข้อที่ยัง Park → ไม่อ่าน
3. `PlanTopic` เพิ่ม 2 field (ค่าเริ่ม = ไม่ Park จึงไม่กระทบ caller เดิม):
   - `parked_sessions: int | None` = `sessions_since_park` ของหัวข้อที่ยัง Park · ไม่ Park → `None`
   - `parked_for_prerequisite: bool` = ยัง Park และ `parked_reason = prerequisite`
4. หัวข้อที่ยัง Park แบ่งเป็น 2 แบบ:
   - **รอ** (`parked_sessions < N`) · หัวข้อที่ Park ใน session นี้ได้ 0 เสมอ (`parked_at ≥ started_at`) จึงรออย่างน้อยจนจบ session นี้ (แทน stage-room §2.7 ข้อ 1 · §10 ข้อ 8)
   - **ครบรอบ** (`parked_sessions ≥ N`)
5. อ่าน `session_starts` ไม่ได้ → หัวข้อที่ยัง Park ทุกหัวข้อนับเป็น **รอ** (`parked_sessions = 0`) · log · ห้องเลือกหัวข้ออื่นต่อตามปกติ (§10 ข้อ 6) · อ่าน `list_progress` ไม่ได้ (planner ไม่เห็น Park) → ตอน `Start` ถ้า `topic_stage` เป็น `park` แต่แถวที่ planner เห็นไม่ใช่ Park → ข้ามหัวข้อนั้นแบบ Start ที่ไม่ได้โจทย์ (stage-room §2.3 ข้อ 4) · Park ไม่ถูกล้างเพราะ DB ล่ม (self-review · Jam 2026-12-24 · AC-25)

### 2.3 กฎของ planner (planner.md §2.3 · ai-orchestration §2.5.3)

ลำดับใหม่ (ตัวหนา = ของใหม่ · ข้อที่ไม่ได้พูดถึงเหมือนเดิม):

0. ถึงรอบทบทวน (`review_due`) · เหมือนเดิม (หัวข้อ `passed` ไม่เคยยัง Park เพราะ Park เกิดเฉพาะหัวข้อที่ยังไม่ผ่าน)
1. ผู้สมัครตาม mode เหมือนเดิม แล้ว **ตัดหัวข้อที่รอ (§2.2 ข้อ 4) ออก** · ตัดแล้วผู้สมัครเป็นศูนย์ → ใช้คิวของ `normal` ที่ตัดหัวข้อที่รอออกแล้ว (เหมือนกฎ "ผู้สมัครเป็นศูนย์" เดิม · §10 ข้อ 5) · ยังเป็นศูนย์ (ทุกหัวข้อ `stars ≥ 1` รออยู่) → `topic_id = null`, **`reason_code = all_parked`**
2. ทำหัวข้อค้างให้จบก่อน (`continue_topic`) · หัวข้อที่รอไม่ถูกเลือก เพราะไม่อยู่ในผู้สมัครแล้ว (หลัง Park ใน session `current_topic_id` ยังเป็นหัวข้อที่ Park) · **หัวข้อที่ยัง Park ที่ครบรอบแล้วก็ไม่ถูกเลือกด้วยข้อนี้** · กลับมาด้วยข้อ 3 หรือ 5 เท่านั้น (ไม่งั้น Start ล้าง Park ก่อน push เช่น session จบก่อนมี decision หลัง Park · self-review · Jam 2026-12-24 · AC-24)
3. **push หัวข้อพื้นฐาน (ai-orchestration §2.5.3 ข้อ 3 · ไม่ใช้ใน `final`):** หัวข้อ P ที่ `parked_for_prerequisite` (รอหรือครบรอบ) และอยู่ในผู้สมัครตาม mode ก่อนตัดหัวข้อที่รอ · เรียงตาม `order_index` · P ตัวแรกที่มี prerequisite เปิดอยู่ → ไล่ลงแบบเดียวกับ `prerequisite_first` (`stars ≥ 1`, ยังไม่ผ่าน · §10 ข้อ 3) โดยข้ามหัวข้อที่รอ → หัวข้อนั้น · **`reason_code = park_prerequisite`** · `reason_topic_id` = P · ไม่มี prerequisite เปิดอยู่ (หรือที่เปิดอยู่รอทั้งหมด) → P ไม่ push (รอตามปกติ)
4. final (`final_review`) · เลือกจากผู้สมัครที่ตัดหัวข้อที่รอแล้ว · หัวข้อที่ครบรอบเลือกได้ตาม `mastery_eff` เหมือนหัวข้ออื่น
5. **หัวข้อที่ Park ครบรอบ (ai-orchestration §2.5.3 ข้อ 4 · ไม่ใช้ใน `final`):** ผู้สมัครตัวแรก (ตามลำดับของข้อ 1 หลังเรียง self-rating) ที่ครบรอบ → **`reason_code = park_return`** · ไม่ไล่ prerequisite (ข้อ 3 ทำแล้วสำหรับ Park จาก `prerequisite`)
6. หัวข้อถัดไปตามลำดับ (`next_in_order` · `triage_focus` · `prerequisite_first` · `self_rating_check`) และ `all_passed` · เหมือนเดิมบนผู้สมัครที่ตัดหัวข้อที่รอแล้ว · `prerequisite_first` ไม่ไล่ลงไปที่หัวข้อที่รอ
7. ไม่มีหัวข้อ `stars ≥ 1` → `no_topic` เหมือนเดิม

ไม่มีหัวข้อไหน Park (`parked_sessions` เป็น `None` ทุกหัวข้อ) → ผลเท่าเดิมทุกกรณี

### 2.4 หัวข้อที่ได้จากกฎใหม่ในห้องติว (stage-room §2.3–2.4)

1. `park_return` → `Start` กับ `stage = park` → Probe ใหม่ (`fail_streak = 0` · stage-machine §10 ข้อ 6) · `save_topic_stage` ด้วย stage ที่ไม่ใช่ `park` ล้าง `parked_*` (planner-db §2.5 ข้อ 3) · หัวข้อจึงกลับเข้าคิวครั้งเดียว · ยังเกินโจทย์ต่อวัน → Park `too_many_today` อีก (`parked_at` ใหม่ · นับใหม่) แล้วถาม planner ใหม่โดยตัดหัวข้อนั้น (stage-room §2.3 ข้อ 4)
2. `park_prerequisite` → หัวข้อพื้นฐานใช้ stage ของตัวเองตาม stage-room §2.3 (โจทย์ค้าง หรือ `Start`)
3. `all_parked` → ห้องทำเหมือน `no_topic`: เปิดห้องแบบไม่มีโจทย์ (room-problems-db §2.2) · ระหว่าง session ไม่มีโจทย์ถัดไป
4. หลัง Park ระหว่าง session: Step ของคำตอบเป็น `park` → ถาม planner ตามเดิม (stage-room §2.4 ข้อ 3) · planner ตัดหัวข้อนั้นเองตาม §2.3 ข้อ 1 · ห้องไม่อ่าน `topic_stage` ทีละหัวข้อเพื่อหา Park อีก (ลบ `parked_here` · §10 ข้อ 8) · ชุด `excluded` ในคำขอเดียว (Start ที่ไม่ได้โจทย์) ยังใช้เหมือนเดิม

### 2.5 `focus` (planner-room §2.4 · ไม่แก้ prompt `open_session/v3` · §10 ข้อ 7)

| `reason_code` | เหตุผล |
|---|---|
| `park_return` | กลับมาทำเรื่องที่พักไว้ |
| `park_prerequisite` | ทวนพื้นฐานก่อนกลับไปทำ {ชื่อของ `reason_topic_id`} |

`all_parked` ไม่มีหัวข้อ จึงไม่มี `focus` (เหมือน `no_topic`)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (planner) | `PlanTopic(…, parked_sessions: int \| None = None, parked_for_prerequisite: bool = False)` · `cfg.park.return_after_sessions` | อนุพันธ์ ★★★ `weak` · `parked_sessions = 0`, `parked_for_prerequisite = true` · ลิมิต ★★ `developing` เป็น prerequisite |
| Output (planner) | `PlannerDecision` · `reason_code` เพิ่ม `park_prerequisite`, `park_return`, `all_parked` | `topic_id` = ลิมิต · `park_prerequisite` · `reason_topic_id` = อนุพันธ์ |
| Input (stage machine) | `Answer(correct=false, error_type="prerequisite", independent)` ที่ทำให้ Park | `fail_streak` 2 → 3 |
| Output (stage machine) | `Step(stage="park", …, park_reason="prerequisite")` | |
| Repository ใหม่ | `ProgressFacts.stage`, `parked_reason`, `parked_at` · `PlannerRepository.session_starts(exam_prep_id, since) -> list[datetime]` | `[2026-12-24T09:00+07, …]` |

## 4. Acceptance criteria

ค่าขอบทั้งหมดอ่านจาก `LearningConfig` ของ test · `N` = `park.return_after_sessions` · ไม่ใช้ AI model จริง

**planner (unit · pure function)**

- **AC-1 (TM-19)** หัวข้อที่รอไม่ถูกเลือก: Given อนุพันธ์ (ลำดับ 1, ★★★, `parked_sessions = 0`) และลิมิต (ลำดับ 2, ★★, ยังไม่เริ่ม) When `plan` Then ลิมิต · `next_in_order`
- **AC-2 (TM-19) boundary ของ `N`:** อนุพันธ์ ยัง Park (ลำดับ 2) · ลิมิต ยังไม่เริ่ม (ลำดับ 1) · `parked_sessions = N − 1` → ลิมิต `next_in_order` · `= N` → อนุพันธ์ `park_return` · `= N + 1` → อนุพันธ์ `park_return`
- **AC-3 (TM-19, TM-01)** `park_return` มาก่อนหัวข้อใหม่และหลัง `continue_topic`: Given หัวข้อค้าง C `developing` (`current_topic_id`) และอนุพันธ์ครบรอบ When `plan` Then C `continue_topic` · Given ไม่มีหัวข้อค้าง Then อนุพันธ์ `park_return`
- **AC-4 (TM-19)** หัวข้อค้างที่รอไม่ทำต่อ: Given `current_topic_id` = อนุพันธ์ที่รอ When `plan` Then ไม่ใช่ `continue_topic` · ได้หัวข้อถัดไปตามลำดับ
- **AC-5 (TM-19, SM-02)** push หัวข้อพื้นฐาน: Given อนุพันธ์ `parked_for_prerequisite` (รอ) prereq = ลิมิต (★★, `developing`) When `plan` Then ลิมิต · `park_prerequisite` · `reason_topic_id` = อนุพันธ์ · Given ลิมิตมี prereq = ฟังก์ชัน (★, ยังไม่ผ่าน) Then ฟังก์ชัน · `park_prerequisite` · `reason_topic_id` = อนุพันธ์
- **AC-6 (TM-19)** push เฉพาะ Park จาก `prerequisite` ที่มี prerequisite เปิดอยู่: Given อนุพันธ์รอด้วย `fail_streak` หรือ `too_many_today` (prereq ลิมิตยังเปิด) Then ไม่มี `park_prerequisite` (ได้ลิมิตด้วย `next_in_order` เพราะอยู่ถัดไปในลำดับ หรือหัวข้ออื่นตามลำดับ) · Given `parked_for_prerequisite` แต่ prerequisite ผ่านหมด, ไม่มี prereq, prereq มี `stars = 0` หรือ prereq รออยู่ Then ไม่มี `park_prerequisite` · อนุพันธ์รอตามปกติ
- **AC-7 (TM-19)** push ยังอยู่หลังครบรอบ: Given อนุพันธ์ `parked_for_prerequisite`, `parked_sessions = N`, ลิมิตยังเปิด When `plan` Then ลิมิต `park_prerequisite` (ไม่ใช่อนุพันธ์ `park_return`) · Given ลิมิตผ่านแล้ว Then อนุพันธ์ `park_return`
- **AC-8 (TM-19)** final: Given mode final, ★★★ 2 หัวข้อ, ตัวที่ `mastery_eff` ต่ำกว่ารออยู่ When `plan` Then อีกตัว `final_review` · Given ตัวนั้นครบรอบ Then ตัวนั้น `final_review` (ไม่มี `park_return`, `park_prerequisite` ใน final)
- **AC-9 (TM-19)** ทุกหัวข้อรอ: Given ทุกหัวข้อ `stars ≥ 1` รอ When `plan` Then `topic_id = null` · `all_parked` · Given มีหัวข้อ `passed` อีก 1 หัวข้อ Then หัวข้อนั้น `all_passed`
- **AC-10 (TM-19)** mode ตัดหมด: Given triage, ★★★ หัวข้อเดียวและรออยู่, ★ ยังไม่เริ่ม 1 หัวข้อ When `plan` Then ★ หัวข้อนั้น (คิวของ normal · `next_in_order`)
- **AC-11 (TM-17, TM-19)** review_due ยังมาก่อน: Given หัวข้อ `passed` ที่ถึงรอบ และอนุพันธ์ `parked_for_prerequisite` ที่ push ได้ When `plan` Then หัวข้อที่ถึงรอบ `review_due`
- **AC-12 (TM-01)** ไม่มี Park → ผลเท่าเดิม: test ของ planner เดิมทั้งหมดผ่านโดยไม่แก้ (field ใหม่มีค่าเริ่ม)

**stage machine (unit)**

- **AC-13 (TM-19)** Given `fail_streak = park.max_fail_streak_per_skill − 1` When `Answer(false, "prerequisite", true)` Then `park` · `park_reason = prerequisite` · When `Answer(false, "sign", true)` Then `park_reason = fail_streak` · Given skill ถัดไปมี `problems_today = park.max_problems_per_skill_per_day` When `Answer(false, "prerequisite", true)` ที่ยังไม่ถึงเพดานผิด Then `park_reason = prerequisite` · When `Start` Then `too_many_today`

**ห้องติว (unit · fake repo)**

- **AC-14 (TM-19)** หลัง Park ใน session: Given อนุพันธ์ Verify `fail_streak = max − 1` และลิมิตยังไม่เริ่ม (ไม่ใช่ prereq) When ตอบผิด (`sign`) Then stage `park` ถูกเขียน · โจทย์ถัดไปเป็นของลิมิต · `inputs` ของ decision มีอนุพันธ์ `parked_sessions = 0`
- **AC-15 (TM-19)** session ถัดไป: Given อนุพันธ์ Park ก่อน session นี้เริ่ม (`session_starts` คืน session นี้ = 1 แถว · `N` จาก config) When เปิดห้อง Then decision `park_return` อนุพันธ์ · Probe (`purpose = probe`) · stage ที่เขียน `probe`, `fail_streak = 0`, ไม่มี `park_reason`
- **AC-16 (TM-19, SM-02)** push ในห้อง: Given อนุพันธ์ prereq = ลิมิต (ยังไม่ผ่าน) When ตอบผิดครั้งที่ `max` ด้วย `error_type = prerequisite` Then `save_topic_stage(…, "park", …, "prerequisite")` · โจทย์ถัดไปเป็นของลิมิต · decision `park_prerequisite` · `reason_topic_id` = อนุพันธ์
- **AC-17 (TM-02)** `focus` ตอนเปิดห้อง: `park_return` → ลงท้าย "กลับมาทำเรื่องที่พักไว้" · `park_prerequisite` → ลงท้าย "ทวนพื้นฐานก่อนกลับไปทำ อนุพันธ์" (table-driven ของฟังก์ชันสร้างข้อความ)
- **AC-18 (TM-19)** อ่าน `session_starts` ไม่ได้: Given อนุพันธ์ Park ก่อน session นี้ และลิมิตยังไม่เริ่ม When เปิดห้อง Then ไม่ใช่ `park_return` · ได้โจทย์ของลิมิต · log
- **AC-19 (TM-19)** ทุกหัวข้อรอ: Given หัวข้อเดียวและ Park ใน session นี้ When โจทย์ถัดไป Then ไม่มีโจทย์ถัดไป · decision `all_parked` ถูกบันทึก · Given เปิดห้องโดยมี session หลัง Park แค่ `N − 1` แถว (หัวข้อเดียวและรออยู่) Then เปิดห้องแบบไม่มีโจทย์ (ไม่มี event `problem`) · decision `all_parked`
- **AC-20 (TM-19)** ครบรอบแต่ยังเกินโจทย์ต่อวัน: Given อนุพันธ์ครบรอบ และ skill แรกมี `problems_today = park.max_problems_per_skill_per_day` และลิมิตยังไม่เริ่ม When เปิดห้อง Then stage `park` `too_many_today` ถูกเขียนอีก · ได้โจทย์ของลิมิต
- **AC-21 (TM-19)** ไม่อ่าน stage ทีละหัวข้อ: When โจทย์ถัดไปหลังตอบ Then ไม่มีการเรียก `topic_stage` เพื่อหา Park (มีแค่ของหัวข้อที่จะ `Start` หรือหัวข้อที่เพิ่งตอบ) · `session_starts` ถูกเรียกไม่เกิน 1 ครั้งต่อการเลือกหัวข้อ และไม่ถูกเรียกเมื่อไม่มีหัวข้อที่ยัง Park

**self-review (Jam 2026-12-24)**

- **AC-24 (TM-19)** Given `current_topic_id` = อนุพันธ์ที่ครบรอบ (`parked_sessions = N`) When `plan` Then ไม่ใช่ `continue_topic`: `parked_for_prerequisite` และลิมิตยังเปิด → ลิมิต `park_prerequisite` · Park ด้วยเหตุผลอื่น → อนุพันธ์ `park_return`
- **AC-25 (TM-19)** Given ลิมิต Park (`prerequisite`) และอ่าน `list_progress` ไม่ได้ตอนเปิดห้อง When planner เลือกลิมิตตามลำดับ Then ห้องข้ามลิมิต · ได้โจทย์ของหัวข้อถัดไป · ไม่เขียน stage ของลิมิต · `parked_reason` เดิมคงอยู่

**DB และ tenant (integration · Supabase ในเครื่อง)**

- **AC-22 (TM-19)** `list_progress` คืน `stage`, `parked_reason`, `parked_at` ของแถว (ค่าที่ `save_topic_stage` เขียน)
- **AC-23 (TM-19) boundary ของเวลา:** `session_starts(P, since)` คืน `started_at` ของ session ของ P ที่ `started_at > since` เท่านั้น · session ที่ `started_at = since` ไม่อยู่ · session ของ prep อื่นของผู้ใช้เดียวกันไม่อยู่
- **AC-tenant (SA-06)** `session_starts` ของ B (tenant อื่น) และของผู้ใช้อื่นใน tenant เดียวกัน ไม่เห็น session ของ A (RLS `owner_rows` ของ `tutor_sessions`) · `list_progress` ของ B ไม่เห็นแถวของ A (มี test เดิม · เพิ่ม assert ของ field ใหม่ไม่จำเป็น)

## 5. Data changes

ไม่มี migration · คอลัมน์มีใน `0001` แล้ว:

| Table | Column / index / policy | เพิ่ม / แก้ |
|---|---|---|
| `topic_progress` | `stage`, `parked_reason`, `parked_at` | อ่านเพิ่มใน `list_progress` · `parked_reason` เขียนค่าใหม่ `prerequisite` (text ไม่มี check) |
| `tutor_sessions` | `started_at` | อ่านใน `session_starts` (RLS `owner_rows` เดิม) |
| `planner_decisions` | `reason_code` | ค่าใหม่ `park_prerequisite`, `park_return`, `all_parked` (text ไม่มี check) · `inputs` มี field ใหม่ของ `PlanTopic` |

repository (ไฟล์ของ Junior · §10 ข้อ 9): `app/db/room_problems.py` (`ProgressFacts` + `list_progress` select) · `app/db/planner.py` (`session_starts` ใน protocol และ Supabase)

## 6. API / SSE changes

ไม่มี (`reason_code` ไม่ออกไปที่ client · `focus` ไปที่ prompt เท่านั้น)

## 7. AI calls

ไม่มี call ใหม่ · `open_session/v3` เดิม (`focus` มีเหตุผลใหม่ 2 แบบ · ไม่ bump · เหมือน planner-room §10 ข้อ 5) · คำอธิบายของติวเตอร์ตอน Park (`explain_check`) ไม่เปลี่ยน (§9)

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_planner_park.py` (ใหม่ · table-driven · `PlanTopic` สร้างด้วย helper) | unit | AC-1 ถึง AC-11, AC-24 |
| `tests/unit/test_planner_mode.py`, `test_planner_queue.py`, `test_planner_review.py`, `test_planner_self_rating.py` (เดิม · ไม่แก้) | unit | AC-12 |
| `tests/unit/test_stage_machine_park.py` (ใหม่ · helper ของ `test_stage_machine.py`) | unit | AC-13 |
| `tests/unit/test_park_room.py` (ใหม่ · fake ของ `test_stage_room.py` + `session_starts` ใน fake planner repo) | unit | AC-14 ถึง AC-16, AC-18 ถึง AC-21, AC-25 |
| `tests/unit/test_room_focus.py` (เพิ่ม 2 test ท้ายไฟล์) | unit | AC-17 |
| `tests/unit/test_stage_room.py` (fake อ่าน stage ใน `list_progress` + `session_starts` · assert ของ stage-room AC-18 ข้อแรกเปลี่ยนตาม §10 ข้อ 8) | unit | AC-14 (เดิม) |
| `tests/integration/test_park_return_db.py` (ใหม่) | integration | AC-22, AC-23, AC-tenant |

## 9. Out of scope

- Park เมื่อผู้ใช้ขอข้าม (`user_skip` · "ข้ามเรื่องนี้" · ai-orchestration §2.5.3 · ต้องจับ intent จากข้อความ)
- คำพูดของติวเตอร์ตอน Park และตอนพาไปทวนพื้นฐาน (`explain_prerequisite`, บอกว่า "พักเรื่องนี้ไว้ก่อน") · ไปกับ `explain_check` v4 (AM-09)
- Park ราย skill: TM-19 เขียนว่า "Park skill" แต่ stage machine (#168) Park ทั้งหัวข้อ · คงตาม stage-machine.md
- กลับมาตามวัน ("กลับมาวันหลัง") · ใช้จำนวน session ตาม `park.return_after_sessions` · Park `too_many_today` ที่กลับมาวันเดียวกันถูก Park ซ้ำโดย stage machine (stage-machine AC-18)
- เดโม่ในเครื่อง (`demo_room.py`)

## 10. Open questions

ตัดสินแล้ว 2026-12-24 (Jam): ทุกข้อ (ก) ตามข้อเสนอ

1. **นับ session หลัง Park:** `park.return_after_sessions` = "ผ่านไปอย่างน้อย N session" · ห้องเปิดใหม่ทุกครั้งสร้าง `tutor_sessions` 1 แถว แม้ไม่ได้ตอบอะไร · (ก) **ข้อเสนอ:** นับ session ของ prep ที่ `started_at > parked_at` รวม session ปัจจุบัน (N = 1 → กลับมา session ถัดไป ตรงกับ ai-orchestration §2.2.4 "กลับมาทำใน session ถัดไป") · (ข) นับเฉพาะ session ที่มี attempt อย่างน้อย 1 ข้อ (ต้อง join `attempts` · เปิดห้องแล้วปิดไม่นับ)
2. **เก็บว่า Park เพราะ `prerequisite` ที่ไหน:** (ก) **ข้อเสนอ:** `ParkReason` ใหม่ `prerequisite` ใน stage machine (§2.1 · แก้ `tutor/stage-machine.md` §2.3 ข้อ 8–9, §3) · code ตัดสินใน domain ที่เดียว · (ข) ห้องติวเปลี่ยน `park_reason` เองตอนบันทึก (stage machine ไม่เปลี่ยน แต่ตรรกะอยู่ใน service)
3. **push หัวข้อพื้นฐานตัวไหน:** (ก) **ข้อเสนอ:** เฉพาะ prerequisite ที่ยังไม่ผ่านและ `stars ≥ 1` ไล่ลงแบบ `prerequisite_first` (SM-02 · ใช้ `_prerequisite` เดิม) · (ข) prerequisite ที่ผ่านแล้วก็ได้โจทย์ทวน 1 ข้อด้วย (ai-orchestration ใช้คำว่า "ทวน" · ต้องมีจำนวนข้อใน config ใหม่)
4. **push อยู่นานแค่ไหน:** (ก) **ข้อเสนอ:** ตราบที่ P ยัง Park (รอหรือครบรอบ) และมี prerequisite เปิดอยู่ · P จึงกลับมาหลังพื้นฐานผ่าน (AC-7) · (ข) เฉพาะช่วงที่ P รอ · ครบรอบแล้ว P กลับมาแม้พื้นฐานยังไม่ผ่าน
5. **ทุกผู้สมัครรออยู่:** (ก) **ข้อเสนอ:** ใช้คิวของ `normal` ที่ตัดหัวข้อที่รอแล้ว (เหมือนกฎ "ผู้สมัครเป็นศูนย์") · ยังไม่มี → `all_parked` ไม่มีโจทย์ (AC-9, AC-10) · (ข) ดึงหัวข้อที่ Park เก่าที่สุดกลับมาเลย (Park ใน session นี้ถูกดึงกลับทันที ไม่มีผล)
6. **อ่าน `session_starts` ไม่ได้:** (ก) **ข้อเสนอ:** นับเป็นรอ (ไม่ดึงกลับก่อนเวลา · แบบเดียวกับ "อ่าน skills ไม่ได้ = ยังไม่ครอบคลุม" ของ #204) · (ข) นับเป็นครบรอบ
7. **เหตุผลใน `focus`:** (ก) **ข้อเสนอ:** 2 แถวใหม่ใน §2.5 ไม่แก้ prompt · (ข) `open_session/v4` + eval
8. **แทน stage-room §2.7:** (ก) **ข้อเสนอ:** ลบ `parked_here` (อ่าน `topic_stage` ทีละหัวข้อ) ใช้กฎ "รอ" ของ planner แทน · N = 1 ให้ผลเท่าเดิม (Park ใน session นี้ = 0 session) · ตาราง `topic_progress` อ่านครั้งเดียว · (ข) เก็บ `parked_here` ไว้คู่กัน
9. **ไฟล์ของ Junior:** `app/db/room_problems.py` และ `app/db/planner.py` · (ก) **ข้อเสนอ:** Jam แก้ช่วง solo (เหมือน #202–#204) · เก็บข้อความแชทกลุ่มไว้ส่งตอนเปิดเทอม

## 11. Spec changes needed

**ทำแล้วใน PR นี้ (2026-12-24)** · ไม่มีไฟล์ใน `specs/system/` หรือ `config/` ที่ต้องแก้ (`park.return_after_sessions` มีแล้ว · ai-orchestration §2.5.3 ข้อ 3–4 คือกฎที่ทำ) · feature spec ที่ต้องตามใน PR นี้:

| ไฟล์ | แก้ |
|---|---|
| `planner/planner.md` §2.3, §2.4 | ข้อ 1 ตัดหัวข้อที่รอ · ข้อ 3 push · ข้อ 5 `park_return` · reason code ใหม่ 3 ค่า · `PlanTopic` 2 field · §9 ลบ "Park (TM-19 · S6)" |
| `tutor/stage-machine.md` §2.3 ข้อ 8–9, §3, §9 | `ParkReason` `prerequisite` (ถ้า §10 ข้อ 2 (ก)) · §9 ลบ "Park ฝั่งกลับเข้า queue" |
| `tutor/stage-room.md` §2.7 | ข้อ 1–3 แทนด้วยกฎของ spec นี้ |
| `planner/planner-room.md` §2.1 ข้อ 1, §2.4 | `parked_sessions`, `parked_for_prerequisite` · ตาราง `focus` 2 แถว |
| `planner/planner-db.md` §2, §9 (spec ของ Junior) | `session_starts` · `parked_reason` ค่า `prerequisite` |
