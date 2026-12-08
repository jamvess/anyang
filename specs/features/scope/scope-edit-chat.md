# Feature: แก้ขอบเขตผ่านแชท + change log + skill

| | |
|---|---|
| Area | scope |
| Requirements | SM-06 (ส่วนพิมพ์), SM-07, SM-08, SM-12 · SA-06 · AI-05 |
| Owner | Junior |
| Reviewer | Junior · Jam (prompt `scope_edit` v1, eval · §11 ป้าย 🔶) |
| Status | approved 2026-12-01 (Junior · §10 ทุกข้อ) · แก้ 2026-12-02 ตาม review ของ #188 (§10 ข้อ 16 · Junior) และ self-review ของ #188 (§10 ข้อ 17 · Junior) · 🔶 ส่วน prompt / eval / ai-orchestration รอ Jam (แยกจาก test ของ code) |
| Related system spec | ai-orchestration.md §2.3.5–2.3.7 · api.md v1.11 (`scope/chat`, `scope_patch`, `ScopeChange`), v1.20 (`Scope.status`, ข้อเสนอข้อ 1) · data-model.md (`topics`, `topic_skills`, `scope_changes`) · `compute-importance.md` ("ผู้เรียก") · `scope-db.md` §9 |

**คำศัพท์ (Junior 2026-12-01):** หลัง #185 "ดาว" คือความแม่นของผู้เรียน (`mastery_stars`) · spec นี้เรียกค่าจากข้อสอบเก่า 0–3 ว่า **importance** ทุกที่ · field ของ API ที่ยังชื่อ `stars` (`ScopeTopic.stars`, `ScopePatchChanges.stars`, `ScopeChange.before/after.stars`) เป็นชื่อเดิมของ importance · ข้อเสนอเปลี่ยนชื่ออยู่ใน §10 ข้อ 1

## 1. Context

หน้า S13 ให้ผู้เรียนแก้ขอบเขตด้วยการพิมพ์ เช่น "บทนี้อาจารย์เน้นมาก" หรือ "กำลังสามไม่ออก" · ตอนนี้ `POST /exam-preps/{id}/scope/chat` และ `GET /exam-preps/{id}/scope/changes` ยังเป็น stub (`scope-db.md` §9) · feature นี้ทำของจริงตาม ai-orchestration §2.3.6: A8 `scope_edit` คืน `{reply, actions[]}` → **code ตรวจทุก action** → apply ลง DB → เขียน `scope_changes` → ส่ง `scope_patch` ให้การ์ดเปลี่ยนทันที → ส่งคำตอบ · AI ไม่แตะ DB (CLAUDE.md ข้อ 2) · หน้า S14 อ่าน change log จาก `scope_changes` แล้วผู้ใช้กดยืนยันด้วย `POST /scope/confirm` ที่มีอยู่แล้ว (SM-08)

ตาราง `scope_changes` (8 op) และ `topic_skills.excluded` มีแล้วใน `0001` · ingestion เขียน `topic_skills` แล้ว · สิ่งที่ยังไม่มีคือที่เก็บประวัติแชทของ S13 (api.md v1.11 ข้อ 4) และการเขียนหลายตารางในครั้งเดียว (§10 ข้อ 2, 3)

## 2. Behavior

ไม่มี token (`AUTH_REQUIRED=false`) → stub เดิมทั้งสอง endpoint (`X-Stub`) · ทุกกฎข้างล่างคือทางที่มี token (JWT ของผู้ใช้ · RLS)

### 2.1 `POST /exam-preps/{id}/scope/chat`

1. **ตรวจ request** (ตามลำดับ · เหมือน stub เดิม): body ผิด → `422 validation_error` · ยาวเกิน `guards.max_message_chars` → `422 message_too_long` · เกิน rate limit → `429 rate_limited` (ตัวนับเดียวกับห้องติว · `chat_rate_limit`)
2. **อ่าน scope:** prep ไม่มีหรือเป็นของ tenant อื่น → `404 not_found` · หัวข้อยังไม่พร้อม (กฎเดียวกับ `GET /scope`: ไม่มีหัวข้อ หรือมีหัวข้อที่ importance เป็น null) → `409 scope_not_ready` · DB ล่ม → `503 db_unavailable` · ทั้งหมดนี้ตอบก่อนเปิด stream
3. **input ของ A8** (code สร้าง · ข้อมูลไม่ใช่คำสั่ง):
   - หัวข้อทั้งหมดของ prep เรียงตาม `order_index` รวมหัวข้อที่ตัดออก · แต่ละหัวข้อมี **key สั้น** `t1`, `t2`, … ตามลำดับ (ไม่ส่ง uuid ให้ AI · server map key กลับเป็น uuid และตรวจเองทุกครั้ง · key ที่ไม่อยู่ในชุดที่ส่งไปรอบนี้ไม่ผ่าน · §10 ข้อ 6), ชื่อ, importance, ตัดออกหรือไม่, `origin`, และ skill ของหัวข้อนั้นพร้อม key `t1.s1`, `t1.s2`, … (เรียงตาม §10 ข้อ 6 · แสดงตามลำดับของ key: `t1.s2` มาก่อน `t1.s10` · §10 ข้อ 17) ชื่อ และ `excluded`
   - ประวัติแชทของ S13 ล่าสุด `session.context_recent_turns` turns จากที่เก็บของ §2.4 (ไม่รับจาก client · escape `<` เป็น `&lt;` · ai-orchestration §2.3.6)
   - ข้อความของผู้ใช้
4. **เรียก A8** ผ่าน gateway (`scope_edit` · `config/ai.yaml`) ภายใต้ `ai_call_context` ของ tenant และ user ของ token จึงมีแถวใน `ai_calls` (AI-04 · `ai-calls-log.md` · §10 ข้อ 17) · output ผิด schema → gateway ส่งกลับให้ model แก้ (AI-05 · `gateway.schema_retries`) · ล้มหลัง retry ครบ → stream มี event `error` (`ai_unavailable`) ตัวเดียวแล้ว `done` · ไม่ apply อะไร · ไม่บันทึกประวัติ
5. **ตรวจ action ทุกตัว** (§2.2) · **ทั้งหมดหรือไม่เลย** (§10 ข้อ 4): ถ้ามีตัวไหนไม่ผ่าน → ไม่ apply ทุกตัว · ไม่มี `scope_patch` · **ไม่ส่ง `reply` ของ AI แม้แต่ส่วนเดียว** (เพราะ `reply` อาจบอกว่าแก้แล้ว) · คำตอบเป็นข้อความถามใหม่ของ code ตาม §2.2a (§10 ข้อ 5) · ไม่มี AI call เพิ่ม
6. **ผ่านทั้งหมด** → คิดสถานะใหม่ของหัวข้อ (§2.3) → เขียนลง DB ในครั้งเดียว (§2.5) → ส่ง `scope_patch` (§2.6) → `token` ของ `reply` (`speaker = "tutor"`) → `done` (`{}`)
7. `actions` ว่าง (เช่นผู้ใช้ถามเฉยๆ) → ไม่เขียน DB · ไม่มี `scope_patch` · ส่ง `reply`
8. **action ที่ไม่เปลี่ยนอะไร** (เช่น `set_importance` เป็นค่าเดิม, `include` หัวข้อที่ไม่ได้ตัด) ผ่านการตรวจแต่ไม่มีแถว `scope_changes` และไม่มี `scope_patch`
9. หลังส่ง `reply` (หรือ `RETRY_MESSAGE`) แล้ว → บันทึกข้อความผู้ใช้ + คำตอบลงที่เก็บของ §2.4 · บันทึกไม่ได้ → log แล้วจบ stream ตามปกติ (การแก้ apply ไปแล้ว)
10. แก้หลังยืนยันแล้วได้ · `Scope.status` กลับเป็น `"draft"` เองเพราะมีแถว `scope_changes` ใหม่หลัง `confirmed_at` (api.md v1.6 · ไม่ต้องเขียนอะไรเพิ่ม)

### 2.2 ตรวจ action (whitelist · ai-orchestration §2.3.6)

