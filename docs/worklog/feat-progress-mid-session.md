# ขอดูความคืบหน้ากลาง session: การ์ด + สรุปสั้นๆ ในแชท (TM-11 · ฝั่ง API)

| | |
|---|---|
| Owner | Jam (item of May · ส่วน API ที่ checklist เขียนว่ารอ Junior/Jam) |
| Branch | `feat/progress-mid-session` |
| Checklist item | ห้องติว: ขอดู progress กลางทาง, ข้อเสนอจบ session (TM-11, TM-12) · ทำเฉพาะ TM-11 ฝั่ง API |
| Status | in progress · 2026-12-24 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/tutor/progress-mid-session.md` (TM-11 · ai-orchestration §2.2.2 · progress-card.md AC-9 · api.md `progress_card`)
  - จับว่าข้อความ "ขอดูความคืบหน้า" (ทั้งตอนมีโจทย์ค้างและไม่มี) · วิธีจับเป็นคำถามใน §10 (code จับคำ หรือให้ classifier ตอบเพิ่ม)
  - ส่ง `progress_card` ใบเดียวกับตอนเปิดห้อง (mode ของ session) + เก็บใน `messages` role `card`
  - ติวเตอร์สรุปสั้นๆ จาก facts ของ code (ไม่บอกแผนทั้งหมด · TM-02) · โจทย์ค้างยังค้างอยู่
  - `GET /exam-preps/{id}/progress` ยังเป็น stub · ทำจริงด้วยไหมเป็นคำถามใน §10
- [x] 2. 🙋 Jam review spec และตอบคำถามใน §10
- [x] 3. 🤖 `/spec-to-tests` → test ที่ล้มเพราะยังไม่มี implementation
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 `/implement-feature` จน test ผ่าน · ruff + unit ทั้งหมด
- [x] 6. ~~🙋 (ถ้ามี prompt ใหม่/เวอร์ชันใหม่) รัน eval บน Vertex ด้วย `.env` ของ Jam~~ ไม่ต้อง: ไม่มี AI call ไม่แก้ prompt
- [ ] 7. 🤖 แก้ spec ที่เกี่ยวข้อง + checklist → `/work-done`

## Definition of done

- ผู้ใช้พิมพ์ขอดูความคืบหน้าระหว่างติว → ได้การ์ดใบเดียวกับตอนเปิดห้องในแชท พร้อมสรุปสั้นๆ (TM-11) · หน้าเว็บของ May แสดงได้เลย (progress-card.md AC-9)
- การ์ดเก็บใน `messages` role `card` (ย้อนดูได้ · ai-orchestration §2.2.2)
- test ตั้งชื่อตาม requirement ID · CI ผ่าน · prompt ที่เปลี่ยน bump version + eval ผ่าน

## Decisions

- 2026-12-26 · Jam ok test ทั้งหมด · implement 2 รอบ red → green (domain · ห้องติว) · unit 2779 passed
- 2026-12-26 · Jam อนุมัติ spec §10 ทุกข้อตามข้อเสนอ (ก): วลีใน config + code · สรุปเป็น template · GET /progress ยัง stub · การ์ด → สรุป · อ่านไม่ได้ไม่มีการ์ด · ไม่มีหัวข้อใช้ทางเดิม · การ์ดตอนเปิดห้องเป็นงานต่อ · แก้ `config/messages.yaml`, `api.md` ได้ (shared · แจ้งกลุ่มตอนเปิดเทอม)
- 2026-12-24 · Jam เลือก TM-11 เพราะ May รออยู่ (หน้าเว็บพร้อมแล้ว · checklist S5 8 ธ.ค.)

## Next step

ขั้น 7: `/work-done` (api.md v1.30, ai-orchestration §2.2.2, progress-card.md §9 แก้แล้ว · เหลือ checklist + PR)

## Waiting on

ไม่มี

## Notes for next time

- ห้องติวพิมพ์: `app/services/room_chat.py` (`typed_answer` ตอนมีโจทย์ค้าง · ไม่งั้น `tutor_reply`) · การ์ด: `room_problems._card` · `GET /exam-preps/{id}/progress` ใน `app/routers/room.py` ยังเป็น stub (ไฟล์ของ Junior) · ช่วงปิดเทอม: เก็บข้อความแชทกลุ่มไว้ส่งตอนเปิดเทอม
