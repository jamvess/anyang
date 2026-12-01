# 3.3 สถาปัตยกรรมของระบบ · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `a58df86` · ตารางที่มาและหมายเหตุด้านล่างเขียนสำหรับฉบับเต็ม (เลขตารางและรูปเปลี่ยน)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 (3.4) มีรูปสถาปัตยกรรมรูปเดียว แล้วแยกหัวข้อย่อยตาม layer (Client Side, Frontend/Backend API Layer, AI/ML Microservice Layer, NAS & Storage Layer) แต่ละ layer เป็น bullet บอกภาษา framework และหน้าที่ · THAI2 (3.5) มีรูปเดียวแล้วเขียนย่อหน้าละส่วน บอกภาษา framework และ protocol ที่เชื่อมกัน · ENG (3.1.3) เป็น bullet ตัวหนาต่อ component
- **ปรับใช้กับเรา:** รูปเดียว + หัวข้อย่อยตาม layer แบบ THAI1 แต่เขียนเป็นย่อหน้าสั้นแบบ THAI2 · เทคโนโลยีและเหตุผลที่เลือกอยู่ใน 2.4 แล้ว จึงไม่ซ้ำ เล่าเฉพาะโครงสร้างและการเชื่อมต่อ · เพิ่มตารางสภาพแวดล้อม (local, CI, staging) เพราะการ deploy อัตโนมัติเป็นงานที่ทีมทำเอง (คอมเมนต์ข้อ 2) · ตัวอย่างไม่มีตารางนี้ แต่ ENG 5.3.1 มีส่วน Hardware and Infrastructure
- **บอกตรงๆ ว่าระบบรันที่ไหน:** ต้นแบบที่ใช้ AI จริงรันบนเครื่องของทีมและใช้ฐานข้อมูลบนคลาวด์ (ตรงกับ 1.7) · staging deploy อัตโนมัติแล้วแต่ยังใช้ fake AI และยังไม่ตรวจ token
- ข้อมูลจาก `specs/system/architecture.md` v1.3 (12 พ.ย.) และตรวจกับโค้ดบน `main` วันที่ 28 พ.ย. (ส่วนที่เปลี่ยนหลัง 12 พ.ย. ดูตารางที่มา)

---

## 3.3 สถาปัตยกรรมของระบบ

ระบบแบ่งเป็น 4 ส่วนตามหน้าที่ ดังรูปที่ 3.2

![รูปที่ 3.2](../figures/fig-3-2-architecture.svg)

รูปที่ 3.2 สถาปัตยกรรมโดยรวมของระบบ (เส้นประคือส่วนที่อยู่ในแผน)

- **ส่วนติดต่อผู้ใช้ (frontend):** เว็บแอปพลิเคชันที่เขียนด้วย Next.js และ TypeScript ทำงานบน Vercel แสดงสมการด้วย KaTeX มี canvas สำหรับเขียนคำตอบด้วยปากกา และแสดงข้อความของ AI ทีละส่วนขณะที่ยังสร้างไม่เสร็จ (streaming) ผ่าน Server-Sent Events (SSE)
- **ส่วนประมวลผลหลัก (backend):** เขียนด้วย FastAPI บน Google Cloud Run แบ่งเป็น 5 ชั้น ได้แก่ routers รับคำขอและตรวจสิทธิ์ผู้ใช้ services เรียงลำดับขั้นตอนของแต่ละงาน domain เก็บกฎการเรียน เช่น การคำนวณความเข้าใจ ซึ่งไม่เรียกฐานข้อมูลหรือ AI จึงทดสอบได้ทุกกรณี math ตรวจคำตอบด้วย SymPy ในกระบวนการแยกที่จำกัดเวลาเพื่อไม่ให้ระบบค้าง และ db อ่านเขียนข้อมูลด้วยสิทธิ์ของผู้ใช้
- **ส่วนเรียกใช้ AI:** AI gateway เรียกใช้ Gemini ผ่านบริการ Vertex AI ของ Google Cloud ระบบมี prompt สำหรับงาน 17 ประเภท และมีตัวจำลอง AI (fake provider) ที่ตอบด้วยข้อมูลตายตัว ใช้ใน automated test เพื่อให้ทดสอบได้โดยไม่เรียก AI จริง
- **ส่วนจัดเก็บข้อมูล:** ใช้บริการ Supabase ซึ่งรวมฐานข้อมูล PostgreSQL ส่วนขยาย pgvector สำหรับค้นหาด้วย embedding ระบบยืนยันตัวตน ที่เก็บไฟล์ และ Row-Level Security ที่จำกัดสิทธิ์การเข้าถึงข้อมูลรายแถว (หัวข้อ 3.9)

