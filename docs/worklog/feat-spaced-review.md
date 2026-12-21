# ทบทวนตามรอบ (spaced review · TM-17)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/spaced-review` |
| Checklist item | buddy ตามกฎของ code (TM-05) · ทบทวนตามรอบ (TM-17) · Park (TM-19) |
| Status | in progress · 2026-12-21 |

## Plan

- [x] 1. 🤖 `/spec-feature TM-17` → `specs/features/planner/spaced-review.md` · สูตรจาก `learning-model.md` §3 และ `ai-orchestration.md` §2.5.5 · ค่าจาก `config/learning.yaml` `spacing:` · PR นี้: (ก) `domain/spacing.py` ฟังก์ชันล้วน (ข) ตั้งรอบใน `topic_progress.review_step` / `next_review_at` ตอนหัวข้อผ่าน และตอนตอบโจทย์ทวน · PR ถัดไป: planner หยิบหัวข้อที่ถึงรอบ (สูงสุด `review_slots_at_session_start` ข้อตอนต้น session) และห้องติวให้โจทย์ทวน
- [x] 2. 🙋 Jam review spec และตัดสินคำถามใน §10
- [x] 3. 🤖 `/spec-to-tests` · ตัวอย่างในตาราง learning-model §3 (เหลือ 7, 12, 30, 60 วัน) เป็น test แบบ table-driven
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 `/implement-feature` จน test เขียว
- [ ] 6. 🤖 `/code-review` → 🙋 `/work-done`

## Definition of done

- TM-17 ส่วนตั้งรอบ: หัวข้อที่ผ่านได้รอบทวนตามสูตร `learning-model.md` §3 (gap 1, 3, 6, … หยุดเมื่อเกิน 20% ของวันที่เหลือ → Final mode) · ทวนผิด → ลด mastery เหลือไม่เกิน `unproven_cap` (ระดับตามสูตร) และล้างรอบ
- ไม่มีตัวเลขในโค้ด ทุกค่าอ่านจาก `config/learning.yaml` `spacing:`
- test ผ่าน · ruff + pytest + CI ผ่าน · PR merge แล้ว

## Decisions

- 2026-12-21 · ไม่ต้องมี migration: `topic_progress.review_step` และ `next_review_at` มีตั้งแต่ `0001` (index `(exam_prep_id, next_review_at)` ด้วย)
- 2026-12-21 · spec approved (Jam · §10 ข้อ 1–5 ตามข้อเสนอ): ทวนผิด → `developing` ทับครั้งเดียว ไม่ลด mastery · `reset_on_wrong = false` → นัดรอบเดิมซ้ำ (AC-19) · ไม่นัดตรงวันสอบ · โจทย์ทวน = `purpose = review` · Final mode ไม่แตะรอบ
- 2026-12-21 · แบ่ง 2 PR: PR นี้ = สูตร + บันทึกรอบ · PR ถัดไป = planner และห้องติวใช้รอบที่ตั้งไว้ (PR เล็ก review ง่าย · ตั้งรอบไว้ก่อนโดยยังไม่มีใครอ่านไม่ทำให้อะไรพัง)
- 2026-12-21 · หลัง code review (medium): §10 ข้อ 1 เปลี่ยนเป็น ทวนผิด → `mastery = min(ค่าหลัง BKT, unproven_cap)` (0.725 · เพดานเดิมของ learning-model §4 ไม่มีค่าใหม่ใน config) ระดับตามสูตร · เหตุผล: progress card และ planner คำนวณระดับจาก mastery ใหม่ การเขียน `developing` ทับจึงไม่มีผล และอาจยก `weak` ขึ้น · Jam อนุมัติแก้ test AC-10, AC-11 และเพิ่ม AC-20 (ไม่ยกระดับ), AC-21 (`reset_on_wrong = false` + หลุด passed → ไม่มีรอบ), AC-22 (ไม่มี prep ก็ยังล้างรอบ)
- 2026-12-21 · code review high: หัวข้อที่ passed แต่ไม่มีรอบ (passed ก่อน deploy · อ่าน prep ไม่ได้ตอนเพิ่งผ่าน) จะไม่ได้รอบอีก · Jam: บันทึกเป็นข้อจำกัดใน spec §9 ไม่แก้โค้ด (ยังไม่มีผู้ใช้จริง · Final mode ยังทวน ★★★ ให้)

## Next step

ขั้น 6: `/code-review` บน PR #201 แล้ว `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- implement 21 ธ.ค.: 2 รอบ red → green (domain `spacing.py` · room state + repository) · `now` ของ request (`get_now`) ส่งเข้า `DbRoomState` จาก route ข้อความ รูป และ confirm
- integration test ใหม่รันในเครื่องไม่ได้ (ไม่มี Docker) · ดูผลจาก CI
- แก้หลัง code review: `bkt.unproven_cap` แยกออกมาใช้ร่วมกับ `mastery_eff` · `spacing.after_attempt` / `failed_review` / `reset_mastery` เป็นฟังก์ชันล้วน · ด้วยค่าปัจจุบันทวนผิดแล้วต้องตอบถูก 2 ข้อจึงผ่านอีกครั้ง · test AC-17 เพิ่ม guard `after(before, True) == passed` 1 บรรทัด
