# Feature: ขอดูความคืบหน้ากลาง session ในห้องติว (API)

| | |
|---|---|
| Area | tutor |
| Requirements | TM-11 (ขอดู progress แล้วได้ progress card ใบเดียวกับ TM-15 + สรุปสั้นๆ) · TM-15 (การ์ดจาก DB) · TM-02 (ไม่แสดงแผนทั้งหมด) · PM-03 (readiness) · SA-06 |
| Owner | Jam (item ของ May · ส่วน API) |
| Reviewer | Jam · Junior ดูย้อนหลัง (`app/routers/room.py` เป็นของ Junior) · May ดูย้อนหลัง (หน้าเว็บรับ event นี้อยู่แล้ว · `progress-card.md` AC-9) |
| Status | approved 2026-12-26 (Jam · §10 ทุกข้อตามข้อเสนอ (ก) · แก้ `config/messages.yaml` และ `specs/system/api.md` ได้) · implemented 2026-12-26 (api.md v1.30) |
| Related system spec | ai-orchestration.md §2.2.2 ("ขอดูความคืบหน้าระหว่างติวได้ ใช้ card เดียวกัน" · card เก็บใน `messages` role `card`) · api.md `POST /sessions/{id}/messages` (v1.15 บันทึก DB), `Message` v1.22 (`role = "card"` มีการ์ดความคืบหน้าได้), event `progress_card` (v1.26) · `tutor/progress-card.md` §2, AC-9, §9 ("intent ขอดูความคืบหน้าเป็นงานของ backend") · `tutor/room-problems-db.md` §2.2 (การ์ดตอนเปิดห้อง) · `planner/planner-room.md` §2.5 (mode ของ session) · `tutor/stage-room.md` §2.2 ข้อ 2 (`covered`) · `tutor/room-answers-db.md` §2.1 ข้อ 1 (ข้อความพิมพ์ตอนมีโจทย์ค้าง) |

## 1. Context

หน้าเว็บแสดง `progress_card` ที่มากลาง stream ได้แล้ว (`progress-card.md` AC-9 · ไม่มีปุ่มพิเศษ ผู้ใช้พิมพ์ข้อความเอง) · แต่ฝั่ง API ยังไม่มีอะไรรู้ว่าผู้ใช้ขอดูความคืบหน้า: ข้อความ "ขอดูความคืบหน้า" ไปที่ `typed_answer` (ถ้ามีโจทย์ค้าง) หรือ `tutor_reply` (ถ้าไม่มี) แล้วติวเตอร์ตอบเป็นข้อความเฉยๆ จากบทสนทนา ไม่มีตัวเลขจาก DB · `GET /exam-preps/{id}/progress` ยังเป็น stub · feature นี้ทำให้ห้องติวในทางที่มี token (DB) ตอบคำขอนี้ด้วยการ์ดใบเดียวกับตอนเปิดห้อง (TM-15) และสรุปสั้นๆ ที่สร้างจากตัวเลขของการ์ด (code ตัดสิน · ไม่ใช้ LLM · §10 ข้อ 2)

## 2. Behavior

ใช้เฉพาะ `POST /sessions/{id}/messages` แบบ `text` อย่างเดียว ในทางที่มี token · ห้องเดโม่ในเครื่องและ stub ไม่เปลี่ยน

### 2.1 รู้ว่าเป็นคำขอดูความคืบหน้า (§10 ข้อ 1)

1. pure function `asks_progress(text, phrases) -> bool` ใน `app/domain/progress_request.py` (`phrases` = `room.progress_phrases` ที่ caller ส่งมา)
2. normalize: casefold · ตัด whitespace ทุกตัว (รวม zero-width `\u200b`) ออก
3. เป็นคำขอ ⇔ ข้อความมีวลีใดวลีหนึ่งใน `config/messages.yaml` → `room.progress_phrases` · ค่าเริ่ม: `ความคืบหน้า`, `ความก้าวหน้า`, `progress`
   - วลีไทย: หาในข้อความที่ normalize แล้ว (normalize วลีแบบเดียวกัน · ภาษาไทยไม่เว้นวรรคระหว่างคำ)
   - วลีที่เป็นตัวอักษร ASCII: ต้องเป็นคำเต็ม · หาในข้อความที่ casefold และย่อช่องว่างเหลือ 1 ตัว โดยหน้าและหลังวลีไม่มี `a–z` หรือ `0–9` · `ขอดูprogress` ✓ · `progression`, `progressive` ✗ (self-review 2026-12-26 · Jam ok · คำคณิต "arithmetic/geometric progression")
