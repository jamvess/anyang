# P8-lite · ใบเก็บ metrics

ใช้ตอนทำ `compute_importance` ด้วยกันใน S4 (`specs/poc/README.md` P8-lite) · กรอกระหว่างทำ ไม่ใช่ย้อนนึกตอนจบ · ตัวเลขชุดนี้ใช้ใน report P8-lite และ Self-Assessment

Spec: `specs/features/scope/compute-importance.md` (approved 31 ต.ค. · 27 AC) · branch `feat/compute-importance` · PR #113 (เริ่ม 8 พ.ย. 2569 ช่วง solo ของ Jam)

## กติกาก่อนเริ่ม (ไม่งั้นตัวเลขเชื่อไม่ได้)

- **commit ที่ Claude เขียน** ต้องมีบรรทัด `Co-Authored-By: Claude …` ท้ายข้อความ (Claude Code ใส่ให้เอง)
- **ถ้าคนแก้โค้ดเอง** ให้ commit แยก และไม่มีบรรทัดนั้น · ห้ามแก้ไฟล์ที่ Claude เขียนแล้วรวมไปใน commit ของ Claude
- จับเวลาด้วยนาฬิกาจริง (เริ่ม–จบ) ไม่ใช่ประมาณ

## 1. % โค้ดที่ agent เขียน

รันจาก root ของ repo ตอน PR พร้อม merge:

```bash
bash poc/P8-lite/agent_lines.sh origin/main HEAD apps/api/app    # แถวโค้ด
bash poc/P8-lite/agent_lines.sh origin/main HEAD apps/api/tests  # แถว test
```

นับบรรทัดที่เพิ่ม (added) ต่อ commit แล้วแยกตามว่า commit นั้นมีบรรทัด `Co-Authored-By: Claude` ไหม · ไม่นับ merge commit · ไม่นับ spec และ worklog (อยู่นอก `apps/`) · ทดสอบกับ PR #87 ได้ agent 377/377 บรรทัด

| ส่วน | agent | คน | รวม | % agent |
|---|---|---|---|---|
| `apps/api/app` (โค้ด) | 203 | 0 | 203 | 100% |
| `apps/api/tests` (test) | 459 | 0 | 459 | 100% |

นับ 8 พ.ย. หลัง `fix: self-review findings` (ก่อน review ได้ 166 / 419)

## 2. รอบ red → green

นับ 1 รอบ = test ชุดหนึ่งแดง แล้วแก้โค้ดจนเขียว · `/implement-feature` จะรายงานจำนวนรอบ · จดทุกรอบ

| # | test ที่แดง (ชื่อหรือกลุ่ม AC) | แดงเพราะ | เขียวหลังแก้อะไร |
|---|---|---|---|
| 1 | AC-19 `test_SM03_unknown_no_past_exam_method_fails_at_config_load` | `no_past_exam_method: str` รับค่าอะไรก็ได้ | `Literal["page_terciles"]` ใน `StarsConfig` |
| 2 | AC-1 ถึง AC-13b, AC-boundary, AC-config, AC-weight-zero-one (18 test) | ยังไม่มี `app/domain/stars.py` | กฎขั้นที่ 2 (มีข้อสอบเก่า) · 11 test ของโหมดไม่มีข้อสอบเก่ายังแดงตามแผน |
| 3 | AC-zero-weight, AC-14 ถึง AC-18, AC-order + test ที่เพิ่มจาก §2 (11 test) | โหมดไม่มีข้อสอบเก่ายังเป็น `NotImplementedError` | กฎขั้นที่ 3 (page terciles) · เขียวครบ 32 test ในรอบแรก ไม่มีรอบแก้ซ้ำ |

## 3. บั๊กที่จับได้ก่อน merge

ทุกครั้งที่เจอว่าโค้ดผิด **หลัง** คิดว่าเสร็จแล้ว (test ทั้งหมดเคยเขียว) · ไม่นับรอบ red → green ปกติในข้อ 2

