# 3.9 ฐานข้อมูลและการแยกข้อมูลผู้ใช้ · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 และ THAI2 มี ER diagram หนึ่งรูป แล้วมีตาราง data dictionary ต่อตาราง (ชื่อคอลัมน์ · ประเภทข้อมูล · Key · คำอธิบาย) พร้อมย่อหน้าอธิบายหนึ่งย่อหน้าต่อตาราง
- **ปรับใช้กับเรา:** ER diagram เฉพาะส่วนหลัก 10 ตาราง (รูป 3.9) + ตารางสรุปทั้ง 28 ตารางตามกลุ่ม · data dictionary เฉพาะ 5 ตารางที่เก็บเส้นทางการเรียนและความก้าวหน้า (ตอบคอมเมนต์ข้อ 1) · ตารางที่เหลืออยู่ในภาคผนวก (Jam ตัดสิน 28 พ.ย.) · เพิ่มหัวข้อการแยกข้อมูลระหว่าง tenant ซึ่งตัวอย่างไม่มี แต่เป็นงานที่ทีมออกแบบและทดสอบเอง (คอมเมนต์ข้อ 2)
- **หัวข้อนี้เป็นของ Junior** ตาม outline · ผมร่างจาก `supabase/migrations/` 0001–0009 และ `specs/system/data-model.md` v1.8 ให้ก่อน
- **รูป 3.9 ร่างเป็น SVG แล้ว** (`docs/report/figures/fig-3-9-erd.svg` · Claude 30 พ.ย.)

---

## 3.9 ฐานข้อมูลและการแยกข้อมูลผู้ใช้

ระบบเก็บข้อมูลใน PostgreSQL ของ Supabase มีทั้งหมด 28 ตาราง สร้างและแก้ไขผ่านไฟล์ migration ที่เรียงลำดับไว้ 9 ไฟล์ โดยไม่แก้ไฟล์เดิม การเปลี่ยนโครงสร้างทุกครั้งจึงตรวจย้อนหลังได้และสร้างฐานข้อมูลใหม่ได้เหมือนเดิมทุกครั้ง ตารางแบ่งเป็น 7 กลุ่มตามตารางที่ 3.22

ตารางที่ 3.22 กลุ่มของตารางในฐานข้อมูล

| กลุ่ม | ตาราง | หน้าที่ |
|---|---|---|
| Tenant | `tenants`, `org_units`, `memberships` | แยกข้อมูลของผู้ใช้แต่ละราย และเตรียมไว้สำหรับสถาบัน |
| ผู้ใช้ | `profiles`, `tutor_profiles`, `buddy_profiles` | ข้อมูลผู้ใช้และค่าของ AI Tutor และ AI Buddy |
| เอกสาร | `exam_preps`, `materials`, `material_pages`, `chunks`, `ingestion_jobs` | การเตรียมสอบ ไฟล์ ข้อความรายหน้า ส่วนย่อยพร้อม embedding และความคืบหน้าของการนำเข้า |
| ขอบเขต | `topics`, `topic_skills`, `topic_sources`, `topic_chunks`, `past_exam_questions`, `scope_changes`, `scope_versions` | หัวข้อ ทักษะย่อย หน้าที่มา ข้อสอบเก่ารายข้อ ประวัติการแก้ และขอบเขตฉบับที่ยืนยันแล้ว |
| การติว | `tutor_sessions`, `messages`, `problems`, `attempts` | บทสนทนา โจทย์พร้อมเฉลย และผลตรวจของทุกคำตอบ |
| ความก้าวหน้า | `topic_progress`, `user_stats` | ความเข้าใจรายหัวข้อ รอบทบทวน และเวลาเฉลี่ยต่อโจทย์ |
| บันทึก | `planner_decisions`, `buddy_events`, `checker_disagreements`, `ai_calls` | เหตุผลของการตัดสินใจ การพูดของ AI Buddy กรณีที่ LLM ขัดกับ SymPy และต้นทุนของการเรียก AI |

รูปที่ 3.9 แสดงความสัมพันธ์ของตารางส่วนหลัก ตั้งแต่การเตรียมสอบจนถึงผลตรวจคำตอบ

