# 4.1 วิธีทำงานของทีม · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `a708f8f` · ตารางบทที่ 4 เรียงใหม่ (4.1 สถิติ · 4.2 เทียบ proposal · 4.3 Must · 4.4 ชุดข้อมูล · 4.5 ผลการวัด · 4.6 ปัญหา) · ภาพหน้าจอเหลือ 4 ภาพ (รูป 4.2–4.5) · ตารางที่มาด้านล่างเขียนสำหรับฉบับเต็ม

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 บทที่ 4 ยังว่าง (กำลังดำเนินการ) · ENG บทที่ 5 มี Implementation details และ development strategies · THAI1 ส่วนการพัฒนาใช้ภาพหน้าจอ terminal และ config · ไม่มีเล่มไหนเล่าขั้นตอนทำงานของทีมหรือการใช้ AI ช่วยเขียนโค้ด
- **ปรับใช้กับเรา:** รูป 4.1 ขั้นตอนพัฒนาหนึ่งงานและ CI/CD (outline ให้ Junior ทำรูป CI/CD · ผมรวมขั้นตอนพัฒนาไว้ในรูปเดียวกัน) + ตารางสถิติ · เพิ่มหัวข้อการใช้ Claude Code ตามที่ Jam ตกลง 28 พ.ย. (5-1 "งานเขียนที่ค้าง")
- **ตอบคอมเมนต์ข้อ 2 แบบตรงไปตรงมา:** PR ส่วนใหญ่ระบุว่า Claude Code เขียนโค้ดเกือบทั้งหมด (เฉลี่ย 94%) · ร่างนี้บอกตัวเลขนี้ตรงๆ แล้วแยกให้เห็นว่าทีมทำอะไรเอง (กำหนด requirement ตัดสินการออกแบบ review test สร้างชุดข้อมูลทดสอบและวัดผล) · ดูคำถามข้อ 1
- **รูป 4.1 ร่างเป็น SVG แล้ว** (`docs/report/figures/fig-4-1-workflow-ci.svg` · Claude 30 พ.ย.)
- ตัวเลขทั้งหมดนับจาก `main` ที่ commit `ca7adac` (merge ล่าสุด 22 พ.ย.) · ต้องนับใหม่ตอนรวมเล่มถ้ามี merge เพิ่ม

---
## 4.1 วิธีทำงานของทีม

ทีมพัฒนาแต่ละความสามารถแบบ spec-driven และ test-driven ดังรูปที่ 4.1 คือ เขียน feature spec ที่มี acceptance criteria ซึ่งทดสอบได้โดยไม่ต้องเรียก AI จริง เขียน test จาก criteria เหล่านั้นโดยชื่อ test ขึ้นต้นด้วย requirement ID ให้สมาชิกตรวจ test แล้วจึงเขียนโค้ดจนผ่าน ก่อน merge โค้ดต้องผ่าน CI ทุก job ได้แก่ lint และ unit test ของ backend integration test กับฐานข้อมูลที่สร้างใหม่จาก migration ทุกไฟล์ รวมถึง test การแยกข้อมูล และ lint test และ build ของหน้าเว็บ หลัง merge ระบบ deploy ขึ้น staging อัตโนมัติ ซึ่ง PoC P6-lite วัดได้ว่าใช้เวลา 3.4 ถึง 4.6 นาทีใน 8 pull request

![รูปที่ 4.1](../figures/fig-4-1-workflow-ci.svg)

รูปที่ 4.1 ขั้นตอนพัฒนาหนึ่งงานและ CI/CD

