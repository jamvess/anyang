# ปุ่ม "ลองใหม่" ในหน้าความคืบหน้า (ขั้นรวม + รายไฟล์)

| | |
|---|---|
| Owner | May |
| Branch | `feat/ingestion-retry` |
| Checklist item | ไม่มีใน checklist · UC-02 E5 ("ลองใหม่") + api.md "รอตัดสิน" ข้อ 8 (ขั้นรวมล้มไม่มีทางออก) · เจอ 19 พ.ย. (`merge_topics: ProviderRateLimited`) · เสนอเพิ่มเข้า checklist ของ May ตอน `/work-done` |
| Status | in progress · 2026-12-02 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/exam-prep/ingestion-retry.md` (CM-07 · UC-02 E5): หน้าเว็บ S11 (ปุ่มที่ขั้นรวมและแถวไฟล์ที่ล้ม) + API (endpoint ใหม่สำหรับขั้นรวม · ต่อ `/materials/{id}/retry` ที่เป็น stub กับ `IngestionRunner.retry` ที่มีแล้ว) + ข้อที่ต้องแก้ใน `api.md` (shared)
- [x] 2. 🙋 May อ่าน spec + ตอบ open questions (ถามเป็นตัวเลือก)
- [x] 3. 🤖 `/spec-to-tests` ทั้ง `apps/api` และ `apps/web` → test แดง
- [x] 4. 🙋 May review test
- [x] 5. 🤖 `/implement-feature` ฝั่ง API (router ของ Junior · service ของ Jam) + แก้ `api.md`
- [x] 6. 🤖 `/implement-feature` ฝั่งหน้าเว็บ + `pnpm gen:api`
- [x] 7. 🙋 (2 ธ.ค. · **ข้าม** · May: ทำให้ล้มบนเครื่องยาก) ลองในเบราว์เซอร์: prep ของ May ที่ "หาหัวข้อ" ล้ม 19 พ.ย. → กดลองใหม่ → ไปหน้า scope
- [ ] 8. 🙋 ส่งข้อความกลุ่ม: แก้ router ของ Junior, `api.md` (shared), เรียก service ของ Jam

## Definition of done

- หน้า S11: ขั้นรวมที่ล้มและไฟล์ที่ล้มมีปุ่ม "ลองใหม่" · กดแล้วกลับไปหมุนในหน้าเดิม poll ต่อ แล้วไปหน้า scope เองเมื่อเสร็จ
- API: endpoint ลองขั้นรวมใหม่ + `/materials/{id}/retry` ทำงานจริง (ไม่ใช่ stub) บนทางที่มี token
- test จาก acceptance criteria ผ่าน · `api.md` อัปเดต · บอกกลุ่มแล้ว
- ลองเส้นจริงบนเครื่อง May ผ่าน

## Decisions

- 2026-12-02 · ไม่ได้ลองในเบราว์เซอร์: prep ที่ "หาหัวข้อ" ล้มเมื่อ 19 พ.ย. ไม่อยู่แล้ว และทำให้ขั้นรวมล้มบนเครื่องไม่ได้ง่าย · ใช้ test อัตโนมัติแทน (`ProgressRetry.test.tsx` ปุ่มบนหน้าเว็บ · `test_ingestion_retry_api.py` endpoint ขั้นรวม · `test_ingestion_retry_runner.py` 429 → ลองใหม่ → scope พร้อม) · เขียนใน PR

- 2026-12-02 · merge main: `POST /materials/{id}/retry` ใช้ของ Junior (#171 · `material-retry.md`) · ลบ `retry_file` ของ runner และ test รายไฟล์ที่ซ้ำ (AC-11, AC-12 + test API รายไฟล์ 6 ข้อ · May ok) · เก็บ endpoint ขั้นรวมเป็น api.md v1.27 (หลัง v1.26 ของ #185) และปุ่มบนหน้าเว็บ

- 2026-11-19 · May เลือก: ครอบคลุมทั้งขั้นรวมและรายไฟล์ · "ไปต่อโดยไม่มีไฟล์นี้" ไม่ทำ (ต้องใช้ลบไฟล์ CM-10 · S5)
- 2026-11-19 · May เลือก: May ทำ API เองด้วย (แบบ #160) · บอก Junior/Jam ในกลุ่ม
- 2026-11-19 · May เลือก: กดแล้วไม่ถามยืนยัน ขั้นนั้นกลับเป็น ◐ แล้ว poll ต่อในหน้าเดิม
- 2026-11-19 · spec §10 ตัดสินทุกข้อตามข้อเสนอ: ไม่แก้ test เดิม AC-19 (แก้ข้อความใน upload-page.md แทน) · ข้อความตาม §2.1 · ขั้นรวมตอบ 202 ไม่มี body · ลองขั้นรวมใหม่ทำ topics ใหม่เสมอ · กดซ้ำไม่จำกัด

## Next step

ขั้น 8: May ส่งข้อความกลุ่ม (api.md ไฟล์ร่วม) · แล้ว `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- 19 พ.ย. implement: red → green 5 รอบ (runner · router ไฟล์ · router ขั้นรวม · หน้าเว็บ · ปุ่มเป็น component ซ้อนใน render ทำให้ปุ่มถูกสร้างใหม่ทุก render แก้เป็นฟังก์ชันธรรมดา) · API unit 2024 ผ่าน · เว็บ 470 ผ่าน · lint (11 warning เดิม), typecheck, build ผ่าน
- `tests/integration/test_ingestion_db.py::test_SA06_the_job_writes_rows_of_the_preps_tenant_only` ล้มบนเครื่อง May ทั้งก่อนและหลังแก้ (`material_pages: nothing written` · ต้องใช้ Supabase ในเครื่อง) ไม่เกี่ยวกับงานนี้
- `lib/api-schema.ts` สร้างจาก `app.openapi()` ลงไฟล์แล้วใช้ `openapi-typescript` กับไฟล์ (ไม่ต้องเปิด API)

- test ไม่ผ่าน 19 พ.ย. ด้วยเหตุผลที่ถูก: เว็บ 12 ตัวหาปุ่มไม่เจอ · API 22 ตัว (`/materials/{id}/retry` ยังเป็น stub · endpoint ขั้นรวม 404 · ไม่มี `retry_file`/`retry_steps`) · 2 ตัวผ่านอยู่แล้ว (stub ไม่มี token · 404 ของ prep tenant อื่น ซึ่งผ่านเพราะยังไม่มี route · จะผ่านจริงหลังทำ)
- `IngestionRunner.retry` เดิมไม่แตะ: test ที่ review แล้ว (`test_classify_never_stuck.py` AC-34, `test_ingestion_pipeline.py`) await มันแล้วคาดว่า classify เสร็จ · ของใหม่ใช้ `retry_file` ที่ไม่รอ

- `IngestionRunner.retry(material_id)` มีแล้วใน `apps/api/app/services/ingestion.py` · `start(prep_id)` ที่ไม่มีไฟล์รอก็รัน `build_scope` ใหม่ได้ (loop `first`) · ขั้นรวมรันซ้ำได้หัวข้อชุดใหม่แทนชุดเดิม (`ingestion.md` §2.4 ข้อ 6)
- prep ของ May ที่ "หาหัวข้อ" ล้ม 19 พ.ย. (`ingestion_jobs.error` = `merge_topics: ProviderRateLimited`) ใช้ลองเส้นจริงได้