| # | บั๊ก | จับได้ด้วย (unit test · CI · `/code-review` · คนอ่าน) | แก้ใน commit |
|---|---|---|---|
| 1 | กฎข้อ 6 ให้เหตุผล `พบเฉพาะในข้อสอบที่ไม่ได้ใช้คิดดาว` เมื่อหัวข้อมีแถวใน `appearances` ของ material ใดก็ได้ที่ไม่ถูกนับ รวม material ที่ไม่อยู่ใน `exams` (ควรนับเฉพาะชุดน้ำหนัก 0) | Claude อ่านทวนตอน refactor (หลัง test เขียวครบ) · ไม่มี test จับ เพราะ spec ไม่ได้พูดถึง material ที่ไม่อยู่ใน `exams` | commit implement (แก้ก่อน commit) |
| 2 | `signal_r` บวกน้ำหนักโดยวนใน `set` ซึ่งลำดับเปลี่ยนทุก process (hash randomization) · ถ้าบวกทีละตัวผลอาจต่างกันที่หลักสุดท้าย ดาวที่อยู่ตรง threshold พอดีจึงอาจไม่เหมือนกันในแต่ละ instance · Python 3.12 `sum()` ชดเชยเศษอยู่แล้วจึงยังไม่เคยเกิดจริง | `/code-review` (high) | `fix: self-review findings` · `math.fsum` วนตามลำดับ `exams` + test ใหม่ `test_SM03_signal_r_does_not_depend_on_exam_order` |
| 3 | `StarsConfig` ไม่มีขอบเขตค่า: `prerequisite_of_three_star_gets: 4` จะไปล้มที่ check `importance between 0 and 3` ตอน ingestion · `three_star_min_r: 0` ให้ ★★★ กับหัวข้อที่ไม่เคยออก | `/code-review` (high) | `fix: self-review findings` · `Field` bounds + test ใหม่ `test_SM03_stars_config_out_of_range_fails_at_load` |

ถ้าเจอว่า **test ผิด** (ไม่ใช่โค้ดผิด) ให้จดแยกด้านล่าง เพราะเป็นตัววัดคุณภาพของ `/spec-to-tests`

| # | test ที่ผิด | ผิดอย่างไร | แก้ spec ด้วยไหม |
|---|---|---|---|
| 1 | `test_SM03_signal_and_stars_from_past_exams` (AC-1 ถึง AC-4) | ไม่ผิด แต่เปราะ: ดาวที่คาดไว้เขียนเป็นเลขตาม AC ซึ่งถือว่า `weight_other_instructor = 0.5` และ `three_star_min_r = 0.6` · ถ้าปรับค่าที่ติด [C] ใน config, test ล้มทั้งที่โค้ดถูก (`/code-review`) | ไม่แก้ test (คน review แล้ว) · ถ้าเปลี่ยนค่า ให้แก้ AC กับ test ไปพร้อมกัน |
| 2 | ช่องโหว่ 2 ข้อ · ไม่มี test ของ spec §10 ข้อ 9 (`appearances` ที่ material ไม่อยู่ใน `exams` ไม่นับ) และข้อ 10 (ผู้ใช้แก้ดาวเองแต่ `current_reason = null` → เหตุผลคง `null`) | ช่องโหว่ ไม่ใช่ test ผิด: กฎสองข้อนี้เพิ่มตอน implement หลัง `/spec-to-tests` จึงไม่มี AC และไม่มี test · ข้อ 9 คือบั๊ก #1 ในตารางบั๊กด้านบน ซึ่งไม่มี test จับ (May review 11 พ.ย.) | ไม่แก้ spec · เสนอ Jam เพิ่ม test 2 ตัวใน PR ใหม่ (ไม่แก้ test เดิม) |
| 3 | `test_SM09_user_three_star_lifts_its_prerequisites` (AC-13) | ไม่ผิด แต่ comment ทำให้เข้าใจผิด: เขียนว่าต้องมีอีกหัวข้อที่ออก "so the exams count" แต่ตาม §2 ขั้นที่ 1 ข้อสอบนับเมื่อ `Σ w_e > 0` ไม่ขึ้นกับว่ามีหัวข้อไหนออก (May review 11 พ.ย.) | ไม่แก้ spec · เสนอ Jam แก้ comment (assert เหมือนเดิม) |
| 4 | ช่องโหว่ 2 ข้อ · (ก) ไม่มี test ที่ล็อกว่ากฎ 1–2 มาก่อนกฎ 5 สำหรับ prerequisite ที่**ตัวมันเอง**ถูกตัดออก (ต้องได้ 0) หรือผู้ใช้แก้ดาวเอง (ต้องคงดาวเดิม) ของหัวข้อ ★★★ · ไม่ใช่กรณีหัวข้อ ★★★ ถูกตัดออก ซึ่ง AC-11 ครอบแล้ว (ข) ไม่มี test ของ prerequisite ของหัวข้อ ★★★ ที่ออกเฉพาะชุดน้ำหนัก 0: กฎ 5 ต้องชนะกฎ 6 (ดาว = `stars.prerequisite_of_three_star_gets` จาก config fixture ตอนนี้ ★★ · เหตุผล `เป็นพื้นฐานของ` ไม่ใช่ `พบเฉพาะ…`) | ช่องโหว่ ไม่ใช่ test ผิด: code ถูกแล้ว (`stars.py` เช็ค `decided` ก่อน `first_parent`) · การสลับสองบรรทัดนี้ตรงๆ AC-8 จับได้ แต่ถ้าแก้ให้กฎ 5 ทำงานกับทุกหัวข้อที่ r = 0 ก่อน `_fixed()` (กฎ 1–2) test ทั้งหมดยังเขียว (Junior review 1 ธ.ค. · ขอบเขตจาก `/code-review`) | ไม่แก้ spec (§2 เขียนลำดับไว้แล้ว) · เสนอ Jam เพิ่ม test 3 ตัวใน PR ใหม่ (ไม่แก้ test เดิม) |

