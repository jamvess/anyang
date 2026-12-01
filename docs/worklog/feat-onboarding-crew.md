# Onboarding: เลือกติวเตอร์ + เพื่อนติว (S04) และปรับเองด้วยคำพูด (S05)

| | |
|---|---|
| Owner | May |
| Branch | `feat/onboarding-crew` |
| Checklist item | หน้า onboarding: Google login, เลือก tutor + buddy (preset และ custom), ชื่อเล่น/ระดับ, แก้ทีหลัง (UM-02, UM-03, UM-04, UM-05, UM-08, UM-09) · ทำเฉพาะส่วน "เลือก tutor + buddy (preset และ custom)" (UM-03, UM-04, UM-05, UM-07) |
| Status | in progress · 2026-12-01 |

## Plan

- [ ] 1. 🤖 `/spec-feature UM-03 UM-04 UM-05 UM-07` → `specs/features/persona/onboarding-crew.md` · S04 preset ติวเตอร์ 3 + เพื่อนติว 2 + "ไม่เอาเพื่อน" (UC-01 ขั้น 5–7, A2) · S05 ปรับเองด้วยคำพูด + ตัวอย่างประโยค (A3, E4, E5 · wireframe S30) · ใช้ `GET /personas/presets`, `POST /personas/extract`, `PUT /me/tutor-profile`, `PUT /me/buddy-profile` ตาม api.md
- [ ] 2. 🙋 May review spec (หน้าตาตาม wireframe S04, S05, S30 · คำถามใน §10)
- [ ] 3. 🤖 `/spec-to-tests` → `apps/web/tests/onboarding/*.test.tsx` (red)
- [ ] 4. 🙋 May review test
- [ ] 5. 🤖 `/implement-feature` (ต่อ stub · persona extract ใช้ AI จริง)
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

ขั้น 1: อ่าน UC-01 (`docs/design/use-cases.md`), wireframe S04, S05, S30 (`docs/design/wireframe.html`), api.md ส่วน persona, `specs/features/ai/persona-extract.md` แล้ว `/spec-feature`

## Waiting on

- Junior: presets, tutor-profile, buddy-profile, profile บน DB (S5 ของ Junior) · ไม่บล็อกรอบนี้

## Notes for next time

- PR #182 (หน้าตั้งชื่อ) ยังไม่ merge · รอ Junior ok เรื่องแก้ CORS + `test_cors.py` แล้ว May `/work-done`
