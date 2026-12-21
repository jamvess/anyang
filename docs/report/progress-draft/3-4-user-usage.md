# 3.4 การใช้งานของผู้ใช้ · ร่าง 1 (Claude ร่าง · ให้ May ตรวจ)

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `a58df86` · ตารางที่มาและหมายเหตุด้านล่างเขียนสำหรับฉบับเต็ม (เลขตารางและรูปเปลี่ยน)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 และ THAI2 มี use case diagram หนึ่งรูป แล้วมีตารางหนึ่งตารางต่อ use case · THAI1 ใช้หัวแถวอังกฤษ (Actor, Goal, Preconditions, Main Success Scenario, Extensions, Postcondition) · THAI2 ใช้หัวแถวไทย (ชื่อกรณีการใช้งาน, ผู้มีส่วนเกี่ยวข้อง, เป้าหมาย, เงื่อนไขก่อนหน้า, สถานการณ์หลัก, ส่วนขยาย, เงื่อนไขภายหลัง) และเขียนส่วนขยายเป็นเลขขั้นตามด้วยตัวอักษร · THAI1 มี Customer Journey Map · activity diagram อธิบายแบบ "จากภาพที่ X …"
- **ปรับใช้กับเรา:** ใช้หัวแถวไทยแบบ THAI2 เพราะเล่มเราเขียนภาษาไทย · ใช้ 4 use case ที่ May approve แล้ว (`docs/design/use-cases.md` UC-01 ถึง UC-04) · ย่อ main flow และเลือกเฉพาะ A/E flow ที่สำคัญมาเป็นส่วนขยาย (ฉบับเต็มอยู่ใน `use-cases.md` · ใส่ในภาคผนวกได้) · แทน journey map ด้วย state diagram ตาม outline (รูป 3.4)
- **บอกสถานะตรงๆ:** ตัวอย่างไม่มีการแยกสถานะ แต่เล่มเราต้องตรงกับ 2.6 และ 3.3.5 · ขั้นที่ยังไม่ทำจึงต่อท้ายด้วย "(อยู่ระหว่างพัฒนา)" คำเดียวกับตาราง 2.2 · ในรูป 3.3 และ 3.4 ใช้เส้นประ เหมือนรูป 3.2
- **UC-04 ขั้น 6–8 (แก้ 30 พ.ย.):** Jam ตัดสินให้เฉลยทันทีแล้วให้โจทย์แบบเดียวกันจนทำเองได้ ซึ่งตรงกับ `use-cases.md` ขั้น 6–8 และ AM-07, AM-08 · ระบบต้นแบบตอนนี้ยังใบ้ 2 ระดับ (3.6.3) · ขั้น 7 (โจทย์แบบเดียวกัน) อยู่ระหว่างพัฒนา
- **รูป 3.3 และ 3.4 ร่างเป็น SVG แล้ว** (`docs/report/figures/fig-3-3-use-case.svg`, `fig-3-4-journey.svg` · Claude 28 พ.ย.) แบบเดียวกับรูป 3.1 และ 3.2

---

## 3.4 การใช้งานของผู้ใช้

ผู้ใช้ของระบบคือผู้เรียน และมีระบบภายนอก 2 ระบบ คือ บริการ AI และ Google สำหรับเข้าสู่ระบบ การใช้งานแบ่งเป็น 4 กรณีหลัก ดังรูปที่ 3.3

![รูปที่ 3.3](../figures/fig-3-3-use-case.svg)

รูปที่ 3.3 แผนภาพกรณีการใช้งาน (Use Case Diagram) ของระบบ

จากรูปที่ 3.3 ผู้เรียนสมัครสมาชิกและเลือกบุคลิกของ AI (UC-01) สร้างการเตรียมสอบ อัปโหลดเอกสาร และยืนยันขอบเขต (UC-02) แล้วติวในห้องติว (UC-03) ซึ่งทุกโจทย์ผ่านการส่งคำตอบและรับผลตรวจ (UC-04) ภาพหน้าจอของการสร้างการเตรียมสอบใหม่และการติวหนึ่งรอบอยู่ในภาคผนวก ก ส่วนลำดับการใช้งานทั้งกรณีปกติและกรณีทางเลือกอยู่ใน SRS