## 4. เวลาที่คนใช้

| ขั้น | ใคร | เริ่ม | จบ | นาที |
|---|---|---|---|---|
| review spec (ทำแล้ว 31 ต.ค. · Jam) | Jam | | | ไม่ได้บันทึก |
| `/spec-to-tests` (รอ Claude) | Claude | 13:47 | 13:50 | 3 |
| review test ด้วยกัน | Jam (8 พ.ย. · Junior, May ดูย้อนหลัง) | 13:52 | 13:56 | 4 |
| `/implement-feature` (รอ Claude + ตอบคำถาม) | Claude | 13:56 | 13:59 | 3 |
| อ่านผล `/code-review` และตัดสินใจ (8 พ.ย.) · ไม่ได้จับเวลาจริง · ใช้ช่วงจาก commit `b9c5d09` ถึง `9cf3fc2` เป็นขอบบน ซึ่งรวมเวลาที่ Claude รัน review และแก้ (Jam ตัดสิน 27 ธ.ค.) | Jam + Claude | 16:12 | 16:19 | ≤ 7 |
| Claude ทำตาราง AC → test ภาษาไทยให้ May (11 พ.ย.) · เวลาเริ่มประมาณจาก commit เริ่ม branch 11:31:53 | Claude | ~11:32 | 11:35 | ~3 |
| review test ย้อนหลัง (11 พ.ย.) · อ่านตารางสรุปของ Claude ไม่ได้อ่านโค้ด test เอง · ตอบ 3 คำถาม = 4 เรื่อง: 2 ช่องโหว่ + 1 comment จดใน §3 · test ของ AC-9 ไม่เช็คดาวของ B ไม่เป็นปัญหา (AC-5 เช็คแล้ว) จึงไม่จด | May | 11:35 | 11:36 | 1 |
| Claude ทำตาราง AC → test ภาษาไทยให้ Junior (1 ธ.ค.) | Claude | 10:01 | 10:03 | 2 |
| review test ย้อนหลัง (1 ธ.ค.) · อ่านโค้ด test เองเฉพาะ 4 test (บรรทัด 99, 137, 246, 287 · AC-5/6, AC-9, AC-boundary, AC-weight-zero-one) ที่เหลืออ่านจากตาราง · ตอบ 3 คำถาม: จด 2 ช่องโหว่ใน §3 #4 · `relevance_weight` ไม่มี check จดใน §5 #6 · AC-9 ไม่เช็คดาวของ B ไม่เป็นปัญหา (เห็นด้วยกับ May) | Junior | 10:05 | 10:14 | 9 |
| รวม | | | | คน ≤ 21 ไม่รวม review spec ซึ่งไม่ได้บันทึกเวลา (Jam ≤ 11 · May 1 · Junior 9) · Claude ~11 ไม่รวมเวลารัน review ซึ่งอยู่ในแถวอ่านผล `/code-review` |

## 5. สิ่งที่ spec ไม่ชัด

ทุกครั้งที่ Claude หรือคนต้องถามเพราะ spec ไม่ได้บอก · ใช้ปรับ `/spec-feature` และเทมเพลตของ spec

