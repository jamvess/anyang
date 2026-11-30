# 4.1 วิธีทำงานของทีม · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 บทที่ 4 ยังว่าง (กำลังดำเนินการ) · ENG บทที่ 5 มี Implementation details และ development strategies · THAI1 ส่วนการพัฒนาใช้ภาพหน้าจอ terminal และ config · ไม่มีเล่มไหนเล่าขั้นตอนทำงานของทีมหรือการใช้ AI ช่วยเขียนโค้ด
- **ปรับใช้กับเรา:** รูป 4.1 ขั้นตอนพัฒนาหนึ่งงานและ CI/CD (outline ให้ Junior ทำรูป CI/CD · ผมรวมขั้นตอนพัฒนาไว้ในรูปเดียวกัน) + ตารางสถิติ · เพิ่มหัวข้อการใช้ Claude Code ตามที่ Jam ตกลง 28 พ.ย. (5-1 "งานเขียนที่ค้าง")
- **ตอบคอมเมนต์ข้อ 2 แบบตรงไปตรงมา:** PR ส่วนใหญ่ระบุว่า Claude Code เขียนโค้ดเกือบทั้งหมด (เฉลี่ย 94%) · ร่างนี้บอกตัวเลขนี้ตรงๆ แล้วแยกให้เห็นว่าทีมทำอะไรเอง (กำหนด requirement ตัดสินการออกแบบ review test สร้างชุดข้อมูลทดสอบและวัดผล) · ดูคำถามข้อ 1
- **รูป 4.1 ร่างเป็น SVG แล้ว** (`docs/report/figures/fig-4-1-workflow-ci.svg` · Claude 30 พ.ย.)
- ตัวเลขทั้งหมดนับจาก `main` ที่ commit `ca7adac` (merge ล่าสุด 22 พ.ย.) · ต้องนับใหม่ตอนรวมเล่มถ้ามี merge เพิ่ม

---

## 4.1 วิธีทำงานของทีม

คณะผู้จัดทำแบ่งงานตามความถนัด คือ Backend และ DevOps, Frontend และ UX, และ AI และการวัดผล (หัวข้อ 1.4) ทำงานเป็น sprint ละ 2 สัปดาห์ เริ่มตั้งแต่วันที่ 12 ตุลาคม 2569 และใช้ repository เดียวกันสำหรับโค้ด spec prompt ชุดข้อมูลทดสอบ และเอกสาร งานทุกชิ้นพัฒนาตามแนวทาง spec-driven และ test-driven โดยใช้ Claude Code เป็นผู้ช่วยเขียนโค้ด

### 4.1.1 ขั้นตอนพัฒนาหนึ่งงาน

รูปที่ 4.1 แสดงขั้นตอนพัฒนาหนึ่งงาน ตั้งแต่เขียน spec จนถึง deploy ขึ้น staging

![รูปที่ 4.1](../figures/fig-4-1-workflow-ci.svg)

รูปที่ 4.1 ขั้นตอนพัฒนาหนึ่งงานและ CI/CD

จากรูปที่ 4.1 งานหนึ่งชิ้นมีขั้นตอนดังนี้

1. **Spec:** ทุกความสามารถต้องมี feature spec ก่อน ซึ่งระบุ requirement ID พฤติกรรมของระบบ และ acceptance criteria ในรูป Given/When/Then ที่ทดสอบได้โดยไม่ต้องเรียก AI จริง เรื่องที่ spec ของระบบยังไม่ได้กำหนดจะถูกจดเป็นคำถามเปิดให้เจ้าของงานตัดสิน ไม่ให้ AI เดาเอง
2. **Test:** เขียน test จาก acceptance criteria ก่อนเขียนโค้ด ชื่อ test ขึ้นต้นด้วย requirement ID เช่น `test_PM02_only_independent_attempts_count` เพื่อให้ตรวจย้อนได้ว่า requirement ใดมี test รองรับ ค่าเกณฑ์ใน test อ่านจาก config และทดสอบที่ค่าขอบทุกเกณฑ์ สมาชิกต้อง review test ก่อนเริ่มเขียนโค้ด
3. **เขียนโค้ด:** Claude Code เขียนโค้ดจนทุก test ผ่าน โดยห้ามแก้ test ที่สมาชิก review แล้ว ถ้าเห็นว่า test ผิดต้องหยุดและอธิบาย
4. **Self-review:** ก่อนเปิด pull request รัน code review อัตโนมัติทั้ง branch แล้วแก้ข้อที่พบจริง ข้อที่ไม่แก้ต้องอธิบายเหตุผลใน pull request
5. **Pull request:** คำอธิบายระบุ spec, requirement ID, สิ่งที่ตัดสินใจระหว่างทาง และผล self-review

