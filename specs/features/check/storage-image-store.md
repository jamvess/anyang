# Feature: รูปและ canvas ในห้องติวผ่าน Supabase Storage (staging)

| | |
|---|---|
| Area | checker |
| Requirements | TM-06 (ตอบด้วยรูป), AM-01 (อ่านลายมือ), AM-02 (ยืนยันก่อนตรวจ), TM-21 (ขนาดและชนิดไฟล์จาก config), SA-06 (isolation), AI-07 (ไม่ส่งข้อมูลจริงผ่าน free tier) |
| Owner | Junior |
| Reviewer | Junior (spec + test) · May ดู AC-14 (หน้าเว็บ) |
| Status | approved 2026-12-08 (Junior · spec + test · §10 ข้อ 1 = `422 unsupported_type`) |
| Related system spec | `photo-check-in-room.md` §2.1, §2.4, §9 · `room-answers-db.md` §2.1, §2.2 ข้อ 8 · `room-sessions-db.md` §2.7 · `materials-db.md` §2.2 (signed URL ด้วย JWT ของผู้ใช้) · api.md "ห้องติว" `POST /sessions/{id}/uploads` + "รอตัดสิน v1.7" ข้อ 1–2 · migration `0008` (bucket `materials` + storage policy) · `infra/README.md` |

## 1. Context

ห้องติวบน staging ตรวจคำตอบที่พิมพ์ได้แล้ว แต่ส่งรูปหรือ canvas ยังได้คำตอบ stub เพราะมี 3 อย่างที่ยังไม่มีนอกเครื่อง:

- `POST /sessions/{id}/uploads` คืน URL ปลอมพร้อม `X-Stub` หน้าเว็บจึงไม่ `PUT` รูปจริง
- `get_image_store` คืน `None` นอก `APP_ENV=local` (`photo_check.py`) ทำให้ `send_message` และ `ocr/confirm` ตอบ stub
- ทางรูปและทางยืนยันใช้ `DbRoomState` เฉพาะ `APP_ENV=local` (`room-answers-db.md` §2.1 ข้อ 2–3) นอกเครื่องจึงไม่เห็นโจทย์ค้างใน DB

feature นี้ทำทั้ง 3 อย่างด้วย bucket `materials` ที่มีอยู่แล้ว (`0008`) ให้รูปและ canvas ตรวจได้จริงใน demo ศุกร์ 11 ธ.ค. หน้าเว็บส่งรูปได้อยู่แล้ว (`httpTransport.ts` `PUT` ตรงไปที่ `upload_url` เมื่อไม่มี `X-Stub` · canvas ส่ง PNG ผ่านทางเดียวกัน)

## 2. Behavior

### 2.1 `POST /sessions/{id}/uploads` ของจริง (TM-06, TM-21)

ลำดับเมื่อมี token และ**ไม่ใช่** `APP_ENV=local`:

1. ตรวจ body ตามเดิม **ก่อน** แตะ DB หรือ Storage: `content_type` นอก `UPLOAD_CONTENT_TYPES[kind]` → `422 unsupported_type` · image ที่ `size_bytes` เกิน `guards.max_image_mb` (× 1,048,576) → `422 file_too_large`
2. ตรวจ session แบบ `room-sessions-db.md` §2.7: ไม่เจอหรือ RLS มองไม่เห็น → `404 not_found` · `ended_at` ไม่ว่าง → `409 session_already_ended` · DB ล่ม → `503 db_unavailable`
3. `path` = `{tenant_id}/sessions/{session_id}/{uuid}.{ext}` (`ext` จาก `content_type` ตามเดิม)
4. ขอ signed upload URL จาก Storage ด้วย **JWT ของผู้ใช้** บน bucket `materials` (แบบ `SupabaseMaterialStorage.signed_upload_url` · policy `materials_tenant_insert` ของ `0008` ตัดสินว่าเขียนได้ไหม) · ล้ม → `503 db_unavailable` (แบบ materials · `materials-db.md` §10 ข้อ 3) · รายละเอียดอยู่ใน log
5. ตอบ `{upload_url, path}` **ไม่มี** header `X-Stub`
6. `kind = "audio"` ได้ URL จริงเหมือนกัน (bucket รับ `audio/webm`, `audio/ogg`, `audio/mp4` แล้ว) · `/transcribe` ยังเป็น stub (§9)

