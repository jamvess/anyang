# หน้าเว็บของดาวความแม่น 1–5 · ป้ายความสำคัญ · ให้ดาวเอง (advisor goals 4–6 · คู่กับ #185)

| | |
|---|---|
| Owner | May |
| Branch | `feat/web-mastery-stars` (แตกจาก `feat/self-rating-stars` ของ Junior · PR ชี้ไปที่ branch นั้น · GitHub ย้ายไป `main` เองเมื่อ #185 merge) |
| Checklist item | (ใหม่ · ยังไม่มีใน `docs/team/sprint-checklists.md` · เพิ่มใน S5 ของ May ตอน `/work-done`) หน้าเว็บดาวความแม่น 1–5 + สีความสำคัญ + ให้ดาวตัวเอง + ความพร้อมที่ประเมินเอง (advisor goals 4–6 · คู่กับ #185) |
| Status | in progress · 2026-12-02 |

## Plan

- [x] 1. 🤖 (2 ธ.ค.) generate `apps/web/lib/api-schema.ts` จาก API ของ #185 (รัน API ชั่วคราวพอร์ต 8010 · fake AI · ไม่ต้องใช้ secret)
- [x] 2. 🤖 (2 ธ.ค. · draft) `/spec-feature PM-08 TM-15 SM-03` → `specs/features/planner/self-rating-web.md` · ตามแบบ canvas (https://claude.ai/artifact/Qs7CuQrZ72abmbTcp773hu) และ `self-rating-stars.md` §2.5: การ์ดความคืบหน้า 5 ดาว + ป้ายความสำคัญ + ความพร้อมที่ประเมินเอง · หน้า scope ป้ายความสำคัญ + กดให้ดาว (`PUT …/self-rating`) · บอก test ที่ review แล้วที่ต้องเปลี่ยน
- [x] 3. 🙋 (2 ธ.ค. · approved) May review spec + อนุมัติการเปลี่ยน test ที่ review แล้ว (`ProgressCard.test.tsx`, `ScopeReview.test.tsx` และที่ใช้ `stars`)
- [x] 4. 🤖 (2 ธ.ค. · red) `/spec-to-tests`: ใหม่ `tests/topics/TopicMarks.test.tsx` (14), `tests/chat/ProgressCardStars.test.tsx` (3), `tests/scope/ScopeSelfRating.test.tsx` (8) · แก้ test ที่ review แล้วเฉพาะส่วน `stars` (May ok §10 ข้อ 4): `ProgressCard.test.tsx`, `ScopeReview.test.tsx` (4 test), `ChatRoomStream.test.tsx`, `ChatRoomProblemHistory.test.tsx`, fixture `room_session_start.txt` (ตาม stub ของ #185)
- [x] 5. 🙋 (2 ธ.ค. · ok) May review test
- [x] 6. 🤖 (2 ธ.ค. · green · 3 รอบ red → green) `/implement-feature`: `components/topics/` (`ImportanceTag.tsx`, `MasteryStars.tsx`, `strings.ts`) · `ProgressCard.tsx` (ดาวความแม่น + ป้าย + ความพร้อมที่ประเมินเอง) · `ScopeReview.tsx` (ป้าย + ให้ดาว `PUT …/self-rating`) · lint 0 error (11 warning เดิม), typecheck, 492 test, build ผ่าน
- [ ] 7. 🙋 ลองในเบราว์เซอร์ (API + เว็บจาก branch นี้ · บัญชีทดสอบ · `0012` ต้องขึ้น `anyang-dev` ก่อน: Junior `db push`)

## Definition of done

- การ์ดความคืบหน้าแสดงดาวความแม่น 1–5 จาก `mastery_stars`, ป้ายความสำคัญจาก `importance`, และความพร้อมที่ประเมินเอง (`self_readiness`) คู่กับความพร้อมจริง
- หน้า scope แสดงความสำคัญเป็นป้าย ไม่ใช่ดาว และผู้ใช้กดให้ดาวตัวเองได้
- ไม่มีหน้าเว็บที่อ่าน `stars` เดิม · test, lint, typecheck, build ผ่าน · deploy คู่กับ #185

## Decisions

- 2026-12-02 · ทำบน branch ของ #185 เพราะต้องใช้ type ใหม่ และต้อง deploy คู่กัน (breaking: `stars` → `mastery_stars` + `importance`)
- 2026-12-01 · (ทีม) ดาวค่าเดียว 1–5 ผู้ใช้ตั้งเริ่ม ระบบขยับตามผลฝึก · ความสำคัญเป็นป้ายสี "ออกบ่อย / ออกบางครั้ง / ไม่เคยออก" (canvas)

## Next step

ขั้น 7: รอ Junior `db push` `0012` ขึ้น `anyang-dev` · แล้ว May ลองในเบราว์เซอร์: เปิด API ใหม่จาก branch นี้ · หน้า scope ของ prep ที่ยังไม่ยืนยัน → ป้าย + กดดาว · ห้องติว → การ์ด 5 ดาว + ป้าย + ความพร้อมที่ประเมินเอง · แล้ว `/work-done` (แก้ `progress-card.md`, `scope-review.md` ตาม §11)

## Waiting on

- Junior: เพิ่ม `self_rating` ใน `GET /scope` topics (§10 ข้อ 2 · PR ถัดไป)
- Junior: merge #185 พร้อม PR นี้ · `db push` `0012` ขึ้น `anyang-dev` (ขั้น 7)

## Notes for next time

- #182 (หน้าตั้งชื่อ) ยังรอ Junior ok เรื่อง CORS
