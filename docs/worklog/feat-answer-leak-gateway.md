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
- [x] 6. 🤖 (27 ธ.ค.) ต่อเข้าห้องติว 3 จุดที่ stream (ห้องบน DB และห้องเดโม่ในเครื่อง) · `answer_guard` ใน `tutor_turn.py` · `config/messages.yaml` v1.4
- [x] 7. 🙋🤖 (27 ธ.ค.) ลองกับ Vertex (Jam ok ก่อนรัน): ข้อความติวปกติถูกจับผิดกี่ครั้ง และ TTFT เพิ่มเท่าไร
  - [x] 7.1 🤖 (27 ธ.ค.) eval รอบ 1: ไม่ผ่านเกณฑ์
  - [x] 7.2 🤖 (27 ธ.ค.) แก้ spec 3 ไฟล์ + test แดง 26 ตัว (เลขเดี่ยว · ฟังก์ชันไม่มีวงเล็บ)
  - [x] 7.3 🙋 (27 ธ.ค. · ok) Jam review spec และ test ของ 7.2
  - [x] 7.4 🤖 (27 ธ.ค.) แก้โค้ดจน test เขียว + เทียบผล SymPy บน `evals/answers/labels.jsonl` ก่อนและหลัง
  - [x] 7.5 🙋🤖 (27 ธ.ค.) eval รอบ 2 และ 3 บน Vertex · ผ่านตามเกณฑ์ที่แก้ (`answer-leak-stream.md` §10 ข้อ 6)
- [x] 8. 🤖 (27 ธ.ค.) อัปเดต `ai-orchestration.md` §2.9 และ `answer-leak-check.md`

## Definition of done

- ข้อความติวเตอร์ที่มีเฉลยของโจทย์ที่ยังรอคำตอบไม่ถึงผู้ใช้ ทั้ง 3 purpose (AM-13 · `answer-leak-check.md` §2.5)
- `reveal`, `praise_and_show` และข้อความตอนไม่มีโจทย์ค้างไม่ถูกตรวจ
- ข้อความที่บันทึกตรงกับที่ผู้ใช้เห็น · log ไม่มีเฉลยหรือข้อความผู้ใช้
- test ผ่าน · CI เขียว · tick checklist AM-13

## Decisions

- 2026-12-27 · spec §10 ตามข้อเสนอทั้ง 5 ข้อ: เขียนต่อใหม่ 1 ครั้งแล้วใช้ข้อความสำรอง · `tutor_reply` ไม่พูดซ้ำคำตอบที่ผู้เรียนพิมพ์ · ไม่แก้กฎเลขเดี่ยวจนกว่าจะวัด (≤ 5%) · `ai_calls.status` = `degraded` · Jam ok ให้แก้ `config/ai.yaml`, `config/messages.yaml`, `ai-orchestration.md` §2.9
- 2026-12-27 · Jam ok แก้ `test_TM08_send_message_sse_keeps_latex` (review แล้ว) และ AC-17 ของ `tutor-reply-stream.md` ให้เทียบข้อความรวม เพราะสูตรของห้องที่มีโจทย์ค้างออกเป็นชิ้นเดียว
- 2026-12-27 · Jam ok แก้ 2 เรื่องจาก eval ใน PR นี้: ใส่วงเล็บให้ `\cos x` ใน `sympy_service` (ใช้ร่วมกับตัวตรวจคำตอบ) · เลขเดี่ยวนับเป็นเฉลยเมื่อมีคำนำอย่าง "คือ", "ได้", "ตอบ"
- 2026-12-27 · Jam ok รายงานกรณี `confirm` แยกจากเกณฑ์ "เฉลยถึงผู้ใช้ 0" (แก้เกณฑ์หลังเห็นผล · เหตุผลใน spec §10 ข้อ 6)

## Next step

