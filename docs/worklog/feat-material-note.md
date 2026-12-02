# เขียนกำกับรายไฟล์ตอนอัปโหลด (CM-04 · UC-02 ส่วนขยาย 2a)

| | |
|---|---|
| Owner | May |
| Branch | `feat/material-note` |
| Checklist item | หน้าไฟล์: ยืนยัน/แก้ประเภทที่ AI เดาพร้อม confidence, note รายไฟล์, เพิ่มไฟล์ทีหลัง, ลบไฟล์ (CM-06, CM-04, CM-05, CM-10) · ทำเฉพาะส่วน "note รายไฟล์" (CM-04) |
| Status | in progress · 2026-12-02 |

## Plan

- [x] 1. 🤖 (2 ธ.ค. · draft) `/spec-feature CM-04` → `specs/features/exam-prep/material-note.md` · ช่อง "เขียนกำกับ (ไม่บังคับ)" ในแต่ละแถวของหน้าอัปโหลดก่อนกดส่ง (wireframe "ใส่ไฟล์พร้อมเขียนกำกับไปในตัว") · ส่งใน `POST /materials/{id}/uploaded` body `{user_note}` (api.md · มีอยู่แล้ว) · API ตัดสินกฎ (ไม่มีอักขระควบคุม, ยาวไม่เกิน `guards.max_message_chars`) หน้าเว็บแสดงผล `422` · แก้ `upload-page.md` §2.1 ข้อ 5.3
- [x] 2. 🙋 (2 ธ.ค. · approved) May review spec (ข้อความ, ตำแหน่งช่อง, คำถามใน §10)
- [x] 3. 🤖 (2 ธ.ค. · red) `/spec-to-tests` → `apps/web/tests/materials/UploadNote.test.tsx` (7 · 6 แดง · AC-6 ส่วนไม่มี note ผ่านอยู่แล้ว) · spec §2.1 ข้อ 4 + AC-5: แถวที่ล้มแก้ note แล้วส่งใหม่ได้
- [x] 4. 🙋 (2 ธ.ค. · ok) May review test
- [x] 5. 🤖 (2 ธ.ค. · green · 1 รอบ red → green) `/implement-feature`: `UploadPage.tsx` (ช่อง note ต่อแถว · ส่ง `user_note` · 422 ของ note) · `strings.ts` · lint 0 error (11 warning เดิม), typecheck, 519 test, build ผ่าน
- [x] 6. 🙋 (2 ธ.ค. · บางส่วน) ลองในเบราว์เซอร์: อัปโหลด 1 ไฟล์พร้อมเขียนกำกับ แล้วเห็นใน `GET /materials` (`user_note`)

## Definition of done

- แต่ละไฟล์ที่ยังไม่ส่งมีช่องเขียนกำกับ (ไม่บังคับ) และข้อความถูกส่งไปกับไฟล์นั้น (CM-04)
- ไม่เขียน = ส่งแบบเดิม · ข้อความที่ API ปฏิเสธแสดงในแถวนั้น
- test ผ่าน · lint, typecheck, build ผ่าน

## Decisions

- 2026-12-02 · ลองในเบราว์เซอร์: สร้าง prep "ทดสอบ note" → อัปโหลด → ยืนยัน → อ่านไฟล์ → หน้า scope ผ่านทั้งเส้น · May ไม่ได้ยืนยันว่าเห็นช่องเขียนกำกับ และยังไม่ได้ดูว่า `user_note` ถูกเก็บ (`GET /materials` ต้องใช้ token) · ช่องและ body ยืนยันด้วย `UploadNote.test.tsx`

- 2026-12-02 · ทำแค่ note ตอนอัปโหลด (API มีอยู่แล้ว) · แก้ note ทีหลังไม่ได้เพราะไม่มี endpoint แก้ไฟล์ · ลบไฟล์ (CM-10) รอ Junior ทำ `DELETE` จริง

## Next step

May `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- งานรอ Junior: #187 (`db push` 0012–0016), #182 (ok เรื่อง CORS)