![รูปที่ 3.9](../figures/fig-3-9-erd.svg)

รูปที่ 3.9 แผนภาพความสัมพันธ์ของข้อมูลส่วนหลัก (ER Diagram)

จากรูปที่ 3.9 การเตรียมสอบหนึ่งรายการ (`exam_preps`) มีหลายไฟล์ (`materials`) หลายหัวข้อ (`topics`) และหลาย session ของการติว (`tutor_sessions`) ข้อสอบเก่ารายข้อ (`past_exam_questions`) ชี้ไปยังไฟล์ที่มาและหัวข้อที่จับคู่ได้ ซึ่งใช้คำนวณดาวความสำคัญ ในแต่ละ session ระบบสร้างโจทย์ (`problems`) ของหัวข้อหนึ่ง และทุกคำตอบของผู้เรียนถูกบันทึกเป็นหนึ่งแถวใน `attempts` ส่วน `topic_progress` เก็บสถานะล่าสุดของผู้เรียนในแต่ละหัวข้อ ซึ่งคำนวณจาก `attempts` ด้วย learning model ในหัวข้อ 3.7

### 3.9.1 พจนานุกรมข้อมูลของตารางหลัก

ตารางที่ 3.23 ถึง 3.27 แสดงคอลัมน์ของ 5 ตารางที่เก็บเส้นทางการเรียนและความก้าวหน้าของผู้เรียน ตารางที่เหลืออยู่ในภาคผนวก ทุกตารางมีคอลัมน์ `tenant_id` (uuid, FK → `tenants`) ซึ่งไม่ได้แสดงซ้ำในตาราง

**ตาราง `exam_preps`** เก็บการเตรียมสอบหนึ่งครั้งของผู้เรียน และชี้ไปยังขอบเขตฉบับที่ยืนยันแล้ว

ตารางที่ 3.23 พจนานุกรมข้อมูลของตาราง exam_preps

| คอลัมน์ | ประเภทข้อมูล | Key | คำอธิบาย |
|---|---|---|---|
| `id` | uuid | PK | รหัสการเตรียมสอบ |
| `user_id` | uuid | FK | ผู้เรียนเจ้าของ |
| `title` | text | | ชื่อการสอบ |
| `subject` | text | | ชื่อรายวิชา (ไม่บังคับ) |
| `exam_date` | date | | วันสอบ ใช้คำนวณจำนวนวันที่เหลือ |
| `daily_minutes` | integer | | เวลาติวต่อวันที่ผู้เรียนระบุ (ไม่บังคับ) |
| `status` | text | | `active` หรือ `archived` |
| `active_scope_version_id` | uuid | FK | ขอบเขตฉบับที่ยืนยันแล้ว |
| `created_at` | timestamptz | | เวลาที่สร้าง |

**ตาราง `topics`** เก็บหัวข้อของการเตรียมสอบที่ได้จากการนำเข้าเอกสาร (หัวข้อ 3.5) พร้อมลำดับการเรียนและดาวความสำคัญ

ตารางที่ 3.24 พจนานุกรมข้อมูลของตาราง topics

| คอลัมน์ | ประเภทข้อมูล | Key | คำอธิบาย |
|---|---|---|---|
| `id` | uuid | PK | รหัสหัวข้อ |
| `exam_prep_id` | uuid | FK | การเตรียมสอบที่หัวข้อนี้อยู่ |
| `name` | text | | ชื่อหัวข้อ |
| `order_index` | integer | | ลำดับการเรียน |
| `prereq_ids` | uuid[] | | รหัสของหัวข้อพื้นฐาน |
| `importance` | smallint | | ดาวความสำคัญ 0 ถึง 3 |
| `importance_reason` | text | | เหตุผลของดาวที่แสดงต่อผู้เรียน |
| `importance_source` | text | | `computed` (โปรแกรมคำนวณ) หรือ `user` (ผู้เรียนแก้เอง) |
| `signal_r` | numeric | | สัดส่วนการออกสอบ $r_t$ (สมการที่ 3.1) |
| `origin` | text | | `doc` (มาจากเอกสาร) หรือ `user` (ผู้เรียนเพิ่ม) |
| `status` | text | | `draft`, `confirmed` หรือ `excluded` |
| `created_at` | timestamptz | | เวลาที่สร้าง |

