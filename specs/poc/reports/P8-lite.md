# PoC P8-lite · SDD/TDD ด้วย Claude Code · report

| | |
|---|---|
| Owner | ทั้งทีม (Jam ทำงานจริง 8 พ.ย. ช่วง solo · May review test ย้อนหลัง 11 พ.ย. · Junior 1 ธ.ค. · Jam สรุป 27 ธ.ค.) |
| Sprint | S4 (ทำ 8 พ.ย. · ตัวเลขหลัง PoC นับ 27 ธ.ค.) |
| Date | 27 ธ.ค. 2569 |
| Code | งานที่ใช้วัด: PR #113 (`compute_importance` · spec `specs/features/scope/compute-importance.md`) · ใบเก็บ metrics: `poc/P8-lite/metrics.md` · คำสั่งรันซ้ำ (อ่านอย่างเดียว · ต้องมี `gh` ที่ login แล้ว): `bash poc/P8-lite/agent_lines.sh 616a567^1 616a567^2 apps/api/app` (PR #113) และ `cd apps/api && uv run python ../../poc/P8-lite/pr_stats.py` (ทุก PR ตั้งแต่ #113) · ผล: `poc/P8-lite/results/pr-stats.json` |

## 1. คำถาม

pipeline spec → test → code ใช้ได้จริงไหม

## 2. วิธีทดสอบ

- **Data:** งานจริง 1 งาน คือ `compute_importance` (ดาวความสำคัญของหัวข้อ · SM-03, SM-09 · spec 27 AC ที่ approve 31 ต.ค.) · หลัง PoC นับตัวเลขชุดเดียวกันจาก PR ที่ merge แล้วทั้งหมดตั้งแต่ #113 ถึง #209 = 90 PR (main `97ddfb6`)
- **ขั้นตอน:** `/spec-feature` (ร่างไว้แล้ว แค่ review) → `/spec-to-tests` → คน review test → `/implement-feature` → `/code-review` → CI → merge · จด metrics ระหว่างทำใน `metrics.md` · % ที่ agent เขียน = บรรทัดที่เพิ่มใน commit ที่มี `Co-Authored-By: Claude` หารด้วยบรรทัดที่เพิ่มทั้งหมด (`agent_lines.sh`)
- **สิ่งที่ไม่ได้ทดสอบ:** ไม่มีกลุ่มเทียบ (ไม่ได้ให้คนเขียนงานเดียวกันเองแล้วเทียบเวลาหรือจำนวนบั๊ก) · งานที่ใช้วัดเป็น pure function ใน `domain/` ซึ่งเขียน test ง่ายที่สุด · review test ของ May และ Junior ทำย้อนหลังหลัง merge ไม่ใช่ก่อน implement · เวลาที่ Jam review spec ไม่ได้บันทึก จึงไม่อยู่ในยอดเวลาคน · เวลาที่ Jam อ่านผล `/code-review` ไม่ได้จับจริง ใช้ขอบบนจากเวลา commit · trailer `Co-Authored-By` บอกว่า commit ทำผ่าน Claude Code ไม่ได้บอกว่าใครพิมพ์

## 3. ผล

| Metric | เกณฑ์ผ่าน | ผล | PASS / FAIL |
|---|---|---|---|
| merge ได้โดย CI เขียว | merge ได้ | PR #113 merge 8 พ.ย. · `api`, `api-integration`, `web` เขียวครบ | **PASS** |
| เก็บ metrics ครบ | ครบ 4 ข้อของ spec | มีค่าครบทั้ง 4 ข้อ: % agent · รอบ red → green · บั๊กก่อน merge · เวลาคน (ขาดเวลา review spec · ด้านล่าง) | **PASS** |

**PR #113 (P8-lite)**

| Metric | ผล |
|---|---|
| % โค้ดที่ agent เขียน | `apps/api/app` 203/203 = 100% · `apps/api/tests` 459/459 = 100% |
| รอบ red → green | 3 · ไม่มีรอบที่ต้องแก้ซ้ำ |
| บั๊กที่จับได้หลัง test เขียวครบ | 3: Claude อ่านทวนตอน refactor 1 · `/code-review` 2 · test และ CI 0 · ทั้ง 3 ข้อเป็นกรณีที่ AC ไม่ได้เขียนไว้ |
| test ที่ผิด | 0 · เปราะ 1 (ค่าที่คาดไว้ผูกกับค่า config) · review ย้อนหลังเจอช่องโหว่ 4 ข้อ (May 2 · Junior 2) และ comment ที่ทำให้เข้าใจผิด 1 |
| เวลาที่คนใช้ (ไม่รวม review spec) | ≤ 21 นาที: Jam review test 4 + อ่านผล `/code-review` ≤ 7 · May 1 · Junior 9 · Claude ~11 นาที |
| จุดที่ spec ไม่ชัด | 6 · ไม่มีข้อไหนเปลี่ยน behavior ที่ spec กำหนด |

