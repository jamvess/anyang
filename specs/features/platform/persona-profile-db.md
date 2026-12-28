# Feature: บันทึก persona และโปรไฟล์ลง DB จริง · `/me/tutor-profile`, `/me/buddy-profile`, `PUT /me/profile`

| | |
|---|---|
| Area | platform (persona · บัญชี · flow 2.7) |
| Requirements | UM-03, UM-04, UM-05 (บันทึกคนที่เลือก) · UM-08 (ชื่อเล่น ระดับการศึกษา ภาษา) · UM-09 (อ่านกลับและแก้ทีหลัง · ฝั่ง API) · SA-06 |
| Owner | Jam ช่วง solo (งานของ Junior) |
| Reviewer | Jam (spec + test) · Junior ดูย้อนหลัง (DB, API) · May ดูย้อนหลัง (S04, S05, S06 เรียก API นี้) |
| Status | implemented 2026-12-28 (PR #214) · approved 2026-12-28 (Jam · §10 ใช้ข้อเสนอทุกข้อ) |
| Related system spec | `api.md` "Persona และโปรไฟล์ (v1.12)" และรอตัดสิน v1.12 ข้อ 1, 3, 4 · `ai-orchestration.md` §2.7 · `0001_init.sql` `profiles`, `tutor_profiles`, `buddy_profiles`, policy `owner_rows` · `display-name.md` (`GET`/`PATCH /me/profile`) · `onboarding-crew.md` §2.1 ข้อ 4, §2.2 (ลำดับ `PUT` ของหน้าเว็บ) · `tutor/room-sessions-db.md` §2 ข้อ 5 · `tutor/buddy-room.md` §2.2 · UC-01 ขั้น 7–8, A2, E6 |

## 1. Context

หน้าเว็บ S04 และ S05 ให้ผู้ใช้เลือกติวเตอร์และเพื่อนติวแล้วส่ง `PUT` ครบแล้ว (#186) แต่ API ยังเป็น stub ที่ตอบค่าเดิมกลับโดยไม่บันทึก ห้องติวจึงใช้ชื่อติวเตอร์ของ preset แรกเสมอ และ buddy ไม่เคยพูดในห้องของผู้ใช้จริง เพราะไม่มีแถวใน `buddy_profiles` · feature นี้ทำให้ 5 endpoint อ่านและเขียน DB จริงเมื่อมี token: `GET`/`PUT /me/tutor-profile`, `GET`/`PUT /me/buddy-profile` และ `PUT /me/profile` · ตารางและ RLS มีตั้งแต่ `0001` จึงไม่มี migration

## 2. Behavior

**2.1 เลือกทางตาม token** (ตารางเดียวกับ `display-name.md` §2.1 · ใช้กับทั้ง 5 endpoint)

| | มี token ที่ถูก | token ผิด | ไม่มี token |
|---|---|---|---|
| `AUTH_REQUIRED=true` | **DB จริง** · ไม่มี `X-Stub` | `401 invalid_token` | `401 missing_token` |
| `AUTH_REQUIRED=false` | **DB จริง** · ไม่มี `X-Stub` | `401 invalid_token` | **stub เดิม** พร้อม `X-Stub: true` · ไม่แตะ DB |

- ทาง DB ใช้ client ของผู้ใช้ (`get_user_db`) จึงผ่าน RLS `owner_rows` · `tenant_id` และ `user_id` ของแถวใหม่มาจาก token เท่านั้น
- body ถูกตรวจก่อนแตะ DB ทุกครั้ง · กฎของ body ไม่เปลี่ยนจาก api.md v1.12

**2.2 แถวของ persona: เพิ่มแถวใหม่ทุกครั้งที่บันทึก** (api.md รอตัดสิน v1.12 ข้อ 4)

1. `PUT` หา `version` สูงสุดของผู้ใช้ในตารางนั้น แล้ว insert แถวใหม่ที่ `version` = ค่านั้น + 1 · ยังไม่มีแถว → `version` = 1 · แถวเก่าไม่ถูกแก้หรือลบ
2. "แถวล่าสุด" = `version` สูงสุด ถ้าเท่ากันเอา `created_at` ล่าสุด · กฎเดียวกับที่ห้องติวใช้อยู่ (`room-sessions-db.md` §2 ข้อ 5)
3. ส่งพร้อมกันสองครั้งอาจได้ `version` ซ้ำกัน (ไม่มี unique ใน DB) · ยอมรับ เพราะข้อ 2 ยังเลือกแถวเดียวเสมอ
4. ส่งค่าเดิมซ้ำก็เพิ่มแถวเหมือนกัน (หน้าเว็บส่งทั้งคู่ใหม่เมื่อ `PUT` ใดล้ม)

**2.3 ติวเตอร์** (UM-03, UM-05, UM-09)

1. `PUT /me/tutor-profile` → เก็บ `params` (หลังตัดช่องว่างตามกฎ `PersonaText`) และ `description` ลง `description_raw` · ตอบ `200` `{params, description, version}` ของแถวใหม่
2. `GET /me/tutor-profile` → แถวล่าสุด · ไม่มีแถว → `404 not_found`
3. `description` ไม่เข้า prompt (§2.7) และไม่ลง log
4. `description` ที่มีอักขระ NUL (`U+0000`) → `422 validation_error` ทั้งติวเตอร์และเพื่อนติว เพราะคอลัมน์ `text` เก็บไม่ได้ (ไม่งั้นได้ `503` ที่ลองใหม่กี่ครั้งก็ไม่หาย) · อักขระอื่นรวมขึ้นบรรทัดและ tab เก็บตามที่ส่ง (self-review PR #214)

**2.4 เพื่อนติว** (UM-04, UM-05, UM-09)

1. `PUT /me/buddy-profile` → เหมือนติวเตอร์ เพิ่ม `enabled`
2. **`params: null`** (ไม่เอาเพื่อน) → คอลัมน์ห้าม null จึงเก็บเป็น `{}` (api.md รอตัดสิน v1.12 ข้อ 3) · ตอนอ่าน `{}` ตอบเป็น `params: null`
3. `enabled: false` พร้อม `params` → เก็บ `params` ไว้ตามที่ส่ง เปิดกลับแล้วไม่หาย
4. `GET /me/buddy-profile` → แถวล่าสุด · ไม่มีแถว → `404 not_found` (ต่างจากแถวที่ `enabled: false` ซึ่งแปลว่าเลือกแล้วว่าไม่เอา)

**2.5 `PUT /me/profile`** (UM-08 · หน้า S06)

1. update แถว `profiles` ของผู้ใช้ 3 คอลัมน์: `nickname`, `education_level`, `explain_language` · ไม่มีแถว → `404 not_found` ไม่สร้างแถวเอง (เหมือน `PATCH`)
2. **`auto_read`** ยังไม่มีคอลัมน์ (api.md รอตัดสิน v1.12 ข้อ 1) · body ยังต้องส่งตามสัญญาเดิม แต่ไม่ถูกบันทึก · response ตอบ `auto_read: false` เสมอ ไม่ตอบ `true` ที่ไม่ได้เก็บ · ระบบเสียง (TM-09) ยังไม่มี จึงยังไม่มีผลกับผู้ใช้
3. ตอบ `200` `Profile` ของแถวหลัง update · `setup_step` คำนวณจากข้อมูลจริง (`display-name.md` §2.2 ข้อ 2)
4. `nickname` ที่เป็น string ไม่ว่าง แต่ผิด whitelist หรือยาวเกินเพดาน → `422 validation_error` ที่ `message` เป็นข้อความไทยเดียวกับ `PATCH` (`display-name.md` §2.3 ข้อ 1b) · เหมือนกันทั้งทาง DB และ stub · ชื่อว่าง, null หรือผิดชนิด → `422 validation_error` ข้อความเดิมของ validation (`PUT` ไม่รับชื่อว่าง)
5. `PATCH /me/profile` ไม่เปลี่ยน

**2.6 ผลต่อห้องติว** (ยืนยันด้วย test · แก้โค้ดของห้องแค่สองจุดจาก self-review PR #214 ด้านล่าง)

- `Room.tutor_name` และ `Room.buddy_name` เป็นชื่อที่บันทึก เมื่อโหลดห้องครั้งถัดไป
- buddy พูดตามกฎของ `buddy-room.md` ด้วย `enabled`, `frequency` และ `personality` ที่บันทึก ตั้งแต่ turn ถัดไป
- **ข้อจำกัด:** ค่าอื่นของติวเตอร์ (`formality`, `energy`, `strictness`, `humor`, `emoji`, `explain_style`, `self_pronoun`, `call_user`) ยังไม่เข้า prompt ของติวเตอร์ ติวเตอร์จึงพูดเหมือนเดิมทุกแบบ (§9) · **แก้แล้ว 28 ธ.ค.:** `tutor-persona-prompts.md`
- **ตรวจชื่อซ้ำก่อนเข้า prompt ของ buddy** (ai-orchestration §2.7 ข้อ 5): RLS ให้ผู้ใช้ insert แถวของตัวเองตรงๆ ได้โดยไม่ผ่าน `PUT` · ค่าที่ผิด whitelist หรือยาวเกินเพดานไม่เข้า prompt (`buddy-room.md` §2.4 ข้อ 1)
- **ข้อความเก่าของ buddy** หลังเปลี่ยนเป็นไม่เอาเพื่อน แสดงชื่อ "เพื่อนติว" (`chat-room-ui.md` §2)

**2.7 DB ล่ม หรือแถวมีรูปร่างผิด**

- ติดต่อหรือใช้ DB ไม่ได้ → `503 db_unavailable` ข้อความคงที่เดิม · log ไม่มี token และไม่มีคำบรรยาย
- แถวใน DB ที่ `params` ไม่ตรง `TutorParams` / `BuddyParams` (`params` เป็น jsonb ไม่มี check) → `GET` ตอบ `503 db_unavailable` เหมือน `GET /me/profile` · บันทึกใหม่ด้วย `PUT` ได้

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input `PUT` ติวเตอร์ | `TutorProfileRequest` | `{"params": {"name": "พี่ตาล", …}, "description": null}` |
| Output ติวเตอร์ | `TutorProfile` | `{"params": {…}, "description": null, "version": 1}` |
| Input `PUT` เพื่อนติว | `BuddyProfileRequest` | `{"enabled": false, "params": null, "description": null}` |
| Output เพื่อนติว | `BuddyProfile` | `{"enabled": false, "params": null, "description": null, "version": 2}` |
| Input `PUT` โปรไฟล์ | `ProfileRequest` | `{"nickname": "ปาล์ม", "education_level": "university", "explain_language": "th_en", "auto_read": false}` |
| Output โปรไฟล์ | `Profile` | `{…, "auto_read": false, "setup_step": "done"}` |
| Error | `ErrorResponse` | `401` · `404 not_found` · `422 validation_error` · `422 message_too_long` · `503 db_unavailable` |

## 4. Acceptance criteria

**ติวเตอร์**

- **AC-1 (UM-03)** Given ผู้ใช้ A ยังไม่มีแถว When `PUT /me/tutor-profile` ด้วย params ของ preset และ `description: null` Then `200` · `version = 1` · ไม่มี `X-Stub` · DB มี 1 แถวของ A ที่ `tenant_id`, `user_id` ตรงกับ token และ `description_raw` เป็น null
- **AC-2 (UM-09)** Given AC-1 When `GET /me/tutor-profile` Then `200` · ค่าเดียวกับที่บันทึก
- **AC-3 (UM-09)** Given A มี `version = 1` When `PUT` ด้วยชื่อใหม่ Then `version = 2` · `GET` ได้ค่าใหม่ · แถว `version = 1` ยังอยู่และไม่เปลี่ยน
- **AC-4 (UM-05)** Given ใดๆ When `PUT` พร้อม `description` Then เก็บใน `description_raw` ตามที่ส่ง · `GET` คืนข้อความเดิม · ไม่มีคำบรรยายใน log
- **AC-5 (UM-09)** Given A ยังไม่มีแถว When `GET` Then `404 not_found`
- **AC-6 (UM-09)** Given สองแถวที่ `version` เท่ากัน When `GET` Then ได้แถวที่ `created_at` ล่าสุด

**เพื่อนติว**

- **AC-7 (UM-04)** Given ใดๆ When `PUT /me/buddy-profile` `{enabled: true, params, description: null}` Then `200` · `GET` ได้ค่าเดียวกัน
- **AC-8 (UM-04 · UC-01 A2)** Given ใดๆ When `PUT` `{enabled: false, params: null, description: null}` Then `200` · `params: null` · DB เก็บ `{}` · `GET` ตอบ `enabled: false`, `params: null`
- **AC-9 (UM-04)** Given ใดๆ When `PUT` `{enabled: false, params: P}` Then `GET` ได้ `params = P`
- **AC-10 (UM-04)** Given A ยังไม่มีแถว When `GET` Then `404 not_found`
- **AC-11 (UM-09)** Given buddy เปิดอยู่ที่ `version = 1` When `PUT` แบบไม่เอาเพื่อน Then `version = 2` · `GET` ตอบ `enabled: false`

**โปรไฟล์**

- **AC-12 (UM-08)** Given A มีแถว `profiles` When `PUT /me/profile` ครบ 4 field Then `200` · DB มี `nickname`, `education_level`, `explain_language` ตามที่ส่ง · `GET` ได้ค่าเดียวกัน
- **AC-13 (UM-08)** Given ใดๆ When `PUT` ด้วย `auto_read: true` Then `200` · `auto_read = false` · 3 field อื่นถูกบันทึก
- **AC-14 (UM-08 · UC-01 E6)** Given บัญชีใหม่ When บันทึกติวเตอร์ → เพื่อนติว (แบบไม่เอาเพื่อนก็นับ) → โปรไฟล์ Then `setup_step` = `crew` → `crew` → `profile` → `done` ตามลำดับ (ก่อนบันทึก, หลังแต่ละขั้น)
- **AC-15 (UM-08)** Given A ไม่มีแถว `profiles` When `PUT /me/profile` Then `404 not_found` · ไม่มีแถวใหม่
- **AC-17 (UM-08)** Given ใดๆ When `PUT /me/profile` ด้วย `nickname` `"ปาล์ม!"` หรือยาว `guards.max_persona_text_chars + 1` Then `422 validation_error` · `message` = ข้อความไทยของ `PATCH` ที่เติมเพดานแล้ว · เหมือนกันทั้งมี token และ stub · ยาวเท่าเพดาน → `200`

**ห้องติว**

- **AC-16 (TM-13, UM-09)** Given A บันทึกติวเตอร์ "พี่ฟ้า" และเพื่อนติว "มีน" ผ่าน API When `GET /sessions/{id}` Then `tutor_name = "พี่ฟ้า"`, `buddy_name = "มีน"` · บันทึกแบบไม่เอาเพื่อนแล้วโหลดใหม่ → `buddy_name = null`

**กฎร่วม**

- **AC-invalid (UM-05, UM-08)** Given มี token When body ผิดกฎ (`enabled: true` ไม่มี `params`, ชื่อผิด whitelist, `education_level` นอก enum) Then `422 validation_error` · ไม่เรียก repository
- **AC-nul (UM-05)** Given มี token When `PUT` ติวเตอร์หรือเพื่อนติวด้วย `description` ที่มี `U+0000` Then `422 validation_error` · ไม่เรียก repository · ขึ้นบรรทัดและ tab → `200` เก็บตามที่ส่ง
- **AC-boundary (UM-05)** `max = guards.max_message_chars` · `description` ยาว `max − 1` และ `max` → `200` · `max + 1` → `422 message_too_long` · ไม่เรียก repository · ใช้กับทั้งติวเตอร์และเพื่อนติว
- **AC-stub (UM-09)** Given `AUTH_REQUIRED=false` ไม่มี token When เรียกทั้ง 5 endpoint Then พฤติกรรมเดิม + `X-Stub: true` · ไม่แตะ DB · test ที่ review แล้วผ่านโดยไม่แก้
- **AC-auth-required (SA-06)** Given `AUTH_REQUIRED=true` When ไม่มี token Then `401 missing_token` · token ผิด → `401 invalid_token` · ไม่เรียก repository
- **AC-db-down (UM-09)** Given repository โยน error ของ DB When เรียก endpoint ใด Then `503 db_unavailable` · ไม่มีรายละเอียดของ exception
- **AC-bad-row (UM-09)** Given แถวล่าสุดมี `params = {"name": "พี่ฟ้า"}` (ไม่ครบ) When `GET` ติวเตอร์ Then `503 db_unavailable` · `PUT` ค่าที่ถูกแล้ว `GET` → `200` · เพื่อนติวที่ `enabled: true` แต่ `params = {}` → `503`
- **AC-tenant (SA-06)** Given A และ B คนละ tenant ต่างบันทึก persona When A `GET` Then เห็นของ A เท่านั้น · client ของ A `select`, `update`, `delete` แถวของ B ใน `tutor_profiles` และ `buddy_profiles` ได้ 0 แถว · insert แถวที่ `tenant_id` หรือ `user_id` เป็นของ B ไม่ได้

## 5. Data changes

ไม่มี migration · ใช้ `tutor_profiles`, `buddy_profiles`, `profiles` และ policy `owner_rows` ของ `0001_init.sql`

## 6. API / SSE changes

รูปร่าง request และ response ไม่เปลี่ยน (ไม่ต้อง `gen:api` ถ้า OpenAPI ไม่ต่าง · ตรวจตอน implement)

| Endpoint | เปลี่ยน | Response เมื่อมี token |
|---|---|---|
| `GET /me/tutor-profile`, `GET /me/buddy-profile` | stub → DB | `200` · `401` · `404 not_found` · `503 db_unavailable` |
| `PUT /me/tutor-profile`, `PUT /me/buddy-profile` | stub → DB | `200` · `401` · `422 validation_error` · `422 message_too_long` · `503 db_unavailable` |
| `PUT /me/profile` | stub → DB | `200` · `401` · `404 not_found` · `422 validation_error` · `503 db_unavailable` |

## 7. AI calls

ไม่มี

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_persona_db_api.py` · router + fake repository | unit | AC-1 ถึง AC-5, AC-7 ถึง AC-15, AC-17, AC-invalid, AC-boundary, AC-stub, AC-auth-required, AC-db-down, AC-bad-row |
| `tests/integration/test_persona_db.py` · Supabase จริงในเครื่องหรือ CI | integration | AC-1 ถึง AC-4, AC-6 ถึง AC-9, AC-11 ถึง AC-16 |
| `tests/integration/test_rls_isolation.py` · เพิ่ม `tutor_profiles`, `buddy_profiles` (ถ้ายังไม่ครอบคลุม) | integration | AC-tenant |
| `test_persona_api_contract.py`, `test_persona_stubs.py`, `test_profile_api.py` (review แล้ว ไม่แก้) | unit | AC-stub |

## 9. Out of scope

- (ทำแล้วใน `tutor/tutor-persona-prompts.md` ยกเว้น `session_summary`) **ส่ง params ของติวเตอร์เข้า prompt** (`tutor_reply`, `open_session`, `explain_check`, `session_summary`) · งานของ Jam แยก PR: prompt version ใหม่ + eval case ที่ชื่อเป็นคำสั่ง (§2.7 ข้อ 5)
- Google OAuth (UM-02) · Junior ต้องตั้งค่าใน dashboard
- หน้า S06, หน้าตั้งค่า และการพากลับหน้าที่ค้างด้วย `setup_step` (May)
- คอลัมน์ `auto_read` และค่าเริ่มต้นของ `explain_language` (api.md รอตัดสิน v1.12 ข้อ 1, 2) · ต้องมี migration
- ย้าย preset ออกจาก stub และรายการ `voice_id` (api.md รอตัดสิน v1.12 ข้อ 5) · `GET /personas/presets` ยังตอบพร้อม `X-Stub`
- `DELETE /me` (UM-10)

## 10. Open questions

1. **แถวของ persona** · ข้อเสนอที่ใช้ใน draft: เพิ่มแถวเป็น version ใหม่ (§2.2) · Jam ok ข้อเสนอ 2026-12-28
2. **ไม่เอาเพื่อน** · ข้อเสนอที่ใช้ใน draft: เก็บ `{}` (§2.4 ข้อ 2) · Jam ok ข้อเสนอ 2026-12-28
3. **`auto_read`** · ข้อเสนอที่ใช้ใน draft: ไม่บันทึก ตอบ `false` (§2.5 ข้อ 2) · Jam ok ข้อเสนอ 2026-12-28
4. **ข้อความเมื่อชื่อเล่นผิดกฎใน `PUT /me/profile`** · ใช้ข้อความไทยเดียวกับ `PATCH` เมื่อผิด whitelist หรือยาวเกิน (§2.5 ข้อ 4 · AC-17) · ชื่อว่างยังเป็น `422` เหมือนเดิมเพราะ test ที่ review แล้วกำหนดไว้ · Jam ok ข้อเสนอ 2026-12-28

## 11. Spec changes needed

`api.md` เป็นไฟล์ shared · แก้ในขั้น 6 หลัง Jam ok · v1.33:

1. 5 endpoint ข้างบนอ่านและเขียน DB จริงเมื่อมี token (§2.1 ถึง §2.5)
2. รอตัดสิน v1.12: ข้อ 3 และ 4 ตัดสินแล้ว (Jam ช่วง solo · Junior ดูย้อนหลัง) · ข้อ 1 ยังเปิด บันทึกว่า `PUT` ตอบ `false` จนกว่าจะมีคอลัมน์
3. `data-model.md`: `buddy_profiles.params` = `{}` หมายถึงไม่ได้เลือกเพื่อน
