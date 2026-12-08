# api-staging: ตรวจ token ทุก endpoint + runtime SA แยก + Gemini จริงบน Vertex

| | |
|---|---|
| Owner | Junior |
| Branch | `chore/staging-live-auth` |
| Checklist item | เตรียม staging สำหรับ demo รวม |
| Status | in progress · 2026-12-08 |

## Plan

- [x] 1. 🙋 (11 พ.ย. · Dashboard: Healthy, migration ล่าสุด topic_sources) เช็คว่า `anyang-staging` เป็น `ACTIVE_HEALTHY` (`npx supabase projects list`) แล้วส่ง `SUPABASE_URL` + anon key (`sb_publishable_...`) ของ `anyang-staging` ให้ Claude · ค่านี้ไม่ใช่ secret (หน้าเว็บใช้อยู่แล้ว · `api-auth.md` §10 ข้อ 4)
- [x] 2. 🤖 `infra/env/api-staging.yaml`: `AUTH_REQUIRED: "true"`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `AI_PROVIDER: live`, `GOOGLE_CLOUD_PROJECT: anyang-513006`, `GOOGLE_CLOUD_LOCATION: global`
- [x] 3. 🤖 `infra/cloudbuild.yaml` + `infra/deploy-staging.ps1` (ตรงกัน): `--service-account=api-runtime@anyang-513006.iam.gserviceaccount.com` + `--set-secrets=SUPABASE_SERVICE_ROLE_KEY=supabase-service-role:latest`
- [x] 4. 🙋 สร้าง secret `supabase-service-role` ใน Secret Manager (พิมพ์ค่าเองผ่าน stdin · Claude ไม่เห็นค่า)
- [x] 5. 🤖 (หลัง Junior ok คำสั่ง) สร้าง SA `api-runtime` · `roles/aiplatform.user` ระดับ project · `roles/secretmanager.secretAccessor` เฉพาะ secret `supabase-service-role` · `cloudbuild-deployer` ได้ `roles/iam.serviceAccountUser` บน `api-runtime` (ถอดจาก default compute SA)
- [x] 6. 🤖 `infra/README.md`: อัปเดตหัวข้อ Backend (auth เปิด, runtime SA, secret, live) + "Monday demo checklist"
- [x] 7. 🤖 (8 ธ.ค.) worklog + `infra/README.md` ตามลำดับใหม่ · demo เป็นศุกร์ 11 ธ.ค. · demo account ดู scope อย่างเดียว · checklist ก่อนวัน demo: demo account + exam prep MTH10101 พร้อมภายในพฤ. 10 ธ.ค., อ่านรูปจาก Storage, ดู Supabase Active วันก่อน demo
- [x] 8. 🙋 (8 ธ.ค.) ก่อน push Junior รัน SQL นับแถวใน `anyang-staging`: migration ล่าสุด `0004` · `planner_decisions` 0 · `ingestion_jobs` 0 · `materials` 0 · `exam_preps` 0 · ไม่มี test account · โพสต์กลุ่มแล้ว · Junior link → dry-run 14 ไฟล์ → Junior ok → push `0005`–`0018` ไม่มี error → `migration list` ตรงกันครบ `0001`–`0018` → Junior unlink
- [ ] 9. 🤖 `/work-done` (CI) → 🙋 บอกกลุ่ม (แก้ `infra/`) → Junior ok → merge #120 → deploy
- [ ] 10. 🤖 ตรวจหลัง deploy: `/health` 200 · route ใดๆ ไม่มี token → 401 `missing_token` · token ของ **test account ของ Junior** → ข้อความ tutor stream จาก Gemini · มีแถวใน `ai_calls` · runtime SA = `api-runtime` · demo account เปิดหน้า scope อย่างเดียว
- [ ] 11. 🙋 ถอด binding เดิมของ default compute SA (Claude โชว์คำสั่ง · Junior รันเอง) · อัปเดตแถว Service account ใน `infra/README.md`

## Definition of done

- `api-staging` รันด้วย `api-runtime` (ไม่ใช่ default compute SA ที่เป็น Editor)
- ทุก endpoint นอก allowlist ตอบ 401 เมื่อไม่มี token · `AUTH_REQUIRED: "true"` ใน `infra/env/api-staging.yaml`
- `AI_PROVIDER=live` ผ่าน Vertex · service role key มาจาก Secret Manager ไม่อยู่ในไฟล์ใน repo
- `infra/README.md` มี demo checklist ศุกร์ 11 ธ.ค. (Supabase ACTIVE, เปิด demo link ก่อน demo ให้ Cloud Run อุ่น, ทดสอบห้องติวด้วย test account ของ Junior, demo account ดู scope อย่างเดียว)
- `anyang-staging` มี migration `0001`–`0018` ตรงกับ `main`

## Decisions