**ตาราง `problems`** เก็บโจทย์ทุกข้อที่ระบบส่งให้ผู้เรียน พร้อมเฉลยที่ผ่านการตรวจด้วย SymPy แล้ว

ตารางที่ 3.25 พจนานุกรมข้อมูลของตาราง problems

| คอลัมน์ | ประเภทข้อมูล | Key | คำอธิบาย |
|---|---|---|---|
| `id` | uuid | PK | รหัสโจทย์ |
| `session_id` | uuid | FK | session ที่ส่งโจทย์ |
| `topic_id` | uuid | FK | หัวข้อของโจทย์ |
| `skill_id` | uuid | FK | ทักษะย่อยของโจทย์ |
| `source` | text | | ที่มาของโจทย์ ได้แก่ สร้างใหม่ ข้อสอบเก่า หรือเอกสาร |
| `source_ref` | uuid | | รหัสของข้อมูลต้นทาง |
| `text` | text | | ตัวโจทย์ |
| `reference_answer` | text | | เฉลย ไม่ส่งถึงผู้เรียนก่อนโจทย์จบ |
| `solution_steps` | jsonb | | วิธีทำตามชีท |
| `answer_format` | text | | รูปแบบของคำตอบ (หัวข้อ 3.8.1) |
| `verified` | boolean | | เฉลยผ่านการตรวจด้วย SymPy แล้ว |
| `difficulty` | smallint | | ความยาก 1 ถึง 3 |
| `purpose` | text | | `probe`, `practice`, `verify` หรือ `review` |
| `ended_at` | timestamptz | | เวลาที่โจทย์จบ (ว่าง = ยังรอคำตอบ) |
| `working_steps` | integer | | จำนวนขั้นที่ถูกของคำตอบที่ยังไม่จบ |
| `created_at` | timestamptz | | เวลาที่สร้าง |

**ตาราง `attempts`** เก็บผลตรวจของทุกคำตอบ เป็นข้อมูลที่ learning model ใช้คำนวณความเข้าใจ และใช้ปรับค่า parameter ของ BKT หลังการทดสอบ Alpha

ตารางที่ 3.26 พจนานุกรมข้อมูลของตาราง attempts

| คอลัมน์ | ประเภทข้อมูล | Key | คำอธิบาย |
|---|---|---|---|
| `id` | uuid | PK | รหัสคำตอบ |
| `user_id` | uuid | FK | ผู้เรียน |
| `problem_id` | uuid | FK | โจทย์ |
| `topic_id` | uuid | FK | หัวข้อ |
| `skill_id` | uuid | FK | ทักษะย่อย |
| `answer_text` | text | | คำตอบที่ผู้เรียนยืนยัน |
| `verdict` | text | | ผลตรวจ 4 แบบ (หัวข้อ 3.8.5) |
| `is_correct` | boolean | | ค่าที่ BKT ใช้ จริงเฉพาะผล "ถูก" |
| `final_answer_correct` | boolean | | คำตอบสุดท้ายมีค่าเท่าเฉลยหรือไม่ |
| `error_type` | text | | ประเภทความผิด 6 ประเภท |
| `first_wrong_line` | integer | | บรรทัดแรกที่ผิด |
| `evidence` | text | | เหตุผลของการจำแนกประเภทความผิด |
| `method` | text | | `doc` (วิธีตามชีท) หรือ `other` (วิธีอื่น) |
| `decided_by` | text | | ผู้ตัดสินถูกหรือผิด `sympy` หรือ `llm` |
| `confidence` | numeric | | ค่าความมั่นใจเมื่อ LLM ตัดสิน |
| `independent` | boolean | | ผู้เรียนทำเองหรือไม่ BKT ใช้เฉพาะแถวที่เป็นจริง |
| `overridden` | boolean | | ผลถูกแก้หลังผู้เรียนแย้งหรือไม่ |
| `seconds_to_answer` | integer | | เวลาที่ใช้ตอบ ใช้ประมาณเวลาต่อโจทย์ของ planner |
| `created_at` | timestamptz | | เวลาที่ตอบ |

