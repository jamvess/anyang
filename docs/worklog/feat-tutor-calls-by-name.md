# ติวเตอร์เรียกชื่อผู้ใช้แทน "คุณ" และผู้ใช้ตั้งชื่อเองได้ (เป้าข้อ 2 ของ advisor)

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/tutor-calls-by-name` |
| Checklist item | ยังไม่มีใน `docs/team/sprint-checklists.md` · เป้าข้อ 2 ของ advisor ("ติวเตอร์เรียกชื่อผู้ใช้แทน 'คุณ' และผู้ใช้ตั้งชื่อได้") · ใกล้กับ S5 "API ของบัญชี + persona บน DB … โปรไฟล์ (UM-08, UM-09)" · เพิ่มเข้าเช็คลิสต์ใน `/work-done` |
| Status | in progress · 2026-11-30 · `/work-done` |

## สิ่งที่มีอยู่แล้ว (สำรวจ 28 พ.ย.)

- `profiles.nickname text` (null ได้) มีตั้งแต่ `0001_init.sql` · RLS `owner_rows` (tenant + `auth.uid()`) · trigger `handle_new_user` คัดลอก `raw_user_meta_data.name` มาตรงๆ (บัญชี email + password ของ demo ได้ null · ชื่อจาก Google อาจไม่ผ่าน whitelist · api.md รอตัดสิน v1.12 ข้อ 8)
- ทางที่อ่านชื่ออยู่แล้ว: `app/db/room.py` → `ProfileFacts.nickname` → `domain/room.py` (`user_name` หรือ "คุณ") → หัวห้อง `Room.user_name` + คำทัก template `hello_named` "สวัสดี {user_name}!" (`config/messages.yaml` · ไม่เรียก AI)
- **prompt ทุกตัวยังไม่ได้รับชื่อ:** `tutor_reply/v2` (problem, conversation, message) · `explain_check/v3` · `session_summary/v1` · `open_session/v2` · ai-orchestration §2.7 ข้อ 5 บอกไว้แล้วว่าตอนนี้ยังไม่มี prompt ไหนใช้ nickname
- `GET /me/profile`, `PUT /me/profile` มีแล้วแต่**เป็น stub** (`routers/persona.py` · `X-Stub`) · `PUT` ต้องส่งทุก field (`education_level`, `explain_language`, `auto_read` ซึ่งยังไม่มีคอลัมน์) · `nickname` ใช้ `PersonaText` (whitelist ไทย/อังกฤษ/ตัวเลข/ช่องว่าง · ไม่เกิน `guards.max_persona_text_chars` = 20 · นับ code point)
- test สัญญาของ `PUT /me/profile` มีแล้วใน `tests/unit/test_persona_api_contract.py` (review แล้ว ห้ามแก้)

## Plan

- [x] 1. 🤖 (28 พ.ย.) `/spec-feature UM-08 UM-09` → `specs/features/platform/display-name.md`
- [x] 2. 🙋 (28 พ.ย. · approved) Junior review spec + ตัดสินคำถามใน §10 + ok ให้แก้ `specs/system/api.md` → v1.25 (shared · Junior บอกกลุ่มก่อน merge)
- [x] 3. 🤖 (28 พ.ย. · red) `/spec-to-tests` → unit (กฎของ body, PATCH/GET, stub, token, ไม่มีแถว, DB ล่ม, `prompt_user_name`) + integration บน DB จริง (บันทึก, อ่านกลับ, `setup_step`, หัวห้องและคำทักใช้ชื่อใหม่, ไม่มีแถว, tenant) + RLS ของ `profiles`
- [x] 4. 🙋 (29 พ.ย. · ok) Junior review test
- [x] 5. 🤖 (29 พ.ย. · green · 4 รอบ red → green) `/implement-feature` · `app/db/profile.py` (repository ผ่าน JWT ผู้ใช้ · `get()`, `update(changes)`) · `app/domain/profile.py` (`prompt_user_name()` + `setup_step`) · route `PATCH /me/profile` + `GET` ทาง DB ใน `app/routers/persona.py` · `apps/web/lib/api-schema.ts`
- [x] 6. 🤖 (29 พ.ย. · PR description แล้ว · ข้อความกลุ่มยังไม่ส่ง) handoff: รายการให้ Jam (prompt · spec §9) และ May (หน้าตั้งค่า · spec §9) ใน PR description + ข้อความกลุ่ม
- [x] 7. 🙋 (30 พ.ย. 01:46 · บัญชีทดสอบ ไม่ใช่ demo · `scripts/try_display_name.py`) PATCH ผ่าน แต่ห้องที่มีหัวข้อทักด้วย AI `open_session` ("สวัสดีครับน้อง") ไม่ใช่ template · ดู Decisions 30 พ.ย. ลองกับ `anyang-dev`: login demo → PATCH ชื่อ → เปิดห้องติวใหม่ → หัวห้องและคำทักเป็นชื่อใหม่ (ไม่มี migration · ไม่ต้อง `db push`)

## Definition of done

- ผู้ใช้ที่มี token อ่านและตั้งชื่อที่ให้ติวเตอร์เรียกได้ · ค่าที่ไม่ผ่านกฎได้ `422 validation_error` · ลบชื่อแล้วกลับเป็น "คุณ"
- `Room.user_name` (ป้ายชื่อในกล่องข้อความของผู้ใช้) และคำทัก template ของ session ใหม่ใช้ชื่อที่ตั้ง (TM-13 AC-11 เดิมยังผ่าน)
- isolation test ของ `profiles` ผ่าน (SA-06)
- api.md อัปเดต · CI ผ่าน · `/code-review` แล้ว
- PR บอกชัดว่า Jam ต้องแก้ prompt อะไร และ May ต้องทำอะไรในหน้าตั้งค่า

## Done (30 พ.ย.)

- spec AC-11 / §10 ข้อ 4 ตรงกับ UI จริง · Junior review `tests/unit/test_profile_nickname_message.py` แล้ว (ok) · 80 passed

## Decisions

- 2026-11-30 · Junior: AC-11 "หัวห้อง" → แก้ spec ให้ตรงกับ UI จริง (ชื่ออยู่ที่ป้ายชื่อในกล่องข้อความของผู้ใช้ · หัวห้องแสดง `prep_name`) · ไม่มีงานเพิ่มของ May · ที่ advisor ขอ (ติวเตอร์เรียกชื่อ) คือ `open_session` v3 ของ Jam · spec §10 ข้อ 4

- 2026-11-28 · ภาษาที่ใช้อธิบาย (`explain_language`) ไม่อยู่ใน scope · Junior สั่ง
- 2026-11-28 · Junior: `PATCH /me/profile` ส่งบาง field (ไม่ใช่ endpoint แยก) เพราะจะเพิ่มภาษาทีหลัง · `nickname` ใช้กฎ persona + ตัดช่องว่าง · ว่าง/null → null → "คุณ" · `GET` คืนชื่อดิบจาก Google แต่ `prompt_user_name()` กรองก่อนเข้า prompt
- 2026-11-28 · Junior: spec §10 ข้อ 1 `{}` → `422` · ข้อ 2 ไม่มีแถว → `404 not_found` ไม่สร้างแถว · ข้อ 3 (`explain_language` นอก enum) นอก scope ปิดพร้อมงานภาษา · `api.md` v1.25 ใน PR นี้
- 2026-11-28 · ทำใน worktree `../anyang-name` เพราะ working tree หลักกำลังรัน P9-lite

- 2026-11-29 · Junior: handoff ของ May ตาม #182 (หน้าเว็บไม่ตรวจชื่อเอง แสดง `error.message` ของ `422` ตรงๆ) · ชื่อที่ผิดกฎได้ `message` ไทย "ชื่อใช้ได้แค่ตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง ยาวไม่เกิน {max} ตัว (นับสระและวรรณยุกต์ด้วย)" (`{max}` จาก `guards.max_persona_text_chars`) · spec §2.3 ข้อ 1b, AC-5b, §9 · api.md v1.25 · test ใหม่ `tests/unit/test_profile_nickname_message.py` (ไฟล์แยก ไม่แตะ test ที่ review แล้ว · **Junior ยังต้อง review**)
- 2026-11-29 · `GET /me/profile` ไม่ใส่ 404 ใน OpenAPI `responses` เพราะ `test_persona_api_contract.py` (review แล้ว) กำหนดไว้แค่ 401, 503 · runtime ยังตอบ 404 ตาม AC-no-row · บอกไว้ใน PR

- 2026-11-30 · ขั้น 7: ด้วย `AI_PROVIDER=live` ผู้ใช้ยังไม่ได้ยินชื่อ · prep ที่มีหัวข้อทักด้วย `open_session` (`app/services/room_problems.py:155` facts ไม่มีชื่อ) · template `hello_named` เป็นแค่ fallback ตอน model ล้มก่อน token แรก · AC-11 ผ่านเพราะ prep ใน test ไม่มีหัวข้อ · หัวห้องในเว็บแสดง `prep_name` (`ChatRoom.tsx:336`) · `Room.user_name` เป็นแค่ป้ายชื่อในกล่องข้อความของผู้ใช้ (`MessageList.tsx:103`) · จดไว้ใน #181 แล้ว · handoff ของ Jam: **`open_session` v3 ก่อน** (advisor เห็นเป็นอย่างแรก)

## Done today (29 พ.ย.)

- implement: `app/domain/profile.py`, `app/db/profile.py`, `ProfilePatch` ใน `app/models/persona.py`, route ใน `app/routers/persona.py`, error type `user_message` (`app/models/error.py` + handler 422 ใน `app/main.py`) · `apps/web/lib/api-schema.ts` generate ใหม่
- ผล: backend 2318 passed (รวม integration บน `anyang-dev`) · ruff ผ่าน · web lint 0 error, typecheck ผ่าน, 467 passed · `test_ingestion_db.py::test_SA06_the_job_writes_rows_of_the_preps_tenant_only` ล้ม 1 ครั้งในรอบแรก ผ่านเมื่อรันซ้ำ (ไม่เกี่ยวกับ `profiles` · น่าจะ flaky)

## Done (28 พ.ย.)

- สำรวจของที่มีอยู่ · spec `specs/features/platform/display-name.md` (approved) · `api.md` v1.25
- red test: `apps/api/tests/unit/test_profile_api.py`, `apps/api/tests/unit/test_prompt_user_name.py` (ล้มตอน import เพราะยังไม่มี `app.db.profile`, `app.domain.profile`) · `apps/api/tests/integration/test_profile_db.py` 8 ตัวล้มเพราะ `PATCH` 405 และ `GET` ยังเป็น stub · `test_SA06_profiles_isolated` ท้าย `test_rls_isolation.py` **ผ่านแล้ว** (RLS เดิมกันอยู่แล้ว · เป็นหลักฐาน SA-06)
- test เดิม 2158 passed · ล้ม 1 ตัวตามคาด: `test_api_md_endpoints.py::test_apimd_every_endpoint_in_the_tables_is_in_openapi` (api.md มี `PATCH /me/profile` แล้วแต่ยังไม่มี route · เขียวเองเมื่อ implement)

## Next step

`/work-done`: ส่งข้อความกลุ่ม (api.md v1.25 shared · Jam `open_session` v3 ก่อน · May ไม่มีงานหัวห้องเพิ่ม) · `/code-review` · **ถาม Junior ก่อน merge #181**

## Waiting on

- Jam: `open_session` v3 ที่รับ `user_name` (ก่อนตัวอื่น · ไม่มีอันนี้ ห้องที่มี AI จะไม่เรียกชื่อ) แล้ว `tutor_reply`, `explain_check`, `session_summary` (หลัง PR นี้)
- May: ช่องชื่อในหน้าตั้งค่า (หลัง PR นี้)

## Notes for next time

- worktree: `C:\Users\Junior\projects\anyang-name` · ลบด้วย `git worktree remove ../anyang-name` หลัง merge
- test กฎของ body รวมอยู่ใน `test_profile_api.py` (ไม่แยกไฟล์ตามร่างแรกของ spec) เพราะ import fixture ข้ามไฟล์ติด ruff F811 · ตาราง §8 ของ spec แก้แล้ว
- รัน pytest จาก `apps/api` ด้วย `env -u AI_PROVIDER -u APP_ENV -u AUTH_REQUIRED uv run pytest …` · integration ต้องมี Supabase ใน `.env` (~70 s)
