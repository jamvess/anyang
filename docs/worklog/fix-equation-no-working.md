# ตัวตรวจสมการ: รากเปล่าๆ ไม่มีวิธีทำ / แก้ไม่จบ

| | |
|---|---|
| Owner | Jam |
| Branch | `fix/equation-no-working` |
| Checklist item | ตัวตรวจคำตอบสมการ: รากเปล่าๆ ไม่มีวิธีทำ (`x=1` / `x=-1` หรือ `x=1, x=-1`) ต้องนับว่าขาดวิธีทำ · แก้ไม่จบ (`x-1=0` / `x+1=0` หรือ `3x^2-3=0` เฉยๆ) ต้องไม่ตรวจว่าถูก (AM-04 · เจอตอนทำ PR #212 · spec `check/sympy-service.md` §10 ข้อ 8) |
| Status | in progress · 2026-12-27 |

## Plan

- [x] 1. 🤖 (27 ธ.ค. · draft) แก้ spec `specs/features/tutor/demo-room.md` §2 I (นับขั้น) และ K ข้อ 2 (ยังไม่จบ) + AC ใหม่ · อัปเดต `specs/features/check/sympy-service.md` §10 ข้อ 8
- [x] 2. 🙋 (27 ธ.ค. · ok ตามข้อเสนอ) Jam ตัดสินกฎใน spec
- [x] 3. 🤖 (27 ธ.ค.) เขียน test แดงใน `apps/api/tests/unit/test_hint_ladder.py`, `test_demo_room.py` และทางที่ใช้ DB (`test_room_answers_db.py`)
- [x] 4. 🙋 (27 ธ.ค. · ok) Jam review test · ให้ `continue` ของสมการใช้ทุก env
- [x] 5. 🤖 (27 ธ.ค.) แก้ `app/domain/checker.py`, `app/domain/hint_ladder.py`, `app/services/photo_check.py` จน test เขียว · เทียบโจทย์สมการ 11 ข้อใน golden set ก่อนและหลัง (ในเครื่อง ไม่เรียก model)
- [ ] 6. 🤖 self-review เจอ 5 ข้อ · แก้แล้ว 2 (อ่านรูปแบบที่ SymPy อ่านได้ให้ครบ · พรีวิวเก่าไม่ขยับอะไร) · รอ Jam ตัดสิน 3: รากเดิมในรูปอื่นนับเป็นขั้น · ค่าของตัวแปรอื่น (`a=1, b=-5, c=6`) นับเป็นขั้น · ตอบรากแล้วถูกขอวิธีทำ ส่งแค่วิธีทำต้องผ่าน

## Definition of done

- รากเปล่าๆ ไม่มีวิธีทำ ทั้งบรรทัดเดียวและหลายบรรทัด → `ask_working` · ไม่มี `verdict` ไม่นับ mastery (AM-04)
- คำตอบสมการที่ยังไม่ได้บอกค่า x → `continue` (ถูกแล้ว ยังไม่จบ) · ไม่มี `verdict` ไม่นับ mastery
- คำตอบที่มีวิธีทำและบอกค่า x ครบยังได้ `correct` เหมือนเดิม · format อื่น (`expression`, `factored`) ไม่เปลี่ยน
- test ผ่าน · CI เขียว · tick checklist

## Decisions

- 2026-12-27 · ใช้ directive ที่มีอยู่ (`ask_working`, `continue`) ไม่เพิ่ม verdict ใหม่ · prompt `explain_check` v3 ไม่ต้องแก้ และไม่ต้องเรียก Vertex
- 2026-12-27 · `demo-room.md` §10 ข้อ 7 ตามข้อเสนอ: (ก) ลอกโจทย์ 1 บรรทัดแล้วตอบราก = ผ่าน (ข) ยังไม่บอกค่า = `continue` (ค) LLM เป็นผู้ตัดสิน = ใช้แค่กฎขาดวิธีทำ
- 2026-12-27 · นอก `local` ไม่มี hint ladder จึงไม่มี `continue` · Jam ให้ใช้ `continue` ทุก env เฉพาะสมการที่ยังไม่บอกค่า (`demo-room.md` §10 ข้อ 7 ง) · ขั้นสะสมอ่านผ่าน `RoomState.steps_before`

## Next step

รอ Jam ตัดสิน 3 ข้อของขั้น 6 แล้วแก้ `demo-room.md` §2 I ข้อ 7, เขียน test, แก้โค้ด และทำ `/work-done` ต่อจากข้อ 4

## Waiting on

ไม่มี

## Notes for next time

- ตอนนี้ `working_steps` นับ `x=1` / `x=-1` = 2, `x=1, x=-1` = 3, `3x^2-3=0` = 2 · `min_working_lines` = 2 จึงผ่านทั้งหมด
- `unfinished()` ดูแค่ตัวดำเนินการที่ค้าง (`\lim`, `\frac{d}{dx}`, …) ในบรรทัดสุดท้าย ไม่รู้ `answer_format`
- test ที่ review แล้วใน `test_demo_room.py`: `a = b = c` = 3 ขั้น, `x = 7` = 1 ขั้น ห้ามเปลี่ยน
