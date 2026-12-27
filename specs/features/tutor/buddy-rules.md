# Feature: buddy ตามกฎของ code (rule engine ใน domain)

| | |
|---|---|
| Area | buddy |
| Requirements | TM-05 (buddy แทรกตามกฎของ code เท่านั้น: 4 roles · hard gates · ห้ามตอบถูกเมื่อ user เพิ่งผิดติดกัน · นอกบทเรียน 1 ประโยค) · SA-09 (ไม่ใช้ข้อยกเว้นนอกเรื่องกับ distress) |
| Owner | Jam |
| Reviewer | Jam · May ดูย้อนหลัง (หน้าเว็บ buddy ใช้ผลนี้ใน PR ถัดไป) |
| Status | approved 2026-12-26 (Jam · §10 ทุกข้อตามข้อเสนอ (ก) · แก้ ai-orchestration §2.1 ได้) · implemented 2026-12-26 (domain เท่านั้น · ต่อเข้าห้องใน PR ถัดไป) |
| Related system spec | ai-orchestration.md §1.3 (P1 code ตัดสินใจ), §2.1.3 (gap + hard gates), §2.1.4 (roles), §2.1.5 (pseudocode), §2.1.7 (นอกเรื่อง), §2.1.8 (`buddy_events`), §2.5 (mode) · learning-model.md §8 · `config/learning.yaml` → `buddy.*` · `0001_init.sql` (`buddy_events.role` check: `encourage`, `teach_back`, `ask_trap`, `wrong_demo`, `off_topic`) |

## 1. Context

