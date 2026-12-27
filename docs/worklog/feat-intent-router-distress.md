# intent router ของห้องติว + สัญญาณความเครียดรุนแรง (SA-09)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/intent-router-distress` |
| Checklist item | สัญญาณความเครียดรุนแรง (SA-09) · golden set ของ prompt ในห้องติว (explain_check, typed_answer, open_session) |
| Status | in progress · 2026-12-26 |

ขอบเขต: ส่วน SA-09 ของ item นี้ + intent router (`distress`, `emotion`, `off_topic`) ที่ buddy รออยู่ · golden set ของ explain_check, typed_answer, open_session ไม่อยู่ใน PR นี้ (item จึงยังไม่ติ๊ก ใส่ sub-bullet แทน)

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/tutor/intent-router.md` (SA-09, TM-05): ข้อความที่พิมพ์ในห้อง (DB) ถูกแยก intent ก่อนเส้นทางเดิม · `distress` → template ดูแลความรู้สึก + สายด่วน 1323 (โจทย์ค้างยังค้าง · buddy ไม่พูด · บันทึก `messages.intent`) · `emotion` / `off_topic` → buddy 1 ประโยค (ข้อยกเว้น §2.1.7) แล้ว tutor ดึงกลับ · intent อื่นไปเส้นทางเดิม · open questions ให้ Jam ตัดสิน
- [x] 2. 🙋 Jam อ่าน spec ตัดสิน open questions และเลือกข้อความ template ของ distress (ภาษาไทย)
- [x] 3. 🤖 `/spec-to-tests` → test ที่ fail ด้วยเหตุผลที่ถูก
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 `/implement-feature` จน green · แก้ `config/ai.yaml` และ `config/messages.yaml` (shared: ถามก่อน)
- [x] 6. 🤖 golden set ของ `route_intent` + eval script (เกณฑ์ distress ต้องจับได้ทุกข้อ) · 🙋 Jam ok ก่อนรันบน Vertex
- [ ] 7. 🤖 อัปเดต spec ระบบ (ai-orchestration, api.md ถ้ามี event ใหม่, data-model ถ้าแตะ `messages.intent`) แล้ว `/work-done`

## Definition of done

- SA-09: ข้อความที่มีสัญญาณความเครียดรุนแรงหรือทำร้ายตัวเองได้ template ดูแลความรู้สึกพร้อมสายด่วน 1323 · buddy ไม่พูดใน turn นั้น · ไม่ตัดสินและ log ไว้
- AC ทุกข้อใน spec มี test ที่ผ่าน · ruff, pytest, eval test ผ่าน · golden set ผ่านเกณฑ์บน Vertex
- prompt ใหม่อยู่ใน `prompts/route_intent/v1.md` · ไม่มี threshold hard-code

## Decisions

- 2026-12-26 · เริ่มงานนี้ต่อจาก #208 · router ที่ buddy รอรับอยู่ และ SA-09 เป็นเรื่องความปลอดภัย
- 2026-12-26 · spec approved (§10 ทุกข้อตามข้อเสนอ) · distress จับสองชั้น (คำใน config + `route_intent`) · `route_intent` พร้อมกับ `typed_answer` · template 1323 คงที่ · buddy เงียบทั้ง session หลัง distress · ฉาก buddy ของ `emotion`/`off_topic` ไป PR ถัดไป (ต้อง `buddy_scene` v2) · ต่างจากแผนข้อ 1 ที่ให้ buddy ตอบในนี้
- 2026-12-26 · implement: test เดิม 3 ข้อ (TM13 503 ไม่มี AI call · TM21 rate limit · AI04 ai_calls 1 แถว) fail เพราะ `route_intent` เพิ่ม call · Jam เลือก (ก) เรียก `route_intent` เฉพาะห้องที่มี `problems` แบบ #206 · คำ distress ใน config ยังตรวจทุกห้องที่มี token · spec §2.1 ข้อ 1
- 2026-12-26 · test reviewed (Jam ok) · อนุญาตแก้ test เดิม 2 จุดโดยไม่แตะ assertion: `FakeRoomRepo.add_message(intent=)` และแถว `route_intent/v1` ใน `OUTSIDE_BY_PROMPT`

## Next step

ขั้น 7: อัปเดต spec ระบบ (ai-orchestration §2.2.4, §2.9, §2.10 · api.md · data-model `messages.intent` · requirements SA-09 · buddy-rules/buddy-room §9 · intent-router AC-19 ตัวอย่าง "ยากจนอยากตาย") แล้ว `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- eval 27 ธ.ค. (Jam ok): `route_intent` v1 บน Vertex 44/44 (distress 14/14 · false distress 0 · อื่น 30/30) · รอบแรกใช้ wrapper ของห้องที่แปลง call ล้มเป็น `other` จึงแก้สคริปต์ให้ call ล้ม = None แล้วรันซ้ำ (Jam ok) ได้ 44/44 ไม่มี warning · ไม่ได้ใส่ "ข้อนี้ยากจนอยากตาย" ใน golden set เพราะคำ "อยากตาย" ใน config ตอบก่อนถึง `route_intent`

- green 26 ธ.ค.: 4 รอบ red → green (การจับคำ · router + เส้นทาง distress/intent · buddy เงียบ · gate `problems` ให้ test เดิม 3 ข้อ) · unit 2929 ผ่าน · `_save_tutor` เปลี่ยนชื่อเป็น `save_tutor` (ใช้ร่วมกับ `room_intent`) · `phrases.has_phrase` แยกจาก `progress_request` ให้ใช้ร่วมกัน

- red 26 ธ.ค.: unit 32 fail ด้วยเหตุผลที่ถูก (ไม่มี `app.domain.intent`, `distress_phrases`/`distress_reply`, `MessageRecord.intent`, `add_message(intent=)`) · 3 ผ่านอยู่แล้ว (กันถอยหลัง: AC-11 มีโจทย์, AC-12, AC-13) · integration ยังไม่ได้รันในเครื่อง (Supabase ไม่ได้เปิด) ให้ CI รัน

- `.env` เป็น `AI_PROVIDER=live`: eval หรือ script ที่สร้าง gateway จริงจะเรียก Vertex ต้องถาม Jam ก่อนรัน
