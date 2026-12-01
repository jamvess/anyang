# Onboarding: เลือกติวเตอร์ + เพื่อนติว (S04) และปรับเองด้วยคำพูด (S05)

| | |
|---|---|
| Owner | May |
| Branch | `feat/onboarding-crew` |
| Checklist item | หน้า onboarding: Google login, เลือก tutor + buddy (preset และ custom), ชื่อเล่น/ระดับ, แก้ทีหลัง (UM-02, UM-03, UM-04, UM-05, UM-08, UM-09) · ทำเฉพาะส่วน "เลือก tutor + buddy (preset และ custom)" (UM-03, UM-04, UM-05, UM-07) |
| Status | in progress · 2026-12-01 |

## Plan

- [x] 1. 🤖 (1 ธ.ค. · draft) `/spec-feature UM-03 UM-04 UM-05 UM-07` → `specs/features/platform/onboarding-crew.md` · S04 preset ติวเตอร์ 3 + เพื่อนติว 2 + "ไม่เอาเพื่อน" (UC-01 ขั้น 5–7, A2) · S05 ปรับเองด้วยคำพูด + ตัวอย่างประโยค (A3, E4, E5 · wireframe S30) · ใช้ `GET /personas/presets`, `POST /personas/extract`, `PUT /me/tutor-profile`, `PUT /me/buddy-profile` ตาม api.md
- [x] 2. 🙋 (1 ธ.ค. · approved) May review spec (หน้าตาตาม wireframe S04, S05, S30 · คำถามใน §10)
- [x] 3. 🤖 (1 ธ.ค. · red) `/spec-to-tests` → `apps/web/tests/onboarding/CrewPicker.test.tsx` (15) + `CrewDescribe.test.tsx` (18) · fixture `tests/fixtures/personas/presets.json` (สำเนา stub)
- [x] 4. 🙋 (1 ธ.ค. · ok) May review test
- [x] 5. 🤖 (1 ธ.ค. · green · 2 รอบ red → green) `/implement-feature`: `components/onboarding/` (`CrewPicker.tsx`, `CrewDescribe.tsx`, `crew.ts`, `CrewRoutes.tsx`, `strings.ts`) · `app/setup/crew/page.tsx`, `app/setup/crew/custom/page.tsx` · lint 0 error (11 warning เดิม), typecheck, 499 test, build ผ่าน
- [ ] 6. 🙋 ลองในเบราว์เซอร์ด้วยบัญชีทดสอบ

## Definition of done

- ผู้ใช้เลือกติวเตอร์ + เพื่อนติว (หรือไม่เอาเพื่อน) จาก preset ได้ (UM-03, UM-04)
- ผู้ใช้ปรับเองด้วยคำพูดแล้วเห็นตัวอย่างประโยคและสิ่งที่ทำให้ไม่ได้ก่อนบันทึก (UM-05, UM-07)
- test ผ่าน · lint, typecheck, build ผ่าน

## Decisions

- 2026-12-01 · ไม่ทำ S06 (ชื่อเล่น ระดับ ภาษา) ในรอบนี้ · `PATCH /me/profile` รับแค่ชื่อ (#181) · ภาษาและระดับรอ Junior
- 2026-12-01 · ไม่ทำการพาไปหน้าที่ค้างหลัง login (UC-01 E6) · `PUT` ของ tutor/buddy ยังเป็น stub ไม่บันทึก `setup_step` จะเป็น `crew` ตลอด ผู้ใช้จะถูกพากลับหน้าเลือกทุกครั้ง · เปิดเมื่อ Junior ต่อ DB
- 2026-12-01 · ไม่ทำ Google login (UM-02) · Junior ต้องตั้ง OAuth

## Next step

ขั้น 6: May ลองในเบราว์เซอร์ (เปิด API ใหม่จาก branch นี้ · บัญชีทดสอบ) http://localhost:3000/setup/crew → เลือก → ใช้สองคนนี้ → หน้าหลัก · ปรับเอง → เล่า → ดูตัวอย่าง (AI จริง) → บันทึก · ยังไม่บันทึกจริงเพราะ PUT เป็น stub · แล้ว `/work-done`

## Waiting on

- Junior: presets, tutor-profile, buddy-profile, profile บน DB (S5 ของ Junior) · ไม่บล็อกรอบนี้

## Notes for next time

- PR #182 (หน้าตั้งชื่อ) ยังไม่ merge · รอ Junior ok เรื่องแก้ CORS + `test_cors.py` แล้ว May `/work-done`
