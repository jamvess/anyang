# เตรียม demo ศุกร์ 11 ธ.ค. (หลัง #198)

| | |
|---|---|
| Owner | Junior |
| Branch | `chore/demo-prep-friday` |
| Checklist item | journey ของ demo บน staging: merge #120 · Storage + migration ขึ้น `anyang-staging` · `ImageStore` ที่อ่านรูปจาก Storage (demo ในเครื่องใช้ `.local/uploads`) · วัด TTFT บน staging (P4-lite) |
| Status | in progress · 2026-12-09 |

## Plan

- [ ] 1. 🙋🤖 ขั้น 7: ทดสอบรูป + canvas บน staging ด้วย test account (ถ้ายังไม่ได้ทำ) แล้วตรวจด้วย SQL อ่านอย่างเดียว: แถวใหม่ใน `attempts`, object ใต้ `{tenant_id}/sessions/{session_id}/…` ใน bucket `materials`, แถว `extract_answer` ใน `ai_calls` (`vertex`)
- [ ] 2. 🙋 (ไม่บังคับ) ถ่ายรูปลายมือจริงจากมือถือ ส่งในห้องติวบน staging → `ocr_preview` → ยืนยัน → `verdict`
- [ ] 3. 🤖 เพิ่ม `self_rating` ใน `GET /scope` ให้ May (หน้า scope อ่านดาวที่เคยให้กลับมา · ดู checklist 2 ธ.ค. PR #187) · ต้อง `/spec-feature` ก่อน และ `specs/system/api.md` เป็นไฟล์ shared: ถาม + แจ้งกลุ่มก่อนแก้
- [ ] 4. 🙋 demo account + exam prep MTH10101 พร้อมภายในพฤ. 10 ธ.ค. (demo account ดู scope อย่างเดียว · ตาม demo checklist ใน `infra/README.md`)

## Definition of done

- ขั้น 7 ผ่านบน staging (รูป + canvas → `verdict` + แถวใน `attempts` + object ใน Storage)
- demo account + MTH10101 พร้อมก่อนศุกร์
- `self_rating` ใน `GET /scope` merge แล้ว หรือบอก May ชัดเจนว่าเลื่อนหลัง demo

## Decisions

- 2026-12-08 · #198 merge แล้ว (`1fb4b62`) · deploy ผ่าน: revision `api-staging-00066-dfp`, max instances 1, SA `api-runtime`, `/health` 200
- 2026-12-08 · ไม่มีการ link Supabase ในเครื่อง (`supabase/.temp/project-ref` ไม่มี)
- 2026-12-08 · Junior ทดสอบ canvas บน staging ผ่าน: `ocr_preview` ถูก · ยืนยัน → `verdict` + คำอธิบาย stream (เหลือตรวจ SQL ของขั้น 7)
- 2026-12-09 · ลำดับวันนี้ (Junior): (a) SQL ขั้น 7 → (b) แผนวัด TTFT + ต้นทุน P4-lite บน staging → (c) รูปจากมือถือ (ไม่บังคับ) → (d) audit checklist ของ Junior (ยังไม่แก้ไฟล์) → (e) `self_rating` ใน `GET /scope` · demo account + MTH10101 ทำพฤ. 10 ธ.ค.

## Next step

ถาม Junior ว่าทดสอบรูป + canvas บน staging แล้วหรือยัง: ถ้าแล้ว ให้ SQL อ่านอย่างเดียวสำหรับ `attempts`, `ai_calls` และ `storage.objects` · ถ้ายัง ให้ขั้นตอนทดสอบด้วย test account (ไม่ใช่ demo account)

## Waiting on

- May: AC-14 (เว็บจัดการ `409 no_pending_ocr`)
- Jam: typed message อ่านโจทย์ค้างแบบ strict (follow-up จาก #198)

## Notes for next time

- **ห้าม merge เข้า `main` ตั้งแต่เช้าศุกร์ 11 ธ.ค. จนจบ demo** (ทุก push deploy ใหม่และทำ preview ในหน่วยความจำหาย)
- บน staging ตอบผิดได้เฉลยทันที (`reveal` · AM-07) เพราะ hint ladder มีแค่ในเครื่อง
- หลัง demo: เก็บ OCR preview ใน DB แล้วกลับเป็น `--max-instances=2`
- เช็คว่า Supabase `anyang-staging` ยัง Active วันก่อน demo
- ยังเหลือ: วัด TTFT บน staging (P4-lite)
