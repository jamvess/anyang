# หน้าตั้งค่า: ชื่อที่ให้ติวเตอร์เรียก (เป้าข้อ 2 ของ advisor · ฝั่งเว็บ)

| | |
|---|---|
| Owner | May |
| Branch | `feat/settings-nickname` |
| Checklist item | หน้า onboarding: Google login, เลือก tutor + buddy (preset และ custom), ชื่อเล่น/ระดับ, แก้ทีหลัง (UM-02, UM-03, UM-04, UM-05, UM-08, UM-09) · ทำเฉพาะส่วน "ชื่อเล่น … แก้ทีหลัง" (UM-08, UM-09) |
| Status | in progress · 2026-12-01 |

## Plan

- [x] 1. 🤖 (29 พ.ย. · draft) `/spec-feature UM-08 UM-09` → `specs/features/platform/settings-page.md` · หน้า `/settings` ช่อง "ชื่อที่ให้ติวเตอร์เรียก" · ค่าเริ่มจาก `GET /me/profile` · บันทึกด้วย `PATCH /me/profile` เฉพาะ `nickname` · กฎตาม `display-name.md` §2.3 และ §9 (หน้าตั้งค่า) · ลิงก์ "ตั้งค่า" ที่หัวหน้า home
- [x] 2. 🙋 (29 พ.ย. · approved) May review spec (หน้าตา, ข้อความ, คำถามใน §10)
- [x] 3. 🤖 (29 พ.ย. · red) `/spec-to-tests` → `apps/web/tests/settings/SettingsForm.test.tsx` (16 test) + `apps/web/tests/preps/PrepListSettingsLink.test.tsx` (1 test)
- [x] 4. 🙋 (29 พ.ย. · ok) May review test
- [x] 5. 🤖 (1 ธ.ค. · green · 2 รอบ red → green) `api-schema.ts` มากับ #181 (merge main) · `/implement-feature`: `components/settings/SettingsForm.tsx`, `strings.ts`, `app/settings/page.tsx`, ลิงก์ "ตั้งค่า" ใน `PrepList.tsx` · web lint 0 error (11 warning เดิม), typecheck, 488 test, build ผ่าน
- [x] 6. 🙋 (1 ธ.ค. · ผ่านหลังแก้ CORS) ลองในเบราว์เซอร์ด้วยบัญชีทดสอบ: ตั้งชื่อ → เปิดห้องติวใหม่ → หัวห้องและคำทักใช้ชื่อนั้น · ลบชื่อ → กลับเป็น "คุณ"

## Definition of done

- ผู้ใช้เปิด `/settings` จากหน้า home ตั้งชื่อ แก้ และลบชื่อได้ (UM-08, UM-09)
- กฎของชื่อตรงกับ API (`display-name.md` §2.3) และแสดงข้อความเมื่อได้ `422`
- ห้องติวที่เปิดใหม่เรียกชื่อที่ตั้ง (`display-name.md` AC-11)
- test ผ่าน · lint, typecheck, build ผ่าน

## Decisions

- 2026-12-01 · ลองในเบราว์เซอร์เจอ: CORS (`apps/api/app/cors.py`) ไม่อนุญาต PATCH → preflight 400 → หน้าเว็บขึ้น "บันทึกไม่ได้ตอนนี้" (บั๊กจาก #181) · May สั่งแก้ใน PR นี้: เพิ่ม PATCH + แก้ test ที่ review แล้ว `test_cors.py` (ของฝั่ง Junior) · ต้องได้ Junior ok ก่อน merge

- 2026-12-01 · `422` แสดง `error.message` ของ API (มีจำนวนตัวอักษร · `display-name.md` §2.3 ข้อ 1b) · ไม่มี message → `invalid` ของหน้าเว็บ · แก้ test AC-5, AC-9 ที่ review แล้ว (May ok)

- 2026-11-29 · หน้าเว็บไม่ตรวจกฎของชื่อเอง ให้ API ตัดสินแล้วแสดงผล `422` · หน้าเว็บไม่มีค่า `guards.max_persona_text_chars` · ต่างจาก `display-name.md` §9 → บอก Junior

- 2026-11-29 · ทำแค่ชื่อ ภาษาเพิ่มทีหลัง · `PATCH` ใน #181 รับแค่ `nickname` (`display-name.md` §9) · ไม่ให้ Junior แก้ spec และ test ที่เขียนไปแล้ว
- 2026-11-29 · หน้าใหม่ `/settings` ลิงก์จากหัวหน้า home · ใช้ต่อได้ตอนเพิ่มภาษาและ persona (UM-09)

## Next step

May พิมพ์ `/work-done` · ก่อน merge ต้องได้ Junior ok เรื่องแก้ `test_cors.py`

## Waiting on

- Junior: ok การแก้ CORS + `test_cors.py` (test ที่ Junior review แล้ว) ก่อน merge
- Jam: `open_session` v3 ที่รับชื่อ · ก่อนหน้านั้นห้องติวที่มี AI ยังไม่เรียกชื่อ (#181 worklog 30 พ.ย.)

## Notes for next time

- spec ของ API อยู่บน branch `feat/tutor-calls-by-name` (#181) ยังไม่อยู่บน main
