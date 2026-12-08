# หลัง #120: ผลตรวจ api-staging (ข้อ 10) + ถอด binding เดิม (ข้อ 11) + demo checklist

| | |
|---|---|
| Owner | Junior |
| Branch | `chore/staging-after-120` |
| Checklist item | journey ของ demo บน staging: merge #120 · Storage + migration ขึ้น `anyang-staging` · `ImageStore` ที่อ่านรูปจาก Storage (demo ในเครื่องใช้ `.local/uploads`) · วัด TTFT บน staging (P4-lite) |
| Status | in progress · 2026-12-08 |

## Plan

- [x] 1. 🙋🤖 (8 ธ.ค.) ข้อ 10 ของ #120 ตรวจหลัง deploy (build `e73a7623` · revision `api-staging-00064-dvq` 100% traffic)
  - `GET /health` 200
  - ไม่มี token: `POST /exam-preps` 401 `missing_token` · `GET /exam-preps` 401 · token เสีย: `GET /me/profile` 401 `invalid_token`
  - runtime SA = `api-runtime@anyang-513006.iam.gserviceaccount.com`
  - test account ของ Junior (สร้างด้วย Add user): ingestion ผ่าน (13 หัวข้อ · ชีทเล็ก) → ยืนยัน scope → ห้องติวทักด้วย Gemini + สร้างโจทย์ → พิมพ์คำตอบ 1/6 ตัดสินว่าถูก → stream ทีละส่วน LaTeX ถูก
  - `ai_calls` ของ test account 18 แถว ทั้งหมด `vertex` · `gemini-3.5-flash` · `ok` · `fallback_used` false · 3 ชม.ล่าสุด: `classify_material`, `embed`, `extract_topics_local`, `merge_topics`, `open_session`, `check_answer` อย่างละ 1 · `typed_answer`, `explain_check`, `generate_problem` อย่างละ 4
  - ยังไม่ได้ตรวจ: demo account เปิดหน้า scope อย่างเดียว (สร้างภายในพฤ. 10 ธ.ค.)
- [x] 2. 🤖 (8 ธ.ค. · Junior ok) ข้อ 11 ของ #120: `get-iam-policy` ก่อนถอด: ทั้ง `api-runtime` และ compute SA มี `cloudbuild-deployer` → `roles/iam.serviceAccountUser` · `remove-iam-policy-binding` บน `659706857266-compute@developer.gserviceaccount.com` · ตรวจซ้ำ: compute SA ไม่มี binding เหลือ (etag `BwZiGKi12-M=`) · `api-runtime` ยังมี binding ของ `cloudbuild-deployer` (deploy ครั้งหน้าใช้ได้)
- [x] 3. 🤖 `infra/README.md`: แถว Service account (ถอด binding เดิมแล้ว) · demo checklist ข้อ 5: ห้องติวพิมพ์แค่คำตอบจริง ไม่พิมพ์คำถามระหว่างมีโจทย์ค้าง
- [ ] 4. 🤖 `/work-done` (checklist S5 + PR description) · Junior บอกให้หยุดก่อนเปิด PR

## Definition of done

- ผลข้อ 10 และ 11 ของ #120 อยู่ในที่ที่ทีมหาเจอ (worklog → PR description · sub-bullet ใน `sprint-checklists.md`)
- `infra/README.md` แถว Service account ตรงกับ IAM จริง (ไม่มี binding บน compute SA)
- demo checklist มีกฎบทพูดในห้องติวจนกว่าปัญหา `typed_answer`/give-up จะแก้

## Decisions

- 2026-12-08 · ถอด binding `serviceAccountUser` ของ `cloudbuild-deployer` บน default compute SA (Editor) หลัง deploy ด้วย `api-runtime` ผ่าน · rollback ไป compute SA ต้องให้สิทธิ์ใหม่ก่อน (Junior)
- 2026-12-08 · จนกว่า Jam จะแก้ `typed_answer`/give-up บทพูด demo ในห้องติวพิมพ์แค่คำตอบจริง (Junior)

## Finding ส่งให้ Jam แล้ว (8 ธ.ค.)

ระหว่างมีโจทย์ค้าง ทุกข้อความพิมพ์ผ่าน `typed_answer` ก่อน (`routers/room.py:259` ส่ง `local=True` ทุก env ตาม `demo-room.md` §2 G ข้อ 7) · `give_up` → `photo_check.give_up_events` → `_record_attempt(is_correct=False)` → `room_db_state.record_check` จบโจทย์ + BKT 1 step · "ขอดูวิธีทำเต็มๆ หน่อย" หลังตอบถูก → give-up ของ**โจทย์ใหม่** (prompt `typed_answer/v2` ข้อ 1 ยกตัวอย่าง "ขอดูวิธีทำ") · "อธิบายว่ากฎโลปิตาลใช้ได้ตอนไหนบ้าง" (คำถาม · prompt บอก false) ก็ไปทาง give-up · ไม่มี `tutor_reply` · spec: `demo-room.md` §2 G, §2 K ข้อ 6, 8, §10 ข้อ 4 · `ai-orchestration.md` §2.2 `question_on_topic` (`typed_answer` เป็นตัวชั่วคราวแทน `route_intent`) · เจ้าของ: Jam

## Next step

ข้อ 4: `/work-done` บน branch นี้ (ไม่มีโค้ด · checklist S5 เพิ่ม sub-bullet ผลข้อ 10–11) · Junior บอกก่อนเปิด PR · งานถัดไปหลังจากนี้: `ImageStore` อ่านรูปจาก Supabase Storage บน staging (ต้องมีใน demo ศุกร์ 11 ธ.ค.)

## Waiting on

- Junior: สร้าง demo account + exam prep MTH10101 บน `anyang-staging` ภายในพฤ. 10 ธ.ค. แล้วตรวจว่า demo account เปิดหน้า scope ได้
- Jam: แก้ `typed_answer`/give-up (finding ด้านบน)

## Notes for next time

- `anyang-staging` ปิดรับสมัคร · บัญชีสร้างที่ Dashboard → Add user เท่านั้น
- Cloud Build รายงานสถานะเป็น check `api-staging-deploy (anyang-513006)` บน commit ใน GitHub · ดูได้ด้วย `gh api repos/jamvess/anyang/commits/<sha>/check-runs` ไม่ต้องใช้ gcloud
