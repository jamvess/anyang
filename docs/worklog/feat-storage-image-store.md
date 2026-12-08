# รูปและ canvas ในห้องติวผ่าน Supabase Storage (staging)

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/storage-image-store` |
| Checklist item | journey ของ demo บน staging: merge #120 · Storage + migration ขึ้น `anyang-staging` · `ImageStore` ที่อ่านรูปจาก Storage (demo ในเครื่องใช้ `.local/uploads`) · วัด TTFT บน staging (P4-lite) |
| Status | in progress · 2026-12-08 |

## Plan

- [x] 1. 🤖 `docs/team/sprint-checklists.md`: model ของ `embed` ตรวจแล้ว (`gemini-embedding-2` · ok) · commit แรก
- [x] 2. 🤖 สำรวจ + เสนอ spec (Junior อนุมัติข้อ 1–6 + ทางเลือก 1 ของ preview · 2026-12-08)
- [x] 3. 🤖 `/spec-feature` → `specs/features/check/storage-image-store.md` · แก้ `room-answers-db.md` §2.1 ข้อ 2–3 · `photo-check-in-room.md` §9 · demo checklist: ห้าม merge ตั้งแต่เช้าศุกร์
- [x] 4. 🙋 Junior โพสต์กลุ่ม (infra + api.md · 8 ธ.ค.) → 🤖 api.md v1.29: "รอตัดสิน v1.7" ข้อ 1–2 ตัดสินแล้ว + error ของ `/uploads` และ `/messages` `{image_path}`
- [x] 5. 🤖 `/spec-to-tests` (8 ธ.ค. · `bb356aa` · 22 แดง ด้วยเหตุที่ถูก + 2 ไฟล์ import ไม่ได้เพราะยังไม่มี `app.services.storage_image_store` · 5 ผ่านเพราะคุมพฤติกรรมเดิม) → 🙋 Junior review แล้ว ok (8 ธ.ค.) · §10 ข้อ 1 = `422 unsupported_type` → แก้ spec + 2 test ตามที่ Junior สั่ง
- [ ] 6. 🤖 `/implement-feature` (8 ธ.ค. · test ใหม่ 41 ข้อเขียว · 4 รอบ red→green · ค้าง: test เก่าที่ review แล้ว 8 ข้อขัดกับ §2.4 รอ Junior ตัดสิน): `/uploads` จริง · `SupabaseImageStore` · `get_image_store` · `DbRoomState` ทุก env · `--max-instances=1` (`cloudbuild.yaml` + `deploy-staging.ps1`) · แถว Region ใน `infra/README.md`
- [ ] 7. 🙋 ทดสอบบน staging หลัง merge ด้วย test account: ส่งรูป 1 ข้อ + canvas 1 ข้อ → `ocr_preview` → ยืนยัน → `verdict` · มีแถว `attempts` · object อยู่ใต้ `{tenant}/sessions/…`
- [ ] 8. 🤖 `/work-done` · 🙋 ถาม Junior ก่อน merge (ต้องก่อนเช้าศุกร์ 11 ธ.ค.)

## Definition of done

- มี token นอก local: `/uploads` คืน signed URL จริงของ Storage ไม่มี `X-Stub` · รูปและ canvas → `ocr_preview` → ยืนยัน → `verdict` บน staging
- `SupabaseImageStore` อ่านด้วย JWT ของผู้ใช้ · ตรวจ path ของ session · ตรวจขนาดและชนิดจาก metadata ก่อน download · Storage ล้ม → 503 ก่อน SSE
- ทางรูปและทางยืนยันใช้ `DbRoomState` ทุก env · `attempts` บันทึก
- `--max-instances=1` ใน `cloudbuild.yaml` และ `deploy-staging.ps1` (ชั่วคราวสำหรับ demo)
- test ของ AC-1–AC-13, AC-15, AC-boundary-*, AC-tenant ผ่าน · ไม่มี migration · ไม่มี env หรือ secret ใหม่

## Decisions

- 2026-12-08 · ใช้ bucket `materials` ของ `0008` (รับรูปและเสียงอยู่แล้ว · policy ตาม prefix ของ tenant) · อ่านและขอ signed URL ด้วย JWT ของผู้ใช้ ไม่ใช้ service role · `api-runtime` ไม่ต้องมี role ใหม่ (Junior)
- 2026-12-08 · preview ที่รอยืนยันอยู่ในหน่วยความจำ → `--max-instances=1` ชั่วคราวสำหรับ demo ศุกร์ · เก็บ preview ใน DB เป็น follow-up หลังศุกร์ ผูกกับการ scale หลายผู้ใช้ (Junior)
- 2026-12-08 · ห้าม merge เข้า `main` ตั้งแต่เช้าศุกร์จนจบ demo (Junior)
- 2026-12-08 · api.md เป็นไฟล์กลาง: ร่างก่อน Junior โพสต์กลุ่มแล้วจึงแก้ (Junior)
- 2026-12-08 · หน้าเว็บเมื่อ `409 no_pending_ocr` (AC-14) เป็นของ May · Junior บอก May แล้ว
- 2026-12-08 · object ที่ path รูปแต่ไม่ใช่รูป → `422 unsupported_type` (code เดิม · spec §10 ข้อ 1 · Junior)

## Next step

รอ Junior ตัดสิน test เก่าที่ขัดกับ §2.4 (มี token → รูป/ยืนยัน/`/uploads` ไป DB): `test_rate_limit.py` 5 ข้อ (Jam+Junior) · `test_photo_check_in_room.py` SA06 (Jam) · `test_room_self_review.py` TM13 (Junior) · `test_room_media_api_contract.py` uploads 409 (Jam) · แล้วรัน suite เต็ม + integration (CI) → `/work-check`

## Waiting on

- Junior: ตัดสินการแก้ test เก่า 4 ไฟล์ (ดู Next step)
- May: AC-14 (ข้อความและสถานะการ์ดเมื่อ `409 no_pending_ocr` · §10 ข้อ 2)

## Notes for next time

- รูปจริงในเครื่องต้องใช้ Vertex ผ่าน ADC ไม่ใช่ `GEMINI_API_KEY` ของ free tier (AI-07)
- `room.py` มี `_own_upload` ตรวจ path ของ session อยู่แล้ว · `material_storage.py` มี pattern ของ signed URL และ `object_info`
