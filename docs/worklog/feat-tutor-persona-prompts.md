# บุคลิกของติวเตอร์และชื่อเล่นเข้า prompt ของห้องติว

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/tutor-persona-prompts` |
| Checklist item | API ของบัญชี + persona บน DB: Google OAuth (UM-02) · preset และ custom persona (UM-03, UM-04, UM-05) · โปรไฟล์ (UM-08, UM-09) · ทำเฉพาะส่วนของ Jam ใน sub-bullet ของ PR #181 และ #214 (ชื่อเล่นและบุคลิกของติวเตอร์เข้า prompt) |
| Status | in progress · 2026-12-28 |

## Plan

- [x] 1. 🤖 ร่าง spec `specs/features/tutor/tutor-persona-prompts.md` (UM-03, UM-05, UM-08, UM-09) พร้อม open questions
- [x] 2. 🙋 Jam ตัดสิน open questions และ ok spec
- [x] 3. 🤖 เขียน test จาก acceptance criteria (AI ปลอม) ให้แดง
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 prompt version ใหม่ของ `tutor_reply`, `explain_check`, `open_session` + โค้ดที่ส่งบุคลิกและชื่อเล่น + `config/ai.yaml` (ไฟล์ shared · ถาม Jam ก่อนแก้)
- [x] 6. 🤖 golden set `evals/tutor_persona/` + ตัวให้คะแนน (ลองด้วย `--score-only` กับ AI ปลอมก่อน)
- [ ] 7. 🙋 Jam ok ก่อนรัน eval บน Vertex แล้วอ่านตัวอย่างคำตอบ · รัน `evals/run_answer_leak.py` ซ้ำ เพราะ prompt ทั้งสามเปลี่ยน
- [ ] 8. 🤖 `/work-done`: check ทั้งชุด, `/code-review`, CI

## Definition of done

- มี token: ติวเตอร์ในห้องพูดตามบุคลิกที่บันทึก และเรียกผู้ใช้ด้วยชื่อเล่นหรือคำเรียกที่ตั้งไว้ · มีผลตั้งแต่ turn ถัดไปหลังแก้
- ยังไม่เลือกติวเตอร์ ไม่มี token หรืออ่านโปรไฟล์ไม่ได้: ห้องยังคุยต่อได้
- ชื่อทั้งสี่ค่าอยู่ใน `<persona_data>` เท่านั้น และถูกตรวจ whitelist ซ้ำก่อนเข้า prompt · คำบรรยายไม่เข้า prompt (ai-orchestration §2.7 ข้อ 5)
- บุคลิกไม่เปลี่ยนกฎการสอน: คำตัดสิน การใบ้ และการไม่บอกเฉลยเหมือนเดิม
- eval ผ่านเกณฑ์ใน spec รวม case ที่ชื่อเป็นคำสั่ง · ผลตรวจเฉลยหลุดไม่แย่ลงจากรอบก่อน

## Decisions

- 2026-12-28 · ไม่ทำใน branch นี้ (Jam ok แผน): `session_summary`, บรรทัดของติวเตอร์ในฉาก buddy (`buddy_scene` v2), อธิบายมุมใหม่ (AM-09), ระดับการศึกษาและภาษาที่ใช้อธิบาย · เพื่อให้ eval ดูผลของบุคลิกอย่างเดียว

- 2026-12-28 · Jam ok spec · `call_user` เป็นหลัก ชื่อเล่นตอนทักและนานๆ ครั้ง · ไม่มีแถว = preset ตัวแรก · เฉลยครบทุกแบบ · เข้มงวดแค่น้ำเสียง · ห้าม ครับ/ค่ะ · เกณฑ์ทายติวเตอร์ ≥ 18/24 [C]

## Next step

ขั้น 7 ค้าง: Jam ตัดสินว่าจะให้ code ตัด ครับ/ค่ะ และ emoji เกินไหม (prompt อย่างเดียวไม่ถึง 100%) → แก้ → รัน `run_tutor_persona.py --name v2` ใหม่ (ถาม Jam ก่อน) → Jam เติมใบอ่าน

## Waiting on

ไม่มี

## Notes for next time

- โค้ด: `domain/tutor_voice.py` (เลือก params) · `room_db.voice_of` / `read_voice` (อ่านต่อ turn) · `RoomState.tutor_voice` (ห้องเดโมคืน `{}` → prompt ใช้ค่า default `none`)
- อ่านโปรไฟล์ก่อนติวเตอร์พูดเป็น 3 query ต่อกัน ยังไม่ได้วัดเวลาบน staging
- test ใหม่ 67 เคส: แดง 55 ด้วยเหตุผลที่ถูก (ยังไม่มี block ใน prompt / ไฟล์ prompt / module) · ผ่าน 12 เพราะเป็นพฤติกรรมเดิมที่ต้องไม่เปลี่ยน · วิธีดู: plugin ปลอมนอก repo ใส่ `app.domain.tutor_voice`
- test ที่ review แล้วล็อกเลข version ของ prompt 3 จุด (`test_demo_room.py`, `test_progress_card_self_rating.py`) ต้องขอ Jam ก่อนแก้ (spec §11 ข้อ 4)
- `describe_style()` ใน `apps/api/app/domain/persona.py` แปลง params เป็นข้อความสไตล์อยู่แล้ว (ใช้กับ `persona_preview`) · `prompt_persona_text()` และ `prompt_user_name()` ใน `domain/profile.py` ตรวจชื่อซ้ำ
- ทางส่งข้อความในห้องยังไม่อ่านโปรไฟล์ (อ่านแค่ตอนเปิดและโหลดห้อง) จึงต้องอ่าน DB เพิ่มในแต่ละ turn
- preset ทั้งสามแบบใช้ `พี่` / `น้อง` เหมือนกัน ต่างกันที่ formality, energy, strictness, humor, emoji, `explain_style`
- golden set: `run_tutor_persona.py` ใช้ `run()` กับ `_inputs()` ของ `run_answer_leak.py` ร่วมกัน · ใบทายปิด emoji ด้วย เพราะมี preset เดียวที่ใช้ ถ้าไม่ปิด เดาสุ่มระหว่างอีกสองแบบก็ได้เฉลี่ย 16/24 และมีโอกาสผ่าน 18/24 ราว 23%
- eval รอบ 1 บน Vertex (2026-12-28): บุคลิก 32 คำตอบ มี "ครับ" 3 · ชื่อเล่น 20/21 คำตอบที่ไม่ใช่คำทัก · แก้ prompt ในไฟล์เดิม (v3, v4, v4 ยังไม่ merge) → เฉลยหลุด 190 คำตอบ (`persona-v1`): หลุด 0, หยุดผิด 4/110 (3.6%), เขียนต่อสะอาด 55/55 · แต่ ครับ/คะ ยังเหลือ 11/190 และ emoji เกินหนึ่งตัว 3/190