| # | คำถาม | เจอตอนไหน (spec-to-tests · implement · review) | ตัดสินว่า | แก้ spec ใน commit |
|---|---|---|---|---|
| 1 | โหมดไม่มีข้อสอบเก่า: หัวข้อที่ผู้ใช้แก้ดาวเองคงดาวไว้แต่ยังนับอันดับ (§2 ขั้นที่ 3 ข้อ 1–3) ไม่มี AC ทดสอบ | spec-to-tests | เพิ่ม `test_SM03_no_past_exam_keeps_user_stars_and_counts_their_rank` (Jam ok) · §2 เขียนไว้แล้ว ไม่ต้องแก้ spec | ไม่แก้ |
| 2 | AC-17: `signal_r` ของหัวข้อที่ตัดออกหารด้วยหน้าของทุกหัวข้อรวมที่ตัดออกไหม (§2 ขั้นที่ 1 "ของทุกหัวข้อ") | spec-to-tests | รวม (9/21 · Jam ok) | ไม่แก้ |
| 3 | `appearances` ที่ material ไม่อยู่ใน `exams` | implement | ไม่นับทั้งเป็นข้อสอบเก่าและชุดน้ำหนัก 0 (Jam ok) | spec §10 ข้อ 9 · `docs: update docs and checklist` |
| 4 | ผู้ใช้แก้ดาวเองแต่ `current_reason = null` | implement | คง `null` (Jam ok) | spec §10 ข้อ 10 · `docs: update docs and checklist` |
| 5 | `StarsConfig` ควรมีขอบเขตค่าไหม (spec ระบุแค่ `no_past_exam_method`) | review | มี: เพิ่ม `Field` bounds ตามเหตุผลเดียวกับ AC-19 | spec §11 · `fix: self-review findings` |
| 6 | น้ำหนักข้อสอบติดลบ: code นับ `weight <= 0` เป็นชุดน้ำหนัก 0 แต่ spec พูดถึงแค่ 0 · `materials.relevance_weight` ใน `0001` ไม่มี check `>= 0` · ตอนนี้ค่ามาจาก `StarsConfig` (`Field(ge=0)`) ทางเดียว จึงยังไม่เกิด | review ย้อนหลัง (Junior 1 ธ.ค.) | ยังไม่ตัดสิน · ถ้าเพิ่มทางให้ผู้ใช้แก้น้ำหนัก ควรเพิ่ม check ใน DB | ไม่แก้ |

## 6. ผล (กรอกตอนจบ)

| Metric | ค่า |
|---|---|
| merge ได้โดย CI เขียว (เกณฑ์ผ่านของ P8-lite) | PR #113 merge 8 พ.ย. 2569 16:34 · CI เขียวครบ 3 ชุด (`api`, `api-integration`, `web`) · merge commit `616a567` · นับบรรทัดซ้ำจาก merge commit 27 ธ.ค. (`agent_lines.sh 616a567^1 616a567^2`) ได้ 203 · 459 เท่าเดิม |
| % โค้ดที่ agent เขียน (`apps/api/app` · `apps/api/tests`) | 100% · 100% (203 · 459 บรรทัด) |
| จำนวนรอบ red → green | 3 (ไม่มีรอบที่ต้องแก้ซ้ำ) · + test 2 ตัวที่เพิ่มหลัง review ถูกเขียนหลังโค้ด (ไม่ใช่ TDD) |
| บั๊กที่จับได้ก่อน merge (แยกตามวิธีที่จับได้) | 3: Claude อ่านทวนตอน refactor 1 · `/code-review` 2 · unit test และ CI 0 (ทุกข้อเป็นกรณีที่ AC ไม่ได้เขียนไว้) |
| test ที่ผิด | 0 ผิด · 1 เปราะ (ดาวที่คาดไว้ผูกกับค่า config · `/code-review` 8 พ.ย.) · จาก May review ย้อนหลัง 11 พ.ย.: 2 ช่องโหว่ (§10 ข้อ 9, 10 ไม่มี test) + 1 comment ทำให้เข้าใจผิด (AC-13) · จาก Junior review ย้อนหลัง 1 ธ.ค.: อีก 2 ช่องโหว่ (ลำดับกฎ 1–2 ก่อนกฎ 5 · กฎ 5 ก่อนกฎ 6) |
| เวลาที่คนใช้รวม (นาที) | ≤ 21 ไม่รวม review spec (ไม่ได้บันทึก) · Jam: review test 4 + อ่านผล review ≤ 7 (ขอบบนจากเวลา commit) · May: review ย้อนหลัง 1 (อ่านสรุปของ Claude ไม่ใช่โค้ด test) · Junior: review ย้อนหลัง 9 (อ่านโค้ด test เอง 4 test ที่เหลืออ่านจากตาราง) |
| จุดที่ spec ไม่ชัด | 6 (§5) · ไม่มีข้อไหนเปลี่ยน behavior ใน §2 |

