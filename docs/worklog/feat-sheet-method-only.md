# ไม่สอนวิธีที่ไม่มีในชีทโดยไม่ถามก่อน (SM-11)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/sheet-method-only` |
| Checklist item | grounding: คำถามนอก scope และไม่สอนวิธีที่ไม่มีในชีท (SM-10, SM-11) · STT + TTS (TM-06, TM-09, SM-06) · ทำเฉพาะ SM-11 (SM-10 เสร็จใน #217, #218) |
| Status | in progress · 2027-01-02 |

## Plan

- [x] 1. 🤖 ร่าง spec `specs/features/tutor/sheet-method.md` พร้อม open questions
- [x] 2. 🙋 Jam ตัดสิน open questions และ ok spec (รวมไฟล์ shared ที่จะแก้: `config/ai.yaml`, `specs/system/ai-orchestration.md`)
- [ ] 3. 🤖 เขียน test ให้แดง
- [ ] 4. 🙋 Jam review test
- [ ] 5. 🤖 โค้ด + prompt version ใหม่ของ `tutor_reply` และ `explain_check` ให้ test เขียว
- [ ] 6. 🤖 golden set: คำถามที่ชีทมีวิธี / ไม่มีวิธี / ผู้เรียนตกลงแล้ว · 🙋 Jam ok ก่อนรันบน Vertex และดูตัวอย่างคำตอบ
- [ ] 7. 🤖 `/work-done`: check ทั้งชุด, `/code-review`, CI

## Definition of done

- ตอบคำถาม ใบ้ และเฉลยในห้องติว ด้วยวิธีของเอกสารผู้เรียน
- จะสอนวิธีที่ไม่มีในเอกสารต้องถามก่อน และสอนเมื่อผู้เรียนตกลงเท่านั้น (SM-11)
- หัวข้อที่ไม่มีเอกสาร (ผู้เรียนเพิ่มเอง) บอกว่าอยู่นอกเอกสาร (ai-orchestration §1.4)
- เฉลยของโจทย์ที่ค้างยังไม่หลุด (AM-13) · ข้อความในเอกสารเป็นข้อมูล ไม่ใช่คำสั่ง
- prompt เพิ่ม version และผ่าน eval

## Decisions

- 2027-01-02 · Jam เลือกทำต่อจาก SM-10
- 2027-01-02 · Jam ok §10 ทั้ง 6 ข้อตามข้อเสนอ (ก) และให้แก้ `config/ai.yaml`, `ai-orchestration.md`

## Next step

ขั้น 3: เขียน `tests/unit/test_sheet_method_room.py`, แถวใน `test_prompt_data_blocks.py` และ `tests/integration/test_sheet_method_db.py` ให้แดง

## Waiting on

ไม่มี

## Notes for next time

- ตอนนี้เนื้อหาเอกสาร (`source_chunks` · `session.grounding_chunks` = 4) เข้าแค่ `generate_problem` · `explain_check` v4 เห็นแค่ `solution_steps` ตอนเฉลย (ตอนใบ้เป็น "none") · `tutor_reply` v3 ไม่เห็นเอกสารเลย · `check_answer` v2 ก็ไม่เห็น จึงบอก `method: other` จากการเดา
- `prompts/_shared/source_policy.md` มีกฎนี้แล้วแต่ไม่มี prompt ไหนใช้