คณะผู้จัดทำใช้ Claude Code เป็นผู้เขียนโค้ดหลัก จาก pull request ที่ merge แล้ว 167 รายการ มี 136 รายการที่ระบุว่าใช้ Claude Code และใน 131 รายการที่ระบุสัดส่วน โค้ดที่ Claude Code เขียนมีค่าเฉลี่ยร้อยละ 94 งานของสมาชิกจึงอยู่ที่การกำหนดว่าระบบต้องทำอะไรและการตรวจว่าระบบทำได้ถูกต้อง ได้แก่ กำหนด requirement และหลักการออกแบบ (หัวข้อ 3.2) ตัดสินเรื่องที่ spec ยังไม่ได้กำหนด ตรวจ test ก่อนเขียนโค้ด ซึ่ง Claude Code แก้ test ที่ตรวจแล้วไม่ได้ สร้างชุดข้อมูลทดสอบและวัดผล (หัวข้อ 4.4) และทดลองระบบกับ AI จริงก่อน merge กติกาของระบบ เช่น ห้ามเรียก AI นอก AI gateway และห้ามเขียนค่าเกณฑ์ในโค้ด ถูกตรวจซ้ำด้วย test และ CI ตารางที่ 4.1 สรุปขนาดของงาน

ตารางที่ 4.1 สถิติของงานในภาคการศึกษาที่ 1 (ถึงวันที่ 22 พฤศจิกายน 2569)

| รายการ | จำนวน | รายการ | จำนวน |
|---|---|---|---|
| pull request ที่ merge | 167 | test ของ backend | 2,229 กรณี |
| commit | 1,288 | test ของหน้าเว็บ | 467 กรณี |
| requirement | 91 ข้อ | API endpoint / หน้าเว็บ | 37 / 9 |
| system spec / feature spec | 7 / 47 ไฟล์ | prompt ที่มีหมายเลขรุ่น | 17 ประเภทงาน |

---

## ที่มา (ตรวจ 30 พ.ย.)

| ข้อความ | ที่มา | |
|---|---|---|
| sprint · เริ่ม 12 ต.ค. | fact sheet G · `sprint-checklists.md` | ✔ |
| 5 ขั้น | root `CLAUDE.md` "How we work" 1–5 · `.claude/skills/` (spec-feature, spec-to-tests, implement-feature, work-start, work-check, work-pause, work-done, poc-report) | ✔ |
| ไม่ต้องรอ approve | `CLAUDE.md` "team decision 2026-10-31" | ✔ |
| worklog | `docs/worklog/<branch>.md` · `daily-workflow.md` | ✔ |
| ตาราง 4.1 | `.github/workflows/ci.yml` (api, api-integration, web) · `web-deploy.yml` (preview เมื่อ PR แก้ `apps/web/**` · production เมื่อ push main) | ✔ |
| Cloud Build | `infra/cloudbuild.yaml`, `trigger-api-staging.yaml` | ✔ |
| P6-lite | fact sheet F: 8/8 PR deploy เอง 3.4–4.6 นาที · isolation test ไม่เคยล้ม · secret ใน git 0 | ✔ |
| 167 / 136 / 131 / 94% | `gh pr list --state merged --limit 500 --json number,body,author` 30 พ.ย. · บรรทัด "Implemented with Claude Code (yes/no) · rough % of code written by the agent" ใน `.github/pull_request_template.md` · yes 136 · no 0 · ไม่มีบรรทัดนี้ 31 (PR ช่วงแรกก่อนมี template หรือ PR เอกสาร) · ค่าเฉลี่ย 94.0 · median 95 · 100% 60 รายการ · 95% 55 · 90% 10 · 0% 4 · แยกคน: Jam 94.2 (71 PR) · May 92.5 (42) · Junior 96.9 (18) | ✔ เป็นค่าที่แต่ละคนประมาณเองใน PR |
| feature spec 47 | `ls specs/features/*/*.md` ไม่นับ template | ✔ |
| test 2,229 · 467 | fact sheet G (รัน 22 พ.ย.) · collect 30 พ.ย.: unit 2,160 + integration 70 (branch นี้ไม่มีโค้ดเปลี่ยนจาก main) | ✔ |
| endpoint, หน้าเว็บ, prompt, ตาราง | fact sheet G · 3.3, 3.9 | ✔ |

## คำถามสำหรับร่างนี้

ตอบแล้ว (Jam 30 พ.ย.): 1. ใส่ตัวเลข 94% ตามที่เสนอ · 2. ok (ยังให้ Junior ตรวจตาราง 4.1 และรูป 4.1)
