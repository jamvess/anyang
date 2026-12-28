# บันทึก persona และโปรไฟล์ลง DB จริง

| | |
|---|---|
| Owner | Jam (item of Junior) |
| Branch | `feat/persona-profile-db` |
| Checklist item | API ของบัญชี + persona บน DB: Google OAuth (UM-02) · preset และ custom persona (UM-03, UM-04, UM-05) · โปรไฟล์ (UM-08, UM-09) · ทำทุกส่วนยกเว้น Google OAuth |
| Status | in progress · 2026-12-28 |

## Plan

- [x] 1. 🤖 ร่าง spec `specs/features/platform/persona-profile-db.md` · `GET`/`PUT` ของ `/me/tutor-profile`, `/me/buddy-profile` และ `PUT /me/profile` เมื่อมี token
- [x] 2. 🙋 Jam ตัดสิน open questions และ ok spec
- [x] 3. 🤖 เขียน test จาก acceptance criteria (unit ด้วย fake repo · integration กับ Supabase + RLS)
- [x] 4. 🙋 Jam review test
- [x] 5. 🤖 repository + router จน test เขียว
- [ ] 6. 🤖 อัปเดต `specs/system/api.md` (ไฟล์ shared · ถาม Jam ก่อนแก้) และ checklist
- [ ] 7. 🤖 `/work-done`: check ทั้งชุด, `/code-review`, CI

## Definition of done

- มี token: `PUT` แล้ว `GET` ได้ค่าที่บันทึก · ยังไม่ตั้ง → `404 not_found` · ไม่มี `X-Stub`
- ไม่มี token: stub เดิม test ที่ review แล้วผ่านโดยไม่แก้
- `setup_step` เดินจาก `crew` → `profile` → `done` จากข้อมูลจริง
- ห้องติวใช้ชื่อติวเตอร์และ buddy ที่บันทึก
- test แยก tenant ผ่าน (SA-06)
- ไม่มี migration (ถ้า Jam ตัดสินตามข้อเสนอ)

## Decisions

- 2026-12-28 · ไม่ทำใน branch นี้: Google OAuth (ต้องใช้ dashboard ของ Junior), หน้า S06 และหน้าตั้งค่า (May), ส่ง params ของติวเตอร์เข้า prompt (งาน prompt + eval ของ Jam แยก PR)

- 2026-12-28 · Jam ok spec · แถวใหม่ทุก version · `{}` = ไม่เอาเพื่อน · `auto_read` ไม่บันทึก ตอบ `false` · ชื่อเล่นผิดกฎใน `PUT` ใช้ข้อความไทยของ `PATCH`
- 2026-12-28 · log ตอนบันทึก persona ล้ม ไม่ใส่ข้อความ error ของ DB เพราะ Postgres อาจยกแถวที่มีคำบรรยายมาด้วย

## Next step

push โค้ดแล้วดู CI `api-integration` (`test_persona_db.py` ยังไม่เคยแตะ DB จริง) · จากนั้นแก้ `specs/system/api.md` เป็น v1.33 หลัง Jam ok

## Waiting on

ไม่มี

## Notes for next time

- unit 3,281 ผ่าน · red → green 1 รอบ
- อย่ารัน `tests/integration` ในเครื่อง Jam: `SUPABASE_URL` ไม่ได้ชี้ที่ Supabase ในเครื่อง และ test สร้าง/ลบ user จริง · ให้ CI รัน
- `api.md` "รอตัดสิน v1.12" ข้อ 1 (`auto_read` ไม่มีคอลัมน์), ข้อ 3 (`buddy_profiles.params` ห้าม null), ข้อ 4 (แถวใหม่หรือทับ) ยังเปิดอยู่
- `test_profile_api.py` (review แล้ว) กำหนดว่า `PATCH /me/profile` ไม่รับ `education_level` และ `explain_language` จึงบันทึกสองค่านี้ผ่าน `PUT`
- ห้องติวใช้แค่ `name` ของติวเตอร์ · buddy ใช้ `enabled`, `frequency`, `personality`, ชื่อ