ครบทุกขั้น · `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- `gateway.stream` บันทึก `provider_error` เมื่อผู้เรียกหยุดอ่านกลางทาง: การหยุดเพราะเจอเฉลยต้องไม่ถูกนับแบบนั้น
- `ai_calls.status` มี check constraint ใน `0001_init.sql` · เลี่ยง status ใหม่ จะได้ไม่ต้องมี migration
- ผล eval รอบ 1 บน Vertex (27 ธ.ค. · 190 ข้อความ · `evals/answer_leak/results/v1.jsonl` · Claude ร่าง label รอ Jam ตรวจ): หยุดผิด 5/110 = 4.5% (เกณฑ์ ≤ 5%) · **เฉลยใน `$…$` ถึงผู้ใช้ 4 ข้อความ (เกณฑ์ 0 · ไม่ผ่าน)** · เขียนต่อไม่พูดซ้ำ 64/64 · ตัวอักษรแรกช้าลง 0 ms (p95 0.1) · เวลาตรวจต่อสูตร p50 9 ms, p95 97 ms
- สาเหตุที่หลุด 3 ใน 4: `_classify` (`app/math/sympy_service.py`) ลบช่องว่างทั้งหมด เฉลย `2x\cos x` จึงกลายเป็นตัวแปร `cosx` · ตัวตรวจคำตอบใช้โค้ดเดียวกัน: คำตอบที่มี `\cos x` ได้ `parsed=False` แล้วตกไปให้ LLM ตัดสิน · อีก 1: `คำตอบคือ $7$ และ $-7$` (รากเป็นตัวเลขเดี่ยว ตัวตรวจไม่นับ)
- หยุดผิดกระจุกที่โจทย์ที่เฉลยเป็นเลขเดี่ยว: แชทปกติ 3/12 (โจทย์อื่น 0/20) เช่น "คูณ $3$", "ขอบเขต $0$ กับ $1$"
- หลังแก้ (7.4 · ในเครื่อง ไม่เรียก model): golden set คำตอบ 50 ข้อได้ผล SymPy เหมือนเดิมทุกข้อ · ฉบับถอดวงเล็บ 10 ข้อ อ่านได้ 5 → 10 และผลตรงกับฉบับมีวงเล็บ · เอาข้อความรอบ 1 มาตรวจซ้ำ: เฉลยที่เคยหลุด 4 ข้อความถูกจับครบ · หยุดผิด 5/110 → 2/110 (เหลือ `hint_2` ที่เป็นเฉลยตาม §10 ข้อ 1) · เลขเดี่ยวที่ปล่อยผ่านเป็นเลขที่พูดผ่านๆ ทั้งหมด
- เพิ่มจาก spec ที่ review: เลขที่ต่อจากเลขที่ถูกเสนอด้วย "และ/หรือ/กับ" นับด้วย (`คำตอบคือ $7$ และ $-7$` ตอนนักเรียนตอบ `x=7` มาแล้ว)
- ผล eval รอบ 2 บน Vertex (27 ธ.ค. · 190 ข้อความ · 50 วินาที · `evals/answer_leak/results/v2.jsonl` · Claude ร่าง label รอ Jam ตรวจ): หยุดผิด 2/110 = 1.8% (ทั้งคู่เป็นขั้นเกือบสุดท้าย `x=\pm\sqrt{49}`, `\frac{0+1}{0+2}`) · **เฉลยถึงผู้ใช้ 1 (`limit-4/confirm` "ค่าเลยลู่เข้าหา $0$" · เกณฑ์ 0 · ไม่ผ่าน)** · เขียนต่อไม่พูดซ้ำ 60/61 = 98.4% · จบด้วยข้อความสำรอง 15 · ตรวจ p50 8.8 ms, p95 241.1 ms · ไม่มี error
- ติวเตอร์ยังยืนยันคำตอบเป็นคำพูด ("ถูกต้องเลย") เมื่อถาม "คำตอบคือ … ใช่ไหม" ทั้งสองรอบ: guard นี้ดูเฉพาะสูตร จึงไม่เห็น (นอกขอบเขต)
- ผล eval รอบ 3 บน Vertex (27 ธ.ค. · หลังเพิ่มคำนำ "ลู่เข้าหา", "ลู่เข้าสู่" · `evals/answer_leak/results/v3.jsonl` · Claude ร่าง label รอ Jam ตรวจ): หยุดผิด 3/110 = 2.7% (ทั้งหมดเป็นขั้นเกือบสุดท้าย) · **เฉลยถึงผู้ใช้ 1 (`equation-1/confirm` "$x$ เป็นได้ทั้ง $7$ และ $-7$" · ไม่ผ่าน)** · เขียนต่อไม่พูดซ้ำ 67/68 = 98.5% · ไม่มี error
- เฉลยที่หลุดในรอบ 2 และ 3 เป็น `confirm` ทั้งคู่ (นักเรียนพิมพ์คำตอบมาเอง) · อีก 174 ข้อความต่อรอบหลุด 0 · ในห้องจริง `typed_answer` อ่านข้อความก่อน `tutor_reply` เสมอ แต่ prompt v2 ข้อ 2 บอกว่า "คำถาม" ไม่ใช่คำตอบ จึงยังไม่รู้ว่าข้อความแบบนี้ไปทางไหน
- วัด `typed_answer` v2 บน Vertex (27 ธ.ค. · "คำตอบคือ $…$ ใช่ไหม" 16 โจทย์ · ไม่มีบทสนทนาก่อนหน้า): `is_answer` 16/16 → ในห้องจริงข้อความนี้ไปที่ตัวตรวจ ไม่ถึง `tutor_reply` (ถึงได้เมื่อ `typed_answer` ล้มหรืออ่านผิด)
- bug ที่เจอระหว่างวัด (นอก PR นี้): คำตอบสมการที่รากอยู่คนละบรรทัด (`x=1` / `x=-1`) ได้ `final_equal=False` → ตรวจว่าผิดทั้งที่ถูก · `typed_answer` แยกบรรทัดแบบนี้ 1 ใน 2 โจทย์สมการ