ทางอื่นไม่เปลี่ยน: ไม่มี token → stub เดิมพร้อม `X-Stub` · `APP_ENV=local` → image ได้ URL `/dev/uploads/…` ของ API ตามเดิม (`demo-room.md` §2 A)

### 2.2 `SupabaseImageStore.read(path)` (AM-01, TM-21, SA-06)

`ImageStore` ตัวใหม่ใน `app/services/` อ่านด้วย **JWT ของผู้ใช้** (policy `materials_tenant_select` ของ `0008`) ไม่ใช้ service role (CLAUDE.md "Database" · `photo-check-in-room.md` §2.4)

1. router ตรวจ path ก่อนเรียก store ตามเดิม (`_own_upload`: ต้องขึ้นต้นด้วย `{tenant_id}/sessions/{session_id ของ request นี้}/` และชื่อไฟล์ไม่มี `/`, `\`, ไม่ขึ้นต้นด้วย `.`) → ไม่ผ่าน → `404 not_found` ไม่เรียก Storage
2. store ตรวจ path ซ้ำด้วยรูปแบบของ upload (`upload_path_ok` · uuid / `sessions` / uuid / ชื่อไฟล์) → ไม่ผ่าน → `None`
3. อ่าน **metadata ก่อน** (ขนาดและ content type ที่ Storage บันทึก · แบบ `object_info` ของ materials):
   - ไม่มี object → `None` → router ตอบ `404 not_found` (เดิม)
   - content type ไม่อยู่ใน `UPLOAD_CONTENT_TYPES["image"]` → ไม่ download · store ส่งสัญญาณ "ไม่ใช่รูป" → router ตอบ `422 unsupported_type` (code ที่มีอยู่แล้ว · Junior 2026-12-08 · §10 ข้อ 1)
   - ขนาดเกิน `guards.max_image_mb` × 1,048,576 → ไม่ download · store ส่งสัญญาณ "ใหญ่เกิน" → router ตอบ `422 file_too_large` (ข้อความเดียวกับการตรวจขนาดเดิม)
4. ผ่านทั้งหมด → download → `Image(data, mime_type)` โดย `mime_type` จาก metadata · router ยังตรวจ `len(data)` ซ้ำตามเดิม (Storage อาจรายงานขนาดไม่ตรง)
5. Storage ล้มทั้งตอนอ่าน metadata และตอน download → error แยกจาก "ไม่พบ" → router ตอบ `503 db_unavailable` **ก่อนเริ่ม SSE** · ไม่เรียก AI · metadata ที่อ่านไม่ได้ (ไม่มี `size` หรือ `mimetype`) นับเป็น Storage ล้ม ไม่ใช่ 500 (self-review #198 · Junior 2026-12-08)

### 2.3 `get_image_store` (dependency)

| เงื่อนไข | ได้อะไร |
|---|---|
| `APP_ENV=local` | `LocalImageStore` (เดิม) |
| ไม่ใช่ local และมีผู้ใช้ (`get_optional_user_db` ไม่เป็น None) | `SupabaseImageStore` ที่ใช้ client ของ request นั้น |
| ไม่มี token | `None` → stub เดิมของ `send_message` และ `ocr/confirm` |

### 2.4 ทางรูปและทางยืนยันใช้ `DbRoomState` ทุก env (แก้ `room-answers-db.md` §2.1 ข้อ 2–3)

1. **รูป / canvas** (`{image_path}`, มี token, มี `ImageStore`): ตรวจ session (404, 409, 503) แล้ว `photo_events` กับ `DbRoomState` **ไม่ว่า env ไหน** (ตัดเงื่อนไข `APP_ENV=local`)
2. **ยืนยันลายมือ** (`ocr/confirm`, มี token, มี `ImageStore`): ตรวจ session แล้ว `confirm_events` กับ `DbRoomState` ทุก env
3. hint ladder ยังเฉพาะ `APP_ENV=local` (`room-answers-db.md` §2.2 ข้อ 2 ไม่เปลี่ยน): บน staging ตอบผิดครั้งแรก → `reveal` แล้วไปข้อต่อไป (AM-07 · `room-answers-db.md` AC-3) · ถูก → ชมแล้วไปข้อต่อไป · บันทึก `attempts` และ BKT ตามเดิม
4. โจทย์ค้างอ่านจาก DB **ก่อนเริ่ม SSE** แบบเข้มงวด (self-review #198 · Junior 2026-12-08): อ่านไม่ได้ (DB ล่ม) → `503 db_unavailable` ไม่เรียก AI · ไม่ใช่ "ไม่มีโจทย์ให้ตอบ" (`DbRoomState` เดิมเปลี่ยน DB ล่มเป็น `None`) · ข้อความพิมพ์ยังเป็นแบบเดิมของ #131 (follow-up ของ Jam · ไม่อยู่ใน spec นี้)

### 2.5 preview ที่รอยืนยันกับหลาย instance (ชั่วคราวสำหรับ demo)

preview ของ `ocr_preview` ที่รอ `ocr/confirm` อยู่ในหน่วยความจำของ process (`room-answers-db.md` §2.2 ข้อ 8 · `room_db_state.py`) · ถ้า request รูปกับ request ยืนยันไปคนละ instance หรือ instance ถูกแทนที่ระหว่างนั้น (deploy ใหม่ · scale) → `409 no_pending_ocr`

1. **ทางเลือก 1 (Junior 2026-12-08 · ชั่วคราวสำหรับ demo ศุกร์ 11 ธ.ค.):** `api-staging` รันด้วย `--max-instances=1` ทั้งใน `infra/cloudbuild.yaml` และ `infra/deploy-staging.ps1` (ต้องตรงกัน) · `--concurrency=40` เดิมพอสำหรับ demo
2. **ทางเลือก 2 (follow-up หลังศุกร์):** เก็บ preview ใน DB (ตารางใหม่ + migration) เพื่อรองรับหลายผู้ใช้และหลาย instance · เมื่อทำแล้วกลับไปใช้ `--max-instances` มากกว่า 1 ได้ · ผูกกับการ scale ก่อน Alpha
3. demo checklist ใน `infra/README.md`: **ห้าม merge เข้า `main` ตั้งแต่เช้าศุกร์จนจบ demo** เพราะทุก push เข้า `main` ที่แก้ `apps/api/**`, `config/**`, `prompts/**` หรือ `infra/**` deploy ใหม่ และ preview ในหน่วยความจำหาย

### 2.6 หน้าเว็บเมื่อยืนยันแล้วได้ `409 no_pending_ocr` (May)

ตอนนี้ (`ChatRoom.tsx` `confirm` → `play` → `catch`) หน้าเว็บแสดง `sendFailed` ("ส่งไม่สำเร็จ ลองส่งอีกทีนะ") และการ์ดกลับเป็น `pending` · กดยืนยันอีกครั้งได้ 409 ซ้ำไม่จบ · ผู้ใช้ไม่รู้ว่าต้องส่งรูปใหม่ · ข้อเสนอ (AC-14 · ให้ May ตัดสินข้อความและสถานะการ์ด · §10 ข้อ 2):

1. 409 `no_pending_ocr` ตอนยืนยัน → บอกให้ส่งรูปหรือ canvas ใหม่ (ไม่ใช่ `sendFailed`)
2. การ์ดใบนั้นยืนยันซ้ำไม่ได้ (เช่นสถานะเดียวกับ "ถ่ายใหม่")

### 2.7 AI-07 และสิทธิ์

1. รูปของนักเรียนเป็นข้อมูลของผู้ใช้จริง · บน staging `extract_answer` ใช้ tier `vision` → `vertex:gemini-3.5-flash-lite` (`config/ai.yaml` · Vertex ใช้ credit ของ trial แบบเสียเงิน ไม่ใช่ free tier ของ AI Studio) · fallback `mathpix` ยังไม่ได้ตั้ง
2. รันในเครื่องด้วยรูปจริงต้องใช้ Vertex ผ่าน ADC (`gcloud auth application-default login`) ไม่ใช่ `GEMINI_API_KEY` ของ free tier
3. runtime SA `api-runtime` **ไม่ต้องมี role ใหม่** · Storage เรียกผ่าน HTTPS API ของ Supabase ด้วย JWT ของผู้ใช้ ไม่ใช่ GCS · ไม่มี env ใหม่ (`SUPABASE_URL`, `SUPABASE_ANON_KEY` มีแล้ว) · ไม่มี secret ใหม่ · ไม่มี migration และไม่แก้ bucket หรือ policy

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (`/uploads`) | `UploadRequest` `{kind, content_type, file_name, size_bytes}` (เดิม) | `{"kind": "image", "content_type": "image/png", "file_name": "canvas.png", "size_bytes": 48211}` |
| Output (`/uploads`) | `UploadTicket` `{upload_url, path}` · ไม่มี `X-Stub` | `{"upload_url": "https://<ref>.supabase.co/storage/v1/object/upload/sign/materials/<tenant>/sessions/<session>/<uuid>.png?token=…", "path": "<tenant>/sessions/<session>/<uuid>.png"}` |
| Input (store) | `path: str` | `<tenant>/sessions/<session>/<uuid>.png` |
| Output (store) | `Image(data: bytes, mime_type: str)` \| `None` \| "ใหญ่เกิน" \| "ไม่ใช่รูป" \| Storage ล้ม | `Image(b"\x89PNG…", "image/png")` |
| Input/Output (ส่งรูป, ยืนยัน) | เดิมตาม `photo-check-in-room.md` §3 | SSE `ocr_preview` · `verdict` |

## 4. Acceptance criteria

ทุกข้อใน unit test ใช้ fake provider, Storage ปลอม (signed URL, metadata, download ตั้งผลได้ และนับการเรียก) และ repository ในหน่วยความจำ · env ที่ไม่ใช่ local = `APP_ENV=staging` · มี token

**`/uploads`**

- **AC-1 (TM-06)** Given session ของผู้ใช้ที่ยังไม่จบ When `POST /sessions/{id}/uploads` `{kind: "image", content_type: "image/png", size_bytes: 1000}` Then 200 · `path` ตรงรูปแบบ `{tenant_id}/sessions/{session_id}/{uuid}.png` · `upload_url` = URL ที่ Storage ปลอมคืนสำหรับ `path` นั้น · ไม่มี header `X-Stub` · Storage ถูกขอ signed URL 1 ครั้งด้วย `path` เดียวกัน
- **AC-2 (TM-06)** Given เหมือน AC-1 When `kind: "audio"`, `content_type: "audio/webm;codecs=opus"` Then 200 · `path` ลงท้าย `.webm` · ไม่มี `X-Stub`
- **AC-3 (TM-06 · room-sessions-db §2.7)** When session ไม่มี → `404 not_found` · session จบแล้ว → `409 session_already_ended` · DB ล่ม → `503 db_unavailable` · ทั้งสามกรณี Storage ไม่ถูกเรียก
- **AC-4 (TM-06)** Given Storage ปลอมล้มตอนขอ signed URL When `/uploads` Then `503 db_unavailable` · body ไม่มีรายละเอียดของ Storage
- **AC-5 (TM-21)** When `content_type: "image/gif"` → `422 unsupported_type` · Storage และ DB ไม่ถูกเรียก
- **AC-boundary-upload (TM-21)** Given `guards.max_image_mb` = M When image `size_bytes` = M × 1,048,576 − 1 และ = M × 1,048,576 → 200 · = M × 1,048,576 + 1 → `422 file_too_large` และ Storage ไม่ถูกเรียก
- **AC-6 (TM-06)** ไม่มี token → stub เดิม (มี `X-Stub`) · `APP_ENV=local` + image → URL `/dev/uploads/…` ของ API (ไม่มี `X-Stub`) · ทั้งคู่ไม่เรียก Storage

**ส่งรูปและยืนยัน**

- **AC-7 (AM-01, TM-06)** Given โจทย์ค้างใน DB ของ session และ object ใน Storage ปลอม (`image/png`, ขนาดในเกณฑ์) When `POST /sessions/{id}/messages` `{image_path}` ที่เป็นของ session นี้ Then metadata ถูกอ่านแล้ว download 1 ครั้ง · `extract_answer` ได้ `Image(data, "image/png")` · SSE มี `ocr_preview` · `messages` ของ session มีแถว `system` `(ส่งรูปวิธีทำ)` (`DbRoomState` · ไม่ใช่ memory)
- **AC-8 (AM-02, AM-07)** Given AC-7 แล้ว When `ocr/confirm` ด้วยบรรทัดเดิม Then `verdict` มาก่อน `token` · มีแถว `attempts` 1 แถวของโจทย์ค้าง · ตอบผิดครั้งแรก → `reveal` (ไม่มี hint ladder นอก local) แล้ว `problem` ข้อใหม่
- **AC-9 (SA-06)** When `image_path` ของ session อื่น หรือ tenant อื่น หรือมี `..` Then `404 not_found` · Storage ไม่ถูกเรียก · `extract_answer` ไม่ถูกเรียก
- **AC-10 (AM-01)** Given ไม่มี object ที่ path นั้น Then `404 not_found` · download ไม่ถูกเรียก · ไม่เรียก AI
- **AC-11 (TM-21)** Given metadata มี content type `audio/webm` ที่ path ของรูป Then `422 unsupported_type` · download ไม่ถูกเรียก · ไม่เรียก AI
- **AC-boundary-read (TM-21)** Given metadata size = M × 1,048,576 − 1 และ = M × 1,048,576 → download และได้ `ocr_preview` · = M × 1,048,576 + 1 → `422 file_too_large` · download ไม่ถูกเรียก · ไม่เรียก AI
- **AC-12 (TM-06)** Given Storage ล้มตอนอ่าน metadata หรือตอน download Then `503 db_unavailable` ก่อน SSE · ไม่เรียก AI · ไม่มีแถว `messages` ใหม่
- **AC-13 (TM-06)** `get_image_store`: `APP_ENV=local` → `LocalImageStore` · ไม่ใช่ local + มีผู้ใช้ → `SupabaseImageStore` · ไม่มี token → `None` และ `send_message` `{image_path}` ตอบ stub `image_reply` เดิม

- **AC-16 (TM-06 · §2.4 ข้อ 4)** Given มี token นอก local และ session เปิดอยู่ When อ่านโจทย์ค้างจาก DB ไม่ได้ (DB ล่ม) ตอนส่งรูป หรือตอน `ocr/confirm` Then `503 db_unavailable` ก่อน SSE · ไม่เรียก `extract_answer` / `check_answer`
- **AC-12b (§2.2 ข้อ 5)** Given Storage คืนรายการของ object ที่ metadata ไม่มี `size` หรือ `mimetype` Then `StorageUnavailableError` (→ 503) ไม่ใช่ 500

**หน้าเว็บ (May)**

- **AC-14 (AM-02 · May)** Given การ์ดยืนยันลายมือ When กดยืนยันแล้ว API ตอบ `409` `no_pending_ocr` Then แสดงข้อความให้ส่งรูปหรือ canvas ใหม่ (ไม่ใช่ `sendFailed`) · การ์ดใบนั้นกดยืนยันซ้ำไม่ได้ · ข้อความและสถานะการ์ด May ตัดสิน (§10 ข้อ 2)

**infra**

- **AC-15 (§2.5 ข้อ 1)** `infra/cloudbuild.yaml` และ `infra/deploy-staging.ps1` มี `--max-instances=1` ทั้งคู่ (test อ่านไฟล์ · ค่าตรงกัน)

**isolation บน Supabase จริง**

- **AC-tenant (SA-06 · integration)** Given ผู้ใช้ A อัปโหลด object ที่ `{tenant_A}/sessions/{s}/{uuid}.png` ผ่าน signed URL ที่ได้จาก JWT ของ A When ผู้ใช้ B (tenant อื่น) อ่าน path นั้นด้วย `SupabaseImageStore` ที่ใช้ JWT ของ B Then ได้ `None` (RLS ของ `0008` ไม่ให้เห็น) · และ B ขอ signed upload URL ที่ path ใต้ `{tenant_A}/…` ไม่ได้ (Storage ปฏิเสธ)

## 5. Data changes

ไม่มี · ไม่มี migration · ใช้ bucket `materials` และ policy `materials_tenant_select` / `materials_tenant_insert` ของ `0008` ตามเดิม (prefix แรกของ path = `current_tenant_id()`)

## 6. API / SSE changes

| Endpoint / event | Request | Response |
|---|---|---|
| `POST /sessions/{id}/uploads` | เดิม | เดิม `{upload_url, path}` · **มี token นอก local: URL จริงของ Storage ไม่มี `X-Stub`** · error ใหม่ของ endpoint นี้ที่มีอยู่แล้วในระบบ: `404 not_found`, `409 session_already_ended`, `503 db_unavailable` |
| `POST /sessions/{id}/messages` `{image_path}` | เดิม | เดิม · มี token นอก local: ใช้ `ImageStore` จริงและ `DbRoomState` · `503 db_unavailable` ก่อน SSE เมื่อ Storage ล้ม · `422 unsupported_type` เมื่อ object ไม่ใช่รูป (code เดิมของ `/uploads`) |
| `POST /sessions/{id}/ocr/confirm` | เดิม | เดิม · มี token นอก local: `DbRoomState` |

ไม่มี field ใหม่ ไม่มี error code ใหม่ของระบบ (`unsupported_type` มีแล้ว · ใช้เพิ่มกับ `/messages`) · api.md "รอตัดสิน v1.7" ข้อ 1–2 เปลี่ยนเป็น "ตัดสินแล้ว" (§11)

## 7. AI calls

ไม่มี purpose หรือ prompt ใหม่ · ใช้ `extract_answer`, `check_answer`, `explain_check`, `generate_problem` ตามเดิม (`photo-check-in-room.md` §7, `room-answers-db.md` §7) · รูปไปที่ tier `vision` บน Vertex (§2.7 · AI-07)

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `test_storage_uploads_api.py` | unit (FastAPI + Storage ปลอม + repository ในหน่วยความจำ) | AC-1–AC-6, AC-boundary-upload |
| `test_storage_image_store.py` | unit (`SupabaseImageStore` กับ client ปลอม) | AC-10, AC-11, AC-boundary-read, AC-12 (ส่วนของ store), AC-12b |
| `test_storage_photo_room.py` | unit (router + store ปลอม + `DbRoomState` บน repository ในหน่วยความจำ · `APP_ENV=staging`) | AC-7, AC-8, AC-9, AC-12, AC-13, AC-16 |
| `test_infra_max_instances.py` | unit (อ่าน `infra/cloudbuild.yaml`, `infra/deploy-staging.ps1`) | AC-15 |
| `test_storage_image_store_db.py` | integration (Supabase local ใน CI · 2 ผู้ใช้ 2 tenant · bucket ของ `0008`) | AC-tenant |
| (May) test ของ `ChatRoom` | unit (Vitest) | AC-14 |

## 9. Out of scope

- ตาราง preview ใน DB (ทางเลือก 2 ของ §2.5 · follow-up หลัง demo)
- `/transcribe` จริง (ยังเป็น stub · `voice-input.md`)
- ลบรูปเก่าใน Storage และอายุของรูป (§10 ข้อ 4)
- hint ladder นอก local (`room-answers-db.md` §2.2 ข้อ 2)
- งานหน้าเว็บของ AC-14 (May)

## 10. Open questions

1. ~~**content type ใน metadata ไม่ใช่รูป (AC-11)**~~ **ตัดสินแล้ว (Junior 2026-12-08):** `422 unsupported_type` (code ที่มีอยู่แล้วของ `/uploads`) · api.md v1.29 เพิ่ม code นี้ใน error ของ `/messages` `{image_path}`
2. **(May) ข้อความและสถานะการ์ดเมื่อ 409 `no_pending_ocr`:** เสนอข้อความ "รูปนี้หมดเวลายืนยันแล้ว ส่งรูปใหม่อีกครั้งนะ" และการ์ดเป็นสถานะเดียวกับ "ถ่ายใหม่" · May ตัดสิน (หน้าจอและ flow เป็นของ May ตาม `roles.md`)
3. **อายุของ signed upload URL:** ใช้ค่า default ของ Supabase (2 ชั่วโมง · ใช้ได้ครั้งเดียว) แบบเดียวกับ materials · ไม่มี key ใน config · เสนอคงไว้
4. **รูปเก่าและการลบบัญชี:** รูปใน `{tenant}/sessions/…` อยู่ตลอด · `delete-account.md` (UM-10 · #196) ยังไม่พูดถึง Storage · ต้องเช็คว่า API ลบบัญชีลบ object ใต้ prefix ของ tenant ด้วย (Junior · S6)

## 11. Spec changes needed

1. **`room-answers-db.md` §2.1 ข้อ 2–3** (branch นี้): ตัด `APP_ENV=local` ออกจากเงื่อนไขของทางรูปและทางยืนยัน · อ้างถึง spec นี้
2. **`photo-check-in-room.md` §9** (branch นี้): ย้าย "`/uploads` จริง, bucket, storage policy และ `ImageStore` ที่อ่าน Supabase Storage" ออกจาก out of scope · ชี้มาที่ spec นี้ · bucket และ policy มีแล้วใน `0008`
3. **`specs/system/api.md` "รอตัดสิน v1.7" ข้อ 1–2** (ไฟล์กลาง · **ร่างเท่านั้น** · Junior โพสต์กลุ่มก่อนแก้): ข้อ 1 body และ response ของ `/uploads` และข้อ 2 path `{tenant_id}/sessions/{session_id}/{uuid}.{ext}` → "ตัดสินแล้ว (Junior 2026-12-08)" · bucket `materials` ของ `0008` · error ของ `/uploads` เมื่อมี token: `404 not_found`, `409 session_already_ended`, `503 db_unavailable` · bump เวอร์ชัน api.md
4. **`infra/cloudbuild.yaml` + `infra/deploy-staging.ps1`**: `--max-instances=1` (ชั่วคราว · §2.5) · แก้ `infra/` จึงบอกกลุ่มก่อน merge
5. **`infra/README.md`**: แถว Region เป็น `--max-instances=1` และเหตุผล · demo checklist ข้อใหม่: ห้าม merge เข้า `main` ตั้งแต่เช้าศุกร์จนจบ demo