## 7. หลัง P8-lite: ทุก PR ตั้งแต่ #113 (นับ 27 ธ.ค.)

P8-lite วัดงานเดียว (#113) · หลังจากนั้นทีมใช้ flow เดียวกันกับทุกงาน จึงนับตัวเลขชุดเดียวกันจาก PR ที่ merge แล้วตั้งแต่ #113 ถึง #209 (main `97ddfb6`)

```bash
cd apps/api
uv run python ../../poc/P8-lite/pr_stats.py   # เขียน poc/P8-lite/results/pr-stats.json (รายตัว PR + summary)
uv run pytest ../../poc/P8-lite -q            # test ของตัวนับ
```

| Metric | ค่า | นับอย่างไร |
|---|---|---|
| PR ที่ merge | 90 (Jam 41 · May 25 · Junior 24) · แก้ไฟล์ใน `apps/` 65 · อีก 25 ไม่แตะ `apps/`: ส่วนใหญ่เป็นเอกสารและ spec มีสคริปต์ PoC และ infra ด้วย | commit `Merge pull request #N` บน first-parent ของ `main` ที่ N ≥ 113 |
| บรรทัดใน `apps/` จาก commit ที่มีบรรทัด `Co-Authored-By: Claude` | 58,996 / 58,996 = 100% (โค้ด 21,944 · test 37,052) · ครบทั้ง 65 PR | วิธีเดียวกับ `agent_lines.sh` · ไม่นับ merge commit, lockfile และ `apps/web/lib/api-schema.ts` (generate) |
| % ที่ agent เขียนตามที่สมาชิกประมาณใน PR | เฉลี่ย 98.8 · median 100 · 64 จาก 65 PR ที่แก้ `apps/` ระบุตัวเลข | ตัวเลขแรกหลัง "Implemented with Claude Code" ใน PR template |
| รอบ red → green | 161 รอบใน 61 PR ที่แก้ `apps/` · median 2 ต่อ PR | ตัวเลขแรกหลัง "red → green cycles:" |
| PR ที่แก้โค้ดหรือ test ตามผล self-review | 58 / 65 = 89% (นับเฉพาะ PR ที่แก้ `apps/`) | subject ของ commit มีคำว่า `self-review` และ commit นั้นแก้ไฟล์ที่นับใน `apps/` · ไม่นับ commit ของ worklog |

ข้อควรระวังในการใช้ตัวเลข:

- บรรทัด `Co-Authored-By` บอกว่า commit ทำผ่าน Claude Code ไม่ได้บอกว่าใครพิมพ์ · ถ้าสมาชิกแก้ไฟล์เองแล้วให้ Claude commit รวมไป บรรทัดนั้นนับเป็น agent (กติกาด้านบนให้แยก commit แต่ไม่ได้ตรวจย้อนหลัง) · 100% จึงเป็นขอบบน · ค่าที่สมาชิกประมาณเอง (98.8) ใกล้กัน
- รอบ red → green แต่ละคนนับต่างกัน (บางคนนับรอบที่เกิดจาก self-review ด้วย) · เป็นเลขที่แต่ละคนรายงานเอง ไม่ใช้เทียบระหว่าง PR
- 58 / 65 นับ PR ไม่ใช่นับบั๊ก · สิ่งที่แก้มีทั้งบั๊ก, test และ comment ไม่ได้แยกประเภท · อีก 7 PR อาจไม่มี finding หรือไม่ได้รัน `/code-review` · ไม่ได้ตรวจแยก
- ร่างเล่ม 4.1 ใช้ 94% (นับ 30 พ.ย. จาก 131 PR ที่ระบุตัวเลข รวม PR ก่อน #113) · คนละช่วงกับตัวเลขชุดนี้
