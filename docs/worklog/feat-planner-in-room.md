# ต่อ planner เข้าห้องติวแทน choose_topic

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/planner-in-room` |
| Checklist item | planner เต็ม: เลือกหัวข้อ + เหตุผล + mode (TM-01, TM-02, TM-18) · ลำดับ prerequisite (SM-02) |
| Status | in progress · 2026-12-21 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/planner/planner-room.md` · ห้องติว (เปิดห้อง + โจทย์ถัดไป) เรียก `plan()` ของ `app/domain/planner.py` แทน `choose_topic` · input จาก DB: หัวข้อ (`order_index`, ความสำคัญ, `prereq_ids`, จำนวน skill), `topic_progress`, `daily_minutes`, นาทีต่อข้อ, หัวข้อค้าง, `previous_mode` (`planner_decisions`) · mode แทนค่าคงที่ `MODE = "normal"` (ระดับและความยากขึ้นกับ mode · planner.md §11) · `reason_code` → `focus` ของคำทัก (TM-02) · บอกเมื่อ mode เปลี่ยน · บันทึก `planner_decisions` · นอก scope: stage machine, Park, TM-17 หยิบหัวข้อที่ถึงรอบ (PR ถัดไป)
- [x] 2. 🙋 Jam review spec และตัดสินคำถามใน §10
- [x] 3. 🤖 `/spec-to-tests`
- [x] 4. 🙋 Jam review test
- [ ] 5. 🤖 `/implement-feature` จน test เขียว
- [ ] 6. 🤖 `/code-review` → 🙋 `/work-done`

## Definition of done

- ห้องติวเลือกหัวข้อด้วย planner ทั้งตอนเปิดห้องและโจทย์ถัดไป · mode มาจาก planner ไม่ใช่ค่าคงที่
- คำทักบอกเหตุผลสั้นๆ จาก `reason_code` ไม่บอกแผนทั้งหมด (TM-02) · บอกเมื่อ mode เปลี่ยน (TM-18)
- ทุกการตัดสินใจมีแถวใน `planner_decisions` · ไม่มีตัวเลขในโค้ด
- test ผ่าน · ruff + pytest + CI ผ่าน · PR merge แล้ว

## Decisions

- 2026-12-21 · spec approved (Jam · §10 ทุกข้อตามข้อเสนอ): หัวข้อค้าง = หัวข้อของแถวล่าสุดใน `planner_decisions` · mode คงที่ทั้ง session · นาทีต่อข้อใช้ default · `skill_coverage` อ่านตามจริง (ตอนนี้ 0) · เหตุผลและ mode ต่อท้าย `focus` ไม่แก้ prompt · test เดิมแก้แค่ input หลัง Jam อนุมัติ · โจทย์เช็ค self-rating ไปพร้อม stage machine
- 2026-12-21 · test approved (Jam): แก้ assert ของ `test_room_problems_api.py` AC-3 (focus มีเหตุผลต่อท้าย) · ลบ `choose_topic` พร้อม test 6 ตัวใน `test_room_problems.py`
- 2026-12-21 · ทำ planner เข้าห้องก่อน TM-17 ส่วนที่เหลือ เพราะการหยิบหัวข้อที่ถึงรอบต้องอยู่ใน planner · stage machine แยก PR

## Next step

ขั้น 5: `/implement-feature` จน `test_planner_room.py`, `test_room_focus.py` เขียว

## Waiting on

ไม่มี

## Notes for next time

- ไม่มี
