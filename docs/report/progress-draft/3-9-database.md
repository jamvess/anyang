# 3.9 ฐานข้อมูลและการแยกข้อมูลผู้ใช้ · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `a58df86` · ตารางที่มาและหมายเหตุด้านล่างเขียนสำหรับฉบับเต็ม (เลขตารางและรูปเปลี่ยน)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 และ THAI2 มี ER diagram หนึ่งรูป แล้วมีตาราง data dictionary ต่อตาราง (ชื่อคอลัมน์ · ประเภทข้อมูล · Key · คำอธิบาย) พร้อมย่อหน้าอธิบายหนึ่งย่อหน้าต่อตาราง
- **ปรับใช้กับเรา:** ER diagram เฉพาะส่วนหลัก 10 ตาราง (รูป 3.9) + ตารางสรุปทั้ง 28 ตารางตามกลุ่ม · data dictionary เฉพาะ 5 ตารางที่เก็บเส้นทางการเรียนและความก้าวหน้า (ตอบคอมเมนต์ข้อ 1) · ตารางที่เหลืออยู่ในภาคผนวก (Jam ตัดสิน 28 พ.ย.) · เพิ่มหัวข้อการแยกข้อมูลระหว่าง tenant ซึ่งตัวอย่างไม่มี แต่เป็นงานที่ทีมออกแบบและทดสอบเอง (คอมเมนต์ข้อ 2)
- **หัวข้อนี้เป็นของ Junior** ตาม outline · ผมร่างจาก `supabase/migrations/` 0001–0009 และ `specs/system/data-model.md` v1.8 ให้ก่อน
- **รูป 3.9 ร่างเป็น SVG แล้ว** (`docs/report/figures/fig-3-9-erd.svg` · Claude 30 พ.ย.)

---
## 3.9 ฐานข้อมูลและการแยกข้อมูลผู้ใช้

ระบบเก็บข้อมูลใน PostgreSQL ของ Supabase 28 ตาราง สร้างผ่านไฟล์ migration 9 ไฟล์ซึ่งบันทึกการเปลี่ยนโครงสร้างตามลำดับ แบ่งเป็น 5 กลุ่ม ได้แก่ ผู้ใช้ เอกสาร ขอบเขตการสอบ การติวและความก้าวหน้า และบันทึกการเรียก AI ส่วนหลักแสดงในรูปที่ 3.8

![รูปที่ 3.8](../figures/fig-3-9-erd.svg)

รูปที่ 3.8 แผนภาพความสัมพันธ์ของข้อมูลส่วนหลัก (ER Diagram)

จากรูปที่ 3.8 การเตรียมสอบหนึ่งรายการมีหลายไฟล์ หลายหัวข้อ และหลายรอบการติว (session) ทุกคำตอบบันทึกเป็นหนึ่งแถวใน `attempts` ซึ่ง learning model ใช้คำนวณ โดยเก็บคำตอบที่ผู้เรียนยืนยัน ผลตรวจ ประเภทความผิด ผู้ตัดสิน และผู้เรียนทำเองหรือไม่ ส่วน `topic_progress` เก็บสถานะล่าสุดของแต่ละหัวข้อ

### 3.9.1 การแยกข้อมูลระหว่างผู้ใช้

ข้อมูลทุกแถวระบุเจ้าของ (tenant) และการแยกข้อมูลบังคับที่ระดับฐานข้อมูล (multi-tenant) ระบบยืนยันตัวตนใส่รหัส tenant ของผู้ใช้ไว้ใน token ทุกตารางเปิด Row-Level Security ซึ่งอนุญาตให้อ่านและเขียนเฉพาะแถวที่ `tenant_id` ตรงกับ token ตารางข้อมูลส่วนตัว เช่น `attempts` ตรวจ `user_id` เพิ่ม

การแยกข้อมูลพิสูจน์ด้วย integration test 76 ฟังก์ชันที่ใช้ token ของผู้ใช้คนหนึ่งพยายามอ่าน เพิ่ม แก้ไข และลบข้อมูลของอีกคน ซึ่งต้องถูกปฏิเสธทุกครั้ง และรันใน CI ทุก pull request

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
