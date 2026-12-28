# Data model (v1.11)

SQL จริงอยู่ที่ `supabase/migrations/` เริ่มจาก `0001_init.sql` (ทดสอบรันบน PostgreSQL + pgvector แล้ว และทดสอบ RLS ว่า user A มองไม่เห็นข้อมูลของ user B) แล้วแก้ต่อด้วย migration ใหม่ทีละไฟล์ ไม่แก้ไฟล์เดิม ไฟล์นี้อธิบายภาพรวมและเหตุผล

| Migration | เปลี่ยนอะไร |
|---|---|
| `0002_messages_attachment_name.sql` | เพิ่ม `messages.attachment_name` (api.md v1.3 · 2026-10-21) |
| `0003_topic_sources.sql` | ตารางใหม่ `topic_sources` (ช่วงหน้าของหัวข้อ) + `past_exam_questions.map_note` · ผลจาก P3 ข้อ 1 และ 3 (2026-11-01) |
| `0005_ingestion_jobs_prep.sql` | `ingestion_jobs.exam_prep_id` (ไม่ null · เติมจาก `materials` ของแถวเดิม) + `material_id` null ได้: แถวของขั้นรวม `topics`, `stars` ทำต่อ prep ไม่ใช่ต่อไฟล์ (`specs/features/scope/ingestion.md` §5 · api.md รอตัดสิน ข้อ 1 · Jam ช่วง solo 2026-11-13 · ขึ้น anyang-dev แล้ว (14–15 พ.ย.)) |
| `0006_problems_ended.sql` | `problems.ended_at` (null = โจทย์ยังไม่จบ · คำตอบผิดที่ได้ใบ้มีแถว `attempts` แต่โจทย์ยังไม่จบ) + `problems.working_steps` (ขั้นที่ถูกของคำตอบที่ยังไม่จบ · `continue`) + index โจทย์ที่ยังไม่จบ (`specs/features/tutor/room-answers-db.md` §5 · Jam ช่วง solo 2026-11-14 · ขึ้น anyang-dev แล้ว (14–15 พ.ย.)) |
| `0007_topic_progress_d_max.sql` | `topic_progress.d_max` (ระดับยากสูงสุดที่ตอบถูกเอง 0–3 · `mastery_eff` ของ learning-model §4 ใช้) (`specs/features/planner/topic-progress-db.md` §5 · Jam ช่วง solo 2026-11-14 · ขึ้น anyang-dev แล้ว (14–15 พ.ย.)) |
| `0008_materials_storage.sql` | `materials.content_type` (ชนิดที่ API ตรวจแล้ว · null ในแถวเก่า) + `materials.uploaded_at` (null = ขอ URL แล้วยังไม่แจ้ง `/uploaded`) · bucket private `materials` (`file_size_limit` = `guards.max_material_mb` · ชนิดไฟล์ = ของ materials + ห้องติว) · storage policy `select`/`insert`/`delete` ของ `authenticated` เฉพาะโฟลเดอร์แรก = `current_tenant_id()` · ไม่มี `update` และไม่มีของ `anon` (`specs/features/exam-prep/materials-db.md` §2.2, §5 · Junior 2026-11-17 · ขึ้น anyang-dev แล้ว (17 พ.ย.)) |
| `0009_materials_path_guard.sql` | trigger `materials_path_guard` บน `materials` (เฉพาะ role `authenticated`): insert ต้องมี `storage_path` = `{tenant_id}/{exam_prep_id}/{id}` · update เปลี่ยน `storage_path`, `tenant_id`, `exam_prep_id` ไม่ได้ · เติม `uploaded_at = created_at` ให้แถวเก่าที่ `status <> 'uploaded'` (`specs/features/exam-prep/materials-db.md` §2.2 ข้อ 7, 9 · Junior 2026-11-17 · ขึ้น anyang-dev แล้ว (17 พ.ย.)) |
| `0010_planner_decisions_owner.sql` | `planner_decisions.user_id` + `exam_prep_id` (ไม่ null · ตารางว่าง) · policy `tenant_rows` (select) → `owner_read` + `owner_insert` (tenant + `auth.uid()` · ไม่มี update/delete) · trigger `planner_decisions_guard` (`authenticated`: session ต้องเป็นของ tenant, user และ prep เดียวกัน · #148) · trigger `tutor_sessions_topic_guard` (`authenticated`: `current_topic_id` ใหม่ต้องเป็นหัวข้อของ prep ของ session) · index `planner_decisions (exam_prep_id, user_id, created_at desc)`, `(session_id)`, `problems (topic_id, created_at)` (`specs/features/planner/planner-db.md` · Junior 2026-11-30) |
| `0011_planner_guards_insert.sql` | trigger `tutor_sessions_topic_guard` ตรวจตอน insert และ update ของ `current_topic_id` หรือ `exam_prep_id` (เดิมตรวจแค่ update ของ `current_topic_id` · insert ตรงผ่าน PostgREST ข้ามได้) · `planner_decisions.mode` check ค่าของ `Mode` (self-review #183 · Junior 2026-11-30) |
| `0012_topic_progress_self_rating.sql` | `topic_progress.self_rating` (smallint 1–5 · check ใน SQL ตรงกับ `self_rating.max_stars`) + `self_rated_at` (check: ทั้งคู่ null หรือไม่ null ทั้งคู่) + `self_checked_at` (ตอบโจทย์เช็คของดาวสูงถูกครบ · ให้ดาวใหม่ล้าง) · ไม่แตะ `mastery`, `level`, `d_max` · RLS `owner_rows` เดิม (`specs/features/planner/self-rating-stars.md` §5 · Junior 2026-12-01) |
| `0013_scope_edit_chat.sql` | ตาราง `scope_messages` (ประวัติแชทของ S13 · `user_id` · RLS เจ้าของเท่านั้น `owner_read` + `owner_insert` ไม่มี update/delete · guard `exam_prep_id` ต้องเป็น prep ของผู้เรียก · #148) + ฟังก์ชัน `apply_scope_edit` (`security invoker` · เขียน `topics`, `topic_skills`, `scope_changes` ใน transaction เดียว · ตรวจว่า prep เป็นของผู้เรียกและทุกแถวอยู่ใน prep นั้น เพราะ 3 ตารางนี้เป็น `tenant_rows`) · `scope-edit-chat.md` · `0012` อยู่ใน #185 |
| `0014_scope_versions_db_clock.sql` | trigger `scope_versions_confirmed_at`: `confirmed_at` = `now()` ของ DB ตอน version เป็น `confirmed` (ไม่ใช้นาฬิกาของ API) และห้ามแก้ภายหลัง · เทียบกับ `scope_changes.created_at` ด้วยนาฬิกาเดียวกัน |
| `0015_topic_progress_db_clock.sql` | trigger `topic_progress_db_clock` (เฉพาะ role `authenticated`): `self_rated_at`, `self_checked_at`, `last_seen_at` = `now()` ของ DB (`last_seen_at` ขยับเฉพาะเมื่อ `attempts_n` เปลี่ยน) · การเขียนของ practice ส่ง `self_rated_at` ที่อ่านมา ถ้ามีการให้ดาวหลังอ่าน → ปฏิเสธ ห้องอ่านใหม่แล้วคิด BKT จากดาวใหม่ (`self-rating-stars.md` §2.2 · PM-08 · Junior 2026-12-01 · ขึ้น anyang-dev แล้ว) |
| `0016_topic_progress_conflict_code.sql` | การปฏิเสธของ `0015` ใช้ `PT409` (HTTP 409 · PostgREST ไม่ retry) แทน `40001` ที่ PostgREST retry วนจน client timeout · ฟังก์ชันเหมือน `0015` ยกเว้น error code (`self-rating-stars.md` §2.2 · ขึ้น anyang-dev แล้ว 2026-12-02) |
| `0017_scope_edit_conflict.sql` | `apply_scope_edit` signature ใหม่ (+ `p_expected jsonb default null`) · lock `exam_preps` `for update` · สถานะหัวข้อ/skill ไม่ตรงกับที่อ่านมา → `PT409` ไม่เขียนอะไร · insert เฉพาะหัวข้อ `is_new` (add_topic) เสมอ · `scope_messages.seq` (identity) + trigger `scope_messages_db_clock` (`created_at` = `now()` ของ DB เมื่อผู้เรียกเป็น `authenticated`) · `scope-edit-chat.md` §2.4, §2.5a (review ของ #188) |
| `0018_scope_changes_seq.sql` | `scope_changes.seq` (identity) + index `(exam_prep_id, created_at, seq)` · `apply_scope_edit` (signature ของ `0017`) insert แถวตามลำดับของ `p_changes` · `GET /scope/changes` เรียง `(created_at, seq)`: แถวของข้อความเดียวได้ `now()` เท่ากัน แถวของผู้ใช้จึงอยู่ก่อนแถว `system` ที่เกิดจากมัน (`scope-edit-chat.md` §2.8 · AC-41 · self-review #188 ข้อ 3) |
| `0019_buddy_events_insert.sql` | `buddy_events` เลิกเป็น `tenant_rows` (select) → `owner_select` + `owner_insert`: แถวของ session ที่ `tutor_sessions.user_id = auth.uid()` เท่านั้น · insert ตรวจว่า `topic_id` อยู่ใน tenant และ `message_id` อยู่ใน session เดียวกัน (FK ไม่ดู RLS · #148) · ไม่มี update/delete (log) · index `(session_id)` · ห้องบันทึกฉากของ buddy ด้วย JWT (`specs/features/tutor/buddy-room.md` §5 · TM-05) · Junior `db push` หลัง merge · ลบ `materials.relevance_weight` เลื่อนเป็น `0020` |
| `0004_tutor_sessions_scope_nullable.sql` | `tutor_sessions.scope_version_id` เป็น null ได้: session ที่เริ่มก่อนยืนยัน scope (`room-sessions-db.md` · Junior 2026-11-11 · ขึ้น anyang-dev และ anyang-staging แล้ว) · FK เดิมยังอยู่ |

## กฎทั่วไป

- ทุกตารางมี `tenant_id` และเปิด RLS (SA-06)
- ตารางที่เป็นข้อมูลส่วนตัว (profiles, exam_preps, tutor_sessions, attempts, topic_progress, ...) ต้องผ่านทั้ง `tenant_id = current_tenant_id()` และ `user_id = auth.uid()`
- `tenant_id` อยู่ใน JWT เป็น custom claim ใส่โดย `custom_access_token_hook` ต้องเปิด hook นี้ใน Supabase (Authentication → Hooks)
- สมัครสมาชิกแล้ว trigger `handle_new_user` สร้าง personal tenant + membership + profile ให้อัตโนมัติ
- งานเบื้องหลัง (ingestion) ใช้ service role ซึ่งข้าม RLS จึงต้องใส่ `tenant_id` เองทุกครั้ง
- **`planner_decisions` เป็น log ส่วนตัว** (`0010` · Junior 2026-11-30): `inputs` มี mastery ของผู้ใช้ จึงเป็นแบบ owner (select + insert · tenant + `user_id = auth.uid()`) ไม่ใช่ log ของ tenant · เขียนแล้วไม่แก้ (ไม่มี update/delete policy) · ห้องติวเขียนด้วย JWT ผู้ใช้ ไม่ใช้ service role · `previous_mode` ของ planner = `mode` ของแถวล่าสุดของ prep · `tutor_sessions.mode` เป็นข้อมูลอย่างเดียว ไม่ใช้ตัดสิน (`planner-db.md`)
- ค่า threshold ไม่อยู่ใน DB ทั้งหมดอยู่ใน `config/learning.yaml`
- Storage path: `{tenant_id}/{exam_prep_id}/{material_id}` (uuid ล้วน ไม่มีนามสกุล) ใน bucket `materials` และตั้ง storage policy ให้อ่านได้เฉพาะ prefix ของ tenant ตัวเอง (`0008`) · ผู้ใช้ตั้ง `materials.storage_path` เองไม่ได้ (trigger ของ `0009`)
- `tutor_sessions.scope_version_id` เป็น null ได้ (`0004` · Junior 2026-11-11): null = **session ที่เริ่มก่อนยืนยัน scope** (ทางของ demo ระหว่างที่ ingestion และ `scope/confirm` ยังไม่จริง · `specs/features/tutor/room-sessions-db.md`) · **กฎของ planner (Jam):** เมื่อ ingestion + confirm จริงแล้ว session ใหม่ต้องผูก `exam_preps.active_scope_version_id` เสมอ ถ้า prep มี scope ที่ยืนยันแล้ว และ planner ต้องรับมือ session เก่าที่เป็น null (เช่น ไม่เลือกหัวข้อจาก scope ให้ session นั้น หรือผูก version ที่ active ตอนเปิด session ครั้งถัดไป)
- **RLS ของ `messages` กรองแค่ tenant** (`tenant_rows` ไม่ดู `user_id` · ต่างจาก `tutor_sessions` ที่เป็น `owner_rows`): พอสำหรับ tenant ส่วนตัวที่มี user เดียว · API อ่านข้อความผ่าน session ที่ RLS ของ `tutor_sessions` เห็นแล้วเท่านั้น (`room-sessions-db.md`) · **เมื่อมี tenant แบบกลุ่ม:** user ในกลุ่มเดียวกันจะอ่านข้อความของกันได้ถ้า query `messages` ตรง ต้องเปลี่ยน policy ให้ตรวจผ่าน `tutor_sessions.user_id = auth.uid()` (migration ใหม่) ก่อนเปิดกลุ่ม
- `messages.attachment_name` คือชื่อไฟล์เดิมที่ user เห็น (เช่น "วิธีทำ.jpg") · ค่ามาจาก user จึงใช้แสดงผลอย่างเดียว **ห้ามใช้ประกอบ path ใน Storage** · `attachment_path` ตั้งชื่อด้วย uuid เสมอ · ความยาวสูงสุดคือ `config/ai.yaml` → `guards.max_attachment_name_chars` (นับเป็น grapheme cluster) ตรวจที่ API ไม่มี `CHECK` ใน SQL · ชื่อที่ยาวเกินให้ **ตัดให้สั้น ไม่ปฏิเสธ**: ตัดเป็น grapheme cluster (สระและวรรณยุกต์ไทยต้องติดกับพยัญชนะ ไม่ตัดตาม code point) และเก็บนามสกุลไฟล์ไว้ (2026-10-21 · ข้อความใน api.md จะตามมาพร้อม PR ของ api.md ข้อ 5 · guard จริงทำพร้อม endpoint uploads ใน S3)
- `tutor_profiles`, `buddy_profiles` (มีตั้งแต่ `0001` · v1.11 เริ่มเขียนจาก API · `platform/persona-profile-db.md` §2.2, §2.4): บันทึกครั้งหนึ่งเพิ่มหนึ่งแถว `version` + 1 ไม่แก้แถวเก่า · แถวที่ใช้ = `version` สูงสุด เท่ากันเอา `created_at` ล่าสุด · `buddy_profiles.params` = `{}` กับ `enabled = false` หมายถึงผู้ใช้เลือกไม่เอาเพื่อนติว (ไม่มีแถว = ยังไม่ได้เลือก)
- `messages.intent` (มีตั้งแต่ `0001` · v1.10 เริ่มเขียน · `tutor/intent-router.md` §2.5): intent ของข้อความ `user` จาก router: `distress`, `emotion`, `off_topic`, `off_scope` (ถามเรื่องนอก scope · `tutor/off-scope-question.md`) หรือ null · ไม่มี check constraint · ไม่ส่งออก API · ข้อความ distress ใน session ทำให้ buddy เงียบทั้ง session · ไม่มี migration

## ERD

ครบทุกตาราง (28 ตารางใน `public`) และทุก foreign key ใน `0001_init.sql`–`0005_ingestion_jobs_prep.sql` แบ่งเป็น 3 รูปตามกลุ่ม (`0004` เปลี่ยนแค่ให้ `tutor_sessions.scope_version_id` เป็น null ได้ · เส้น `|o--o{` ในรูป 3 ถูกอยู่แล้ว · `0005` เพิ่ม `ingestion_jobs.exam_prep_id` ในรูป 2)

วิธีอ่าน:

- `users` ในรูปคือ `auth.users` ของ Supabase (ไม่ได้อยู่ใน `public`)
- **ไม่ได้ลากเส้น `tenant_id`** · ทุกตารางยกเว้น `tenants` มี `tenant_id → tenants(id) on delete cascade` (27 ตาราง) รูป 1 ลากให้ดูแค่ `org_units` กับ `memberships` และรูป 2–3 ไม่ได้ใส่ `tenant_id` ใน column
- ข้อความบนเส้นคือชื่อ FK column ฝั่งลูก
- `||` = มี 1 แถวเสมอ · `|o` = มี 0 หรือ 1 แถว (FK เป็น null ได้) · `o{` = 0 แถวขึ้นไป · `o|` ฝั่งลูก = ไม่เกิน 1 แถว
- ตารางที่มี column แค่ `id` เป็นตารางจากรูปอื่น ใส่ไว้ให้เห็นว่าเส้นเชื่อมไปไหน
- แสดงเฉพาะ PK, FK และ column สำคัญ ส่วน column ทั้งหมดดูใน SQL

### รูป 1 · Tenancy + User

```mermaid
erDiagram
  tenants ||--o{ org_units : "tenant_id"
  tenants ||--o{ memberships : "tenant_id"
  org_units |o--o{ org_units : "parent_id"
  org_units |o--o{ memberships : "org_unit_id"
  users ||--o{ memberships : "user_id"
  users ||--o| profiles : "user_id"
  users ||--o{ tutor_profiles : "user_id"
  users ||--o{ buddy_profiles : "user_id"

  tenants {
    uuid id PK
    text type "personal | organization"
    text plan
    int quota_tokens_day
    text status "active | suspended"
  }
  org_units {
    uuid id PK
    uuid tenant_id FK
    uuid parent_id FK "null = root"
    text name
  }
  memberships {
    uuid user_id PK, FK
    uuid tenant_id PK, FK
    uuid org_unit_id FK
    text role "owner | student | teacher | admin"
  }
  users {
    uuid id PK "auth.users"
  }
  profiles {
    uuid user_id PK, FK
    text nickname
    text education_level
    text explain_language
  }
  tutor_profiles {
    uuid id PK
    uuid user_id FK
    jsonb params "enum-only persona"
    int version
  }
  buddy_profiles {
    uuid id PK
    uuid user_id FK
    bool enabled
    jsonb params
    int version
  }
```

### รูป 2 · Content + Scope

```mermaid
erDiagram
  users ||--o{ exam_preps : "user_id"
  exam_preps ||--o{ materials : "exam_prep_id"
  exam_preps ||--o{ topics : "exam_prep_id"
  exam_preps ||--o{ scope_versions : "exam_prep_id"
  exam_preps ||--o{ scope_changes : "exam_prep_id"
  exam_preps ||--o{ scope_messages : "exam_prep_id"
  scope_versions |o--o{ exam_preps : "active_scope_version_id"
  materials ||--o{ material_pages : "material_id"
  materials ||--o{ chunks : "material_id"
  materials |o--o{ ingestion_jobs : "material_id"
  exam_preps ||--o{ ingestion_jobs : "exam_prep_id"
  materials ||--o{ past_exam_questions : "material_id"
  topics ||--o{ topic_skills : "topic_id"
  topics ||--o{ topic_chunks : "topic_id"
  chunks ||--o{ topic_chunks : "chunk_id"
  topics |o--o{ past_exam_questions : "topic_id"
  topic_skills |o--o{ past_exam_questions : "skill_id"
  topics |o--o{ scope_changes : "topic_id"
  topics ||--o{ topic_sources : "topic_id"
  materials ||--o{ topic_sources : "material_id"

  users {
    uuid id PK "auth.users"
  }
  exam_preps {
    uuid id PK
    uuid user_id FK
    uuid active_scope_version_id FK
    text title
    date exam_date
    int daily_minutes
    text status "active | archived"
  }
  materials {
    uuid id PK
    uuid exam_prep_id FK
    text storage_path
    text content_type
    timestamptz uploaded_at
    text kind "sheet | slides | past_exam | notes | other"
    numeric relevance_weight "unused since #199 · dropped in 0020"
    text status
  }
  material_pages {
    uuid id PK
    uuid material_id FK "unique with page_no"
    int page_no
    text extract_method
  }
  chunks {
    uuid id PK
    uuid material_id FK
    int page_from
    int page_to
    text text
    vector embedding "768 dims, wait P3"
  }
  ingestion_jobs {
    uuid id PK
    uuid exam_prep_id FK "0005"
    uuid material_id FK "null = step of the prep (0005)"
    text stage
    numeric progress
    text status
  }
  topics {
    uuid id PK
    uuid exam_prep_id FK
    text name
    int order_index
    uuid_array prereq_ids "no FK, array of topics.id"
    smallint importance "0-3 stars"
    text importance_source "computed | user"
    numeric signal_r
    text status "draft | confirmed | excluded"
  }
  topic_skills {
    uuid id PK
    uuid topic_id FK
    text name
    int exam_freq
    jsonb common_mistakes
  }
  past_exam_questions {
    uuid id PK
    uuid material_id FK
    uuid topic_id FK
    uuid skill_id FK
    text q_no
    text reference_answer
    text map_note "A7 note, every question"
  }
  topic_sources {
    uuid id PK
    uuid topic_id FK
    uuid material_id FK
    int page_from ">= 1"
    int page_to ">= page_from"
  }
  topic_chunks {
    uuid topic_id PK, FK
    uuid chunk_id PK, FK
    numeric score
  }
  scope_changes {
    uuid id PK
    uuid exam_prep_id FK
    uuid topic_id FK
    text op
    jsonb before
    jsonb after
    text actor "user | ai | system"
  }
  scope_versions {
    uuid id PK
    uuid exam_prep_id FK "unique with version"
    int version
    text status "draft | confirmed"
    jsonb snapshot
  }
  scope_messages {
    uuid id PK
    uuid exam_prep_id FK
    uuid user_id FK "owner only (0013)"
    text role "user | tutor"
    text content
  }
```

### รูป 3 · Tutoring + Progress + Logs

```mermaid
erDiagram
  users ||--o{ tutor_sessions : "user_id"
  exam_preps ||--o{ tutor_sessions : "exam_prep_id"
  scope_versions |o--o{ tutor_sessions : "scope_version_id"
  topics |o--o{ tutor_sessions : "current_topic_id"
  tutor_sessions ||--o{ messages : "session_id"
  tutor_sessions ||--o{ problems : "session_id"
  topics ||--o{ problems : "topic_id"
  topic_skills |o--o{ problems : "skill_id"
  problems ||--o{ attempts : "problem_id"
  users ||--o{ attempts : "user_id"
  topics ||--o{ attempts : "topic_id"
  topic_skills |o--o{ attempts : "skill_id"
  attempts ||--o{ checker_disagreements : "attempt_id"
  users ||--o{ topic_progress : "user_id"
  exam_preps ||--o{ topic_progress : "exam_prep_id"
  topics ||--o{ topic_progress : "topic_id"
  users ||--o| user_stats : "user_id"
  tutor_sessions ||--o{ planner_decisions : "session_id"
  exam_preps ||--o{ planner_decisions : "exam_prep_id"
  tutor_sessions ||--o{ buddy_events : "session_id"
  topics |o--o{ buddy_events : "topic_id"
  messages |o--o{ buddy_events : "message_id"
  users |o--o{ ai_calls : "user_id"
  tutor_sessions |o--o{ ai_calls : "session_id"

  users {
    uuid id PK "auth.users"
  }
  exam_preps {
    uuid id PK "see figure 2"
  }
  scope_versions {
    uuid id PK "see figure 2"
  }
  topics {
    uuid id PK "see figure 2"
  }
  topic_skills {
    uuid id PK "see figure 2"
  }
  tutor_sessions {
    uuid id PK
    uuid user_id FK
    uuid exam_prep_id FK
    uuid scope_version_id FK
    uuid current_topic_id FK
    text stage "probe | teach | verify | practice | done | park"
    text mode "normal | tight | triage | final"
    bool buddy_muted
    text end_reason
  }
  messages {
    uuid id PK
    uuid session_id FK
    text role "user | tutor | buddy | card | system"
    text content
    jsonb card
    text input_mode "text | voice | image"
    text attachment_path "uuid path in Storage"
    text attachment_name "display only (0002)"
  }
  problems {
    uuid id PK
    uuid session_id FK
    uuid topic_id FK
    uuid skill_id FK
    text source "generated | past_exam | doc"
    uuid source_ref "no FK"
    text answer_format
    bool verified
    text purpose "probe | verify | practice | review"
    timestamptz ended_at "null = open"
    int working_steps
  }
  attempts {
    uuid id PK
    uuid user_id FK
    uuid problem_id FK
    uuid topic_id FK
    uuid skill_id FK
    text verdict
    bool is_correct
    text error_type
    text decided_by "sympy | llm"
    bool independent
  }
  checker_disagreements {
    uuid id PK
    uuid attempt_id FK
    jsonb sympy_result
    jsonb llm_result
  }
  topic_progress {
    uuid user_id PK, FK
    uuid topic_id PK, FK
    uuid exam_prep_id FK
    numeric mastery
    smallint d_max "0-3"
    text level "not_started | weak | developing | passed"
    jsonb skill_coverage
    int review_step "k of the booked review round, 0 = none (spaced-review.md)"
    date next_review_at
  }
  user_stats {
    uuid user_id PK, FK
    numeric avg_minutes_per_problem
    numeric avg_session_minutes
  }
  planner_decisions {
    uuid id PK
    uuid session_id FK
    uuid exam_prep_id FK
    uuid user_id FK
    text mode
    jsonb decision
    text reason_code
    jsonb inputs
  }
  buddy_events {
    uuid id PK
    uuid session_id FK
    uuid topic_id FK
    uuid message_id FK
    text role
    text trigger
  }
  ai_calls {
    uuid id PK
    uuid user_id FK
    uuid session_id FK
    text purpose
    text model
    text prompt_version
    int tokens_in
    int tokens_out
  }
```

### FK ที่ไม่ใช่ `on delete cascade`

FK ส่วนใหญ่เป็น `on delete cascade` (ลบแม่แล้วลูกหายตาม) ยกเว้น:

- `on delete set null` (ลบแม่แล้วลูกยังอยู่ แต่ FK กลายเป็น null): `memberships.org_unit_id`, `exam_preps.active_scope_version_id`, `past_exam_questions.topic_id` / `skill_id`, `tutor_sessions.current_topic_id`, `problems.skill_id`, `attempts.skill_id`, `buddy_events.topic_id` / `message_id`, `ai_calls.user_id` / `session_id`
- ไม่มี `on delete` (ลบแม่ไม่ได้ถ้ายังมีลูก): `tutor_sessions.scope_version_id`
- ไม่มี FK แต่เก็บ id: `topics.prereq_ids` (array ของ `topics.id`) และ `problems.source_ref` (spec ยังไม่ได้ระบุว่าชี้ไปตารางไหน · ดู "สิ่งที่ยังไม่ชัด" ด้านล่าง)

## ตารางตาม flow

| กลุ่ม | ตาราง | หน้าที่ | Flow |
|---|---|---|---|
| Tenancy | `tenants`, `org_units`, `memberships` | แยกข้อมูลและโควตา v1 ใช้ personal tenant ส่วน `org_units` เตรียมไว้สำหรับสถาบัน | 3.4 |
| User | `profiles`, `tutor_profiles`, `buddy_profiles` | ข้อมูลผู้ใช้และ persona (`description_raw` ไม่เข้า prompt · ai-orchestration §2.7 ข้อ 5) | 2.7 |
| Content | `exam_preps`, `materials`, `material_pages`, `chunks`, `ingestion_jobs` | ไฟล์ ข้อความรายหน้า chunk + vector และความคืบหน้า | 2.3 |
| Scope | `topics`, `topic_skills`, `past_exam_questions`, `topic_chunks`, `scope_changes`, `scope_versions`, `scope_messages` | หัวข้อ ดาว skills ข้อสอบเก่ารายข้อ ประวัติการแก้ และ snapshot ที่ยืนยันแล้ว | 2.3 |
| Tutoring | `tutor_sessions`, `messages`, `problems`, `attempts` | บทสนทนา โจทย์พร้อมเฉลย และผลตรวจแต่ละครั้ง | 2.2, 2.4 |
| Progress | `topic_progress`, `user_stats` | mastery, skill coverage, รอบทวน, เวลาเฉลี่ยต่อข้อ | 2.2, 2.5 |
| Logs | `planner_decisions`, `buddy_events`, `checker_disagreements`, `ai_calls` | อธิบายการตัดสินใจย้อนหลัง, quota buddy, ปรับ prompt, ต้นทุน | 2.5, 2.1, 2.4, 2.11 |

Golden sets ของการวัดผล AI ไม่อยู่ใน DB แต่อยู่ในโฟลเดอร์ `evals/`

## สิ่งที่ยังไม่ชัด

- `problems.source_ref` เป็น `uuid` ที่ไม่มี FK · `ai-orchestration.md` §3 ระบุแค่ชื่อ column ไม่ได้บอกว่าตอน `source = past_exam` หรือ `doc` ต้องชี้ไปตารางไหน (น่าจะเป็น `past_exam_questions` / `chunks` แต่ยังไม่ได้ตกลงกัน)
- **(รอทีม · จากข้อเสนอแก้ AM-07 · PR #127)** ถ้าทีมรับ hint ladder: `attempts` ต้องเก็บจำนวน hint ต่อโจทย์ (AM-10 กลับมา active · PM-01) เช่น `hints_used smallint not null default 0` · ตอนนี้ `independent` ที่มีอยู่แล้วพอสำหรับกติกา BKT (ถูกหลัง hint ระดับสุดท้าย = `independent = false`) · migration ใหม่ทำเมื่อบันทึก `attempts` จริง (ตอนนี้ hint ladder อยู่ในเดโม่ในเครื่องที่เก็บใน memory เท่านั้น · `demo-room.md` §2 K)
- ห้องติวบน DB เขียน `tutor_sessions` + `messages` (`room-sessions-db.md`), `problems` (`room-problems-db.md`), `attempts` + `problems.ended_at` / `working_steps` (`room-answers-db.md`) · `topic_progress` (`topic-progress-db.md` · BKT ตอนโจทย์จบ) · mastery ในเดโม่อยู่ใน memory (`demo-room.md` §2 D)

## สิ่งที่ยังรอผล PoC

- มิติของ chunks.embedding ยืนยันแล้ว vector(768) ไม่ต้องทำ migration · P3b (PR #39): gemini-embedding-2 ที่ 768 มิติ (output_dimensionality) ได้ recall@4 95%
- index แบบ HNSW ใช้ cosine distance (vector_cosine_ops) ยืนยันแล้ว · Gemini ไม่ normalize vector ที่ 768 มิติ จึงใช้ cosine ไม่ใช่ inner product (Junior + Jam ตกลง 21 ต.ค.)
  
### สิ่งที่อาจต้องแก้ใน schema จาก P3a (จดไว้ 2026-10-20 · แยกประเภท 2026-10-21 · migration `0003` 2026-11-01)

อ่านจาก branch `poc/P3` (`apps/api/app/models/scope_ai.py`, `poc/P3/results/gemini-3.5-flash-lite-a5v1/`, report `specs/poc/reports/P3.md` ใน PR #37)

**แยกประเภท 2026-10-21 (หลังปิด report P3):** ไม่มีข้อไหนต้องรอ A6/A7 บน Vertex แม้ P3a จะ FAIL เพราะ

- รูปร่างของ output (field ไหนมี ชนิดอะไร) กำหนดโดย Pydantic schema ใน `scope_ai.py` ไม่ได้ขึ้นกับ model · flash-lite รัน A6 (1/1) และ A7 (2 ชุด 43 ข้อ) ผ่าน schema แล้ว (`run.json`) · ที่ FAIL คือคุณภาพของหัวข้อ (ตรง label 3.7%) ไม่ใช่รูปร่าง
- ข้อ 3 และ 4 ข้อมูล MTH10101 ทดสอบไม่ได้อยู่แล้ว รันซ้ำบน Vertex ก็ไม่ได้คำตอบ: label ไม่มีข้อ unmapped (`unmapped: {}`) และ P3 รันด้วย `user_notes = "ไม่มี"`

ประเภท: **ยืนยันแล้วจาก P3** · **ตัดสินด้วย design** (Junior + Jam, ข้อ 3 + May) · **รอ A6/A7 บน Vertex** (ไม่มีข้อไหน)

| # | ที่มาใน P3 | schema ตอนนี้ | ประเภท + หลักฐาน | ข้อเสนอ (Jam ตอบแล้ว 2026-10-28 · ผลในตารางถัดไป) |
|---|---|---|---|---|
| 1 | A6 `merge_topics` คืน `sources` (ช่วงหน้าของแต่ละหัวข้อ) เพราะขั้น 5d ต้องใช้สร้าง `topic_chunks` และ SM-04 ต้องแสดงเลขหน้า | `topics` ไม่มีที่เก็บช่วงหน้า | **ยืนยันแล้วว่าต้องเก็บ** · หัวข้อเดียวมีหลายช่วงและข้ามไฟล์ได้ เช่น `t02` → `sheet-01:2-26`, `sheet-03:1-1`, `sheet-03:1-2` · ตารางหรือ jsonb = **design** | ตาราง `topic_sources (tenant_id, topic_id, material_id, page_from, page_to)` ไม่ใช้ jsonb · ขั้น 5d join ช่วงหน้ากับ `chunks` ด้วย `material_id` + `page_from/page_to` และเมื่อลบไฟล์ (CM-10) FK `on delete cascade` จะลบช่วงหน้าตามไปด้วย ถ้าเป็น jsonb จะเหลือ id ของไฟล์ที่ลบไปแล้วค้างอยู่ · ต้องมี `tenant_id` + RLS + เพิ่มใน `test_SA06_tenant_isolation` |
| 2 | A4 `split_past_exam` คืน `points` (คะแนนของข้อ) | `past_exam_questions` ไม่มี column คะแนน | **design** · A4 ตรงกับ label 43/43 และคืน `points` จริง แต่ `poc/P3/stars.py` ไม่ใช้ | เลื่อนไปตัดสินตอนทำ `compute_importance` (P8-lite, S4) · ตอนนี้ยังไม่มี ingest จริงที่ทิ้งค่านี้ไป |
| 3 | A7 `map_questions` คืน `topic_id: null` พร้อม `note` (ข้อที่ map ไม่ได้ ตรงกับ `unmapped` ใน label) | `topic_id` เป็น null ได้แล้ว แต่ไม่มีที่เก็บเหตุผล | **design** (UX) · A7 คืน null 0/43 และ label ไม่มีข้อ unmapped · A7 คืน `note` ในข้อที่ map ได้ด้วย 2/43 ข้อ เช่น "ใช้ Squeeze Theorem" | ถาม May ว่าหน้า scope จะแสดงเหตุผลไหม · ถ้าแสดง ให้เพิ่ม `past_exam_questions.map_note text` ที่เก็บ `note` ทุกข้อ ไม่ใช่เฉพาะข้อที่เป็น null |
| 4 | A6 คืน `excluded_by_note` (หัวข้อที่ตัดออกเพราะ note ของผู้ใช้) | มี `topics.status = 'excluded'` แต่ไม่รู้ว่าใครตัด | **design** · P3 รันด้วย `user_notes = "ไม่มี"` จึงไม่เคยมีกรณีนี้ | ไม่เพิ่ม column · ใช้ `status = 'excluded'` + บันทึก 1 แถวใน `scope_changes` (`actor = 'ai'`) |
| 5 | ingest ใช้ `vision_extract_pages` อ่านทั้งไฟล์ใน call เดียว และวัด % ตัวอักษรไทยเพื่อเลือกระหว่าง text layer กับ vision | `material_pages.extract_method` มี `vision` อยู่แล้ว · ไม่มีที่เก็บค่าคุณภาพข้อความ | **ยืนยันแล้วว่า `extract_method` พอสำหรับการเลือกวิธี** (สแกน 0%, ชีท 48–85%) · เก็บค่าไว้ debug หรือไม่ = **design** | ไม่เก็บ `text_quality` · ถ้าต้อง debug ให้ดูจาก log ของ ingest |

**ผลการตัดสิน 2026-10-28** (Jam ตกลงข้อ 1, 2, 4, 5 ตามข้อเสนอ · May ตอบข้อ 3)

| # | ผล | ทำที่ไหน |
|---|---|---|
| 1 | แก้ · เพิ่มตาราง `topic_sources` ตามข้อเสนอ · มี `check (page_from >= 1 and page_to >= page_from)` (Jam ตัดสินช่วง solo 2026-11-01 · Junior ยืนยัน 2026-11-09) | migration `0003` ✅ |
| 2 | ไม่แก้ตอนนี้ · เลื่อนไปตัดสินตอนทำ `compute_importance` (P8-lite, S4) | - |
| 3 | แก้ · หน้า scope แสดงเหตุผลของการ map · เพิ่ม `past_exam_questions.map_note text` เก็บ `note` ของ A7 ทุกข้อ ไม่ใช่เฉพาะข้อที่ `topic_id` เป็น null | migration `0003` ✅ |
| 4 | ไม่แก้ · ใช้ `topics.status = 'excluded'` + 1 แถวใน `scope_changes` (`op = 'exclude'`, `actor = 'ai'`) · ตรวจแล้ว check ของ `op` และ `actor` ใน `0001_init.sql` รับทั้งสองค่าอยู่แล้ว ไม่ต้องแก้ constraint | - |
| 5 | ไม่แก้ · ไม่เก็บ `text_quality` · debug จาก log ของ ingest | - |

ไม่กระทบ schema: `thinking` อยู่ใน `config/ai.yaml` · ค่า `stars.*` อยู่ใน `config/learning.yaml` · `q_no` แบบ `ก1.2` เก็บใน `text` ได้อยู่แล้ว