**ตาราง `topic_progress`** เก็บสถานะล่าสุดของผู้เรียนในแต่ละหัวข้อ หนึ่งแถวต่อผู้เรียนหนึ่งคนต่อหัวข้อ

ตารางที่ 3.27 พจนานุกรมข้อมูลของตาราง topic_progress

| คอลัมน์ | ประเภทข้อมูล | Key | คำอธิบาย |
|---|---|---|---|
| `user_id` | uuid | PK, FK | ผู้เรียน |
| `topic_id` | uuid | PK, FK | หัวข้อ |
| `exam_prep_id` | uuid | FK | การเตรียมสอบ |
| `mastery` | numeric | | ค่าความเข้าใจจาก BKT ก่อนเพดาน |
| `level` | text | | `not_started`, `weak`, `developing` หรือ `passed` |
| `d_max` | smallint | | ความยากสูงสุดที่ทำถูกเอง ใช้คำนวณเพดาน (สมการที่ 3.2) |
| `stage` | text | | ขั้นการสอนของหัวข้อ (หัวข้อ 3.6.2) |
| `skill_coverage` | jsonb | | จำนวนคำตอบที่ทำถูกเองของแต่ละทักษะย่อย |
| `attempts_n`, `correct_n` | integer | | จำนวนคำตอบและจำนวนที่ถูก |
| `error_counts` | jsonb | | จำนวนความผิดแยกตามประเภท |
| `fail_streak` | integer | | จำนวนครั้งที่ผิดติดกัน ใช้ตัดสินการพักทักษะ |
| `review_step`, `next_review_at` | integer, date | | รอบทบทวนปัจจุบันและวันที่ต้องทบทวน (หัวข้อ 3.7.4) |
| `parked_reason`, `parked_at` | text, timestamptz | | เหตุผลและเวลาที่พักหัวข้อ |
| `last_seen_at` | timestamptz | | เวลาที่ทำหัวข้อนี้ล่าสุด |

### 3.9.2 การแยกข้อมูลระหว่างผู้ใช้

ระบบออกแบบเป็น multi-tenant ตั้งแต่แรก ข้อมูลของผู้ใช้แต่ละรายอยู่ใน tenant ของตนเอง และการแยกข้อมูลบังคับที่ระดับฐานข้อมูล ไม่ได้พึ่งโค้ดของ backend เพียงอย่างเดียว ดังนี้

- **tenant ถูกสร้างอัตโนมัติ:** เมื่อสมัครสมาชิก trigger ของฐานข้อมูลสร้าง tenant ส่วนตัว สมาชิกภาพ และข้อมูลผู้ใช้ให้ทันที
- **รหัส tenant อยู่ใน token:** Supabase Auth ใส่รหัส tenant ลงใน JWT ของผู้ใช้ และ backend อ่านหรือเขียนฐานข้อมูลด้วย token ของผู้ใช้ทุกครั้ง
- **Row-Level Security ทุกตาราง:** ทุกตารางเปิด Row-Level Security ตาราง 19 ตารางใช้นโยบายที่อนุญาตเฉพาะแถวที่ `tenant_id` ตรงกับ tenant ใน token และตารางข้อมูลส่วนตัว 8 ตาราง เช่น `exam_preps`, `attempts` และ `topic_progress` ตรวจเพิ่มว่า `user_id` ตรงกับผู้ใช้ใน token ด้วย นโยบายเดียวกันใช้กับทั้งการอ่านและการเขียน ผู้ใช้จึงสร้างแถวที่อ้างว่าเป็นของ tenant อื่นไม่ได้
- **ไฟล์แยกตาม tenant:** ไฟล์ใน Storage เก็บในโฟลเดอร์ที่ขึ้นต้นด้วยรหัส tenant และรหัสการเตรียมสอบ นโยบายของ Storage ให้อ่านได้เฉพาะโฟลเดอร์ของ tenant ตนเอง และ trigger ของฐานข้อมูลไม่ให้ผู้ใช้ตั้งหรือแก้ที่อยู่ของไฟล์เอง
- **งานเบื้องหลัง:** งานนำเข้าเอกสารใช้สิทธิ์ของระบบซึ่งไม่ผ่าน Row-Level Security จึงใส่รหัส tenant เองทุกแถว และตรวจที่อยู่ของไฟล์ก่อนอ่าน (หัวข้อ 3.5.4)

