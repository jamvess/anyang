# Park ในห้องติว: กลับเข้าคิวหลัง N session และ push prerequisite (TM-19)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/park-return` |
| Checklist item | buddy ตามกฎของ code (TM-05) · ทบทวนตามรอบ (TM-17) · Park (TM-19) · ทำเฉพาะส่วน Park (TM-19) |
| Status | in progress · 2026-12-24 |

## Plan

- [x] 1. 🤖 (24 ธ.ค. · draft `36c4e92`) `/spec-feature` → `specs/features/tutor/park-return.md` (TM-19 · ai-orchestration §2.2.4, §2.5.3 ข้อ 3–4 · learning-model §7)
  - planner รู้จัก Park: หัวข้อที่ Park ยังไม่ครบ `park.return_after_sessions` session ไม่เป็นผู้สมัคร · ครบแล้วกลับมาก่อนหัวข้อใหม่
  - push prerequisite: Park ที่ error ล่าสุดเป็น `prerequisite` → หัวข้อพื้นฐานที่ยังไม่ผ่านขึ้นก่อน
  - ห้องติวอ่าน `stage`, `parked_*` ของทุกหัวข้อในครั้งเดียว และนับ session หลัง Park
  - เหตุผลใน `focus` (ไม่แก้ prompt)
- [x] 2. 🙋 (24 ธ.ค. · approved) Jam review spec และตอบคำถามใน §10
- [x] 3. 🤖 (24 ธ.ค. · red: 68 unit ล้ม เพราะยังไม่มี field/reason ใหม่ · integration 3 ตัวรอ CI) `/spec-to-tests` → test ที่ล้มเพราะยังไม่มี implementation
- [x] 4. 🙋 (24 ธ.ค. · ok รวม `test_stage_room.py` fake 2 ตัว + assert stage-room AC-18) Jam review test
- [x] 5. 🤖 (24 ธ.ค. · green · 4 รอบ red → green: stage machine, planner, focus, repo + ห้องติว · unit 2734 ผ่าน) `/implement-feature` จน test ผ่าน · ruff + unit ทั้งหมด
- [ ] 6. 🤖 แก้ spec ที่เกี่ยวข้อง (stage-room §2.7, planner.md, planner-room) + checklist → `/work-done`

## Definition of done

- หัวข้อที่ Park กลับมาเมื่อผ่านไปอย่างน้อย `park.return_after_sessions` session และไม่กลับมาก่อนนั้น (TM-19 · ai-orchestration §2.5.3 ข้อ 4)
- Park ที่ error ล่าสุดเป็น `prerequisite` พาไปทวนหัวข้อพื้นฐานก่อน (TM-19 · §2.5.3 ข้อ 3)
- ทุกค่ามาจาก `config/learning.yaml` · test ตั้งชื่อตาม requirement ID · CI ผ่าน

## Decisions

- 2026-12-24 · Jam เลือก Park TM-19 ต่อจาก stage machine (#204) · ไม่ต้องรอใคร
- 2026-12-24 · spec §10 ทุกข้อ (ก): นับ session ที่เริ่มหลัง `parked_at` รวม session ปัจจุบัน · `ParkReason` `prerequisite` ใน stage machine · push เฉพาะพื้นฐานที่ยังไม่ผ่าน ★ ≥ 1 ตราบที่ยัง Park · ทุกหัวข้อรอ → คิว normal แล้ว `all_parked` · อ่าน session ไม่ได้ = รอ · `focus` 2 แถวไม่แก้ prompt · ลบ `parked_here` · Jam แก้ไฟล์ของ Junior ช่วง solo

## Next step

ขั้น 6: แก้ spec ตาม park-return §11 (planner.md, stage-machine.md, stage-room.md §2.7, planner-room.md, planner-db.md) + Status implemented + checklist S6 → `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- ไฟล์ของ Junior ที่น่าจะแตะ: `app/db/room_problems.py` (`ProgressFacts` + `list_progress` อ่าน `stage`, `parked_*`), `app/db/planner.py` (นับ session หลัง Park) · ช่วงปิดเทอม: เก็บข้อความแชทกลุ่มไว้ส่งตอนเปิดเทอม