แต่ละ action: `{op, topic, value, reason}` · `topic` คือ key ของ §2.1 ข้อ 3 (`t3` หรือ `t3.s2` สำหรับ op ของ skill) · `reason` ข้อความสั้นจาก AI ที่สรุปเหตุผลของผู้ใช้

| op | `topic` | `value` | ไม่ผ่านเมื่อ |
|---|---|---|---|
| `set_importance` | หัวข้อ | int 1–3 | key ไม่มี · ค่านอก 1–3 (0 ใช้ `exclude`) · หัวข้อถูกตัดออกอยู่ (§10 ข้อ 7) |
| `exclude` | หัวข้อ | ไม่มี (null) | key ไม่มี |
| `include` | หัวข้อ | ไม่มี | key ไม่มี |
| `rename` | หัวข้อ | string | key ไม่มี · ว่างหลังตัดช่องว่าง · ยาวเกิน `guards.max_topic_name_chars` (§11) · ชื่อซ้ำกับหัวข้ออื่นของ prep (ไม่สนตัวพิมพ์และช่องว่างหัวท้าย) |
| `reorder` | หัวข้อ | int ตำแหน่งใหม่ 1..n (n = จำนวนหัวข้อของ prep) | key ไม่มี · ค่านอกช่วง |
| `add_topic` | null | string ชื่อ หรือ `{name, importance}` (importance 1–3 · §10 ข้อ 8) | ชื่อผิดกฎเดียวกับ `rename` · importance นอก 1–3 |
| `exclude_skill` | skill | ไม่มี | key ไม่มี · key เป็นหัวข้อไม่ใช่ skill |
| `include_skill` | skill | ไม่มี | เหมือน `exclude_skill` |

ทุก op: `op` นอก whitelist → ไม่ผ่าน · `true` / `false` ไม่ใช่ int (ทั้ง `value` และ `importance` ใน `{name, importance}` · schema ไม่แปลง `true` เป็น 1 · ไม่ผ่านด้วย `RETRY_MESSAGE` ไม่ใช่ schema retry · §10 ข้อ 16 (d)) · `reason` ยาวเกิน `guards.max_scope_reason_chars` (§11) → ไม่ผ่าน · action สองตัวขึ้นไปที่แก้ field เดียวกันของหัวข้อเดียวกันในข้อความเดียว → ไม่ผ่าน (กำกวม) · field ของแต่ละ op: `set_importance` → importance · `exclude` → status **และ** importance (ตั้ง importance เป็น 0 · §10 ข้อ 17) · `include` → status · `rename` → name · `reorder` → order · op ของ skill → skill นั้น (เพิ่มตอนเขียน test · `include` + `set_importance` ของหัวข้อเดียวกันจึงทำได้ตาม §10 ข้อ 7)

### 2.2a ข้อความถามใหม่เมื่อไม่ผ่าน (§10 ข้อ 5 · ตัดสินแล้ว)

ตรวจ action ตามลำดับ · ใช้เหตุผลของ **action ตัวแรกที่ไม่ผ่าน** · code รู้เหตุผลชัด → ข้อความเฉพาะ · ไม่งั้น → `RETRY_MESSAGE` · ข้อความทั้งหมดเป็นค่าคงที่ใน code (ข้อความที่ผู้ใช้เห็น · ภาษาไทย) · **ถ้อยคำด้านล่างเป็นร่าง · May ตัดสินถ้อยคำสุดท้าย** · test ตรวจว่าเลือกข้อความถูกตัว ไม่ตรวจถ้อยคำ

| เหตุผล (code) | เมื่อ | ข้อความ (ร่าง) |
|---|---|---|
| `unknown_topic` | key ของหัวข้อไม่อยู่ในชุดที่ส่งให้ AI | "หาหัวข้อที่พูดถึงไม่เจอ ช่วยบอกชื่อหัวข้ออีกทีได้ไหม" (ไม่มีชื่อให้บอก เพราะ key ไม่ตรงกับหัวข้อไหน) |
| `unknown_skill` | key ของ skill ไม่มี หรือ op ของ skill ได้ key ของหัวข้อ | "หาประเภทโจทย์ที่พูดถึงไม่เจอในหัวข้อนี้ ช่วยบอกอีกทีได้ไหม" |
| `topic_excluded` | `set_importance` กับหัวข้อที่ตัดออก | "หัวข้อ \"{name}\" ถูกตัดออกอยู่ ต้องเอากลับเข้าขอบเขตก่อนถึงจะปรับความสำคัญได้ จะเอากลับมาไหม" |
| `duplicate_name` | `rename` / `add_topic` ชื่อซ้ำ | "มีหัวข้อชื่อ \"{name}\" อยู่แล้ว ใช้ชื่ออื่นได้ไหม" |
| `name_too_long` | ชื่อยาวเกิน `guards.max_topic_name_chars` | "ชื่อหัวข้อยาวไป ขอสั้นลงหน่อยได้ไหม" |
| `empty_name` | ชื่อว่าง | `RETRY_MESSAGE` |
| `scope_changed` | ขอบเขตใน DB เปลี่ยนระหว่างที่อ่านกับที่เขียน (§2.5a) | "ขอบเขตเพิ่งเปลี่ยนระหว่างที่คิดอยู่ ช่วยพิมพ์อีกครั้งได้ไหม" |
| อื่นๆ (`op` นอก whitelist, ค่านอกช่วง, `reason` ยาวเกิน, สอง action ชนกัน, ชนิดของ `value` ผิด) | | `RETRY_MESSAGE` = "ขอโทษนะ ยังไม่แน่ใจว่าหมายถึงหัวข้อไหนหรือให้ปรับยังไง ช่วยบอกอีกทีได้ไหม" |

`{name}` = ชื่อหัวข้อจาก DB (`topic_excluded`) หรือชื่อที่ซ้ำ (`duplicate_name` · ชื่อของหัวข้อที่มีอยู่) · ไม่ใช่ข้อความจาก AI

### 2.3 สถานะใหม่ของหัวข้อ (code · ทำตามลำดับของ `actions`)

1. `set_importance` → `importance = value` · `importance_source = 'user'` · `importance_reason` = `"คุณบอกว่า{reason}"` เมื่อ action มี `reason` · ไม่มี → `"คุณปรับเอง"` (§10 ข้อ 9 · ตัดสินแล้ว)
2. `exclude` → `status = 'excluded'` · `importance = 0` (ไปด้วยกันเสมอ · api.md v1.20 ข้อ 1) · `importance_reason` = เหตุผลของหัวข้อที่ตัดออกจาก `compute_importance` (`REASON_EXCLUDED`) ไม่ใช่เหตุผลเดิม (§10 ข้อ 16 (a))
3. `include` → `status = 'draft'` · `importance_source = 'computed'` · importance คิดใหม่ในข้อ 8
4. `rename` → `name = value` (ตัดช่องว่างหัวท้าย)
5. `reorder` → ย้ายหัวข้อไปตำแหน่ง `value` แล้วเลื่อนหัวข้ออื่น · `order_index` เป็น 1..n ต่อเนื่องเสมอ · ไม่ตรวจลำดับ prerequisite (§10 ข้อ 10)
6. `add_topic` → หัวข้อใหม่ `origin = 'user'`, `status = 'draft'`, ต่อท้าย (`order_index = n + 1`), `prereq_ids = []`, ไม่มี `topic_sources` · มี importance ใน `value` → `importance_source = 'user'` · ไม่มี → `'computed'` และคิดในข้อ 8
7. `exclude_skill` / `include_skill` → `topic_skills.excluded = true / false` · ไม่เปลี่ยนหัวข้อ
8. **คิด importance ใหม่ทั้ง prep** ด้วย `compute_importance` (`compute-importance.md` "ผู้เรียก": หลังทุก scope edit ที่ apply แล้ว) เมื่อมี op ใดใน `set_importance`, `exclude`, `include`, `reorder`, `add_topic` · input จาก DB: `excluded` = `status = 'excluded'` · `importance_source`, `current_importance`, `current_reason` จาก `topics` · `page_count` = จำนวนหน้าที่ไม่ซ้ำใน `topic_sources` ของหัวข้อ (หัวข้อ `origin = 'user'` เป็น 0) · `exams` = `materials` ชนิด `past_exam` ที่ `status = 'ready'` กับ `relevance_weight` · `appearances` = `past_exam_questions.topic_id` · ค่าที่ได้เขียน `importance`, `importance_reason`, `signal_r` ของทุกหัวข้อ · หัวข้อเก็บเหตุผลเดิมได้เฉพาะเมื่อ importance เท่ากับค่า**ก่อนแก้** (เทียบกับก่อนข้อความนี้ ไม่ใช่กับค่าระหว่างทางของข้อ 1–7)
9. หัวข้อที่ importance เปลี่ยนเพราะข้อ 8 และข้อความนี้ไม่มีแถวที่บอกค่า importance ของมัน (ไม่ได้ถูก `set_importance`, `exclude`, `include`, `add_topic` · หัวข้อที่ถูก `rename` หรือ `reorder` นับด้วย เพราะแถวของสอง op นี้ไม่มี importance) → มีแถว `scope_changes` `op = 'set_importance'`, `actor = 'system'` และ `scope_patch` ของหัวข้อนั้นด้วย (§10 ข้อ 11, 17)

