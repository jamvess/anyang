# planner หยิบหัวข้อที่ถึงรอบทบทวน · ห้องติวให้โจทย์ review (TM-17 ครึ่งหลัง)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/review-due-topics` |
| Checklist item | buddy ตามกฎของ code (TM-05) · ทบทวนตามรอบ (TM-17) · Park (TM-19) · ทำเฉพาะส่วน TM-17 ที่เหลือ (planner หยิบหัวข้อที่ถึงรอบ + โจทย์ review) |
| Status | in progress · 2026-12-21 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/planner/review-due.md` · planner หยิบหัวข้อที่ `next_review_at` ≤ วันนี้ ก่อนหัวข้อค้าง (ai-orchestration §2.5.3 ข้อ 1) สูงสุด `spacing.review_slots_at_session_start` ข้อต่อ session (หัวข้อละ 1 โจทย์) · `reason_code` ใหม่ `review_due` + ข้อความใน `focus` · ห้องติวสร้างโจทย์ `purpose = review` ที่ความยากเป้าหมาย (ไม่ใช้โจทย์ค้างเดิม) · นับ slot ที่ใช้แล้วจากโจทย์ review ของ session · ไม่มี migration (`purpose = 'review'` และ `next_review_at` มีแล้ว) · นอก scope: Final mode (ทวน ★★★ อยู่แล้ว), interleaving (Could), backfill หัวข้อ passed ที่ไม่มีรอบ (spaced-review §9)
- [x] 2. 🙋 Jam review spec และตัดสินคำถามใน §10
- [x] 3. 🤖 `/spec-to-tests`
- [x] 4. 🙋 Jam review test
- [ ] 5. 🤖 `/implement-feature` จน test เขียว
- [ ] 6. 🤖 `/code-review` → 🙋 `/work-done`

## Definition of done

- หัวข้อที่ถึงรอบ (`next_review_at` ≤ วันนี้ ตาม Bangkok) ได้โจทย์ `purpose = review` ก่อนงานอื่นตอนต้น session ไม่เกิน `review_slots_at_session_start` ข้อ หัวข้อละ 1 โจทย์
- ตอบโจทย์ review แล้วรอบถัดไปตั้งตาม #201 (ถูก → รอบ k+1 · ผิด → ลด mastery และล้างรอบ) โดยไม่ต้องแก้โค้ดส่วนนั้น
- คำทักบอกเหตุผล "ถึงรอบทบทวน" (TM-02) · decision บันทึกใน `planner_decisions` · ไม่มีตัวเลขในโค้ด
- test ผ่าน · ruff + pytest + CI ผ่าน · PR merge แล้ว

## Decisions

- 2026-12-21 · ทำ TM-17 ครึ่งหลังต่อจาก #202 เพราะ planner อยู่ในห้องติวแล้ว · buddy (TM-05) และ Park (TM-19) แยก PR
- 2026-12-21 · spec approved (Jam · §10 ทุกข้อตามข้อเสนอ): triage ทวนแค่ ★★★, final ไม่มี `review_due` · ใช้โจทย์ค้างเฉพาะ `review` · ความยาก = `session_target` · รอบที่เลยกำหนดยังนับ (เก่าสุดก่อน) · slot นับจากโจทย์ `review` ของ session (นับไม่ได้ = หมด) · ทวนได้ตลอด session ถ้า slot เหลือ
- 2026-12-21 · test approved (Jam): helper `FakeProblemRepo.review_problems` ใน `test_room_problems_api.py` (ไม่แตะ assert) · spec §2.4 ระดับ "ผ่าน" ตาม `LEVEL_NAMES`

## Next step

ขั้น 5: `/implement-feature` จน test เขียว

## Waiting on

ไม่มี

## Notes for next time

- spec draft 21 ธ.ค.: AC-1–18 + AC-tenant · ไม่มี migration, API หรือ prompt ใหม่ · เมธอดใหม่ `review_problems(session_id)` ในไฟล์ของ Junior
- spec-to-tests 21 ธ.ค.: 27 แดง (domain 19 ตัว TypeError `next_review_at` · ห้อง 7 · focus 1) · 5 ตัวเขียวอยู่แล้วเพราะเป็นกรณี "ไม่ทวน" (AC-11 ข, AC-13, AC-14, AC-15 วันพรุ่งนี้, AC-16) · test เดิมทั้งชุดผ่าน
