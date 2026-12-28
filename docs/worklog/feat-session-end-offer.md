# ระบบเสนอให้จบ session (TM-12 · ฝั่ง API)

| | |
|---|---|
| Owner | Jam (item of May) |
| Branch | `feat/session-end-offer` |
| Checklist item | ห้องติว: ขอดู progress กลางทาง, ข้อเสนอจบ session (TM-11, TM-12) · ทำเฉพาะ TM-12 |
| Status | in progress · 2026-12-28 |

## Plan

- [x] 1. 🤖 ร่าง spec `specs/features/tutor/session-end-offer.md` (TM-12) พร้อม open questions
- [x] 2. 🙋 Jam ตัดสิน open questions และ ok spec
- [x] 3. 🤖 เขียน test จาก acceptance criteria (AI ปลอม, repository ปลอม) ให้แดง
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 โค้ด: กฎใน `app/domain/` (pure) + ต่อเข้าห้องหลังโจทย์จบ + ข้อความใน `config/messages.yaml` (ไฟล์ shared · ถาม Jam ก่อนแก้)
- [x] 6. 🤖 `specs/system/api.md` และ `ai-orchestration.md` §2.2.9 ถ้าพฤติกรรมเปลี่ยน (ไฟล์ shared · ถาม Jam ก่อนแก้)
- [ ] 7. 🤖 `/work-done`: check ทั้งชุด, `/code-review`, CI

## Definition of done

- ห้องที่มี token เสนอให้จบเมื่อครบเป้าหมาย, หมดเวลาที่ตั้งไว้ หรือประเมินว่าพร้อมแล้ว (TM-12) · code ตัดสิน ไม่ใช่ LLM
- เสนอหลังโจทย์ข้อที่ทำอยู่จบ ไม่ขัดกลางข้อ · ไม่บังคับ: ทำต่อได้ตามเดิม ไม่ปิด session เอง
- ไม่เสนอซ้ำจนรบกวน และเปิดห้องใหม่กลางทางแล้วไม่เสนอซ้ำ
- ตัวเลขทุกตัวมาจาก `config/learning.yaml` หรือค่าที่ผู้ใช้ตั้ง (`daily_minutes`)

## Decisions

- 2026-12-28 · Jam เลือกงานนี้จาก `/work-start ALL` · ok แผน
- 2026-12-28 · Jam ok spec: §10 ทั้ง 6 ข้อตามข้อเสนอ (ก) · แก้ไฟล์ shared 3 ไฟล์ได้
- 2026-12-28 · เจอตอนเขียน test: `ready` นับเฉพาะหัวข้อความสำคัญ ≥ 1 (planner ไม่หยิบหัวข้อความสำคัญ 0) · แก้ spec §2.2, §2.7, AC-12b
- 2026-12-28 · Jam ok test (3 ไฟล์) · คำของ `ready` เปลี่ยนเป็น "ผ่านครบทุกหัวข้อที่น่าจะออกสอบ"
- 2026-12-28 · Jam ok แก้ test 1 บรรทัด (`message_ids` ไม่ถูกส่งเมื่อไม่มีฉาก buddy · สิ่งที่ตรวจเหมือนเดิม)

## Next step

ขั้น 7: `/work-done`

## Waiting on

ไม่มี · May ดูย้อนหลังได้ (คำพูดของข้อเสนอและหน้าจอ S26)

## Notes for next time

- มีแล้ว: ปุ่ม "จบการติว" (`session-end-ui.md`) และ `POST /sessions/{id}/end` (`end_reason = 'user'`) · ค่า `time_budget`, `plan_done` มีใน check constraint ของ `0001` แล้ว
- มีแล้วใน config: `planner.default_session_minutes` 45 (ยังไม่มีโค้ดใช้) · `exam_preps.daily_minutes` ไม่บังคับ
- ยังไม่มี: แผนวันนี้ (`plan_today` · §2.5.6) จึงต้องนิยาม "ครบเป้าหมาย" จากสิ่งที่มี (เช่น `all_passed` ของ planner)
- จุดที่ต่อได้: `DbRoomState.next_problem` ใน `services/room_db_state.py` (โจทย์เก่าจบแล้ว ก่อนโจทย์ใหม่)
