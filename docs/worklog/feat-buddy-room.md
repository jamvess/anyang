# buddy เข้าห้องติว: ฉากของ buddy ในแชท + บันทึก `buddy_events` (TM-05)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/buddy-room` |
| Checklist item | buddy ตามกฎของ code (TM-05) · ทบทวนตามรอบ (TM-17) · Park (TM-19) · ทำ buddy ส่วนต่อเข้าห้องติว |
| Status | in progress · 2026-12-26 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/tutor/buddy-room.md` (TM-05 · ai-orchestration §2.1.3–2.1.8 · `tutor/buddy-rules.md` §9 · `tutor/chat-streaming.md` (เว็บรับ `token` speaker buddy และ `buddy` แล้ว))
  - ห้องที่มี token สร้าง `BuddyState` จาก DB (`buddy_profiles`, `buddy_muted`, `buddy_events`, stage ของหัวข้อ, `trap`, `common_mistakes`, `attempts`) แล้วเรียก `buddy_decide`
  - จังหวะ: gap หลังคำอธิบาย/feedback ก่อนโจทย์ถัดไป · ฉากเขียนด้วย AI ผ่าน gateway (prompt ไหน → §10)
  - SSE `token` speaker `buddy` · บันทึก `messages` role `buddy` + แถว `buddy_events` · id อยู่ใน `done.message_ids`
  - migration ใหม่: policy insert ของ `buddy_events` (ใน `0001` มีแค่ select)
- [x] 2. 🙋 Jam review spec และตอบคำถามใน §10
- [x] 3. 🤖 `/spec-to-tests` → test ที่ล้มเพราะยังไม่มี implementation (unit ผ่าน router + fake repo · integration RLS ของ `buddy_events`)
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 `/implement-feature` จน test ผ่าน · migration · prompt เวอร์ชันใหม่ + golden set · ruff + unit ทั้งหมด
- [x] 6. 🙋 รัน eval ของ prompt ใหม่บน Vertex ด้วย `.env` ของ Jam (คำสั่งจะเขียนให้ตอนถึงขั้นนี้)
- [x] 7. 🤖 แก้ spec ที่เกี่ยวข้อง (api.md, data-model.md, ai-orchestration) + checklist → `/work-done`

## Definition of done

- ในห้องติวที่มี token buddy พูดตาม `buddy_decide` เท่านั้น (TM-05): ไม่แทรกตอนมีโจทย์ค้าง · ไม่เกิน quota · เว้นระยะ · role ให้กำลังใจไม่ตอบถูก
- ข้อความ buddy แสดงเป็น bubble ของ buddy บนหน้าเว็บที่มีอยู่ (ไม่แก้เว็บ) และอยู่ในประวัติแชทหลังโหลดใหม่
- `buddy_events` บันทึกได้ด้วย JWT ของผู้ใช้ (RLS) · test isolation ของ tenant
- prompt ใหม่ bump version + eval ผ่าน · CI ผ่าน

## Decisions

- 2026-12-26 · Jam ok ผล golden set และเลื่อนสรรพนามของ tutor ในฉากไป `buddy_scene` v2 (บันทึกใน spec §9) · ขั้น 7: api.md v1.31, data-model.md v1.9 (0019), ai-orchestration v1.12 (§2.1.6 ฉากเป็น call `buddy_scene`), checklist ติ๊ก (TM-05, TM-17, TM-19 ครบในห้อง) · แก้ spec ที่ยังอ้าง migration ลบ `relevance_weight` เป็น `0019` → `0020`
- 2026-12-26 · ขั้น 6: Jam ok ให้ Claude รัน golden set บน Vertex · `buddy_scene/v1` หลังเพิ่มข้อห้าม "เราทำได้" ผ่าน 20/20 (encourage 5/5, teach_back 5/5, ask_trap 5/5, wrong_demo 5/5) · ผลอยู่ใน `evals/buddy_scene/results/v1.jsonl`
- 2026-12-26 · ขั้น 5 (ทำเอง รอ Jam ดู): ข้อห้ามของแต่ละ role อยู่ใน `prompts/buddy_scene/v1.rules.yaml` คู่กับ prompt (CLAUDE.md กฎ 8: ไม่เขียนข้อความ prompt ใน code) · block เฉลยใช้ชื่อจาก code (`<document name="{{answer_name}}">`) เพื่อให้ `encourage` ไม่มี block `reference_answer` เลย (AC-15) · ชื่อ buddy/tutor อยู่ใน `<document>` ไม่ใช่ `<persona_data>` ตาม test AC-15 (prompts/README กฎ 5 พูดถึง `<persona_data>` · กันแบบเดียวกัน) · `done.message_ids` ของทางคำตอบมีแค่ id ของฉาก buddy (ทางนี้เดิมเป็น `[]` · api.md v1.18) · บรรทัดของ buddy เข้า conversation ของ tutor เป็น `(buddy) …` · test_prompt_data_blocks เพิ่มแถว `buddy_scene/v1` ตามที่ test บอกให้ prompt ใหม่ทำ
- 2026-12-26 · Claude รัน golden set บน Vertex ไปแล้ว 1 รอบโดยไม่ได้ตั้งใจ (`.env` เป็น `AI_PROVIDER=live` · 20 call) · ผล 17/20 → แก้ตัวตรวจที่เข้มเกิน (คำถามที่ลงท้าย "บ้าง/ครับ", wrong_demo ที่ใช้ตัวอย่างใหม่) และให้จับ "เราก็ทำได้" → 19/20 เหลือ e03 → เพิ่มข้อห้าม "เราทำได้" ใน `encourage` ของ v1.rules.yaml (v1 ยังไม่เคย merge)
- 2026-12-26 · Jam review test ok ตามข้อเสนอทั้งหมด: traps เรียง `page_no`, `q_no`, `id` (ไม่มี `created_at`) · AC-15 ใช้ `<document name="seed">` · เก็บ test `buddy_muted` + guard และเพิ่ม integration ของ `wrong_counts` + `traps` ในขั้น 5 · แก้ spec §2.2 และ AC-15 แล้ว
- 2026-12-26 · Jam อนุมัติ spec §10 ทุกข้อตามข้อเสนอ (ก): `buddy_scene/v1` แยก call ไม่ stream · skill ยากสุด = ผิดมากสุด แล้ว `exam_freq` · บันทึก event ไม่ได้ buddy ยังพูด · RLS เฉพาะ session ของตัวเอง migration 0019 (stars-no-weight เลื่อนเป็น 0020) · ระยะห่างจาก `messages` · `encourage` ไม่ได้เฉลย · model tier เดียวกับ `explain_check` · แก้ไฟล์ shared ได้ (แจ้งกลุ่มตอนเปิดเทอม)
- 2026-12-26 · Jam เลือก buddy เข้าห้องติว (ปิด TM-05 · หน้าเว็บ buddy ของ May รอ)

## Next step

ทุกขั้นเสร็จ → `/work-done`

## Waiting on

- Junior: `npx supabase db push` migration policy insert ของ `buddy_events` หลัง merge (ก่อน push บน staging buddy จะบันทึก event ไม่ได้ · ต้องกำหนดใน spec ว่าห้องทำอย่างไรเมื่อบันทึกไม่ได้)

## Notes for next time

- คำอธิบายหลังตอบมาจาก `explain_check` (ไม่ใช่ `tutor_reply`) · ฉาก buddy ใน §2.1.6 เขียนด้วย `tutor_reply` call เดียว → ต้องเลือกใน spec ว่าจะใส่ฉากที่ prompt ไหน
- ยังไม่มี intent router (`emotion`, `off_topic`, `distress`) · `typed_answer` ตอบแค่ is_answer, lines, give_up
- `trap` มาจาก `map_questions` · `common_mistakes` มาจาก ingestion ของ skill (`app/services/ingestion.py`)