เมื่อ merge โค้ดเข้า branch หลัก ระบบ deploy ขึ้น staging ซึ่งเป็นระบบสำหรับทดสอบก่อนใช้งานจริงโดยอัตโนมัติ (หัวข้อ 4.1) แต่ staging ยังใช้ตัวจำลอง AI ระบบต้นแบบที่เรียก AI จริงจึงรันบนเครื่องของคณะผู้จัดทำ โดยใช้ฐานข้อมูลบนคลาวด์

---

## ที่มา (ตรวจ 28 พ.ย.)

| ข้อความ | ที่มา | |
|---|---|---|
| 4 ส่วนและการเชื่อมต่อ | `architecture.md` "ภาพรวม 3 ชั้น" (mermaid) · ผมแยกชั้นข้อมูลออกมาเป็นส่วนที่ 4 ตามแบบ THAI1 | ✔ |
| canvas | `architecture.md` "Canvas เขียนคำตอบท้ายแชท" · `answer-canvas.md` · ⚠ ยังไม่ได้ลองบน iPad | ✔ |
| ชั้นของโค้ด | `apps/api/CLAUDE.md` Layout · `ls apps/api/app` (routers, services, domain, math, db, ai, models) | ✔ |
| SymPy worker pool + timeout | `architecture.md` Tech stack แถว Math · `sympy-service.md` | ✔ |
| Vertex ใช้ ADC ไม่มี key file | `architecture.md` AI gateway · `gemini-vertex.md` | ✔ |
| prompt 17 ประเภทงาน | `ls prompts` ไม่นับ `README.md`, `_shared` | ✔ |
| Storage สำหรับเอกสาร | `services/material_storage.py` `SupabaseMaterialStorage` ใช้ใน `POST /exam-preps/{id}/materials` (หลัง 12 พ.ย.) · ⚠ รูปคำตอบในห้องติวยังใช้ `LocalImageStore` เฉพาะในเครื่อง จึงไม่เขียนว่ารูปคำตอบเก็บใน Storage | ✔ |
| ตาราง 3.3 | `architecture.md` Environments · `infra/env/api-staging.yaml` (`AUTH_REQUIRED: "false"`) · P6-lite 3.40–4.58 นาที | ✔ |
| ต้นแบบรันในเครื่อง | `1-7-deliverables.md` · `sprint-checklists.md` "เครื่องที่รัน (D2 · 14 พ.ย.)" | ✔ |

## คำถามสำหรับร่างนี้

1. **Junior ตรวจ:** หัวข้อนี้เป็นงานของ Junior ตาม outline · ผมร่างจาก repo ให้ก่อน · ให้ Junior ตรวจเรื่อง staging (fake AI, ยังไม่ตรวจ token) ว่ายังจริงอยู่ไหม และ #120 จะ merge ก่อนส่งเล่มหรือไม่
2. **รูป 3.2:** Claude ร่าง SVG แล้ว (`docs/report/figures/fig-3-2-architecture.svg` · Jam 28 พ.ย.) · เส้น browser → Storage ตรวจแล้ว: `MaterialUploadTicket` ให้ browser `PUT` ไฟล์ไปที่ `upload_url` โดยตรง แล้วเรียก `POST /materials/{id}/uploaded` · ให้ Junior ตรวจเส้นอื่น
