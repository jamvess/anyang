# ข้อสอบเก่าทุกชุดนับเท่ากันในสูตรดาว (ตัดน้ำหนักข้อสอบ)

| | |
|---|---|
| Owner | Jam |
| Branch | `feat/stars-no-weight` · PR #199 (draft) |
| Checklist item | ไม่มีใน `sprint-checklists.md` · `compute-importance.md` §10 ข้อ 12 (Jam 8 ธ.ค. 2569 · SM-03) |
| Status | in progress · 2026-12-21 |

## Plan

- [x] 1. 🤖 commit งานที่ทำไว้ใน worktree (8 ธ.ค.) → merge `origin/main` → ruff + unit test อีกรอบ
- [x] 2. 🤖 worklog นี้ → push → draft PR → ใส่เลข PR ใน `compute-importance.md` (ตารางท้ายไฟล์ "PR นี้")
- [x] 3. 🤖 หมายเหตุใน `poc/P3/README.md`: โค้ด P3 ใช้สูตรมีน้ำหนัก รันซ้ำต้อง checkout commit ก่อน PR นี้
- [x] 4. 🙋 Jam ยืนยันการแก้ไฟล์ร่วม `config/ai.yaml`, `config/learning.yaml`, `specs/system/ai-orchestration.md` (21 ธ.ค. · ok)
- [x] 5. 🤖 `/code-review` แล้วแก้สิ่งที่เจอ (21 ธ.ค. · 3 finding เรื่อง deploy · แยก migration 0019 ออกไป PR ถัดไป)
- [ ] 6. 🙋 `/work-done` → merge
- [ ] 7. 🤖 (PR ถัดไป · หลัง API ของ #199 deploy บน staging) branch `chore/drop-relevance-weight`: เอา `0019_drop_relevance_weight.sql` กลับมาจาก `git show 8d472ff:supabase/migrations/0019_drop_relevance_weight.sql` (เปลี่ยนเลขถ้าชน) · ลบบรรทัด `relevance_weight` ใน `data-model.md` · แก้ข้อความ "PR ถัดไป" ใน `compute-importance.md`, `ingestion.md`, `ai-orchestration.md`

## Definition of done

- สูตรดาว `r = n_in ÷ n_total` ไม่มีน้ำหนัก (`compute-importance.md` §10 ข้อ 12)
- `classify_material/v2` ไม่คืน `other_instructor` · `config/ai.yaml` ใช้ v2
- code ไม่อ่านและไม่เขียน `materials.relevance_weight` · column ยังอยู่ (ลบใน PR ถัดไป)
- spec อัปเดตใน PR เดียวกัน · CI ผ่าน · `/code-review` ผ่าน · PR merge แล้ว

## Decisions

- 2026-12-08 · ข้อสอบเก่าทุกชุดนับเท่ากัน · ค่า 0.5 ของ "คนละอาจารย์" เป็นค่า [C] ที่ P3 วัดไม่ได้ (ข้อสอบ 2 ชุดมาจากอาจารย์ชุดเดียวกัน) · Jam
- 2026-12-21 · โค้ด PoC P3 (`poc/P3/run.py`, `score.py`, `test_p3.py`) ไม่แก้ เพราะเป็นบันทึกผลของ PoC ที่จบแล้ว · ใส่หมายเหตุใน README แทน · CI ไม่รัน PoC
- 2026-12-21 · ไม่มี eval ของ `classify_material` · v2 ตัด field ออกอย่างเดียว จึงไม่วัดซ้ำ · เขียนเหตุผลใน PR
- 2026-12-21 · ช่วงปิดเทอม (ถึง 18 ม.ค.) · ข้อความแจ้งกลุ่มเรื่องไฟล์ร่วมเก็บไว้ส่งตอนเปิดเทอม
- 2026-12-21 · แยก migration 0019 ออกจาก #199 (expand/contract · Jam) · `/code-review` เจอว่าถ้าลบ column พร้อม PR นี้ rollback API กลับเวอร์ชันก่อน #199 ไม่ได้ (โค้ดเก่าอ่าน `relevance_weight`) และถ้า `db push` ก่อน deploy ทุกไฟล์จะล้มตอน classify · #199 ไม่อ่านไม่เขียน column (default 1.0) จึงใช้ได้กับ DB ทั้งก่อนและหลัง 0019 · ลบ column ใน PR ถัดไป (ขั้น 7)
- 2026-12-21 · prep เก่าที่มีข้อสอบน้ำหนัก 0.5 ยังเก็บดาวแบบเก่า และจะคำนวณใหม่ตอนแก้ scope ครั้งถัดไป · ให้ Junior เช็กจำนวนบน staging ก่อน (Waiting on) · ถ้าเป็น 0 ไม่ต้องทำอะไร

## Next step

Jam พิมพ์ `/work-done` เพื่อปิด #199 (ช่วงปิดเทอม CODEOWNERS ปิดอยู่ ไม่มีเมลขอ review) · หลัง merge และ API deploy บน staging แล้ว ทำขั้น 7

## Waiting on

- Junior: deploy API ของ #199 ขึ้น staging (ถ้าไม่ deploy อัตโนมัติ) · หลังเปิดเทอม 18 ม.ค.
- Junior: SQL อ่านอย่างเดียวบน staging `select count(*) from materials where relevance_weight <> 1` · ถ้าไม่ใช่ 0 แปลว่ามี prep ที่ดาวจะเปลี่ยนตอนแก้ scope ครั้งถัดไป ให้ทีมตัดสินว่าจะคำนวณใหม่หรือไม่
- Junior: `npx supabase db push` migration 0019 (PR ของขั้น 7) **หลัง** API ของ #199 deploy แล้ว
- Junior: รับทราบว่า `test_stars.py` ลบ AC-3, AC-4 (เคสคนละอาจารย์) ที่ review ไว้ใน P8-lite #175 · เปลี่ยนตาม spec §10 ข้อ 12

## Notes for next time

- งานนี้อยู่ใน worktree `../anyang-stars-no-weight` (ไม่ใช่โฟลเดอร์หลัก)
- integration test ไม่ได้รันในเครื่อง (ไม่มี Docker) · ดูผลจาก CI
