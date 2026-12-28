# ห้องติว: ตอบคำถามที่อยู่นอก scope (SM-10)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/off-scope-question` |
| Checklist item | grounding: คำถามนอก scope และไม่สอนวิธีที่ไม่มีในชีท (SM-10, SM-11) · STT + TTS (TM-06, TM-09, SM-06) · ทำเฉพาะ SM-10 |
| Status | in progress · 2026-12-28 |

## Plan

- [x] 1. 🤖 ร่าง spec `specs/features/tutor/off-scope-question.md` (SM-10) พร้อม open questions
- [x] 2. 🙋 Jam ตัดสิน open questions (อะไรนับเป็นนอก scope · รู้ได้ยังไง · ผู้ใช้ตกลงแล้วเพิ่มหัวข้อยังไง · ถ้อยคำ) และ ok spec
- [x] 3. 🤖 เขียน test จาก acceptance criteria (AI ปลอม) ให้แดง
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 โค้ด + prompt version ใหม่ (`prompts/`, `config/ai.yaml` ไฟล์ shared · ถามก่อนแก้)
- [ ] 6. 🤖 golden set (คำถามในขอบเขต / นอกขอบเขต / ก้ำกึ่ง) · 🙋 Jam ok ก่อนรันบน Vertex และดูข้อที่ผิด
- [ ] 7. 🤖 `api.md`, `ai-orchestration.md` §2.2.4 ถ้าพฤติกรรมเปลี่ยน (ไฟล์ shared · ถามก่อนแก้)
- [ ] 8. 🤖 `/work-done`: check ทั้งชุด, `/code-review`, CI

## Definition of done

- ถามเรื่องนอก scope ในห้องที่มี token แล้วติวเตอร์: ตอบสั้น · บอกว่าอยู่นอก scope · เสนอให้เพิ่มเข้า scope · ดึงกลับหัวข้อเดิม (SM-10)
- คำถามที่อยู่ใน scope และคำตอบของโจทย์ไม่ถูกบอกผิดว่านอก scope (วัดด้วย golden set)
- โจทย์ที่ค้างยังค้าง ไม่มี `attempts` และไม่หลุดเฉลย (AM-13)
- AI ไม่แก้ scope เอง (CLAUDE.md กฎ 2) · AI ล้ม → ห้องตอบตามทางเดิม

## Decisions

- 2026-12-28 · Jam เลือก SM-10 ก่อน · SM-11 (ไม่สอนวิธีที่ไม่มีในชีท) เป็น PR ของตัวเอง
- 2026-12-28 · Jam ok §10 ทั้ง 6 ข้อตามข้อเสนอ (ก) และให้แก้ไฟล์ shared 4 ไฟล์ · ทางเข้าหน้าขอบเขตหลังยืนยันบนเว็บเป็น PR ถัดไปทันที (ก่อน SM-11)
- 2026-12-28 · Jam ok test ทั้งชุด และให้แก้ `test_ai_gateway.py` 4 จุด (ระบุ prompt v1 ของ config ที่ยืมมา · ไม่แตะสิ่งที่ตรวจ)

## Next step

ขั้น 6: เพิ่มข้อใน `evals/route_intent/cases.jsonl` (นอก scope ≥ 12 · ใน scope ≥ 10 · ก้ำกึ่ง ≥ 8) + แก้ `evals/run_route_intent.py` ให้ `evals/test_run_route_intent_scope.py` เขียว แล้ว**ถาม Jam ก่อนรันบน Vertex**

## Waiting on

ไม่มี

## Notes for next time

- ตอนนี้ `tutor_reply/v3` บอกว่า "asks about something else, answer it normally" จึงตอบทุกเรื่องโดยไม่บอกว่านอก scope
- `route_intent/v1` คืน `off_topic` เฉพาะเรื่องที่ไม่เกี่ยวกับการเรียน (อาหาร กีฬา) · คำถามวิชาการนอก scope เป็น `other`
- ai-orchestration §2.2.4 `question_off_scope`: vector search ไม่พบในเอกสาร → บอกว่านอกชีท · เพิ่มเป็น `add_topic` มีผล session ถัดไป · ยังไม่มีโค้ด vector search (มีแค่ `chunks.embedding` + index ใน `0001`) · ถ้าทำต้องมี function ใน DB (migration · Junior `db push`)
- เพิ่มหัวข้อทำได้แล้วที่หน้า S13 (`POST /exam-preps/{id}/scope/chat` · `add_topic`) · ห้องติวยังไม่มีทางเพิ่ม
