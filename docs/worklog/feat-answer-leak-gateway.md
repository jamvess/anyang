# ต่อ answer-leak check เข้า gateway

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/answer-leak-gateway` |
| Checklist item | answer-leak check แบบ deterministic ใน gateway (AM-13) |
| Status | in progress · 2026-12-27 |

## Plan

- [x] 1. 🤖 (27 ธ.ค. · draft) `/spec-feature AM-13` → `specs/features/ai/answer-leak-stream.md`: กัก math block ใน stream จนตรวจผ่าน · generate ต่อ · ข้อความสำรอง · log · จุดที่เรียก (`tutor_reply`, `open_session`, `explain_check` ตอนโจทย์ยังค้าง)
- [x] 2. 🙋 (27 ธ.ค. · ok ทั้งหมด) Jam review spec และตัดสิน §10 (รวม ok ก่อนแก้ `config/ai.yaml` และข้อความสำรองใน `config/messages.yaml` ซึ่งเป็นไฟล์ shared)
- [x] 3. 🤖 (27 ธ.ค.) `/spec-to-tests` → test แดงจาก acceptance criteria: `test_answer_leak_hold.py`, `test_answer_leak_stream.py`, `test_answer_leak_room.py` (AC-1 ถึง AC-20)
- [x] 4. 🙋 (27 ธ.ค. · ok) Jam review test 3 ไฟล์ · ok เพิ่มแถว `answer_leak_retry/v1` ใน `OUTSIDE_BY_PROMPT`
- [x] 5. 🤖 (27 ธ.ค.) `/implement-feature`: ตัวกัก math block (`app/ai/guards.py`) + gateway + `check_leak(allowed=…)` + prompt `answer_leak_retry` v1 + `config/ai.yaml` v1.32 · red → green 1 รอบ · เพิ่ม test กรณีขอบ 2 ตัวใน `test_answer_leak_hold.py`
- [ ] 6. 🤖 ต่อเข้าห้องติว 3 จุดที่ stream (ห้องบน DB และห้องเดโม่ในเครื่อง)
- [ ] 7. 🙋🤖 ลองกับ Vertex (Jam ok ก่อนรัน): ข้อความติวปกติถูกจับผิดกี่ครั้ง และ TTFT เพิ่มเท่าไร
- [ ] 8. 🤖 อัปเดต `ai-orchestration.md` §2.9 และ `answer-leak-check.md`

## Definition of done

- ข้อความติวเตอร์ที่มีเฉลยของโจทย์ที่ยังรอคำตอบไม่ถึงผู้ใช้ ทั้ง 3 purpose (AM-13 · `answer-leak-check.md` §2.5)
- `reveal`, `praise_and_show` และข้อความตอนไม่มีโจทย์ค้างไม่ถูกตรวจ
- ข้อความที่บันทึกตรงกับที่ผู้ใช้เห็น · log ไม่มีเฉลยหรือข้อความผู้ใช้
- test ผ่าน · CI เขียว · tick checklist AM-13

## Decisions

- 2026-12-27 · spec §10 ตามข้อเสนอทั้ง 5 ข้อ: เขียนต่อใหม่ 1 ครั้งแล้วใช้ข้อความสำรอง · `tutor_reply` ไม่พูดซ้ำคำตอบที่ผู้เรียนพิมพ์ · ไม่แก้กฎเลขเดี่ยวจนกว่าจะวัด (≤ 5%) · `ai_calls.status` = `degraded` · Jam ok ให้แก้ `config/ai.yaml`, `config/messages.yaml`, `ai-orchestration.md` §2.9

## Next step

ขั้น 6: ส่ง `AnswerGuard` จาก `reply_events`, `greeting_events` (DB + เดโม่), `tutor_events` · `room.answer_leak_fallback` ใน `config/messages.yaml` · ให้ `test_answer_leak_room.py` เขียว

## Waiting on

ไม่มี

## Notes for next time

- `gateway.stream` บันทึก `provider_error` เมื่อผู้เรียกหยุดอ่านกลางทาง: การหยุดเพราะเจอเฉลยต้องไม่ถูกนับแบบนั้น
- `ai_calls.status` มี check constraint ใน `0001_init.sql` · เลี่ยง status ใหม่ จะได้ไม่ต้องมี migration