4. ตรวจ**ก่อน** `typed_answer` และก่อน `tutor_reply` · เป็นคำขอ → ไม่เรียก AI เลยใน turn นี้
5. ไม่ตรวจเมื่อ session ไม่มีหัวข้อ (prep ที่เปิดห้องแบบไม่มีหัวข้อ · room-problems-db §2.4) → ทางเดิม (`tutor_reply`) · §10 ข้อ 6

### 2.2 การ์ด (TM-11, TM-15)

1. อ่าน prep (`days_left` ตามกฎเดิม `domain.exam_prep.days_left` วันกรุงเทพ), หัวข้อ (`usable_topics(list_topics)` เหมือนตอนเปิดห้อง), `list_progress`
2. mode = `session_mode(planner, prep_id, session_id)` (mode ของ decision ล่าสุดของ session นี้ · ไม่มี → normal · planner-room §2.5) · ไม่เรียก planner ใหม่และไม่บันทึก decision
3. `covered` = `room_stages.covered_topics(...)` แบบเดียวกับ `choose` (อ่าน skill ไม่ได้ → ไม่ครบ ตามเดิม · self-review #204)
4. การ์ด = `_card(topics, progress, days, mode, covered)` ตัวเดียวกับตอนเปิดห้อง → event `progress_card` (schema `ProgressCardEvent` เดิม)
5. บันทึกการ์ดเป็นแถว `messages` 1 แถว: `role = "card"`, `content = null`, `input_mode = null`, `card` = payload ของ event ทุก field (รูปเดียวกับที่ `MessageList` อ่าน `m.card` เป็น `ProgressCardData`) · id **ไม่อยู่**ใน `done.message_ids` (เหมือนการ์ดโจทย์ · api.md v1.22) · บันทึกไม่สำเร็จ → log แล้ว stream ต่อ

### 2.3 สรุปสั้นๆ (TM-11, TM-02 · §10 ข้อ 2)

ข้อความจาก template ใน `config/messages.yaml` → `room.*` เติมค่าจากการ์ดที่เพิ่งส่ง · readiness เป็น % ปัดแบบ `Math.round` ของการ์ด (`floor(r × 100 + 0.5)`) · ไม่พูดถึงแผน ลำดับหัวข้อ หรือหัวข้อถัดไป (TM-02)

| เงื่อนไข (ตรวจตามลำดับ) | key | ข้อความเริ่มต้น |
|---|---|---|
| `days_left ≤ 0` | `progress_summary_exam_day` | `ผ่านแล้ว {passed} จาก {total} หัวข้อ ความพร้อมตอนนี้ {readiness}% วันนี้ถึงวันสอบแล้ว สู้ๆ นะ` |
| อื่นๆ | `progress_summary` | `ผ่านแล้ว {passed} จาก {total} หัวข้อ ความพร้อมตอนนี้ {readiness}% เหลืออีก {days} วันก่อนสอบ` |

มีโจทย์ค้าง → ต่อท้ายด้วยช่องว่าง 1 ตัว + `room.progress_back_to_problem` (`ทำข้อเดิมต่อได้เลยนะ`)

### 2.4 ลำดับ event และสิ่งที่บันทึก (§10 ข้อ 4)

1. บันทึกข้อความ `user` (`content` = text, `input_mode = "text"`) ก่อน stream เหมือนข้อความปกติ
2. SSE: `progress_card` → `token` (speaker `tutor`, สรุปทั้งก้อนใน token เดียว) → `done`
3. บันทึกข้อความ `tutor` (สรุป) ก่อน `done` · `done.message_ids` = [id ของข้อความ tutor] · บันทึกไม่สำเร็จ → `message_ids = []` + log (เหมือน `_save_tutor`)
4. ไม่มี `verdict`, `problem`, `session_end`

### 2.5 โจทย์ค้างไม่เปลี่ยน (TM-11)

ตอนมีโจทย์ค้าง: ไม่เรียก `typed_answer` · ไม่มี `record_check` / แถว `attempts` · ไม่เขียน `topic_progress` หรือ stage · ไม่ขึ้นข้อใหม่ · ไม่บันทึกการ์ดโจทย์ซ้ำ · คำตอบถัดไปของผู้ใช้ยังตรวจกับโจทย์เดิม

### 2.6 อ่านไม่ได้ (§10 ข้อ 5)

อ่าน prep, หัวข้อ หรือ `list_progress` ไม่ได้ (`DbUnavailableError`) → ไม่มี `progress_card` · SSE `token` `room.progress_unavailable` (`ตอนนี้ดูความคืบหน้าไม่ได้ ลองใหม่อีกครั้งนะ`) → `done` · บันทึกเป็นข้อความ tutor ตาม §2.4 ข้อ 3 · log พร้อม request_id · ข้อความ user ที่บันทึกแล้วคงอยู่ (ไม่ใช่ 503 เพราะ stream เริ่มแล้ว)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input | `POST /sessions/{id}/messages` `{text}` | `{"text": "ขอดูความคืบหน้าหน่อย"}` |
| Detection | `asks_progress(text: str, phrases: Sequence[str]) -> bool` · `room.progress_phrases: list[str]` · `progress_summary(*, days_left, passed, total, readiness, pending, texts) -> str` · `readiness_percent(r) -> int` | `"ขอดู Progress"` → true · `"x^2 + 2x"` → false |
| Output (SSE) | `progress_card` (`ProgressCardEvent`) → `token` → `done` | `{days_left: 12, passed: 2, total: 6, readiness: 0.46, …}` → `"ผ่านแล้ว 2 จาก 6 หัวข้อ ความพร้อมตอนนี้ 46% เหลืออีก 12 วันก่อนสอบ"` |
| Saved | `messages`: `user` → `card` (payload) → `tutor` | |

## 4. Acceptance criteria

ไม่ใช้ AI model จริง · fake provider ต้อง**ไม่ถูกเรียก**ในทุก AC ที่เป็นคำขอ

**detection (unit · pure function · table-driven)**

- **AC-1 (TM-11)** `asks_progress` เป็น true: `"ขอดูความคืบหน้า"` · `"ขอดู ความ คืบหน้า หน่อย"` · `"ความก้าวหน้าเป็นไงบ้าง"` · `"PROGRESS"` · `"ขอดู progress"` · `"ความ\u200bคืบหน้า"` · เป็น false: `""` · `"x^2+2x+1"` · `"ไม่เข้าใจข้อนี้"` · `"ขอดูเฉลย"` · `"คืบ"`
- **AC-2 (TM-11)** วลีอ่านจาก config: Given `room.progress_phrases = ["ดูคะแนน"]` (config ของ test) When `asks_progress("ขอดูคะแนน")` Then true · `asks_progress("ขอดูความคืบหน้า")` Then false

- **AC-21 (TM-11) self-review:** `"ไม่เข้าใจ arithmetic progression"`, `"geometric progression คืออะไร"`, `"progressive"` → false · `"ขอดูprogressหน่อย"` → true

**สรุป (unit · pure function)**

- **AC-3 (TM-11, TM-02) boundary ของ `days_left`:** การ์ด passed 2, total 6, readiness 0.46 · `days_left = 1` → `progress_summary` "… 46% เหลืออีก 1 วันก่อนสอบ" · `= 0` → `progress_summary_exam_day` · `= −1` → `progress_summary_exam_day`
- **AC-4 (PM-03)** การปัด readiness: 0.455 → 46 · 0.4549 → 45 · 0 → 0 · 1 → 100 (ตรงกับ `Math.round` ของการ์ด)
- **AC-5 (TM-11)** มีโจทย์ค้าง → ข้อความลงท้าย " ทำข้อเดิมต่อได้เลยนะ" · ไม่มี → ไม่มี
- **AC-6 (TM-02)** สรุปไม่มีชื่อหัวข้อใดๆ (ไม่บอกหัวข้อถัดไปหรือแผน): Given การ์ด 3 หัวข้อ Then ข้อความไม่มีชื่อหัวข้อทั้ง 3

**ห้องติว · ไม่มีโจทย์ค้าง (unit · fake repo + fake gateway)**

- **AC-7 (TM-11, TM-15) happy path:** Given session มี 2 หัวข้อ (หัวข้อ A passed) และไม่มีโจทย์ค้าง When ส่ง "ขอดูความคืบหน้า" Then SSE `progress_card` → `token` tutor → `done` · การ์ด = `_card(...)` ของค่าเดียวกัน (passed 1, total 2) · token = สรุปตาม §2.3 · gateway ไม่ถูกเรียก
- **AC-8 (TM-11)** บันทึก: แถว `user` (text, `input_mode "text"`) → แถว `card` (`content null`, `card` = payload การ์ดทุก field) → แถว `tutor` (สรุป) ตามลำดับ · `done.message_ids` = [id ของแถว tutor] เท่านั้น
- **AC-9 (TM-11)** mode ของ session: Given หัวข้อ ★★ ที่ `d_max` ถึงเป้าของ tight แต่ไม่ถึงเป้าของ normal และ decision ล่าสุดของ session นี้ mode `tight` When ขอดู Then หัวข้อนั้น `passed` ในการ์ด · Given ไม่มี decision ของ session นี้ Then mode normal · ไม่มีการบันทึก decision ใหม่
- **AC-10 (TM-11)** `covered`: Given หัวข้อที่ skill ที่ Done ต้องการยังไม่ครบ Then level ไม่ `passed` (เหมือนตอนเปิดห้อง)
- **AC-11 (TM-11)** ข้อความอื่นไม่เปลี่ยน: When ส่ง "ไม่เข้าใจข้อนี้" Then ทางเดิม `tutor_reply` (gateway ถูกเรียก purpose `tutor_reply`) · ไม่มี `progress_card`

**ห้องติว · มีโจทย์ค้าง**

- **AC-12 (TM-11)** Given โจทย์ค้าง P When ส่ง "ขอดู progress" Then SSE `progress_card` → `token` (ลงท้าย "ทำข้อเดิมต่อได้เลยนะ") → `done` · ไม่มี `verdict`, `problem` · gateway ไม่ถูกเรียก (ไม่มี `typed_answer`)
- **AC-13 (TM-11)** โจทย์ค้างไม่เปลี่ยน: หลัง AC-12 · ไม่มี `record_check` / attempts · ไม่มี `save_topic_stage` · P ยังเป็น `session_problem` · ไม่มีแถวการ์ดโจทย์ใหม่ · When ส่งคำตอบที่ถูกของ P ต่อ Then ตรวจกับ P (verdict ถูก)
- **AC-14 (TM-11)** บันทึกเหมือน AC-8 (user → card → tutor)

**ห้องติว · ขอบ**

- **AC-15 (TM-11)** อ่าน `list_progress` ไม่ได้: Then ไม่มี `progress_card` · `token` = `room.progress_unavailable` → `done` · แถว user และ tutor ถูกบันทึก · ไม่มีแถว card · log · เหมือนกันเมื่ออ่านหัวข้อหรือ prep ไม่ได้ (parametrize)
- **AC-16 (TM-11)** บันทึกการ์ดไม่ได้: Then stream ยังเป็น `progress_card` → `token` → `done` · log
- **AC-17 (TM-11)** session ไม่มีหัวข้อ: When ส่ง "ขอดูความคืบหน้า" Then ทางเดิม `tutor_reply` · ไม่มี `progress_card`
- **AC-18 (TM-11)** session จบแล้ว: `409 session_already_ended` ก่อน SSE (เหมือนเดิม · ไม่มีการ์ด)
- **AC-19 (TM-11)** ห้องเดโม่ไม่มี token: ไม่เปลี่ยน (test เดิมของ demo room ผ่านโดยไม่แก้)

**DB และ tenant (integration · Supabase ในเครื่อง)**

- **AC-20 (TM-11)** แถว `role = "card"` ที่มี `card` เป็น payload การ์ดบันทึกได้และ `GET /sessions/{id}/messages` คืนกลับมาเป็น `card` ทุก field
- **AC-tenant (SA-06)** ผู้ใช้ tenant B ส่ง "ขอดูความคืบหน้า" ไปที่ session ของ A → `404` (ไม่เห็น session ของ A · RLS เดิม) · ไม่มีแถวใหม่ใน session ของ A

## 5. Data changes

ไม่มี migration · `messages.role = 'card'` และ `messages.card jsonb` มีแล้ว (api.md v1.22)

| Table | Column | เพิ่ม / แก้ |
|---|---|---|
| `messages` | `role`, `card` | เขียนแถว `card` แบบการ์ดความคืบหน้า (ค่าใหม่ของการใช้ ไม่ใช่ schema ใหม่) |

## 6. API / SSE changes

- ไม่มี endpoint หรือ event ใหม่
- `POST /sessions/{id}/messages` (text): stream อาจเป็น `progress_card` → `token` → `done` · ต้องเขียนใน api.md (§11)
- `GET /exam-preps/{id}/progress` ยังเป็น stub ใน PR นี้ (§10 ข้อ 3)

## 7. AI calls

ไม่มี · turn ที่เป็นคำขอดูความคืบหน้าไม่เรียก AI · ไม่แก้ prompt · ไม่ต้อง eval

## 8. Test plan

| ไฟล์ | ระดับ | AC |
|---|---|---|
| `tests/unit/test_progress_request.py` (ใหม่) | unit · pure | AC-1–6 |
| `tests/unit/test_progress_mid_session.py` (ใหม่) | unit · fake repo + fake gateway ผ่าน router | AC-7–19 |
| `tests/integration/test_progress_mid_session_db.py` (ใหม่) | integration · Supabase | AC-20, AC-tenant |

## 9. Out of scope

- TM-12 (ข้อเสนอจบ session) · item เดียวกันใน checklist แต่แยก PR
- เสียง (TM-09) · ห้องเดโม่ในเครื่อง · stub
- `GET /exam-preps/{id}/progress` จริง (§10 ข้อ 3)
- บันทึกการ์ด**ตอนเปิดห้อง**เป็นแถว `card` (ai-orchestration §2.2.2 บอกให้เก็บ แต่ตอนนี้ไม่เก็บ · TM-15 · §10 ข้อ 7)
- ขอดูความคืบหน้าพร้อมรูป (`image_path`) · ทางรูปไม่เปลี่ยน
- สรุปด้วย LLM (เช่น `concern`, `changed` ของ ai-orchestration §2.2.2)

## 10. Open questions

1. **รู้ว่าเป็นคำขอยังไง** · draft: (ก) วลีใน config + code · ทางเลือก (ข) เพิ่ม field ใน `typed_answer` (ต้อง v3 + eval และได้แค่ตอนมีโจทย์ค้าง) · (ค) classifier ใหม่ (เพิ่ม AI call ทุกข้อความ)
2. **สรุปสั้นๆ** · draft: (ก) template ใน `config/messages.yaml` · ทางเลือก (ข) prompt ใหม่ `progress_summary/v1` (ต้อง eval + 🙋 Vertex) · (ค) ส่งตัวเลขเข้า `tutor_reply` ในข้อความ
3. **`GET /exam-preps/{id}/progress` จริงใน PR นี้ไหม** · draft: ไม่ (หน้าเว็บใช้ event ใน stream · router ของ Junior)
4. **ลำดับ event** · draft: `progress_card` → `token` สรุป (ไม่มีคำนำ "นี่เลย" ก่อนการ์ดแบบ AC-9 ของเว็บ · เว็บแสดงได้ทั้ง 2 แบบ)
5. **อ่านไม่ได้** · draft: ไม่มีการ์ด + ข้อความ `progress_unavailable` (ไม่แสดงการ์ดว่างที่ทุกหัวข้อ "ยังไม่เริ่ม")
6. **session ไม่มีหัวข้อ** · draft: ไม่ตรวจคำขอ ใช้ `tutor_reply` ตามเดิม
7. **การ์ดตอนเปิดห้องยังไม่ถูกบันทึก** · draft: ไม่ทำใน PR นี้ · จดเป็นงานต่อ

## 11. Spec changes needed

- `config/messages.yaml` (shared · ต้องถามก่อนแก้และแจ้งกลุ่ม): `room.progress_phrases`, `room.progress_summary`, `room.progress_summary_exam_day`, `room.progress_back_to_problem`, `room.progress_unavailable`
- `specs/system/api.md` (shared): ใต้ `POST /sessions/{id}/messages` (text) เพิ่ม v1.x · ข้อความที่เป็นคำขอดูความคืบหน้า → `progress_card` → `token` → `done` · บันทึกแถว `card` (id ไม่อยู่ใน `message_ids`) · ไม่เรียก AI · โจทย์ค้างไม่เปลี่ยน
- `specs/system/ai-orchestration.md` §2.2.2: ต่อท้ายบรรทัด TM-11 ว่า "รู้จากวลีใน config (code) · สรุปเป็น template ไม่ใช่ LLM · ดู `tutor/progress-mid-session.md`"
- `specs/features/tutor/progress-card.md` §9: บรรทัด intent ชี้มาที่ spec นี้
- `specs/requirements/requirements.md` TM-11: ไม่เปลี่ยน status จนกว่าจะ implement (ห้องเดโม่ยังไม่มี)