---

## ที่มา (ตรวจกับโค้ดบน `main` 28 พ.ย.)

| ข้อความ | ที่มา | |
|---|---|---|
| 4 กรณี ผู้มีส่วนเกี่ยวข้อง เป้าหมาย เงื่อนไข | `docs/design/use-cases.md` (May approve 19 และ 21 ต.ค.) | ✔ |
| ระบบภายนอก 2 ระบบ | `use-cases.md` ไม่ได้แยก actor ภายนอก · ผมเพิ่ม บริการ AI และ Google ตามรูปแบบ use case diagram · AI Tutor และ AI Buddy เป็นส่วนของระบบ ไม่ใช่ actor | ⚠ May ตรวจ |
| UC-01 สมัครด้วยอีเมล + อีเมลซ้ำ | `components/auth/SignupForm.tsx` (`user_already_exists`) · การยืนยันอีเมลยังปิดบน `anyang-dev` (`SignupForm.tsx` ได้ session ทันที · ทาง `checkEmail` รองรับไว้แต่ยังไม่ใช้) · เนื้อหาในเล่มไม่ได้อ้างการยืนยันอีเมล | ✔ |
| tenant + profile อัตโนมัติ | `0001_init.sql` `handle_new_user` trigger | ✔ |
| Google, เลือก preset, ตั้งค่าตัวเอง ยังไม่ทำ | ไม่มีหน้าใน `apps/web/app` · API `GET /personas/presets`, `PUT /me/profile` มีแค่ contract ที่ตอบเป็น stub (`routers/persona.py` · ตรวจ 30 พ.ย.) · 5-1 แถวบัญชี | ✔ |
| persona จากคำบรรยาย (3b) | `POST /personas/extract` (#178) · หน้าเว็บยังไม่ต่อ (fact sheet D) | ✔ |
| UC-02 ขั้น 2 ชนิดไฟล์, 2c | `UploadPage.tsx` `ACCEPT = ".pdf,image/*,.heic,.pptx,.docx"` · แต่ `services/ingestion.py` `NOT_YET` ให้ PPTX, DOCX ล้มตั้งแต่ classify ("ไฟล์ชนิดนี้ยังอ่านไม่ได้ ส่งเป็น PDF หรือรูปแทนได้" · `ingestion.md` §2.5 ข้อ 3) · แก้ 29 พ.ย. ตอนร่าง 3.5 | ✔ |
| UC-02 ขั้น 3 ยืนยันประเภทไฟล์ | `UploadPage.tsx` ขั้น `kinds` → `POST /materials/confirm` (ของจริงเมื่อมี token) · ⚠ 5-1 แถว "ไฟล์" เขียนว่าหน้ายืนยันประเภทยังไม่ทำ ซึ่งไม่ตรงกับโค้ด → แก้ 5-1 แล้ว | ✔ |
| 2a note รายไฟล์ ยังไม่ทำ | ไม่มี field note ใน `components/materials/` | ✔ |
| 4a ลองใหม่รายไฟล์ | API `POST /materials/{id}/retry` (material-retry.md) · ไม่มีการเรียกใน `components/` | ✔ |
| 4b การ์ด "กำลังอ่านไฟล์" | `components/preps/strings.ts` `processing` | ✔ |
| 5a ไม่มีข้อสอบเก่า | `domain/stars.py` `no_past_exam_method` = `page_terciles` | ✔ |
| 5b ดูต้นฉบับ | `GET /topics/{id}/sources` | ✔ |
| 6a แก้ขอบเขตผ่านแชท | `routers/scope.py` `scope_chat`, `list_scope_changes` ยังเป็น stub | ✔ |
| UC-03 1a ใช้ session เดิม | `GET /exam-preps/{id}/sessions/active` (TM-13) | ✔ |
| UC-03 ขั้น 3, 5 และ 3a | `services/room_problems.next_problem` เลือกจาก level และ mastery · planner, stage machine มีโมดูลยังไม่ต่อ (fact sheet D) | ✔ |
| UC-03 ขั้น 6 จบด้วยปุ่ม | `POST /sessions/{id}/end` · `session-end-ui.md` · prompt `session_summary` | ✔ |
| UC-03 ขั้น 7, 7a หน้าหลัก | `PrepList.tsx` แสดงวันที่เหลือ · `routers/exam_prep.py` ส่ง `readiness=None` (PM-04 ยังไม่ทำ) | ✔ |
| 4b เสียง | `routers/room.py` `transcribe` เป็น stub · ปุ่มไมค์ใน UI มีแล้ว (#79) | ✔ |
| 6b ปิดอัตโนมัติ | ไม่พบใน `apps/api/app` | ✔ |
| *a AI ช้า | gateway retry + ข้อความแจ้ง · ผู้ให้บริการสำรองยังไม่ทำ จึงไม่เขียนถึง | ✔ |
| UC-04 ขั้น 6–8 | Jam 30 พ.ย. (เฉลยทันที + โจทย์แบบเดียวกัน) · `stage-machine.md` ข้อ 6, 8 · `use-cases.md` UC-04 ขั้น 6–8 · ระบบตอนนี้ `max_hints_before_solution: 2` (3.6.3) | ✔ |
| 1b ทำไม่ได้ → เฉลย | `decide_directive` `give_up` → `reveal` · ต่างจาก `use-cases.md` A8 (ทำขั้นแรกให้ดู) | ✔ ⚠ |
| 1c ไม่มีวิธีทำ | `decide_directive` `no_working` → `ask_working` | ✔ |
| 4b ยังไม่อยู่ในรูปที่ถาม | `hint_ladder.unfinished` → `continue` · ต่างจาก `use-cases.md` A7 (นับผิด) | ✔ ⚠ |
| 5a ผิดสองทีหักล้าง | `domain/checker.py` `correct_with_flaw` · `bkt.py` นับเป็นผิด | ✔ |
| 2a รูปอ่านไม่ได้ | `services/photo_check.py` (`unreadable`) | ✔ |
| ขั้น 7, *a, *b ยังไม่ทำ | stage machine และ `answer_leak` ยังไม่ต่อ · ไม่พบ dispute ใน `apps/api/app` | ✔ |
| เงื่อนไขภายหลัง UC-04 | PM-01 · `_record_progress` BKT เฉพาะคำตอบที่ทำเอง | ✔ |

## คำถามสำหรับร่างนี้

1. **May ตรวจ:** หัวข้อนี้เป็นงานของ May ตาม outline · ผมร่างจาก `use-cases.md` และตรวจสถานะกับโค้ดให้ก่อน · ให้ May ตรวจว่าการย่อ main flow และการเลือกส่วนขยายครบพอ และสถานะ "(อยู่ระหว่างพัฒนา)" ของฝั่งหน้าเว็บถูกต้อง
2. **พฤติกรรมที่ต่างจาก `use-cases.md` เหลือ 2 จุด** (หลัง Jam ตัดสินเรื่องเฉลยทันที 30 พ.ย.): "ทำไม่ได้" แสดงวิธีทำเต็มแทนการทำขั้นแรกให้ดู · ค่าถูกแต่ยังไม่อยู่ในรูปที่ถามให้ทำต่อ ไม่นับผิด · แก้ `use-cases.md` หลังส่งเล่ม

**คำตอบของ May (1 ธ.ค.)**

1. ตรวจแล้ว · แก้ 2 จุดตามร่าง 2 ด้านบน
2. ตกลง แก้ `use-cases.md` หลังส่งเล่มพร้อม AM-07
3. **ดาว:** เล่มเขียนตามระบบตอนนี้ (ดาว = ความสำคัญจากข้อสอบเก่า) · ทีมตกลงหลัง advisor feedback 25 พ.ย. ว่าจะเปลี่ยนดาวเป็นความแม่น 1–5 ที่ผู้เรียนตั้งเริ่มเองได้ และแสดงความสำคัญเป็นป้ายสี (#185 · ยังไม่ทำ) · ขอ Jam เติมใน 5.1 งานที่เหลือ