### 2.4 ที่เก็บประวัติแชทของ S13 (api.md v1.11 ข้อ 4 · §10 ข้อ 2 · ตัดสินแล้ว)

ตารางใหม่ `scope_messages` (migration `0013`) · 1 แถวต่อข้อความ (`role` `user` หรือ `tutor`) · **เจ้าของเท่านั้น** (`user_id = auth.uid()` · แบบ `planner_decisions` ใน `0010`) · guard ข้าม tenant แบบ `0010` (FK ไม่สน RLS · issue #148): `exam_prep_id` ต้องเป็น prep ที่ผู้เรียกมองเห็น (ของตัวเอง ใน tenant เดียวกัน) · อ่าน `context_recent_turns` turns ล่าสุดของ prep ของตัวเอง · **เวลาจาก DB** (`0017` · §10 ข้อ 16 (e)): trigger ตั้ง `created_at = now()` ของ DB (API ไม่ส่งเวลา) · คอลัมน์ `seq` (identity) เรียงข้อความใน insert เดียว (ผู้ใช้ก่อนคำตอบ) · อ่านเรียงตาม `(created_at, seq)` · ยังไม่มี endpoint อ่านประวัติ (รีเฟรชแล้วหน้าเว็บเริ่มว่าง แต่ A8 ยังจำได้ · §9)

### 2.5 การเขียน DB (§10 ข้อ 3 · ตัดสินแล้ว)

ฟังก์ชัน Postgres `public.apply_scope_edit(...)` ใน `0013` · **`security invoker` เท่านั้น ห้าม `security definer`** (RLS ของผู้เรียกตัดสินทุกแถว) · รับผลที่ code คิดเสร็จแล้ว (แถว `topics` ที่เปลี่ยน, หัวข้อใหม่, `topic_skills` ที่เปลี่ยน, แถว `scope_changes`) แล้วเขียนใน transaction เดียว · ก่อนเขียน ฟังก์ชันตรวจว่า prep มองเห็นได้ด้วยสิทธิ์ของผู้เรียก (`exam_preps` เป็น `owner_rows`) และทุก topic / skill / แถว log เป็นของ prep นั้น · ไม่ใช่ → `raise` (`42501`) ไม่มีอะไรเปลี่ยน · เหตุผลที่ต้องตรวจเอง: `topics`, `topic_skills`, `scope_changes` เป็น `tenant_rows` ผู้ใช้อื่นใน tenant เดียวกันจึงผ่าน RLS ของตารางเหล่านี้ได้ · ล้ม → ไม่มีอะไรเปลี่ยน → `error` (`db_unavailable`) แล้ว `done` · ไม่มี `scope_patch` · เหตุผลของ transaction: ถ้า `topics` เปลี่ยนแต่ `scope_changes` เขียนไม่ได้ `Scope.status` จะยัง `confirmed` ทั้งที่ขอบเขตเปลี่ยนแล้ว

### 2.5a แก้ชนกัน (`0017` · §10 ข้อ 16 (b), (c) · Junior 2026-12-02)

ระหว่างที่อ่านหัวข้อ (§2.1 ข้อ 2) กับที่เขียน (§2.5) มีการเรียก A8 ซึ่งใช้เวลาหลายวินาที · ระหว่างนั้นข้อความอื่นของผู้ใช้ (อีกแท็บ หรือกดส่งซ้ำ) หรือ ingestion ที่สร้างหัวข้อใหม่ (retry ขั้นรวม) อาจเปลี่ยนหัวข้อไปแล้ว · ถ้าเขียนทับ การแก้ของอีกฝั่งจะหายเงียบๆ (b) หรือหัวข้อที่ ingestion ลบไปจะกลับมา (c)

1. code ส่ง **สถานะที่อ่านมา** ให้ `apply_scope_edit` ด้วย: ทุกหัวข้อของ prep (`id`, `name`, `order_index`, `importance`, `importance_reason`, `importance_source`, `status`, `prereq_ids`) และทุก skill (`id`, `excluded`) · หัวข้อใหม่ของ `add_topic` ติดป้าย `is_new`
2. ฟังก์ชัน lock แถว `exam_preps` (`for update`) ก่อน แล้วเทียบ: ชุด id ของหัวข้อใน DB = ชุดที่อ่านมา · ทุกค่าข้างบนตรงกัน · skill ตรงกัน · ไม่ตรง → `raise` ด้วย code `PT409` (PostgREST ไม่ลองซ้ำ · บทเรียนจาก `0016`) และไม่เขียนอะไร
3. หัวข้อที่ไม่มีใน DB และไม่ติด `is_new` (ไม่มี key = false) → `PT409` · ไม่ `insert` · `insert` เฉพาะหัวข้อที่ติด `is_new` · ใช้ทุกครั้ง ไม่ขึ้นกับ `p_expected`
4. **ห้องตอบ (§10 ข้อ 16 ทางเลือก ก):** ไม่มี `scope_patch` · ไม่ส่ง `reply` ของ AI · `token` เป็นข้อความ `scope_changed` ของ §2.2a · `done` · บันทึกประวัติเหมือนกรณีไม่ผ่าน (ข้อความผู้ใช้ + ข้อความถามใหม่) · ไม่ลองวางแผนซ้ำ ไม่เรียก AI ซ้ำ
5. lock ของ prep ทำให้สองข้อความของ prep เดียวกันเขียนทีละอัน · ตัวที่สองเห็นสถานะที่ตัวแรกเขียนแล้วจึงไม่ตรงกับที่อ่านมา → ข้อ 4
6. `p_expected` เป็น argument ไม่บังคับ (`default null`) เพื่อให้ caller เดิมและ integration test ที่ review แล้ว (`test_scope_edit_db.py` เรียกแบบ 4 argument ด้วย plan ที่มีบางหัวข้อ) ยังผ่าน · null → ไม่เทียบสถานะ (เป็นตัวกันการเขียนพร้อมกัน ไม่ใช่การคุมสิทธิ์ · ความเป็นเจ้าของตรวจแยกแล้ว · Junior 2026-12-02) · **กฎ insert ของข้อ 3 ใช้เสมอ แม้ `p_expected` เป็น null** (นี่คือตัวแก้ (c)) · **repository ส่ง `p_expected` ทุกครั้ง** (unit test ตรวจ `plan_rows`) · plan ที่ไม่มีสถานะที่อ่านมา (สร้างเองใน test) ส่ง null

### 2.6 `scope_patch` (api.md v1.11 · ตามตารางเดิม)

- หลังเขียน DB สำเร็จ · ก่อน `token` · 1 event ต่อหัวข้อที่การ์ดเปลี่ยน (รวมทุก action ของหัวข้อนั้นเป็น event เดียว) · เรียงตาม `order` ใหม่
- `changes` มีเฉพาะ field ที่ต่างจากก่อนแก้: importance (field `stars`) และ `reason` เมื่อ importance หรือเหตุผลเปลี่ยน · `name` · `order` · หัวข้อใหม่ส่งครบทุก field ยกเว้น `id` (`source_label = ""` เหมือน `GET /scope` · §10 ข้อ 12, `origin = "user"`)
- `exclude_skill` / `include_skill` ไม่มี event (skill ไม่อยู่บนการ์ด · SM-12)

### 2.7 แถว `scope_changes`

1 แถวต่อ action ที่เปลี่ยนจริง (+ แถว `system` ของ §2.3 ข้อ 9) · `actor = 'user'` (แก้เพราะผู้ใช้พิมพ์สั่ง · §10 ข้อ 13) · `reason` = `reason` ของ action · `before` / `after`:

| op | `before` | `after` |
|---|---|---|
| `set_importance`, `exclude`, `include` | `{importance}` (§10 ข้อ 1 (ข)) | `{importance}` · `exclude` เป็น 0 · `include` เป็นค่าที่คิดใหม่ |
| `rename` | `{name}` | `{name}` |
| `reorder` | `{order}` | `{order}` · เฉพาะหัวข้อที่ผู้ใช้สั่งย้าย (หัวข้อที่เลื่อนตามไม่มีแถว) |
| `add_topic` | null | `{name, importance}` |
| `exclude_skill`, `include_skill` | `{skill_name}` | `{skill_name}` · `topic_id` = หัวข้อของ skill |

### 2.8 `GET /exam-preps/{id}/scope/changes`

1. prep ไม่มีหรือเป็นของ tenant อื่น → `404 not_found` · หัวข้อยังไม่พร้อม → `409 scope_not_ready` · DB ล่ม → `503 db_unavailable`
2. แถว `scope_changes` ของ prep ที่ `created_at` หลัง `confirmed_at` ของ version ที่ `active_scope_version_id` ชี้ (ทุกแถวถ้ายังไม่เคยยืนยัน) · เรียง `(created_at, seq)` เก่าไปใหม่ (แถวของข้อความเดียวได้ `now()` เท่ากัน · `seq` คงลำดับของ `p_changes`: แถวของผู้ใช้ก่อนแถว `system` ที่เกิดจากมัน · `0018` · §10 ข้อ 17) · แถวที่ `topic_id` null ไม่ส่ง
3. `topic_name` = `topics.name` ปัจจุบัน · ที่เหลือตาม api.md `ScopeChange`

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (chat) | `ScopeChatRequest {text}` · path `id` (uuid) | `{"text": "บทลิมิตอาจารย์เน้นมาก"}` |
| A8 output | `ScopeEditResult {reply: str (ไม่ว่าง), actions: ScopeAction[]}` · `ScopeAction {op, topic: str \| null, value: int \| str \| {name, importance} \| null, reason: str \| null}` | `{"reply": "ดันลิมิตขึ้นเป็นสำคัญมากแล้ว", "actions": [{"op": "set_importance", "topic": "t1", "value": 3, "reason": "อาจารย์เน้นมาก"}]}` |
| Output (chat) | SSE: `scope_patch`* → `token`+ → `done` · หรือ `error` → `done` | `scope_patch {"topic_id": "<uuid>", "changes": {"stars": 3, "reason": "คุณบอกว่าอาจารย์เน้นมาก"}}` |
| Output (changes) | `ScopeChange[]` | `[{"op": "set_importance", "before": {"importance": 2}, "after": {"importance": 3}, "actor": "user", …}]` |

## 4. Acceptance criteria

ทุกข้อใช้ fake provider (script output ของ `scope_edit`) และ repository ปลอม เว้นแต่บอกว่า integration

**ทางหลัก**

- **AC-1 (SM-06, SM-07)** Given scope พร้อม หัวข้อ `t1` importance 2 When A8 คืน `set_importance t1 3 "อาจารย์เน้นมาก"` Then stream เป็น `scope_patch` 1 ตัว (`topic_id` = uuid ของ t1, `changes` = importance 3 + reason ใหม่) → `token` ของ `reply` → `done` · DB: `importance = 3`, `importance_source = 'user'` · 1 แถว `scope_changes` (`set_importance`, before `{importance: 2}`, after `{importance: 3}`, `actor = 'user'`, reason)
- **AC-2 (SM-07)** `exclude t2` → `status = 'excluded'` และ `importance = 0` พร้อมกัน · patch importance 0
- **AC-3 (SM-07)** `include` หัวข้อที่ตัดออก → `status = 'draft'`, `importance_source = 'computed'` · importance = ค่าที่ `compute_importance` คืน · after ของ log = ค่านั้น
- **AC-4 (SM-07)** `rename t1 "ลิมิตและความต่อเนื่อง"` → `name` เปลี่ยน · patch `{name}` · log `{name}` ทั้งสองฝั่ง
- **AC-5 (SM-07)** 4 หัวข้อ · `reorder t4 1` → order เป็น t4, t1, t2, t3 (1..4 ต่อเนื่อง) · patch `{order}` 1 ตัวต่อหัวข้อที่ order เปลี่ยน (4 ตัว) · log 1 แถว (t4: before `{order: 4}`, after `{order: 1}`)
- **AC-6 (SM-07)** `add_topic "อนุพันธ์ย่อย"` → หัวข้อใหม่ `origin = 'user'`, `status = 'draft'`, `order = n + 1`, importance จาก `compute_importance` · patch ครบทุก field ยกเว้น `id` · log `add_topic` before null, after `{name, importance}`
- **AC-6b (SM-07)** `add_topic {name, importance: 3}` → `importance_source = 'user'`, importance 3
- **AC-7 (SM-12)** `exclude_skill t1.s2` → `topic_skills.excluded = true` ของ skill นั้น · ไม่มี `scope_patch` · log `exclude_skill` `{skill_name}` และ `topic_id` = t1 · `include_skill` กลับเป็น false
- **AC-8 (SM-07)** หลาย action ในข้อความเดียว → apply ตามลำดับ · patch ของหัวข้อเดียวกันรวมเป็น event เดียว
- **AC-9 (SM-06)** `actions` ว่าง → ไม่มี patch · ไม่มีแถว log · `token` ของ `reply`
- **AC-10 (SM-07)** action ที่ไม่เปลี่ยนอะไร (`set_importance` ค่าเดิม · `include` หัวข้อที่ไม่ได้ตัด) → ไม่มีแถว log และไม่มี patch ของ action นั้น
- **AC-11 (SM-07)** การแก้ทำให้ importance ของหัวข้ออื่นเปลี่ยน (เช่น `set_importance t3 3` ทำให้ prerequisite t1 จาก ★ เป็น ★★ ตาม `compute-importance.md` AC-13) → t1 มี patch และแถว log `set_importance` `actor = 'system'`

**ไม่ผ่านการตรวจ (UC-02 E2)**

- **AC-12 (SM-06)** แต่ละแถวของตาราง §2.2 (key ไม่มี · `t1.s9` · `set_importance` ค่า 0 และ 4 · ชื่อว่าง · ชื่อซ้ำ · `reorder` 0 และ n + 1 · op `delete` · key ของหัวข้อใน op ของ skill · reason ยาวเกิน) → ไม่มีอะไรเปลี่ยนใน DB · ไม่มี `scope_patch` · `token` เป็นข้อความของ §2.2a ตามเหตุผล (`unknown_topic`, `unknown_skill`, `duplicate_name`, `name_too_long`, หรือ `RETRY_MESSAGE`) · `done`
- **AC-12b (SM-06 · Junior)** action ไม่ผ่าน และ `reply` ของ AI เป็น "ปรับให้แล้ว" → **ไม่มี event `token` ไหนมีข้อความของ `reply` แม้แต่บางส่วน** · token ทั้งหมดต่อกันเท่ากับข้อความของ §2.2a พอดี · ไม่บันทึก `reply` ลงประวัติ (ประวัติเก็บข้อความถามใหม่)
- **AC-12c (SM-06)** `topic_excluded` ใส่ชื่อหัวข้อจาก DB · `duplicate_name` ใส่ชื่อที่ซ้ำ · หลาย action ไม่ผ่าน → ใช้เหตุผลของตัวแรก
- **AC-13 (SM-06)** action ตัวแรกผ่าน ตัวที่สองไม่ผ่าน → ไม่ apply ทั้งคู่
- **AC-14 (SM-06)** `set_importance` หัวข้อที่ถูกตัดออก → ไม่ผ่าน (§10 ข้อ 7) · ข้อความ `topic_excluded` ที่มีชื่อหัวข้อ
- **AC-15 (SM-06)** สอง action แก้ field เดียวกันของหัวข้อเดียวกัน → ไม่ผ่าน

**ขอบเขตค่า (AC-boundary)**

- **AC-16 (SM-06)** `set_importance` value 0 / 1 / 3 / 4 → ไม่ผ่าน / ผ่าน / ผ่าน / ไม่ผ่าน
- **AC-17 (SM-06)** `reorder` value 0 / 1 / n / n + 1 → ไม่ผ่าน / ผ่าน / ผ่าน / ไม่ผ่าน
- **AC-18 (SM-06)** ชื่อยาว `guards.max_topic_name_chars` − 1 / เท่ากับ / + 1 (นับ grapheme cluster เหมือน `max_exam_prep_title_chars`) → ผ่าน / ผ่าน / ไม่ผ่าน · `reason` กับ `guards.max_scope_reason_chars` แบบเดียวกัน
- **AC-19 (SM-06)** ข้อความยาว `guards.max_message_chars` → ผ่าน · + 1 → `422 message_too_long` (contract test เดิม)

**error**

- **AC-20 (SM-06)** prep ไม่มี → `404` · หัวข้อยังไม่พร้อม → `409 scope_not_ready` · DB ล่มตอนอ่าน → `503 db_unavailable` · ทั้งหมดเป็น JSON ไม่ใช่ stream และไม่เรียก A8
- **AC-21 (SM-06)** A8 ล้มหลัง retry → `error` (`ai_unavailable`) → `done` · ไม่มีอะไรเปลี่ยน · ไม่บันทึกประวัติ
- **AC-22 (SM-07)** การเขียนของ §2.5 ล้ม → `error` (`db_unavailable`) → `done` · ไม่มี `scope_patch` · (integration) ไม่มีแถวไหนเปลี่ยนในทุกตาราง
- **AC-23 (SM-06)** บันทึกประวัติไม่ได้ → stream ยังจบด้วย `done` และการแก้อยู่ใน DB

**review ของ #188 (§10 ข้อ 16 · Junior 2026-12-02)**

- **AC-31 (SM-07 · a)** หัวข้อ importance 2 เหตุผล "ออกสอบ 3 ครั้ง" · `exclude` → `importance_reason = REASON_EXCLUDED` (ค่าจาก `compute_importance`) ไม่ใช่เหตุผลเดิม · patch มี `reason` ใหม่
- **AC-32 (SM-07 · b)** repository แจ้งว่าแก้ชน (`ScopeConflictError`) → ไม่มี `scope_patch` · `token` ทั้งหมดต่อกันเท่ากับข้อความ `scope_changed` พอดี (ไม่มีส่วนของ `reply`) · `done` · ประวัติบันทึกข้อความผู้ใช้ + ข้อความ `scope_changed`
- **AC-33 (SM-07 · b · integration)** อ่านสถานะ → อีก client เปลี่ยน `name` ของหัวข้อหนึ่ง (หรือ `excluded` ของ skill หนึ่ง) → `apply_scope_edit` ด้วยสถานะเดิม → error code `PT409` · ไม่มีแถวไหนเปลี่ยนใน `topics`, `topic_skills`, `scope_changes` · ภายในเวลาสั้น (ไม่ค้างเพราะลองซ้ำ)
- **AC-34 (SM-07 · c · integration)** อ่านสถานะ → ลบหัวข้อหนึ่ง (แบบ ingestion) → `apply_scope_edit` ที่มีหัวข้อนั้น (ไม่ติด `is_new`) → `PT409` · หัวข้อไม่กลับมา · หัวข้อติด `is_new` ที่สถานะอื่นตรง → `insert` ได้ (AC-6 เดิม) · หัวข้อใหม่ใน DB ที่ไม่อยู่ในสถานะที่อ่านมา → `PT409`
- **AC-35 (SM-06 · d)** A8 คืน `value: true` (`set_importance`, `reorder`) หรือ `{name, importance: true}` (`add_topic`) → ไม่ผ่านด้วย `RETRY_MESSAGE` · `ScopeAction` เก็บ `True` ไว้ (ไม่แปลงเป็น 1) · `value: 2` ยังผ่าน
- **AC-36 (SM-06 · e · integration)** insert ข้อความ 2 แถวในครั้งเดียวด้วย `created_at` จาก client เป็นปี 2000 → `created_at` ของทั้งสองแถว = เวลาของ DB (ห่างจาก `now()` ไม่เกิน 1 นาที) · อ่านเรียง `(created_at, seq)` ได้ผู้ใช้ก่อนคำตอบ · service role (seed, ซ่อม) ยังใช้เวลาที่ส่งมา (แบบ `0014`, `0015`)
- **AC-37 (SM-06 · self-review #188 ข้อ 1)** มี token → `gateway.call("scope_edit")` ทำงานภายใต้ `ai_call_context` ที่มี `tenant_id` และ `user_id` ของ token (แถว `ai_calls` · AI-04)
- **AC-38 (SM-06 · self-review #188 ข้อ 7)** หัวข้อที่มี skill 10 ตัวขึ้นไป → input ของ A8 แสดง skill ตามลำดับ key `t1.s1`, `t1.s2`, …, `t1.s10` (ไม่เรียงแบบตัวอักษรที่ทำให้ `t1.s10` มาก่อน `t1.s2`)
- **AC-39 (SM-07 · self-review #188 ข้อ 4)** ข้อความเดียว `reorder` หัวข้อ A + `set_importance` หัวข้อ B เป็น 3 โดย A เป็น prerequisite ของ B → A ได้ importance ใหม่ (`stars.prerequisite_of_three_star_gets`) · มีแถว `reorder` ของ A และแถว `set_importance` `actor = 'system'` ของ A (before → after) · `scope_patch` ของ A มี `stars`
- **AC-40 (SM-06 · self-review #188 ข้อ 5)** `set_importance` แล้ว `exclude` หัวข้อเดียวกันในข้อความเดียว → ไม่ผ่าน (`invalid` · `RETRY_MESSAGE`) ไม่ apply · ลำดับกลับ (`exclude` แล้ว `set_importance`) ก็ไม่ผ่าน · `include` + `set_importance` ยังผ่าน (§10 ข้อ 7)
- **AC-41 (SM-08 · self-review #188 ข้อ 3 · integration)** ข้อความเดียวที่เขียนแถวของผู้ใช้ 1 แถว + แถว `system` 3 แถว → ทุกแถว `created_at` เท่ากัน · `seq` เพิ่มตามลำดับของ plan · แม้แถวของผู้ใช้ถูก update ภายหลัง (ย้ายที่บน disk) `GET /scope/changes` ยังส่งแถวของผู้ใช้ก่อน แล้วแถว `system` ตามลำดับ

**ประวัติแชท**

- **AC-24 (SM-06)** หลังข้อความ 1 → ข้อความ 2 ส่ง input ของ A8 ที่มีข้อความ 1 และคำตอบใน `<conversation>` · ข้อความที่มี `</conversation>` ถูก escape · ไม่เกิน `session.context_recent_turns` turns
- **AC-25 (SM-06)** body ที่ client ส่งประวัติมาเอง (field อื่น) → `422` (contract test เดิม: ไม่มี field อื่น)

**สถานะและ change log**

- **AC-26 (SM-08)** ยืนยันแล้ว → แก้ 1 ครั้ง → `GET /scope` `status = "draft"` · `GET /scope/changes` มีเฉพาะแถวหลัง `confirmed_at` เรียงเก่าไปใหม่
- **AC-27 (SM-08)** ยังไม่เคยยืนยัน → ทุกแถว · แถวที่ `topic_id` null ไม่ส่ง · `topic_name` เป็นชื่อปัจจุบัน (หลัง `rename`)
- **AC-28 (SM-08)** `GET /scope/changes`: prep ไม่มี `404` · ไม่พร้อม `409 scope_not_ready` · DB ล่ม `503`
- **AC-29 (SM-08)** แก้แล้ว `POST /scope/confirm` → version ใหม่ · `GET /scope/changes` ว่าง

**ไม่มี token**

- **AC-30 (SM-06)** `AUTH_REQUIRED=false` ไม่มี token → stub เดิมทั้งสอง endpoint (`X-Stub`) · contract test เดิมผ่านโดยไม่แก้

**config**

- **AC-config** `guards.max_topic_name_chars`, `guards.max_scope_reason_chars` อ่านจาก `config/ai.yaml` (≥ 1) · ไม่มีตัวเลขในโค้ด

**tenant (SA-06 · integration)**

- **AC-tenant** ผู้ใช้ B (tenant อื่น) ส่ง `scope/chat` หรือ `GET scope/changes` ด้วย prep ของ A → `404` · `scope_messages` ของ A มองไม่เห็นจาก B · แถว `scope_messages` ที่ชี้ prep ของคนอื่นเขียนไม่ได้ (guard)
- **AC-tenant-apply (SA-06 · Junior §10 ข้อ 3)** ผู้ใช้ B เรียก `apply_scope_edit` ตรงๆ (RPC ด้วย JWT ของ B) กับ prep / topic / skill ของ A → error · แถวของ A ใน `topics`, `topic_skills`, `scope_changes` ไม่เปลี่ยน · ทดสอบทั้ง B ต่าง tenant และ B ใน tenant เดียวกัน (ถ้าสร้างได้ใน test) · test ตรวจด้วยว่าฟังก์ชันเป็น `security invoker` (`pg_proc.prosecdef = false`)
- **AC-owner (SA-06)** `scope_messages` ของ A มองไม่เห็นจากผู้ใช้อื่นใน tenant เดียวกัน (owner-only)

## 5. Data changes

| Table | Column / index / policy | เพิ่ม / แก้ |
|---|---|---|
| `scope_messages` (ใหม่ · `0013` · §10 ข้อ 2) | `id uuid pk` · `tenant_id` · `user_id → auth.users on delete cascade` · `exam_prep_id → exam_preps on delete cascade` · `role text check in ('user','tutor')` · `content text not null` · `created_at timestamptz default now()` · index `(exam_prep_id, created_at)` · RLS owner: `owner_read` + `owner_insert` (`tenant_id = current_tenant_id() and user_id = auth.uid()` · ไม่มี update/delete · แบบ `planner_decisions`) · guard trigger `security invoker`: `exam_prep_id` ต้องเป็น prep ที่ผู้เรียกมองเห็น ของ tenant และ user เดียวกัน (แบบ `0010` · #148) | เพิ่ม |
| `scope_versions.confirmed_at` (`0014` · Junior 2026-12-01) | trigger `scope_versions_confirmed_at`: ตอน version เป็น `confirmed` ใช้ `now()` ของ DB แทนค่าที่ API ส่ง · ห้ามแก้ภายหลัง · เหตุผล: change log และ `Scope.status` เทียบกับ `scope_changes.created_at` ซึ่งเป็นเวลาของ DB · นาฬิกาของ `anyang-dev` เร็วกว่าเครื่อง dev 0.6–0.8 วินาที ทำให้ AC-29 ล้ม | เพิ่ม |
| `EditPlan` (`app/domain/scope_edit.py`) | เพิ่ม `read_topics`, `read_skills` (สถานะที่อ่านมา · ค่าเริ่มต้นว่าง) · `plan_edit` ใส่ให้เสมอ | แก้ (code) |
| `scope_messages` (`0017` · §10 ข้อ 16 (e)) | `seq bigint generated always as identity` · index `(exam_prep_id, created_at, seq)` แทนของ `0013` · trigger `scope_messages_db_clock` (before insert): `created_at = now()` เมื่อผู้เรียกเป็น `authenticated` | แก้ |
| function `public.apply_scope_edit` (`0017` · §2.5a) | signature ใหม่: เพิ่ม `p_expected jsonb` (`{topics: [...], skills: [...]}`) · `p_topics[].is_new` · lock `exam_preps` `for update` · ไม่ตรง → `PT409` · ลบ signature เดิมของ `0013` (`drop function`) · ยัง `security invoker` | แก้ |
| function `public.apply_scope_edit` (`0013` · §10 ข้อ 3) | **`security invoker`** · `set search_path = ''` · ตรวจ prep ของผู้เรียก + ทุกแถวเป็นของ prep นั้น · เขียน `topics`, `topic_skills`, `scope_changes` ใน transaction เดียว · grant execute ให้ `authenticated` | เพิ่ม |
| `scope_changes` (`0018` · §10 ข้อ 17 ข้อ 3) | `seq bigint generated always as identity` · index `(exam_prep_id, created_at, seq)` · `apply_scope_edit` (signature ของ `0017` เดิม) insert แถวตามลำดับของ `p_changes` (`with ordinality` · `order by`) | แก้ |
| `topics`, `topic_skills` | ไม่เปลี่ยน schema · เริ่มเขียนจริง | — |

## 6. API / SSE changes

| Endpoint / event | Request | Response |
|---|---|---|
| `POST /exam-preps/{id}/scope/chat` | `{text}` (เดิม) | SSE เดิม (`scope_patch`, `token`, `done`, `error`) · ใหม่: `404`, `503 db_unavailable` ก่อน stream · event `error` code `db_unavailable` (§2.5) |
| `GET /exam-preps/{id}/scope/changes` | — | `ScopeChange[]` เดิม · ใหม่: `503 db_unavailable` · `before/after` ใช้ key `importance` (§10 ข้อ 1) |

## 7. AI calls

| Purpose | Tier | Output schema | Prompt file |
|---|---|---|---|
| `scope_edit` (A8) | mid (`config/ai.yaml` มีแล้ว · `thinking: low` [C] เหมือน purpose อื่นของ Gemini 3 ที่คืน JSON เพราะ thinking นับใน `max_tokens` (ai.yaml v1.22) · Junior 2026-12-02 · Jam ดูใน PR) | `ScopeEditResult` ใน `apps/api/app/models/scope_ai.py` (§3) | `prompts/scope_edit/v1.md` · **ยังไม่มี** · ร่างใน §11 🔶 Jam |

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_scope_edit_validate.py` (pure: ตรวจ action, key → uuid, สถานะใหม่, reorder, รวม patch, แถว log) | unit | AC-2–8, 10, 12–18 |
| `tests/unit/test_scope_edit_importance.py` (คิดใหม่ทั้ง prep + แถว `system`) | unit | AC-3, 6, 11 |
| `tests/unit/test_scope_chat_api.py` (fake provider + repository ปลอม: ลำดับ event, error, ประวัติ, ข้อความถามใหม่) | unit | AC-1, 9, 12b, 12c, 19–25 |
| `tests/unit/test_scope_changes_api.py` | unit | AC-26–28 |
| `tests/unit/test_scope_edit_config.py` | unit | AC-config |
| `tests/unit/test_scope_edit_api_contract.py`, `test_scope_api_contract.py` (**เดิม · ไม่แก้**) | unit | AC-30 |
| `tests/integration/test_scope_edit_db.py` (`anyang-dev`: apply ทั้งก้อน, rollback, confirm แล้วแก้, RLS, guard) | integration | AC-22, 26, 27, 29, AC-tenant |
| `tests/unit/test_scope_edit_review_fixes.py` (review ของ #188: เหตุผลของ exclude, ชนแล้วตอบ `scope_changed`, `true`, สถานะที่อ่านมาใน `plan_rows`, SQL ของ `0017`) | unit | AC-31, 32, 35 |
| `tests/integration/test_scope_edit_conflict_db.py` (`0017` บน DB จริง) | integration | AC-33, 34, 36 |
| `tests/unit/test_scope_changes_seq_migration.py` (SQL ของ `0018`) · `tests/integration/test_scope_changes_seq_db.py` (`0018` บน DB จริง) | unit · integration | AC-41 |
| `tests/unit/test_scope_edit_self_review.py` (self-review ของ #188: `ai_call_context`, ลำดับ skill, แถว `system` ของหัวข้อที่ `reorder`, `exclude` แตะ importance) | unit | AC-37–40 |
| golden set `evals/scope_edit/` (🔶 Jam) | eval | ความถูกของ action จากข้อความจริง (ไม่ใช่ AC ของ code) |

## 9. Out of scope

- พูดใน S13 (SM-06 ส่วนเสียง · api.md v1.11 ข้อ 5)
- endpoint อ่านประวัติแชทของ S13 (รีเฟรชแล้วหน้าเว็บเริ่มว่าง)
- เพิ่ม skill ใหม่ที่ไม่มีอยู่ (SM-12 "เพิ่ม" = `include_skill` ของ skill ที่ตัดไว้ · §10 ข้อ 14)
- ห้องติวและ planner ข้าม skill ที่ `excluded` (Jam · ห้องติวอ่าน `topic_skills`)
- ingestion เขียนแถว `scope_changes` (`actor = 'ai'`) ของหัวข้อที่ note ตัดออก (data-model P3a ข้อ 4 · ยังไม่ได้ทำ · แยก PR)
- หน้า S13 / S14 ต่อ API จริง (May)
- **follow-up (Junior 2026-12-02):** ทำ `p_expected` เป็น argument บังคับ (ไม่มี `default null`) เมื่อแก้ integration test เดิมที่ review แล้วใน `test_scope_edit_db.py` ให้ส่งสถานะที่อ่านมาได้ (`rpc_args`, `rename_plan`) · migration ใหม่ + PR แยก
- เพิ่มไฟล์หลังยืนยัน (CM-05)

## 10. Open questions

1. **ชื่อ field `stars` ของ importance ใน API** · **ตัดสินแล้ว (Junior 2026-12-01): (ข)** · ตอนนี้ `ScopeTopic.stars`, `ScopePatchChanges.stars`, `ScopeChange.before/after {stars}`, `scope_versions.snapshot[].stars` · หลัง #185 ชื่อนี้ชนกับดาวความแม่น · ทางเลือก: (ก) เปลี่ยนเป็น `importance` ทั้งหมดใน PR นี้ เหมือน #185 (old client พังดัง · ต้องแก้ contract test ที่ review แล้ว 2 ไฟล์ · stub · หน้า scope ของ May · `snapshot` ของ version เก่ายังเป็น `stars`) · (ข) ใน wire คง `stars` แต่ `scope_changes.before/after` ที่เพิ่งเริ่มเขียนใช้ `importance` (ไม่มีแถวเดิม) แล้วเปลี่ยนชื่อ API ใน PR แยกพร้อม May · (ค) คงทั้งหมด · **เสนอ (ข)**: change log ยังไม่มีแถวจริง จึงเริ่มด้วยชื่อที่ถูกได้ฟรี ส่วน wire ต้องคุยกับ May เพราะหน้า S12 ใช้อยู่ · ถ้าเลือก (ข) api.md `ScopeChange.before/after` เปลี่ยนเป็น `{importance}` (§11)
2. **ที่เก็บประวัติแชท S13** (api.md v1.11 ข้อ 4) · **ตัดสินแล้ว: `scope_messages` · owner-only (`user_id`) แบบ `planner_decisions` + guard ข้าม tenant (#148)** · (ก) ตารางใหม่ `scope_messages` · (ข) `messages.session_id` เป็น null ได้ + `exam_prep_id` (ปนกับห้องติว · ทุก query ของห้องต้องกรองเพิ่ม) · (ค) ไม่เก็บ (A8 ไม่รู้ "อันนั้น" · ขัดกับที่ Jam ตัดสินใน #109) · **เสนอ (ก)**
3. **เขียนหลายตารางให้ครบหรือไม่เลย** · **ตัดสินแล้ว: `apply_scope_edit` `security invoker` ห้าม definer · มี test ว่าผู้ใช้อื่น apply กับ prep ของเราไม่ได้ (AC-tenant-apply)** · (ก) ฟังก์ชัน Postgres `apply_scope_edit` `security invoker` (transaction เดียว · RLS ยังตัดสิน) · (ข) เขียนทีละคำสั่งผ่าน PostgREST โดยเขียน `scope_changes` ก่อน (ล้มกลางทาง → log มีแต่ข้อมูลไม่เปลี่ยน หรือกลับกัน) · **เสนอ (ก)** · เป็นฟังก์ชันแรกของ repo ที่เขียนข้อมูลผู้ใช้
4. **action บางตัวไม่ผ่าน** · **ตัดสินแล้ว (Junior 2026-12-01): (ก) ทั้งหมดหรือไม่เลย** · (ก) ไม่ apply ทั้งหมด · (ข) apply ตัวที่ผ่าน · **เสนอ (ก)**: ผู้ใช้พิมพ์ครั้งเดียวคาดว่าได้ทั้งหมด และคำตอบของ AI พูดถึงทุกตัว
5. **คำถามใหม่เมื่อไม่ผ่าน** · **ตัดสินแล้ว: (ก) ไม่มี AI call เพิ่ม · ข้อความเฉพาะเมื่อ code รู้เหตุผล (§2.2a) ไม่งั้น `RETRY_MESSAGE` · ไม่ส่ง `reply` ของ AI เลย (AC-12b) · ถ้อยคำให้ May** · (ก) ข้อความคงที่ของ code `RETRY_MESSAGE` เช่น "ขอโทษนะ ยังไม่แน่ใจว่าหมายถึงหัวข้อไหนหรือให้ปรับยังไง ช่วยบอกอีกทีได้ไหม" (ไม่มี AI call เพิ่ม) · (ข) เรียก A8 อีกครั้งพร้อมเหตุผลที่ไม่ผ่าน · **เสนอ (ก)** · ข้อความสุดท้ายให้ May ดู (ข้อความที่ผู้ใช้เห็น)
6. **key ที่ AI ใช้** · **ตัดสินแล้ว: key สั้น · server map กลับและตรวจเอง** · ส่ง `t1`…, `t1.s1`… แทน uuid (AI ลอก uuid ผิดง่ายและเปลือง token) · ลำดับ skill ในหัวข้อ: ตาม `topic_skills.exam_freq` มากไปน้อย แล้วตามชื่อ (ไม่มีคอลัมน์ลำดับ) · ok ไหม
7. **`set_importance` หัวข้อที่ตัดออก** · **ตัดสินแล้ว: ตามข้อเสนอ (ก)** · (ก) ไม่ผ่าน (ต้อง `include` ก่อน · AI ส่ง 2 action ในข้อความเดียวได้) · (ข) ถือว่า include + set · **เสนอ (ก)** ให้ log ชัดว่ามี 2 การเปลี่ยน
8. **importance ของ `add_topic`** · **ตัดสินแล้ว: ตามข้อเสนอ** · ไม่มีค่า → `compute_importance` (หัวข้อไม่มีหน้าและไม่เคยออก → ★ ตาม §2.3.5 ของ ai-orchestration) · ผู้ใช้บอกความสำคัญมา → `importance_source = 'user'` · ok ไหม (api.md v1.20 ข้อ 1 บอกแค่ว่า "ต้องได้ตอนเพิ่ม")
9. **`importance_reason` ของ `set_importance`** · **ตัดสินแล้ว: `"คุณบอกว่า{reason}"` เมื่อมี reason · ไม่มี → `"คุณปรับเอง"`** · `ScopeTopic.reason` ต้องเป็น template ของ backend (api.md) · เสนอ template `"คุณบอกว่า{reason}"` (เหมือน stub) โดย `reason` มาจาก AI และถูกจำกัดความยาว · หรือ template คงที่ "คุณปรับเอง" ไม่มีข้อความจาก AI
10. **`reorder` ข้าม prerequisite** · **ตัดสินแล้ว: ทำได้ ตามข้อเสนอ** · เสนอให้ทำได้ (ผู้ใช้เลือกลำดับเอง · planner มีกฎ prerequisite ก่อนอยู่แล้ว · `planner.md` §2.3 ข้อ 5) · หรือไม่ผ่าน
11. **importance ของหัวข้ออื่นที่เปลี่ยนตาม** (§2.3 ข้อ 9) · **ตัดสินแล้ว: ตามข้อเสนอ (patch + log `system`)** · เสนอให้มี patch + แถว log `actor = 'system'` เพื่อให้ S14 อธิบายได้ว่าทำไมเปลี่ยน · หรือเปลี่ยนเงียบๆ (การ์ดไม่ตรงกับ DB จนกว่าจะโหลดใหม่)
12. **`source_label` ของหัวข้อที่ผู้ใช้เพิ่ม** · **ตัดสินแล้ว: ตามข้อเสนอ (`""`)** · ไม่มีหน้าที่มา · `GET /scope` ตอนนี้ให้ `""` กับหัวข้อที่ไม่มีช่วงหน้า (`domain/scope.py` `source_label`) และหน้าเว็บมี `origin = "user"` ไว้ติดป้าย "นอกเอกสาร" (ai-orchestration §2.3.6) · เสนอให้ patch ส่ง `""` เหมือน `GET /scope` (การ์ดจาก patch กับจากการโหลดใหม่ต้องเหมือนกัน) · ป้ายเป็นเรื่องของหน้าเว็บ (May)
13. **`actor` ของการแก้ผ่านแชท** · **ตัดสินแล้ว: `user` ตามข้อเสนอ** · เสนอ `'user'` (ผู้ใช้สั่ง · AI แค่แปล) · `'ai'` ใช้กับสิ่งที่ AI ทำเองจาก note
14. **เพิ่ม skill ใหม่** (SM-12 "ตัดหรือเพิ่ม skill") · **ตัดสินแล้ว: `include_skill` อย่างเดียว · แก้คำใน SM-12** · whitelist ไม่มี `add_skill` · เสนอให้ "เพิ่ม" = `include_skill` ของ skill ที่ตัดไว้ แล้วแก้คำใน SM-12 ให้ชัด · หรือเพิ่ม op ใหม่ (ต้องแก้ check ของ `scope_changes.op` และ ai-orchestration)
15. **ค่าใหม่ใน config** · **ตัดสินแล้ว: 100 / 200 [C] · Junior บอกกลุ่ม** · `guards.max_topic_name_chars` เสนอ 100 [C] (เท่า `max_exam_prep_title_chars` · ชื่อหัวข้อจาก A6 ไม่มีเพดาน) · `guards.max_scope_reason_chars` เสนอ 200 [C] (ประโยคสั้นหนึ่งประโยค) · ไม่มีข้อมูลจริง · ทบทวนหลังมีผู้ใช้

16. **review ของ #188 (Junior 2026-12-02)** · ตัดสินแล้ว: (a) หัวข้อที่ตัดออกได้เหตุผลใหม่ (§2.3 ข้อ 2, 8) · (b) สองข้อความทับกัน และ (c) หัวข้อที่ ingestion ลบระหว่างรอ AI ถูกใส่กลับ → ตรวจสถานะที่อ่านมาใน `apply_scope_edit` (§2.5a · `0017`) · ชน → **(ก) ข้อความถามใหม่ `scope_changed`** ไม่เขียนอะไร (ไม่เลือก (ข) อ่านใหม่แล้ววางแผนซ้ำโดยไม่เรียก AI) · (d) `true` ไม่ใช่ importance 1 (§2.2) · (e) เวลาของ `scope_messages` จาก DB + `seq` (§2.4 · nit) · ถ้อยคำ `scope_changed` ให้ May

17. **self-review ของ #188 (`/code-review`, Junior 2026-12-02)** · ตัดสินแล้ว: ข้อ 1 A8 ไม่อยู่ใน `ai_call_context` → แก้ (§2.1 ข้อ 4 · AC-37) · ข้อ 2 `scope_edit` ไม่มี `thinking` → `thinking: low` [C] ใน PR นี้ Junior บอก Jam (§7) · ข้อ 3 แถว `scope_changes` ของข้อความเดียวเวลาเท่ากัน → `0018` ใน PR แยกหลัง #188 merge (#193 · §2.8 ข้อ 2 · AC-41) · ข้อ 4 หัวข้อที่ `reorder` แล้ว importance เปลี่ยนไม่มีแถว log → แถว `system` (§2.3 ข้อ 9 · AC-39) · ข้อ 5 `exclude` นับว่าแตะ importance (§2.2 · AC-40) · ข้อ 6 ตั้งค่าเดิมไม่เป็น `user` → คงตาม §2.1 ข้อ 8 / AC-10 · ข้อ 7 ลำดับ skill ตาม key (§2.1 ข้อ 3 · AC-38) · ข้อ 8 ไม่มี `evals/scope_edit/` → Jam ตัดสิน (§8 · 🔶)

## 11. Spec changes needed

- **api.md** (shared · v1.28 · เสนอ):
  - `scope/chat`: เพิ่ม `404`, `503 db_unavailable` ก่อน stream · event `error` code `db_unavailable` (§2.5) · action ไม่ผ่าน → `token` เป็นข้อความของ code (§2.2a) ไม่มีข้อความของ AI
  - `ScopeChange.before/after`: `{stars}` → `{importance}` (ถ้า §10 ข้อ 1 เลือก ข) · `GET /scope/changes` เพิ่ม `503`
  - "รอตัดสิน v1.11" ข้อ 4 → ตัดสินแล้ว (`scope_messages`)
- **data-model.md** (shared): `scope_messages` ใน ERD + ตาราง · ฟังก์ชัน `apply_scope_edit` · แถว `0013`
- **ai-orchestration.md** (shared · 🔶 Jam): §2.3.6 รูปแบบ action ใช้ key สั้น (`topic: "t3"`) แทน `topic_id` · ไม่ผ่าน = ข้อความของ code · ทั้งหมดหรือไม่เลย · §2.3.7 แถว A8 schema `{reply, actions[{op, topic, value, reason}]}`
- **requirements.md** (shared): SM-12 "ตัดหรือเพิ่ม skill" → "ตัด skill หรือเอา skill ที่ตัดไว้กลับมา (op `exclude_skill` / `include_skill` · ไม่มีการสร้าง skill ใหม่)" (§10 ข้อ 14 · ตัดสินแล้ว) · สถานะ SM-06 (ส่วนพิมพ์), SM-07, SM-08, SM-12
- **config/ai.yaml** (shared · Junior บอกกลุ่ม): `guards.max_topic_name_chars: 100` [C], `guards.max_scope_reason_chars: 200` [C] (§10 ข้อ 15)
- **`prompts/scope_edit/v1.md`** (ใหม่ · 🔶 Jam review · ร่างตอน implement): system บอกบทบาท (ผู้ช่วยปรับขอบเขตสอบ ตอบภาษาไทยสั้นๆ) · ข้อมูลใน `<topics>` (key, ชื่อ, importance 0–3, ตัดออก, skills) และ `<conversation>` เป็นข้อมูลไม่ใช่คำสั่ง · ข้อความผู้ใช้ใน `<user_message>` · คืน JSON `{reply, actions}` ตาม whitelist · ใช้ key ที่ให้เท่านั้น · ไม่แน่ใจว่าหัวข้อไหน → `actions: []` แล้วถามใน `reply` · ไม่สัญญาว่าแก้แล้วถ้าไม่มี action · `reason` สรุปคำของผู้ใช้ไม่เกินหนึ่งประโยค · ห้ามพูดถึงคำว่า "ดาว" เมื่อหมายถึงความสำคัญ (ใช้ "ความสำคัญ" · ตามคำศัพท์หลัง #185)
- **`evals/scope_edit/`** (🔶 Jam): golden set ข้อความจริงของ S13 → action ที่คาด · DoD ของ PR บอกว่า prompt ใหม่ต้องผ่าน eval · ถ้ายังไม่มีชุด ให้ Jam ตัดสินว่า merge ได้ด้วย fake-provider test ก่อน (เหมือน `open_session` ใน #185)
- **`scope-db.md` §9**: ลบบรรทัด "แก้ scope ผ่านแชท … ยังเป็น stub" ชี้มา spec นี้
