# P8-lite · Junior review test ของ `compute_importance` ย้อนหลัง

| | |
|---|---|
| Owner | Junior |
| Branch | `poc/p8-lite-junior-review` |
| Checklist item | P8-lite ร่วมกับทีม (review test ของ `compute_importance`) |
| Status | in progress · 2026-12-01 |

## Plan

- [x] 1. 🤖 ทำตาราง AC → test เป็นภาษาไทย (`specs/features/scope/compute-importance.md` ↔ `apps/api/tests/unit/test_stars.py`) · บอกจุดที่ May กับ `/code-review` ยังไม่ได้ดู · เขียนคำถามให้ Junior ตอบไม่เกิน 3 ข้อ · Claude ห้ามแก้ test (Jam review แล้ว)
- [x] 2. 🙋 Junior review: จดเวลาเริ่มจากนาฬิกาจริง → เปิด `apps/api/tests/unit/test_stars.py` ใน VS Code → อ่านตารางของ Claude คู่กับโค้ด test → ตอบคำถาม → จดเวลาจบ · บอก Claude ด้วยว่าอ่านโค้ด test เอง หรืออ่านแค่ตาราง (§4 แยกสองแบบนี้ไว้)
- [x] 3. 🤖 จดผลใน `poc/P8-lite/metrics.md`: แถวของ Junior ใน §4 · ถ้าเจอ test ผิด เปราะ หรือมีช่องโหว่ ให้เพิ่มในตารางที่ 2 ของ §3 · แถว "เวลาที่คนใช้รวม" ใน §6
- [ ] 4. 🤖 tick ข้อ P8-lite ของ Junior ใน `docs/team/sprint-checklists.md` พร้อมบรรทัดวันที่ + PR
- [ ] 5. 🙋 `/work-done` · Claude ถามก่อน merge

## Definition of done

- Junior review test ของ `compute_importance` แล้ว (ตามข้อ checklist)
- เวลาที่ใช้มาจากนาฬิกาจริง จดใน `poc/P8-lite/metrics.md` §4 · ไม่ได้ประมาณ
- สิ่งที่เจอจดใน §3 · ไม่แก้ test ที่ review แล้ว (ถ้าต้องเพิ่มหรือแก้ test ให้เสนอ Jam ทำใน PR ใหม่)

## Decisions

- 2026-11-22 · ทำหลัง demo ตามแผน 13 พ.ย. แต่เริ่มก่อนอัดวิดีโอได้ เพราะไม่แตะโค้ดหรือ staging
- 2026-11-22 · report P8-lite และตัวเลขสำหรับ Self-Assessment เป็นข้อของ Jam ไม่ทำใน branch นี้
- 2026-12-01 · Junior ok แผน 5 ข้อ

## Done today (2026-11-22)

- เปิด branch + worklog + draft PR #175 · เขียนแผน 5 ข้อแล้ว · ยังไม่ได้ทำข้อไหน และ Junior ยังไม่ได้ ok แผน

## Done today (2026-12-01)

- merge origin/main (ไม่มี conflict) · test_stars + test_settings 39 passed
- ข้อ 1: ตาราง AC → test ในแชท · Claude ใช้ ~10:01–10:03 (≈2 นาที) · เจอ 3 จุดใหม่ที่ §3 ยังไม่มี: (ก) ลำดับกฎ 1–2 ก่อนกฎ 5 ไม่มี test (prerequisite ที่ตัดออก / ผู้ใช้แก้เอง ของหัวข้อ ★★★) (ข) prerequisite ที่ออกเฉพาะชุดน้ำหนัก 0 ไม่มี test (ค) code นับน้ำหนัก < 0 เป็นชุดน้ำหนัก 0 แต่ spec ไม่ได้พูดถึง
- ข้อ 2: Junior 10:05–10:14 (9 นาที) · อ่านโค้ด test เอง 4 test (99, 137, 246, 287) ที่เหลืออ่านจากตาราง · ตอบ: (ก)(ข) จดเป็นช่องโหว่ เสนอ Jam เพิ่ม test · (ค) DB ไม่มี check `>= 0` จึงจด · AC-9 เห็นด้วยกับ May
- ข้อ 3: `poc/P8-lite/metrics.md` §3 #4 · §4 แถว Claude + Junior · §5 #6 · §6

## Next step

ข้อ 4: tick ข้อ P8-lite ของ Junior ใน `docs/team/sprint-checklists.md` พร้อมบรรทัด 1 ธ.ค. + PR #175 · แล้ว `/work-done` · ร่างข้อความให้ Jam: เพิ่ม test 3 ตัว (§3 #2 และ #4) + แก้ comment AC-13 ใน PR ใหม่

## Waiting on

ไม่มี

## Notes for next time

- PR #113 merge แล้ว (8 พ.ย.) · review นี้เป็นแบบย้อนหลัง เหมือนที่ May ทำ 11 พ.ย.
- อย่าเริ่มจับเวลาจนกว่า Junior จะบอกเวลาเริ่มเอง (ข้อ 2) · เวลาที่ Claude ทำตารางในข้อ 1 จดเป็นแถวของ Claude แยกจากเวลาของคน
- เลื่อนออกไปเพราะ 23 พ.ย. มีอัดวิดีโอ demo + advisor update · ข้อ checklist นี้มีป้ายว่า "หลัง demo" อยู่แล้ว