ทีมตกลงเมื่อวันที่ 31 ตุลาคม 2569 ว่าไม่ต้องรอให้สมาชิกคนอื่น approve ก่อน merge เพราะสมาชิกอยู่ต่างเขตเวลาและการรอทำให้งานหยุด แต่ CI ต้องผ่านทุก job และการเปลี่ยนแปลงที่มีความเสี่ยง เช่น migration ของฐานข้อมูล นโยบาย Row-Level Security ไฟล์ config และ requirement ต้องแจ้งในกลุ่มก่อน merge สมาชิกคนอื่นตรวจย้อนหลังได้ และแก้ใน pull request ใหม่

ทีมเขียนคำสั่งของ Claude Code (skill) ไว้ใน repository สำหรับขั้นตอนเหล่านี้ เช่น เริ่มงาน ตรวจหลังแต่ละขั้น และส่งงาน ความคืบหน้าของงานแต่ละชิ้นเก็บเป็นไฟล์ worklog ใน branch ของงานนั้น สมาชิกคนอื่นจึงทำงานต่อได้เมื่อเจ้าของงานไม่ว่าง

### 4.1.2 CI/CD

CI ของระบบรันบน GitHub Actions ทุก pull request มี 4 job ตามตารางที่ 4.1 และ merge ได้เมื่อผ่านทุก job

ตารางที่ 4.1 job ของ CI

| job | สิ่งที่ตรวจ |
|---|---|
| api | lint และ format ของโค้ด Python และ unit test ทั้งหมด โดยใช้ fake AI provider |
| api-integration | สร้าง Supabase ใหม่ในเครื่องของ CI รัน migration ทุกไฟล์ แล้วรัน integration test รวมถึง test การแยกข้อมูลระหว่าง tenant (หัวข้อ 3.9.2) |
| web | lint, typecheck, unit test และ build ของหน้าเว็บ |
| web-deploy | deploy หน้าเว็บตัวอย่าง (preview) บน Vercel เมื่อมีการแก้หน้าเว็บ |

เมื่อ merge เข้า branch หลัก Google Cloud Build จะ build image และ deploy backend ขึ้น Cloud Run ของ staging และ GitHub Actions จะ deploy หน้าเว็บขึ้น Vercel โดยอัตโนมัติ PoC P6-lite วัดว่า pull request ทั้ง 8 รายการในช่วงทดสอบ deploy ได้เองภายใน 3.4 ถึง 4.6 นาที test การแยกข้อมูลไม่เคยล้ม และไม่มี secret ถูก commit ลง repository

### 4.1.3 การใช้ Claude Code และสิ่งที่คณะผู้จัดทำทำเอง

คณะผู้จัดทำใช้ Claude Code เป็นผู้เขียนโค้ดหลัก จาก pull request ที่ merge แล้ว 167 รายการ มี 136 รายการที่ระบุว่าใช้ Claude Code และใน 131 รายการที่ระบุสัดส่วน โค้ดที่ Claude Code เขียนมีค่าเฉลี่ยร้อยละ 94 คณะผู้จัดทำจึงไม่ได้วัดผลงานจากจำนวนบรรทัดของโค้ด แต่จากการกำหนดว่าระบบต้องทำอะไรและการตรวจว่าระบบทำได้ถูกต้อง ซึ่งเป็นงานของสมาชิก ดังนี้

