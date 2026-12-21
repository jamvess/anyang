# ข้อสอบเก่าทุกชุดนับเท่ากันในสูตรดาว (ตัดน้ำหนักข้อสอบ)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/stars-no-weight` |
| Checklist item | ไม่มีใน `sprint-checklists.md` · `compute-importance.md` §10 ข้อ 12 (Jam 8 ธ.ค. 2569 · SM-03) |
| Status | in progress · 2026-12-21 |

## Plan

- [x] 1. 🤖 commit งานที่ทำไว้ใน worktree (8 ธ.ค.) → merge `origin/main` → ruff + unit test อีกรอบ
- [ ] 2. 🤖 worklog นี้ → push → draft PR → ใส่เลข PR ใน `compute-importance.md` (ตารางท้ายไฟล์ "PR นี้")
- [ ] 3. 🤖 หมายเหตุใน `poc/P3/README.md`: โค้ด P3 ใช้สูตรมีน้ำหนัก รันซ้ำต้อง checkout commit ก่อน PR นี้
- [x] 4. 🙋 Jam ยืนยันการแก้ไฟล์ร่วม `config/ai.yaml`, `config/learning.yaml`, `specs/system/ai-orchestration.md` (21 ธ.ค. · ok)
- [ ] 5. 🤖 `/code-review` แล้วแก้สิ่งที่เจอ
- [ ] 6. 🙋 `/work-done` → merge

## Definition of done

- สูตรดาว `r = n_in ÷ n_total` ไม่มีน้ำหนัก (`compute-importance.md` §10 ข้อ 12)
- `classify_material/v2` ไม่คืน `other_instructor` · `config/ai.yaml` ใช้ v2
- migration `0019_drop_relevance_weight.sql` อยู่ใน PR
- spec อัปเดตใน PR เดียวกัน · CI ผ่าน · `/code-review` ผ่าน · PR merge แล้ว

## Decisions

- 2026-12-08 · ข้อสอบเก่าทุกชุดนับเท่ากัน · ค่า 0.5 ของ "คนละอาจารย์" เป็นค่า [C] ที่ P3 วัดไม่ได้ (ข้อสอบ 2 ชุดมาจากอาจารย์ชุดเดียวกัน) · Jam
- 2026-12-21 · โค้ด PoC P3 (`poc/P3/run.py`, `score.py`, `test_p3.py`) ไม่แก้ เพราะเป็นบันทึกผลของ PoC ที่จบแล้ว · ใส่หมายเหตุใน README แทน · CI ไม่รัน PoC
- 2026-12-21 · ไม่มี eval ของ `classify_material` · v2 ตัด field ออกอย่างเดียว จึงไม่วัดซ้ำ · เขียนเหตุผลใน PR
- 2026-12-21 · ลำดับ deploy: API ก่อน แล้วค่อย `db push` 0019 (column มี default 1.0 API ใหม่กับ DB เก่าจึงใช้ได้ · กลับกันไม่ได้ API เก่ายังเขียน column นี้)
- 2026-12-21 · ช่วงปิดเทอม (ถึง 18 ม.ค.) · ข้อความแจ้งกลุ่มเรื่องไฟล์ร่วมเก็บไว้ส่งตอนเปิดเทอม

## Next step

push branch `feat/stars-no-weight` แล้วเปิด draft PR (ไม่ใส่ @ ชื่อเพื่อน) · ใส่เลข PR ใน `specs/features/scope/compute-importance.md` แถว "ตัดน้ำหนักข้อสอบ (§10 ข้อ 12)"

## Waiting on

- Junior: `npx supabase db push` migration 0019 ขึ้น staging **หลัง** API ของ PR นี้ deploy แล้ว (หลังเปิดเทอม 18 ม.ค.)
- Junior: รับทราบว่า `test_stars.py` ลบ AC-3, AC-4 (เคสคนละอาจารย์) ที่ review ไว้ใน P8-lite #175 · เปลี่ยนตาม spec §10 ข้อ 12

## Notes for next time

- งานนี้อยู่ใน worktree `../anyang-stars-no-weight` (ไม่ใช่โฟลเดอร์หลัก)
- integration test (migration 0019) ไม่ได้รันในเครื่อง (ไม่มี Docker) · ดูผลจาก CI
