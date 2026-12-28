# หน้าเว็บ: ทางเข้าแก้ขอบเขตหลังยืนยันแล้ว (SM-06, SM-10)

| | |
|---|---|
| Owner | Jam (item of May) |
| Branch | `feat/scope-edit-entry` |
| Checklist item | grounding: คำถามนอก scope และไม่สอนวิธีที่ไม่มีในชีท (SM-10, SM-11) · STT + TTS (TM-06, TM-09, SM-06) · ทำเฉพาะส่วนที่เหลือของ SM-10: ทางเข้าหน้าขอบเขตหลังยืนยันบนเว็บ |
| Status | in progress · 2026-12-28 |

## Plan

- [x] 1. 🤖 ร่าง spec `specs/features/scope/scope-edit-entry.md` พร้อม open questions
- [x] 2. 🙋 Jam ตัดสิน open questions (ลิงก์ในห้องติวอยู่ตรงไหน ใช้คำว่าอะไร · กดแล้วเข้าหน้าไหน · test เดิมที่ต้องแก้) และ ok spec
- [x] 3. 🤖 เขียน test (Vitest) ให้แดง + แก้ test เดิมเฉพาะข้อที่ Jam ok
- [x] 4. 🙋 Jam review test
- [ ] 5. 🤖 โค้ดหน้าเว็บ (`ScopeReview`, `ChatRoom`, `strings.ts`) ให้ test เขียว + lint, typecheck, build
- [ ] 6. 🙋 Jam ลองกดในเครื่อง: ห้องติว → หน้าขอบเขต → แก้ → ยืนยัน → กลับห้อง (บอกขั้นตอนกดทีละขั้นตอนถึงขั้นนี้)
- [ ] 7. 🤖 `/work-done`: check ทั้งชุด, `/code-review`, CI

## Definition of done

- อยู่ในห้องติวแล้วไปหน้าขอบเขตได้ และแก้ขอบเขตที่ยืนยันแล้วได้ (เช่น เพิ่มหัวข้อ) แล้วยืนยันใหม่และกลับห้องติว
- เข้าไปดูเฉยๆ ไม่แก้อะไร → scope ยังยืนยันอยู่ และกลับห้องติวได้
- ข้อความของติวเตอร์ (`room.off_scope_*` "เพิ่มเป็นหัวข้อได้ที่หน้าขอบเขต") ชี้ไปที่ที่ทำได้จริง
- เข้าถึงด้วย keyboard ได้ · ไม่มีปุ่มตัวเลือกคำตอบในห้องติว (TM-06)

## Decisions

- 2026-12-28 · Jam ให้ทำต่อจาก PR #217 ก่อน SM-11 · หน้าตาจอเป็นเรื่องที่ May ตัดสิน: ทำแบบเรียบง่าย แล้วให้ May ดูย้อนหลัง
- 2026-12-28 · Jam ok §10 ทั้ง 5 ข้อตามข้อเสนอ (ก) · test เดิมไม่ต้องแก้ · UC-03 A7 (ตกลงในแชทแล้วเพิ่มทันที) ยังไม่ทำ ให้ May ยืนยันตอนเปิดเทอม · เวลาที่ scope ใหม่มีผลให้ทีมตัดสินตอนเปิดเทอม
- 2026-12-28 · Jam review test แล้ว ok · เพิ่ม AC-13: ข้อความใต้ข้อสอบที่ไม่เข้าหัวข้อไหนบอกปุ่มที่มีจริงในหน้าที่ยืนยันแล้ว

## Next step

ขั้น 5: ใส่โค้ดหน้าเว็บให้ test เขียว + แก้ spec ตาม §11 ของ `scope-edit-entry.md`

## Waiting on

ไม่มี (May ดูหน้าตาและถ้อยคำย้อนหลังเมื่อเปิดเทอม)

## Notes for next time

- API แก้หลังยืนยันได้แล้ว (`scope-edit-chat.md` §2.1 ข้อ 10): แก้ 1 ครั้ง → `Scope.status` กลับเป็น `draft` เอง → ยืนยันใหม่ได้ version ถัดไป
- หน้าเว็บบล็อกไว้ที่ `ScopeReview.tsx`: `inChat = editing && !confirmed` และไม่มีปุ่ม "ขอแก้ก่อน" เมื่อ `confirmed` · `ScopeChanges.tsx` (S14) เมื่อ `confirmed` มีลิงก์ "ไปห้องติว" แล้ว
- test เดิมที่ล็อกกฎนี้: `ScopeEditChat.test.tsx` (2 ข้อ), `ScopeReview.test.tsx` SM09 confirmed read-only, `scopeLive.test.tsx` SM09 shown again
- `PrepList` ส่ง prep ที่ยืนยันแล้วไปห้องติวเสมอ จึงไม่มีทางไป `/scope` จากหน้า home
