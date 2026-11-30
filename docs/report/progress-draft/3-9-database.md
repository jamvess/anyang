# 3.9 ฐานข้อมูลและการแยกข้อมูลผู้ใช้ · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `a58df86` · ตารางที่มาและหมายเหตุด้านล่างเขียนสำหรับฉบับเต็ม (เลขตารางและรูปเปลี่ยน)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 และ THAI2 มี ER diagram หนึ่งรูป แล้วมีตาราง data dictionary ต่อตาราง (ชื่อคอลัมน์ · ประเภทข้อมูล · Key · คำอธิบาย) พร้อมย่อหน้าอธิบายหนึ่งย่อหน้าต่อตาราง
- **ปรับใช้กับเรา:** ER diagram เฉพาะส่วนหลัก 10 ตาราง (รูป 3.9) + ตารางสรุปทั้ง 28 ตารางตามกลุ่ม · data dictionary เฉพาะ 5 ตารางที่เก็บเส้นทางการเรียนและความก้าวหน้า (ตอบคอมเมนต์ข้อ 1) · ตารางที่เหลืออยู่ในภาคผนวก (Jam ตัดสิน 28 พ.ย.) · เพิ่มหัวข้อการแยกข้อมูลระหว่าง tenant ซึ่งตัวอย่างไม่มี แต่เป็นงานที่ทีมออกแบบและทดสอบเอง (คอมเมนต์ข้อ 2)
- **หัวข้อนี้เป็นของ Junior** ตาม outline · ผมร่างจาก `supabase/migrations/` 0001–0009 และ `specs/system/data-model.md` v1.8 ให้ก่อน
- **รูป 3.9 ร่างเป็น SVG แล้ว** (`docs/report/figures/fig-3-9-erd.svg` · Claude 30 พ.ย.)

---
## 3.9 ฐานข้อมูลและการแยกข้อมูลผู้ใช้

ระบบเก็บข้อมูลใน PostgreSQL ของ Supabase มี 28 ตาราง สร้างและแก้ไขผ่านไฟล์ migration ที่เรียงลำดับไว้ 9 ไฟล์ ตารางแบ่งเป็นกลุ่มตามตารางที่ 3.12

ตารางที่ 3.12 กลุ่มของตารางในฐานข้อมูล

| กลุ่ม | ตารางหลัก | หน้าที่ |
|---|---|---|
| Tenant และผู้ใช้ | `tenants`, `memberships`, `profiles`, `tutor_profiles`, `buddy_profiles` | แยกข้อมูลของผู้ใช้แต่ละราย และเก็บบุคลิกของ AI |
| เอกสาร | `exam_preps`, `materials`, `material_pages`, `chunks` | การเตรียมสอบ ไฟล์ ข้อความรายหน้า และ embedding |
| ขอบเขต | `topics`, `topic_skills`, `topic_sources`, `past_exam_questions`, `scope_versions` | หัวข้อ ทักษะย่อย หน้าที่มา ข้อสอบเก่า และขอบเขตที่ยืนยันแล้ว |
| การติวและความก้าวหน้า | `tutor_sessions`, `messages`, `problems`, `attempts`, `topic_progress` | บทสนทนา โจทย์ ผลตรวจของทุกคำตอบ และความเข้าใจรายหัวข้อ |
| บันทึก | `planner_decisions`, `checker_disagreements`, `ai_calls` | เหตุผลของการตัดสินใจ และต้นทุนของการเรียก AI |

![รูปที่ 3.8](../figures/fig-3-9-erd.svg)

รูปที่ 3.8 แผนภาพความสัมพันธ์ของข้อมูลส่วนหลัก (ER Diagram)

จากรูปที่ 3.8 การเตรียมสอบหนึ่งรายการมีหลายไฟล์ หลายหัวข้อ และหลาย session ในแต่ละ session ระบบสร้างโจทย์ (`problems`) และบันทึกทุกคำตอบเป็นหนึ่งแถวใน `attempts` ซึ่งเป็นข้อมูลที่ learning model ใช้คำนวณ และ `topic_progress` เก็บสถานะล่าสุดของผู้เรียนในแต่ละหัวข้อ ตารางที่ 3.13 แสดงคอลัมน์หลักของ `attempts`

ตารางที่ 3.13 คอลัมน์หลักของตาราง attempts

| คอลัมน์ | ประเภทข้อมูล | Key | คำอธิบาย |
|---|---|---|---|
| `id` | uuid | PK | รหัสคำตอบ |
| `tenant_id`, `user_id` | uuid | FK | tenant และผู้เรียน |
| `problem_id`, `topic_id`, `skill_id` | uuid | FK | โจทย์ หัวข้อ และทักษะย่อย |
| `answer_text` | text | | คำตอบที่ผู้เรียนยืนยัน |
| `verdict` | text | | ผลตรวจ 4 แบบ |
| `is_correct` | boolean | | ค่าที่ BKT ใช้ จริงเฉพาะผล "ถูก" |
| `error_type` | text | | ประเภทความผิด 6 ประเภท |
| `first_wrong_line` | integer | | บรรทัดแรกที่ผิด |
| `decided_by` | text | | ผู้ตัดสิน `sympy` หรือ `llm` |
| `independent` | boolean | | ผู้เรียนทำเองหรือไม่ BKT ใช้เฉพาะแถวที่เป็นจริง |
| `seconds_to_answer` | integer | | เวลาที่ใช้ตอบ สำหรับ planner |

### 3.9.1 การแยกข้อมูลระหว่างผู้ใช้

ระบบเป็น multi-tenant ตั้งแต่แรก และบังคับการแยกข้อมูลที่ระดับฐานข้อมูล ไม่พึ่งโค้ดของ backend เพียงอย่างเดียว เมื่อสมัครสมาชิก ฐานข้อมูลสร้าง tenant ส่วนตัวให้อัตโนมัติ และ Supabase Auth ใส่รหัส tenant ไว้ใน token ของผู้ใช้ ทุกตารางเปิด Row-Level Security ซึ่งอนุญาตเฉพาะแถวที่ `tenant_id` ตรงกับ token และตารางข้อมูลส่วนตัว เช่น `attempts` ตรวจ `user_id` เพิ่มด้วย นโยบายเดียวกันใช้ทั้งการอ่านและการเขียน ไฟล์ใน Storage ก็แยกโฟลเดอร์ตาม tenant เช่นกัน

คณะผู้จัดทำพิสูจน์การแยกข้อมูลด้วย integration test ที่สร้างผู้ใช้จริง 2 คน แล้วใช้ token ของคนแรกพยายามอ่าน เพิ่ม แก้ไข และลบข้อมูลของคนที่สอง test ผ่านเมื่อทุกการกระทำถูกปฏิเสธและข้อมูลของคนที่สองไม่เปลี่ยน ปัจจุบันมี test การแยกข้อมูล 76 ฟังก์ชัน ซึ่งรันใน CI กับฐานข้อมูลที่สร้างใหม่จาก migration ทุกไฟล์ในทุก pull request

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