**ทุก PR ตั้งแต่ #113 (90 PR · 8 พ.ย.–27 ธ.ค.)**

| Metric | ผล |
|---|---|
| PR ที่แก้ไฟล์ใน `apps/` | 65 (อีก 25 ไม่แตะ `apps/`: ส่วนใหญ่เป็นเอกสารและ spec มีสคริปต์ PoC และ infra ด้วย) |
| บรรทัดใน `apps/` จาก commit ที่ทำผ่าน Claude Code | 58,996 / 58,996 = 100% (โค้ด 21,944 · test 37,052) |
| % ที่สมาชิกประมาณใน PR | เฉลี่ย 98.8 · median 100 (64 จาก 65 PR ที่แก้ `apps/`) |
| รอบ red → green | 161 รอบใน 61 PR ที่แก้ `apps/` · median 2 ต่อ PR |
| PR ที่แก้โค้ดหรือ test ตามผล self-review | 58 / 65 (89%) ของ PR ที่แก้ `apps/` |

## 4. การตัดสินใจ

**ผ่าน** · ทีมใช้ flow spec → test → code ต่อกับทุกงานที่แก้โค้ด ซึ่งทำจริงแล้วหลัง #113 (65 PR ที่แก้ `apps/` · 61 PR ในนั้นรายงานรอบ red → green)

- โค้ดและ test เกือบทั้งหมดเขียนโดย agent ส่วนที่คนทำคือกำหนด requirement, ตัดสินจุดที่ spec ไม่ชัด, review test และตัดสินผลของ `/code-review` · หลัง spec approve แล้ว #113 ใช้เวลาคน ≤ 21 นาที ทั้งหมดเป็นการ review และตัดสินใจ
- test จาก AC ไม่จับบั๊กที่อยู่นอก AC: บั๊ก 3 ข้อของ #113 จับได้ด้วยการอ่านทวนและ `/code-review` ไม่ใช่ test · หลัง PoC `/code-review` ยังเจอสิ่งที่ต้องแก้ในโค้ดหรือ test ใน 58 จาก 65 PR ที่แก้ `apps/` · self-review ก่อน merge (`/work-done`) จึงเป็นขั้นที่ขาดไม่ได้
- กฎที่เพิ่มตอน implement (spec §10 ข้อ 9, 10 ของ #113) ไม่มี AC จึงไม่มี test · May เจอช่องโหว่ 2 ข้อนี้ตอน review ย้อนหลัง · Junior เจออีก 2 ข้อเรื่องลำดับของกฎ ซึ่ง spec เขียนไว้แต่ไม่มี test

## 5. สิ่งที่ต้องแก้ใน spec / config

- [x] `specs/poc/README.md` §P8-lite: เพิ่มบรรทัด "ผล" (PR นี้)
- [ ] เสนอ (ยังไม่แก้ · ทีมตัดสิน): ใน `/implement-feature` เมื่อต้องเพิ่มกฎที่ spec ไม่ได้เขียน ให้เพิ่ม AC ใน spec และ test ใหม่ก่อน merge
- ไม่มีค่าใน `config/learning.yaml` หรือ `config/ai.yaml` ที่ต้องเปลี่ยน

## 6. ความเสี่ยงที่เหลือ

- **% ที่ agent เขียนเป็นขอบบน:** ถ้าสมาชิกแก้ไฟล์เองแล้วให้ Claude commit รวมไป บรรทัดนั้นนับเป็น agent · ค่าที่สมาชิกประมาณเอง (98.8%) ใกล้กัน · ร่างเล่ม 4.1 ใช้ 94% (นับ 30 พ.ย. จาก 131 PR ที่ระบุตัวเลข รวม PR ก่อน #113) ซึ่งคนละช่วง
- **รอบ red → green นับไม่เหมือนกัน** (บางคนนับรอบจาก self-review ด้วย) · เป็นเลขที่แต่ละคนรายงานเอง ไม่ใช้เทียบระหว่าง PR
- **test ช่องโหว่ของ #113 ยังไม่ได้เพิ่ม** (May 2 ข้อ · Junior 2 ข้อ · `metrics.md` §3) · กฎข้อ 6 (ข้อสอบน้ำหนัก 0) ถูกเอาออกใน #199 ช่องโหว่ข้อ (ข) ของ Junior จึงไม่ต้องทำแล้ว · ที่เหลือต้องตรวจกับ `domain/stars.py` ปัจจุบันก่อนเพิ่ม
- **วัดงานเดียว ไม่มีกลุ่มเทียบ** · ตัวเลขบอกว่า pipeline ใช้ได้จริงกับทีมนี้ ไม่ได้บอกว่าเร็วหรือมีบั๊กน้อยกว่าการเขียนเอง

ข้อความสำหรับ Self-Assessment (สไลด์ 38 · เล่ม 4.1 · Q&A): `poc/P8-lite/self-assessment.md`
