# buddy ตามกฎของ code: rule engine ใน domain (TM-05)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/buddy-rules` |
| Checklist item | buddy ตามกฎของ code (TM-05) · ทบทวนตามรอบ (TM-17) · Park (TM-19) · ทำเฉพาะ buddy ส่วน domain (rule engine) |
| Status | in progress · 2026-12-26 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/tutor/buddy-rules.md` (TM-05 · ai-orchestration §2.1.3–2.1.5, §2.1.7 · `config/learning.yaml` → `buddy:`)
  - pure function `buddy_decide(state, cfg) -> BuddyScene | None` ใน `app/domain/buddy.py` (hard gates 4 ข้อ · 4 roles ตามลำดับ · quota ตาม frequency และหารครึ่งใน triage/final ปัดขึ้น · off_topic 1 ประโยค)
  - ไม่ต่อเข้าห้องติว ไม่แก้ prompt ไม่มี migration (แบบเดียวกับ stage machine #168 → #204)
- [x] 2. 🙋 Jam review spec และตอบคำถามใน §10
- [x] 3. 🤖 `/spec-to-tests` → test ที่ล้มเพราะยังไม่มี implementation (table-driven · boundary ของทุกค่าใน `buddy:`)
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 `/implement-feature` จน test ผ่าน · ruff + unit ทั้งหมด
- [ ] 6. 🤖 แก้ spec ที่เกี่ยวข้อง + checklist → `/work-done`

## Definition of done

- `buddy_decide` ตัดสินตาม ai-orchestration §2.1.3–2.1.5 ทุก gate และทุก role · ค่าทุกตัวจาก `config/learning.yaml` (TM-05)
- role ให้กำลังใจห้ามตอบถูก (ข้อห้ามอยู่ใน scene ให้ prompt ใช้ภายหลัง) · ถามแทนเป็นคำถาม · ตอบผิดให้ดูต้องให้ tutor แก้ในฉากเดียวกัน
- test ตั้งชื่อตาม requirement ID · CI ผ่าน

## Decisions

- 2026-12-26 · Jam ok test · implement 1 รอบ red → green · `Mode` ย้ายไปอยู่ `settings.py` (bkt import จาก settings อยู่แล้ว · `bkt.Mode` ยังใช้ได้) เพื่อให้ `halve_quota_in_modes: list[Mode]` · unit 2846 passed
- 2026-12-26 · Jam อนุมัติ spec §10 ทุกข้อตามข้อเสนอ (ก): quota ต่อ session · ข้อยกเว้นนอกเรื่องข้ามแค่โจทย์ค้าง · บ่น → encourage · ยังไม่เจอ = ไม่เคยเป็น seed กับ user · Teach จบ = Step มี teach · skill ยากสุดตัดสินใน PR ถัดไป · `halve_quota_in_modes: list[Mode]` · แก้ ai-orchestration §2.1 ได้ (shared · แจ้งกลุ่มตอนเปิดเทอม)
- 2026-12-26 · Jam เลือก buddy TM-05 (ส่วนสุดท้ายของข้อ S6 · หน้าเว็บ buddy ของ May รอ API)

## Next step

ขั้น 6: `/work-done` (ai-orchestration §2.1.3, §2.1.7 แก้แล้ว · เหลือ checklist sub-bullet + PR)

## Waiting on

ไม่มี (PR ถัดไปที่ต่อเข้าห้องติวต้องมี migration policy insert ของ `buddy_events` → Junior `db push`)

## Notes for next time

- PR ถัดไป (ต่อเข้าห้องติว): `buddy_events` ใน `0001` มีแค่ policy select → ต้อง migration เพิ่ม insert · `tutor_reply` v3 เขียนทั้งฉากด้วย `@tutor:` / `@buddy:` (§2.1.6) + eval บน Vertex · แยก stream เป็น event `token` speaker buddy · `trap` (`past_exam_questions`) และ `common_mistakes` (`topic_skills`) มีคอลัมน์แล้ว ต้องดูว่า ingestion เติมค่าหรือยัง