TM-05 ให้ buddy พูดตามกฎของ code เท่านั้น ai-orchestration §2.1.5 เขียน pseudocode ไว้แล้ว และ `config/learning.yaml` มีค่า `buddy:` แล้ว แต่ยังไม่มีโค้ด · feature นี้ทำ **rule engine เป็น pure function** ใน `app/domain/buddy.py` แบบเดียวกับ stage machine (#168 domain ก่อน · #204 ต่อเข้าห้อง) · ยังไม่ต่อเข้าห้องติว ไม่แก้ prompt ไม่มี migration · PR ถัดไปต่อเข้าห้อง (อ่านข้อมูลจาก DB · `tutor_reply` เขียนทั้งฉาก §2.1.6 · บันทึก `buddy_events`)

## 2. Behavior

ทุกค่าอ่านจาก `cfg.buddy` (`BuddyConfig`) · ไม่มีตัวเลขในโค้ด

### 2.1 Input

`buddy_decide(state, cfg) -> BuddyScene | None` · `state: BuddyState` สร้างโดยผู้เรียก (PR ถัดไป):

| field | type | มาจาก (PR ถัดไป) |
|---|---|---|
| `enabled` | bool | `buddy_profiles.enabled` (ไม่มีแถว → false) |
| `frequency` | `"low" \| "med" \| "high" \| None` | `buddy_profiles.params.frequency` (params null → None) |
| `muted` | bool | `tutor_sessions.buddy_muted` |
| `mode` | `Mode` | mode ของ session (planner-room §2.5) |
| `problem_pending` | bool | มีโจทย์รอคำตอบ ณ จังหวะที่ buddy จะพูด (หลังตอบที่จบโจทย์ = false · หลังตอบผิดที่ยังใบ้ต่อ = true) |
| `count_in_topic` | int ≥ 0 | จำนวน `buddy_events` ของหัวข้อนี้ใน session นี้ (§10 ข้อ 1) |
| `turns_since_buddy` | int ≥ 0 \| None | จำนวนข้อความ user นับจาก buddy พูดครั้งล่าสุดใน session นี้ · None = ยังไม่เคยพูดใน session นี้ |
| `intent` | `"emotion" \| "off_topic" \| "distress" \| None` | intent ของข้อความ user ล่าสุด (ผู้เรียกตัดสิน · None = ข้อความปกติหรือคำตอบ) |
| `fail_streak` | int ≥ 0 | `fail_streak` ของ skill ปัจจุบัน หลังคำตอบล่าสุด (stage machine) |
| `last_error_type` | `ErrorType \| None` | error ของคำตอบผิดล่าสุด |
| `topic_just_done` | bool | stage machine เพิ่งให้ Done ใน turn นี้ |
| `teach_back_asked` | bool | มี `buddy_events` role `teach_back` ของหัวข้อนี้ใน session นี้แล้ว |
| `hardest_skill` | str \| None | ชื่อ skill ที่ยากที่สุดของหัวข้อ (ผู้เรียกเลือก · §10 ข้อ 6) |
| `teach_just_ended` | bool | turn นี้ tutor เพิ่งสอนจบ (Step มี `teach`) |
| `traps` | tuple[str, ...] | `past_exam_questions.trap` ของ skill ปัจจุบัน (ไม่ว่าง · ตามลำดับที่ผู้เรียกส่ง) |
| `practice_right` | bool | stage ของ turn นี้คือ Practice และคำตอบล่าสุดถูก |
| `mistakes` | tuple[Mistake, ...] | `topic_skills.common_mistakes` ของ skill ปัจจุบัน · `Mistake(error_type, text)` |
| `user_error_types` | frozenset[ErrorType] | error type ที่ user เคยทำผิดใน skill นี้ (`attempts`) |
| `used_seeds` | frozenset[str] | seed ที่ buddy เคยใช้กับ user คนนี้ (role `ask_trap`, `wrong_demo` · §10 ข้อ 4) |

### 2.2 quota (§2.1.3 ข้อ 3)

`quota(frequency, mode) = cfg.quota_per_topic[frequency]` · ถ้า `mode ∈ cfg.halve_quota_in_modes` → `ceil(q / 2)` (1 → 1, 2 → 1, 3 → 2 · 0 → 0)

### 2.3 กฎ (ตามลำดับ · ข้อแรกที่ให้ผลชนะ)

1. `not enabled` หรือ `frequency is None` หรือ `muted` → None
2. `intent = distress` → None (SA-09 · ai-orchestration §2.9 เป็นคนตอบ · §2.1.7)
3. `count_in_topic ≥ quota` → None
4. `turns_since_buddy` ไม่ใช่ None และ `< cfg.min_user_turns_between` → None
5. **ข้อยกเว้นนอกเรื่อง** (§2.1.7 · ผ่าน gate 1–4 แล้ว แต่ไม่ดู `problem_pending` · §10 ข้อ 2–3):
   - `intent = emotion` → `encourage` · trigger `intent_emotion` · seed = `last_error_type` (None ได้) · `one_sentence = true`
   - `intent = off_topic` → `off_topic` · trigger `intent_off_topic` · seed None · `one_sentence = true`
6. `problem_pending` → None (§2.1.3 ข้อ 2 · ไม่แทรกตอน user กำลังคิด)
7. roles ตามลำดับ (§2.1.4 · ความรู้สึกมาก่อนเนื้อหา) · role ที่ seed ไม่มี → ข้ามไป role ถัดไป:
   1. **`encourage`** · `fail_streak ≥ cfg.encourage_fail_streak` · trigger `fail_streak` · seed = `last_error_type`
   2. **`teach_back`** · `topic_just_done` และ `not teach_back_asked` และ `hardest_skill` ไม่ว่าง · trigger `topic_done` · seed = `hardest_skill`
   3. **`ask_trap`** · `teach_just_ended` และมี trap ที่ไม่อยู่ใน `used_seeds` · trigger `teach_ended` · seed = trap แรกที่ยังไม่ใช้
   4. **`wrong_demo`** · `practice_right` และมี mistake ที่ `error_type ∉ user_error_types` และ `text ∉ used_seeds` · trigger `practice_right` · seed = `text` ของ mistake แรกที่ตรง
8. ไม่มี role ไหนตรง → None

### 2.4 Output

`BuddyScene(role, trigger, seed, one_sentence)` · `role` เป็นค่าใน check ของ `buddy_events.role` · `trigger` และ `seed` ใช้เขียน `buddy_events` ใน PR ถัดไป · `seed: str | None` (`ErrorType` เป็น str)

ข้อห้ามของแต่ละ role (prompt ใน PR ถัดไปต้องทำตาม · code ไม่ได้เขียนข้อความเอง):

| role | ข้อห้าม (ai-orchestration §2.1.4 · TM-05) |
|---|---|
| `encourage` | ห้ามตอบถูกหรือบอกว่าตัวเองทำได้ |
| `teach_back` | ถามให้ user อธิบาย · ไม่เกิน 1 ครั้งต่อหัวข้อ (กฎข้อ 7.2) |
| `ask_trap` | ต้องเป็นคำถาม ไม่ใช่เฉลย |
| `wrong_demo` | tutor ต้องแก้ในฉากเดียวกันเสมอ |
| `off_topic` | 1 ประโยค แล้ว tutor ดึงกลับ |

ไม่มี role ไหนให้ buddy ตอบถูก จึงไม่มีกรณีที่ buddy ตอบถูกหลัง user ผิดติดกัน (TM-05) · `wrong_demo` เกิดได้หลัง user ตอบถูกเท่านั้น

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input | `BuddyState` (§2.1) · `BuddyConfig` | `enabled`, `frequency="med"`, `mode="normal"`, `problem_pending=false`, `count_in_topic=0`, `turns_since_buddy=None`, `teach_just_ended=true`, `traps=("x² + 49 แยกไม่ได้ในจำนวนจริง",)` |
| Output | `BuddyScene \| None` | `BuddyScene("ask_trap", "teach_ended", "x² + 49 แยกไม่ได้ในจำนวนจริง", False)` |

## 4. Acceptance criteria

ค่าขอบอ่านจาก `LearningConfig` ของ test (`cfg.buddy`) · pure function · ไม่ใช้ AI

`BASE` = state ที่ผ่านทุก gate และ trigger ของ `ask_trap` ตรง (ตัวอย่างใน §3) · แต่ละ AC เปลี่ยนเฉพาะ field ที่บอก

**hard gates**

- **AC-1 (TM-05)** happy path: `BASE` → `ask_trap` · trigger `teach_ended` · seed = trap · `one_sentence = false`
- **AC-2 (TM-05)** ปิดหรือ mute: `enabled = false` → None · `frequency = None` → None · `muted = true` → None
- **AC-3 (TM-05)** โจทย์ค้าง: `problem_pending = true` → None (ทุก role ใน §2.3 ข้อ 7 · parametrize trigger ของ 4 roles)
- **AC-4 (TM-05) boundary ของ quota** ต่อ `frequency` (low, med, high) ใน mode `normal`: `count_in_topic = q − 1` → scene · `= q` → None · `= q + 1` → None (`q` จาก `cfg.quota_per_topic`)
- **AC-5 (TM-05)** quota หารครึ่ง: ทุก mode ใน `cfg.halve_quota_in_modes` · `q' = ceil(q / 2)` · `count_in_topic = q' − 1` → scene · `= q'` → None · mode ที่ไม่อยู่ในรายการ (`normal`, `tight`) ใช้ `q` เต็ม · frequency ที่ `q = 1` ยังได้ `q' = 1`
- **AC-6 (TM-05)** `quota` เป็น function ที่ test ตรงได้: `quota(f, m, cfg)` ตรงกับ §2.2 ทุกคู่ (frequency × mode) · `quota_per_topic` = 0 → 0 ทุก mode (config ของ test)
- **AC-7 (TM-05) boundary ของระยะห่าง:** `turns_since_buddy = min − 1` → None · `= min` → scene · `= min + 1` → scene · `None` → scene (`min = cfg.min_user_turns_between`)

**roles**

- **AC-8 (TM-05) boundary ของ encourage:** `fail_streak = cfg.encourage_fail_streak − 1` (และ trigger อื่นไม่ตรง) → None · `= cfg.encourage_fail_streak` → `encourage` trigger `fail_streak` seed = `last_error_type` · `+ 1` → `encourage`
- **AC-9 (TM-05)** `teach_back`: `topic_just_done`, `hardest_skill = "แยกกำลังสาม"` → `teach_back` seed "แยกกำลังสาม" · `teach_back_asked = true` → ไม่ใช่ `teach_back` · `hardest_skill = None` → ไม่ใช่ `teach_back`
- **AC-10 (TM-05)** `ask_trap`: trap แรกอยู่ใน `used_seeds` → seed = trap ที่สอง · ทุก trap อยู่ใน `used_seeds` → ไม่ใช่ `ask_trap` · `traps = ()` → ไม่ใช่ `ask_trap` · `teach_just_ended = false` → ไม่ใช่ `ask_trap`
- **AC-11 (TM-05)** `wrong_demo`: `practice_right`, mistakes `[(sign, "ลืมเปลี่ยนเครื่องหมาย"), (calculation, "คูณผิด")]`, `user_error_types = {sign}` → `wrong_demo` seed "คูณผิด" · `user_error_types = {sign, calculation}` → None · seed อยู่ใน `used_seeds` → None · `practice_right = false` → None
- **AC-12 (TM-05)** ลำดับ role: trigger ตรงพร้อมกันทุก role → `encourage` · ไม่มี encourage → `teach_back` · ไม่มี teach_back → `ask_trap` · ไม่มี ask_trap → `wrong_demo` (table-driven)
- **AC-13 (TM-05)** ไม่มี trigger ตรง → None
- **AC-14 (TM-05)** ไม่ตอบถูกหลังผิดติดกัน: ทุก state ที่ `fail_streak ≥ 1` และ `practice_right = false` → role ไม่ใช่ `wrong_demo` (และไม่มี role ไหนที่ให้ buddy ตอบ · ตรวจด้วยตาราง state ที่ trigger ทุกแบบตรง)

**ข้อยกเว้นนอกเรื่อง**

- **AC-15 (TM-05)** `intent = off_topic`: `problem_pending = true` → `off_topic` trigger `intent_off_topic` seed None `one_sentence = true` · `problem_pending = false` → เหมือนกัน
- **AC-16 (TM-05)** `intent = emotion` (ระหว่างมีโจทย์ค้าง) → `encourage` trigger `intent_emotion` seed = `last_error_type` `one_sentence = true`
- **AC-17 (TM-05)** ข้อยกเว้นยังผ่าน gate อื่น: `intent = off_topic` กับ `muted`, `count_in_topic = quota`, `turns_since_buddy = min − 1` → None ทุกกรณี
- **AC-18 (SA-09)** `intent = distress` → None ทุกกรณี (รวม state ที่ trigger ทุกแบบตรงและไม่มีโจทย์ค้าง)

**config**

- **AC-19 (TM-05)** ค่าทั้งหมดมาจาก config: เปลี่ยน `min_user_turns_between`, `encourage_fail_streak`, `quota_per_topic`, `halve_quota_in_modes` ใน config ของ test แล้วผลเปลี่ยนตาม (`model_copy`) · `halve_quota_in_modes` ที่มีค่าที่ไม่ใช่ `Mode` → config โหลดไม่ผ่าน (validation)

## 5. Data changes

ไม่มี · `buddy_events`, `buddy_profiles`, `tutor_sessions.buddy_muted`, `past_exam_questions.trap`, `topic_skills.common_mistakes` มีใน `0001` แล้ว (ใช้ใน PR ถัดไป)

## 6. API / SSE changes

ไม่มี

## 7. AI calls

ไม่มี

## 8. Test plan

| ไฟล์ | ระดับ | AC |
|---|---|---|
| `tests/unit/test_buddy.py` (ใหม่) | unit · pure · table-driven | AC-1–18 |
| `tests/unit/test_buddy.py` หรือ test ของ settings | unit | AC-19 |

## 9. Out of scope

- ต่อเข้าห้องติว: อ่าน state จาก DB, บันทึก `buddy_events`, `tutor_reply` v3 เขียนทั้งฉาก (`@tutor:` / `@buddy:` · §2.1.6) + eval, แยก stream เป็น `token` speaker `buddy` · PR ถัดไป
- migration policy insert ของ `buddy_events` (ใน `0001` มีแค่ select) · PR ถัดไป · Junior `db push`
- intent router (`emotion`, `off_topic`, `distress`, `teach_back` ของข้อความถัดไป · `command` mute buddy) · domain รับ `intent` มาเป็น input · `distress`, `emotion`, `off_topic` ถูกแยกแล้ว (`tutor/intent-router.md` · 27 ธ.ค.) แต่ห้องยังไม่ส่ง `emotion` / `off_topic` เข้า `buddy_decide` (`buddy_scene` v2)
- `teach_back` ของข้อความถัดไปไม่นับ mastery (§2.1.6) · PR ถัดไป
- หน้าเว็บ (May · S6)

## 10. Open questions

1. **quota นับต่อ session หรือตลอดไป** · §2.1.3 เขียน "จำนวนครั้งที่แทรกในหัวข้อนี้" ไม่บอกขอบเขต · draft: ต่อ session (`count_in_topic`, `teach_back_asked` นับใน session นี้) · ถ้านับตลอดไป หัวข้อหนึ่ง buddy พูดได้ 1–3 ครั้งทั้งชีวิต
2. **ข้อยกเว้นนอกเรื่องข้าม gate ไหน** · §2.1.7 บอก "แม้จะอยู่นอก gap" และ "นับเข้า quota" · draft: ข้ามแค่โจทย์ค้าง ยังต้องผ่าน mute, quota, ระยะห่าง · ทางเลือก: ข้ามระยะห่างด้วย · ข้ามทุก gate ยกเว้น mute
3. **บ่นเหนื่อยเป็น role ไหน** · ตาราง §2.1.4 ให้ intent บ่นเหนื่อย/ท้อเป็น `encourage` · §2.1.7 รวมบ่นไว้กับนอกเรื่อง · draft: `emotion` → `encourage` (1 ประโยค, ตอนมีโจทย์ค้างได้) · `off_topic` → `off_topic`
4. **trap หรือ mistake ที่ "ยังไม่เจอ"** · ไม่มีที่ไหนเก็บว่า user เจอ trap แล้ว · draft: ยังไม่เจอ = ไม่เคยเป็น seed ของ buddy กับ user คนนี้ (`buddy_events` ทุก session) · mistake ยังต้องเป็น error type ที่ user ไม่เคยทำผิดใน skill นี้ตาม §2.1.4
5. **"Teach จบ" คือจังหวะไหน** · draft: turn ที่ stage machine ให้ Step ที่มี `teach` (อธิบายหลังตอบผิดแล้วต่อด้วย Verify) · ผู้เรียกส่ง `teach_just_ended` · ฉาก buddy อยู่หลังคำอธิบายก่อนโจทย์ Verify (gap)
6. **"skill ที่ยากที่สุด"** · ไม่มี field ความยากของ skill · draft: domain รับชื่อมาเป็น input · ผู้เรียก (PR ถัดไป) ตัดสิน เช่น skill ที่ผิดบ่อยที่สุดของ user ในหัวข้อนี้ หรือ `exam_freq` สูงสุด
7. **ใส่ `halve_quota_in_modes` เป็น `list[Mode]`** · ตอนนี้เป็น `list[str]` จึงพิมพ์ผิดได้โดยไม่มีใครรู้ · draft: เปลี่ยน type ใน `BuddyConfig` (ไม่แก้ค่าใน yaml)

## 11. Spec changes needed

- ai-orchestration §2.1.3, §2.1.7: เขียนขอบเขตของ quota (ข้อ 1), gate ของข้อยกเว้น (ข้อ 2) และ role ของบ่นเหนื่อย (ข้อ 3) ตามที่ตัดสิน · ชี้มาที่ spec นี้
- `config/learning.yaml`: ไม่เปลี่ยนค่า (ข้อ 7 แก้แค่ type ใน `settings.py`)
