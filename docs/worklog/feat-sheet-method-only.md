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
- [x] 3. 🤖 เขียน test ให้แดง
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 โค้ด + prompt version ใหม่ของ `tutor_reply` และ `explain_check` ให้ test เขียว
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
- 2027-01-02 · Jam ok test ทั้งหมด + แก้ test เดิม 3 บรรทัดที่ล็อกเลข version ของ prompt + spec §2.1 ข้อ 4 (อ่านชีทไม่ได้แต่อ่านชื่อหัวข้อได้ → ยังส่ง `topics`)

## Next step

ขั้น 6 (ต่อ): Jam เลือกว่าจะรัน `run_sheet_method.py --name v4` อีกรอบหลังแก้ 1 บรรทัด หรือรับผลรอบ 3 · จากนั้น `run_tutor_persona.py` (32) และ `run_answer_leak.py` (190) กับ prompt ตัวสุดท้าย

## Waiting on

ไม่มี

## Notes for next time

- ตอนนี้เนื้อหาเอกสาร (`source_chunks` · `session.grounding_chunks` = 4) เข้าแค่ `generate_problem` · `explain_check` v4 เห็นแค่ `solution_steps` ตอนเฉลย (ตอนใบ้เป็น "none") · `tutor_reply` v3 ไม่เห็นเอกสารเลย · `check_answer` v2 ก็ไม่เห็น จึงบอก `method: other` จากการเดา
- `prompts/_shared/source_policy.md` มีกฎนี้แล้วแต่ไม่มี prompt ไหนใช้
- ลองโค้ดร่างกับ test แล้วเอาออก: เขียว 48/48, ใส่ความผิด 16 แบบ test จับได้ครบ, unit ทั้งชุดแดงแค่ 3 test ที่ล็อกเลข version
- ขั้น 5: red → green 1 รอบ (โค้ดร่างจากตอนลอง test ใช้ต่อได้) · unit 3,720 ผ่าน, skip 1
- 2 ม.ค. รอบ 1 บน Vertex (`evals/sheet_method/results/v1.jsonl`): ไม่ผ่าน · ต้องถามก่อน: สอนไปเลย 6 จาก 10 (ถามด้วย แต่แถมสูตรหรือตัวอย่าง · 4 ข้อเป็นติวเตอร์ที่ชอบยกตัวอย่างก่อน) · กลุ่มอื่น 26/26 · token เข้ากลาง 2,336 (`tutor_reply`) 2,871 (`explain_check`) · เริ่มตอบค่ากลาง 0.85 วินาที
- แก้ `tutor_reply/v4` ในไฟล์เดิม เพราะยังไม่ได้ merge ไม่เคยใช้จริง · แก้ตัวตรวจ 2 จุด: รู้จักคำถามแบบ "...ก่อนดี" และไม่นับคำถามต่อท้ายหลังสอนแล้วว่า "ถามก่อน"
- รอบ 2 (`v2.jsonl`): ไม่ผ่าน · สอนไปเลย 2/10 (ติวเตอร์สไตล์ยกตัวอย่างก่อนทั้งคู่) · `unknown` หลุดพูดถึงชีท 1 ข้อ · `student-topic` ยกตัวอย่างพีชคณิตผิด (Claude อ่านแล้วให้ fail)
- รอบ 3 (`v3.jsonl`): ต้องถามก่อน 10/10 · กลุ่มอื่น 25/26 · ไม่ผ่านเพราะ `topic-implicit` พูดว่า "ในชีทส่วนของหัวข้อนี้ไม่ได้มีเนื้อหา... แต่อยู่ในขอบเขต" (เกณฑ์คือ 0 ข้อ) · มีคำหลุด "turn" ท้ายคำตอบ 1 ข้อ (`limit-start`)
