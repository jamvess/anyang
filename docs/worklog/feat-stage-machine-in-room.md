# stage machine เข้าห้องติว

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/stage-machine-in-room` |
| Checklist item | stage machine: probe → teach → Verify ด้วยโจทย์แบบเดียวกัน → practice (TM-03, TM-04, AM-08, AM-09) · ผ่านตาม skill (TM-16, SM-12) |
| Status | in progress · 2026-12-22 |

## Plan

- [x] 1. 🤖 `/spec-feature` ร่าง `specs/features/tutor/stage-room.md`: ต่อ `next_step()` (#168) เข้าห้องติวบน DB · เปิดห้อง = `Start` · ตอบจบข้อ = `Answer` หลัง BKT · โจทย์ถัดไปตาม `ProblemSpec` (skill, ความยาก, purpose) · เขียน `topic_progress.stage`/`fail_streak`/Park และ `tutor_sessions.stage` · `problems_today` จาก `skill_counts` · ลำดับกับ planner (`review_due`, หัวข้อค้าง) · Teach ส่งเข้า `explain_check` · รายการคำถามเปิด
- [x] 2. 🙋 Jam review spec + ตอบคำถามเปิด (§10)
- [x] 3. 🤖 `/spec-to-tests` → test สีแดง
- [x] 4. 🙋 Jam review tests
- [x] 5. 🤖 `/implement-feature` จน green · ruff + unit ทั้งชุด
- [ ] 6. 🤖 (ถ้า spec เลือกส่ง Teach เข้า prompt) prompt `explain_check` v4 + eval ผ่าน
- [ ] 7. 🤖 `/work-done` (self-review `/code-review high` · PR description · checklist)

## Definition of done

- ห้องติวบน DB ตัดสิน stage ด้วย `app/domain/stage_machine.py`: probe ก่อนสอน, ผิด → สอนทันทีแล้ว Verify ด้วยโจทย์ skill เดิม, ถูก → practice skill ถัดไป, ผ่านตาม skill → Done แล้ว planner เลือกหัวข้อต่อ
- `topic_progress.stage`, `fail_streak`, `parked_*` และ `tutor_sessions.stage` ถูกเขียนทุกครั้งที่ stage เปลี่ยน
- ทุก AC ของ `stage-room.md` มี test ที่ผ่าน · CI เขียว

## Decisions

- 2026-12-22 · ตอน implement (Jam ok): หัวข้อที่ผ่านแล้วที่ planner เลือก (`all_passed`, `final_review`) ให้โจทย์ตามกฎเดิม ไม่เรียก Start (spec §2.3 ข้อ 3a · §10 ข้อ 8 · AC-24) · `ProgressProblemRepo` ไม่มี skill เป็นค่าเริ่มต้น · AC-15 ทวนถูกใส่ coverage ของ A
- 2026-12-22 · tests ok (Jam) รวม helper stage ว่างใน `FakePlannerRepo` (ไม่แก้ assert)
- 2026-12-22 · spec §10 ทุกข้อตามข้อเสนอ: ถาม planner ทุกครั้ง · ตัดหัวข้อที่ Park ใน session นี้ · ไม่แก้ prompt (AM-09 มุมใหม่ไป PR ถัดไป) · `user_new` false · ไม่ backfill coverage · ขอเฉลย = `no_answer` · แก้ไฟล์ของ Junior ช่วง solo
- 2026-12-22 · เริ่มหลัง TM-17 (#203) · Jam เลือกข้อนี้เพราะ Park (TM-19) และโจทย์เช็ค self-rating รอข้อนี้

## Next step

Jam ok ขั้น 5 แล้ว commit `feat: ... green` · ข้อ 6 ข้าม (spec §10 ข้อ 3 (ก) ไม่แก้ prompt) · ไปข้อ 7 `/work-done`

## Waiting on

ไม่มี (`topic_stage`, `save_topic_stage`, `skill_counts`, `save_session_stage` ใน `app/db/planner.py` ของ Junior มีแล้วตั้งแต่ planner-db · ถ้าต้องแก้ไฟล์ของ Junior จะบอกในแชทกลุ่มตอนเปิดเทอม)

## Notes for next time

- red → green: 2 รอบ (ต่อ stage machine เข้าห้อง · หัวข้อที่ผ่านแล้วที่ planner เลือก)
- ห้องอ่าน `topic_stage` ทีละหัวข้อเพื่อหาหัวข้อที่ Park (gather) และ `list_skills` ของหัวข้อที่ mastery ถึงเกณฑ์ · ถ้าช้า: เพิ่ม `stage`, `parked_at` ใน `list_progress` (ไฟล์ของ Junior)

- ห้องบน DB ไม่มี hint ladder (`ladder` คืน None นอกเดโม่) ผิดครั้งเดียว → `reveal` แล้วจบข้อ · stage machine จะเปลี่ยนเป็น Teach → Verify
- `skill_coverage` ไม่เคยถูกเขียน (`topic_level` ถือว่าครอบคลุมเสมอ) · spec §2.2 เริ่มเขียนและใช้จริง (TM-16)
- `generate_problem` v2 รับ `skills` เป็นรายการ: ส่งแค่ skill ที่ stage machine เลือกได้โดยไม่ต้องแก้ prompt