- **กำหนดความต้องการและการออกแบบ:** requirement 91 ข้อ system spec 7 ไฟล์ และหลักการออกแบบในหัวข้อ 3.2 ซึ่งกำหนดว่าส่วนใดโปรแกรมตัดสิน และส่วนใดให้ LLM ทำ
- **ตัดสินคำถามเปิดใน spec:** Claude Code ร่าง feature spec ได้ แต่เรื่องที่ spec ของระบบไม่ได้กำหนดต้องให้เจ้าของงานตัดสิน และบันทึกผู้ตัดสินกับวันที่ไว้ใน spec ปัจจุบันมี feature spec 47 ไฟล์
- **Review test ก่อนเขียนโค้ด:** test เป็นตัวกำหนดว่าโค้ดถูกต้องเมื่อใด สมาชิกจึงตรวจ test ก่อน และ Claude Code แก้ test ที่ตรวจแล้วไม่ได้
- **สร้างชุดข้อมูลทดสอบและวัดผล:** สมาชิกเก็บและ label ชุดข้อมูลลายมือ คำตอบ และหัวข้อของรายวิชา ออกแบบเกณฑ์ผ่านของ PoC และตัดสินผล (หัวข้อ 4.4)
- **ทดลองใช้ระบบจริง:** สมาชิกทดลองระบบในเครื่องกับ AI จริงก่อน merge งานที่ผู้ใช้เห็น และนำปัญหาที่พบกลับไปแก้ spec

กติกาที่จำกัดการทำงานของ Claude Code อยู่ในไฟล์ `CLAUDE.md` ซึ่งเป็นข้อตกลงที่ Claude Code ต้องอ่านก่อนทุกงาน เช่น ห้ามเรียก AI นอก AI gateway ห้ามเขียนค่าเกณฑ์ในโค้ด และทุกตารางต้องมี `tenant_id` พร้อม Row-Level Security กติกาเหล่านี้ตรวจซ้ำได้ด้วย test และ CI ไม่ได้พึ่งการอ่านโค้ดของสมาชิกเพียงอย่างเดียว

### 4.1.4 สถิติของงาน

ตารางที่ 4.2 สรุปขนาดของงานจนถึงวันที่ 22 พฤศจิกายน 2569

ตารางที่ 4.2 สถิติของงานในภาคการศึกษาที่ 1

| รายการ | จำนวน |
|---|---|
| pull request ที่ merge | 167 |
| commit | 1,288 |
| requirement | 91 ข้อ |
| system spec / feature spec | 7 / 47 ไฟล์ |
| test ของ backend (unit และ integration) | 2,229 กรณี |
| test ของหน้าเว็บ | 467 กรณี |
| API endpoint | 37 |
| หน้าเว็บ | 9 หน้า |
| prompt ที่มีหมายเลขรุ่น | 17 ประเภทงาน |
| ตารางในฐานข้อมูล / migration | 28 / 9 |

จำนวน pull request แยกตามสมาชิกไม่ได้สะท้อนปริมาณงาน เพราะขนาดของแต่ละงานต่างกันมาก คณะผู้จัดทำจึงแสดงงานของแต่ละคนตามส่วนงานในหัวข้อ 1.4 แทน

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

1. **ตัวเลข 94%:** ร่างบอกตรงๆ ว่าโค้ดเฉลี่ยร้อยละ 94 เขียนโดย Claude Code แล้วแยกว่าทีมทำอะไรเอง · คิดว่าตอบคอมเมนต์ข้อ 2 ได้ตรงที่สุดและกรรมการน่าจะถามอยู่แล้ว · ใส่ตัวเลขแบบนี้ หรือเขียนแค่ "Claude Code เป็นผู้เขียนโค้ดหลัก" ไม่ใส่ตัวเลข
2. **Junior ตรวจ:** 4.1 เป็นของ Junior ตาม outline · ตรวจตาราง 4.1, ส่วน CI/CD และรูป 4.1
