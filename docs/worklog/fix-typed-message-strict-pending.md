# ข้อความพิมพ์: อ่านโจทย์ค้างไม่ได้ → 503 (spec + test)

| | |
|---|---|
| Owner | Jam |
| Branch | `fix/typed-message-strict-pending` |
| Checklist item | ไม่มีใน `sprint-checklists.md` · follow-up ของ #198 ("Jam · typed messages (from #131)") · อยู่ใน Waiting on ของ `chore/demo-prep-friday` (Junior) |
| Status | in progress · 2026-12-21 |

## Plan

- [x] 1. 🤖 spec `specs/features/tutor/room-answers-db.md`: §2.1 ข้อ 1 เพิ่มว่าอ่านโจทย์ค้างไม่ได้ (DB ล่ม) → `503 db_unavailable` ก่อน SSE และไม่บันทึกข้อความ (ทำแล้วใน router ตั้งแต่ #131) · AC ใหม่ · ตาราง test
- [x] 2. 🙋 Jam review บรรทัด spec และ AC ใหม่
- [x] 3. 🤖 test ใน `tests/unit/test_room_answers_db.py`: `session_problem` โยน `DbUnavailableError` → 503 · ไม่มีแถว `messages` ใหม่ · ไม่เรียก AI (ผ่านตั้งแต่แรก เพราะโค้ดทำแล้ว · test กันถอยหลัง)
- [x] 4. 🙋 Jam review test
- [ ] 5. 🤖 docstring ของ `DbRoomState.pending_problem`: บอกว่าเป็นการอ่านแบบผ่อน ทาง typed ส่ง `open_problem` ที่อ่านแบบ strict มาแล้ว ทางรูปและ confirm ใช้ `load_pending()`
- [ ] 6. 🤖 `/code-review` → 🙋 `/work-done`

## Definition of done

- spec บอกพฤติกรรม DB ล่มตอนอ่านโจทย์ค้างของข้อความพิมพ์ (`room-answers-db.md` §2.1 ข้อ 1 + AC)
- test ใหม่ผ่าน · ruff + pytest ผ่าน · CI ผ่าน
- PR merge แล้ว

## Decisions

- 2026-12-21 · ทาง typed เป็น strict อยู่แล้วตั้งแต่ #131 (`check_and_save_user` ใน `routers/room.py` อ่าน `session_problem` ใน `try` → `_db_unavailable()` แล้วส่ง `open_problem` ให้ `DbRoomState` · `pending_problem` แบบผ่อนไม่ถูกเรียกบนทางนี้) · follow-up ของ #198 จึงเหลือแค่ spec + test ไม่ต้องแก้โค้ด

## Next step

ขั้น 4: Jam review test `test_TM06_a_typed_message_answers_503_when_the_open_problem_cannot_be_read` ท้าย `apps/api/tests/unit/test_room_answers_db.py` · จากนั้นขั้น 5 docstring ของ `DbRoomState.pending_problem`

## Waiting on

ไม่มี (บอก Junior ตอนเปิดเทอมว่าทาง typed strict อยู่แล้ว · ลบบรรทัด "Jam: typed message…" ใน Waiting on ของ `chore/demo-prep-friday` ได้)

## Notes for next time

- test AC-15 ผ่านตั้งแต่แรก (โค้ดทำแล้ว) · พิสูจน์ว่าจับได้ด้วยการแก้ router ชั่วคราวให้อ่านแบบผ่อน → test ล้ม (21 ธ.ค.)