คณะผู้จัดทำพิสูจน์การแยกข้อมูลด้วย integration test ที่สร้างผู้ใช้จริง 2 คน แต่ละคนมี tenant ของตนเอง แล้วใช้ token ของผู้ใช้คนแรกพยายามอ่าน เพิ่ม แก้ไข และลบข้อมูลของผู้ใช้คนที่สองในตาราง `exam_preps`, `attempts`, `messages` และ `topic_sources` test ผ่านเมื่อผู้ใช้คนแรกเห็นเฉพาะข้อมูลของตนเอง การเพิ่มถูกปฏิเสธ และข้อมูลของผู้ใช้คนที่สองไม่เปลี่ยน ปัจจุบันมี test ที่ตรวจการแยกข้อมูล (SA-06) 76 ฟังก์ชัน ทั้งระดับฐานข้อมูล API งานเบื้องหลัง และ Storage ทุก test รันใน CI กับฐานข้อมูลที่สร้างใหม่จาก migration ทุกไฟล์ในทุก pull request (หัวข้อ 3.3.5) และ CI ถูกตั้งให้ล้มแทนการข้าม test เมื่อไม่มีฐานข้อมูลให้ทดสอบ

---

## ที่มา (ตรวจกับโค้ดบน `main` 30 พ.ย.)

| ข้อความ | ที่มา | |
|---|---|---|
| 28 ตาราง · 9 migration | `grep "create table public."` ใน `supabase/migrations/` = 28 · `0001`–`0009` | ✔ |
| ตาราง 3.22 | `data-model.md` "ตารางตาม flow" + `topic_sources` (`0003`) | ✔ |
| รูป 3.9 | คอลัมน์จาก `0001_init.sql` · FK ตามรูป 2–3 ของ `data-model.md` · `attempts.topic_id → topics` มีแต่ไม่ได้ลากเส้น (ทับกล่อง problems) · `scope_versions` ไม่อยู่ในรูป | ✔ |
| ตาราง 3.23–3.27 | `0001_init.sql` + `0006` (`problems.ended_at`, `working_steps`) + `0007` (`topic_progress.d_max`) | ✔ |
| `stage`, `skill_coverage`, `review_step`, `parked_*` | มีคอลัมน์แล้ว · โค้ดยังไม่เขียน (stage machine, spacing ยังไม่ต่อ · 3.6, 3.7) | ⚠ ใส่ใน dictionary เพราะเป็น schema จริง · Junior ตัดสินว่าจะหมายเหตุไหม |
| trigger สมัครสมาชิก | `handle_new_user` (`0001`) | ✔ |
| JWT claim | `custom_access_token_hook` · `current_tenant_id()` อ่าน `auth.jwt() ->> 'tenant_id'` | ✔ |
| 19 + 8 นโยบาย | `create policy tenant_rows` 19 ครั้ง · `owner_rows` 8 ตาราง (profiles, tutor_profiles, buddy_profiles, exam_preps, tutor_sessions, attempts, topic_progress, user_stats) · `tenant_read` บน `tenants` · `memberships` ใช้ tenant_rows ด้วย | ✔ |
| Storage | `0008_materials_storage.sql` (policy 3 ตัว) · `0009_materials_path_guard.sql` | ✔ |
| test การแยกข้อมูล | `tests/integration/test_rls_isolation.py` `test_SA06_tenant_isolation` (parametrize 4 ตาราง) · `grep "def test_SA06"` ใน `apps/api/tests` = 76 · `RuntimeError` เมื่อ `CI` ไม่มี env ("CI must never silently skip the isolation proof") · `.github/workflows/ci.yml` job `api-integration` | ✔ |

## คำถามสำหรับร่างนี้

1. **Junior ตรวจ:** หัวข้อนี้เป็นของ Junior · ตรวจว่าการเลือก 5 ตารางหลัก รูป 3.9 และคำอธิบาย RLS ถูกต้อง และคอลัมน์ที่ยังไม่มีโค้ดเขียน (`stage`, `skill_coverage`, `review_step`, `parked_*`) ควรหมายเหตุในตารางไหม
