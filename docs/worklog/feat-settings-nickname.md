# หน้าตั้งค่า: ชื่อที่ให้ติวเตอร์เรียก (เป้าข้อ 2 ของ advisor · ฝั่งเว็บ)

| | |
|---|---|
| Owner | May |
| Branch | `feat/settings-nickname` |
| Checklist item | หน้า onboarding: Google login, เลือก tutor + buddy (preset และ custom), ชื่อเล่น/ระดับ, แก้ทีหลัง (UM-02, UM-03, UM-04, UM-05, UM-08, UM-09) · ทำเฉพาะส่วน "ชื่อเล่น … แก้ทีหลัง" (UM-08, UM-09) |
| Status | paused · 2026-12-01 · ทำรายงานก่อน |

## Plan

- [x] 1. 🤖 (29 พ.ย. · draft) `/spec-feature UM-08 UM-09` → `specs/features/platform/settings-page.md` · หน้า `/settings` ช่อง "ชื่อที่ให้ติวเตอร์เรียก" · ค่าเริ่มจาก `GET /me/profile` · บันทึกด้วย `PATCH /me/profile` เฉพาะ `nickname` · กฎตาม `display-name.md` §2.3 และ §9 (หน้าตั้งค่า) · ลิงก์ "ตั้งค่า" ที่หัวหน้า home
- [x] 2. 🙋 (29 พ.ย. · approved) May review spec (หน้าตา, ข้อความ, คำถามใน §10)
- [x] 3. 🤖 (29 พ.ย. · red) `/spec-to-tests` → `apps/web/tests/settings/SettingsForm.test.tsx` (16 test) + `apps/web/tests/preps/PrepListSettingsLink.test.tsx` (1 test)
- [x] 4. 🙋 (29 พ.ย. · ok) May review test
- [ ] 5. 🤖 `pnpm gen:api` จาก API ของ #181 (ต้องมี route `PATCH /me/profile` ก่อน) แล้ว `/implement-feature`
- [ ] 6. 🙋 ลองในเบราว์เซอร์ด้วยบัญชีทดสอบ: ตั้งชื่อ → เปิดห้องติวใหม่ → หัวห้องและคำทักใช้ชื่อนั้น · ลบชื่อ → กลับเป็น "คุณ"

## Definition of done

- ผู้ใช้เปิด `/settings` จากหน้า home ตั้งชื่อ แก้ และลบชื่อได้ (UM-08, UM-09)
- กฎของชื่อตรงกับ API (`display-name.md` §2.3) และแสดงข้อความเมื่อได้ `422`
- ห้องติวที่เปิดใหม่เรียกชื่อที่ตั้ง (`display-name.md` AC-11)
- test ผ่าน · lint, typecheck, build ผ่าน

## Decisions

- 2026-11-29 · หน้าเว็บไม่ตรวจกฎของชื่อเอง ให้ API ตัดสินแล้วแสดงผล `422` · หน้าเว็บไม่มีค่า `guards.max_persona_text_chars` · ต่างจาก `display-name.md` §9 → บอก Junior

- 2026-11-29 · ทำแค่ชื่อ ภาษาเพิ่มทีหลัง · `PATCH` ใน #181 รับแค่ `nickname` (`display-name.md` §9) · ไม่ให้ Junior แก้ spec และ test ที่เขียนไปแล้ว
- 2026-11-29 · หน้าใหม่ `/settings` ลิงก์จากหัวหน้า home · ใช้ต่อได้ตอนเพิ่มภาษาและ persona (UM-09)

## Next step

#181 merge แล้ว (30 พ.ย.) · `git merge origin/main` (ได้ `api-schema.ts` ที่มี `PATCH`) · ตัดสินข้อความ 422: Junior ให้หน้าเว็บแสดง `error.message` ของ API (มีจำนวนตัวอักษร · `display-name.md` §2.3 ข้อ 1b) ซึ่งต่างจาก `settings-page.md` §2.1 ข้อ 6 และ test AC-5 ที่ May review แล้ว → ถาม May ก่อนแก้ spec + test · แล้ว `/implement-feature specs/features/platform/settings-page.md`

## Waiting on

- Jam: `open_session` v3 ที่รับชื่อ · ก่อนหน้านั้นห้องติวที่มี AI ยังไม่เรียกชื่อ (#181 worklog 30 พ.ย.)

## Notes for next time

- spec ของ API อยู่บน branch `feat/tutor-calls-by-name` (#181) ยังไม่อยู่บน main