- 2026-11-11 · เป้าหมายคือ advisor update วันจันทร์ (ไม่ใช่ demo ศุกร์ 13 พ.ย.) · user journey เดียวบน staging: login → สร้าง exam prep → upload sheet → topics → ห้องติว AI จริง → บันทึกและกลับมาต่อได้ · ให้ใช้ได้ภายในเย็นวันอาทิตย์ · ส่วนไหนยังไม่พร้อมต้องล้มอย่างนุ่มนวล (stub มีป้ายชัด) ไม่ใช่พัง
- 2026-11-11 · runtime SA แยก `api-runtime` · env ที่ไม่ใช่ secret อยู่ใน `infra/env/api-staging.yaml` · secret อยู่ใน Secret Manager
- 2026-11-11 · merge PR นี้พร้อม PR login ของ May (ทางเลือก 1) · Claude ไม่ merge เอง ต้องถาม Junior ทุกครั้ง
- 2026-11-11 · ลำดับงานของ Junior สำหรับวันจันทร์ (Junior ส่งกลุ่มแล้ว): 1) login + #120 2) exam prep API 3) บันทึก messages + resume 4) upload + Storage 5) ingestion (Jam เป็นเจ้าของ · Junior ช่วยเขียน DB) · ไม่ทันให้ตัดจากล่างขึ้นบน
- 2026-11-11 · Monday demo checklist มี 3 ข้อไปก่อน · เพิ่มการซ้อม journey เต็มวันเสาร์ 15 พ.ย. เมื่อชิ้นอื่นพร้อม
- 2026-12-08 · demo คือศุกร์ 11 ธ.ค. (S5) · push migration `0005`–`0018` ขึ้น `anyang-staging` (มี `0004` อยู่แล้ว) **ก่อน** merge #120 เพื่อให้ API เจอทุกตารางทันทีที่ auth เปิด · ก่อน push Junior นับแถวด้วย SQL แบบอ่านอย่างเดียวและโพสต์กลุ่ม · Claude หยุดโชว์ dry-run ก่อน push ทุกครั้ง
- 2026-12-08 · demo account ใช้ดูหน้า scope เท่านั้น · ทดสอบห้องติวและ stream ด้วย test account ของ Junior (`+test`) เท่านั้น (Junior)
- 2026-12-08 · อ่านรูปจาก Storage บน staging (canvas/รูปคำตอบ) ต้องมีใน demo ศุกร์ · เป็นงานถัดไปทันทีหลัง #120 (Junior)

## Done today (2026-11-11)

- ข้อ 1–6 เสร็จ: `infra/env/api-staging.yaml` (auth true, Supabase, live Vertex) · `cloudbuild.yaml` + `deploy-staging.ps1` (`--service-account=api-runtime@…`, `--set-secrets=SUPABASE_SERVICE_ROLE_KEY=supabase-service-role:latest`) · secret `supabase-service-role` (Junior · Console) · SA `api-runtime` + 3 binding (Junior รันใน PowerShell · Claude เช็คแล้วว่า project role มีแค่ `aiplatform.user`) · `infra/README.md` + Monday demo checklist

## Next step

ข้อ 9: `/work-done` → CI → บอกกลุ่ม (แก้ `infra/`) → **ถาม Junior ก่อน merge #120** · ก่อนข้อ 10 Junior สร้าง test account บน `anyang-staging` เอง · ข้อ 10 คำสั่งตรวจ: `curl -s -o /dev/null -w "%{http_code}" -X POST <api>/exam-preps` ได้ 401 · login test account ของ Junior บน https://anyang-amber.vercel.app แล้วส่งข้อความ ต้องได้ Gemini stream · `gcloud run services describe api-staging --region=asia-southeast1 --format="value(spec.template.spec.serviceAccountName)"` = `api-runtime@…` · มีแถวใหม่ใน `ai_calls` · ข้อ 11: `gcloud iam service-accounts remove-iam-policy-binding 659706857266-compute@developer.gserviceaccount.com --project=anyang-513006 --member="serviceAccount:cloudbuild-deployer@anyang-513006.iam.gserviceaccount.com" --role="roles/iam.serviceAccountUser"` (Junior ok แล้ว) · **งานถัดไปทันทีหลัง #120:** `ImageStore` ที่อ่านรูปจาก Supabase Storage บน staging (canvas/รูปคำตอบ · ตอนนี้ `get_image_store` คืน `None` นอก local → ตรวจรูปเป็น stub) · ต้องมีใน demo ศุกร์ 11 ธ.ค.

## Waiting on

- ~~May: หน้า login ที่ส่ง `Authorization: Bearer` ทุก fetch/SSE (`api-auth.md` §10 ข้อ 1) · ถ้า merge #120 ก่อน ห้องติวบน Vercel จะได้ 401~~ · merge แล้วใน #138 (16 พ.ย.) · ไม่ต้องรอแล้ว (8 ธ.ค.)
- Junior: สร้าง demo account ใน `anyang-staging` (ใช้ในข้อ 8 และ Monday checklist)

## Notes for next time

- ⚠️ ถ้ามี PR อื่นแก้ `infra/**` แล้ว merge เข้า `main` ก่อน #120 ไม่กระทบ (flag ใหม่อยู่ใน branch นี้เท่านั้น)
- Junior ให้ Claude โชว์คำสั่ง gcloud ทีละข้อ แล้วรันเองใน PowerShell พร้อม paste ผล · บอก role + resource ก่อนทุกคำสั่ง
- secret `supabase-service-role` เป็น key แบบใหม่ `sb_secret_` (ไม่ใช่ JWT `service_role` แบบเดิม) · supabase-py 2.32 สร้าง client ได้ · หลักฐานว่าเขียนได้: test RLS isolation บน staging ผ่านด้วย `SUPABASE_SERVICE_ROLE_KEY=sb_secret_…` ซึ่งใช้ client service role สร้าง user, tenant และแถว (Junior 11 พ.ย.) · ยังต้องยืนยันในข้อ 8 ว่ามีแถวใน `ai_calls` ถ้าไม่มี ให้ดู log `ai_calls insert failed`

- `anyang-staging` บน free tier ถูก pause ได้ · ถ้า JWKS ไม่ตอบ token จะตรวจไม่ได้ (ได้ `503 auth_unavailable`)
