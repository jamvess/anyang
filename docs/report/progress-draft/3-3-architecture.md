# 3.3 สถาปัตยกรรมของระบบ · ร่าง 1 (Claude ร่าง · ให้ Junior ตรวจ)

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `a58df86` · ตารางที่มาและหมายเหตุด้านล่างเขียนสำหรับฉบับเต็ม (เลขตารางและรูปเปลี่ยน)

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- **ตัวอย่างทำอย่างไร:** THAI1 (3.4) มีรูปสถาปัตยกรรมรูปเดียว แล้วแยกหัวข้อย่อยตาม layer (Client Side, Frontend/Backend API Layer, AI/ML Microservice Layer, NAS & Storage Layer) แต่ละ layer เป็น bullet บอกภาษา framework และหน้าที่ · THAI2 (3.5) มีรูปเดียวแล้วเขียนย่อหน้าละส่วน บอกภาษา framework และ protocol ที่เชื่อมกัน · ENG (3.1.3) เป็น bullet ตัวหนาต่อ component
- **ปรับใช้กับเรา:** รูปเดียว + หัวข้อย่อยตาม layer แบบ THAI1 แต่เขียนเป็นย่อหน้าสั้นแบบ THAI2 · เทคโนโลยีและเหตุผลที่เลือกอยู่ใน 2.4 แล้ว จึงไม่ซ้ำ เล่าเฉพาะโครงสร้างและการเชื่อมต่อ · เพิ่มตารางสภาพแวดล้อม (local, CI, staging) เพราะการ deploy อัตโนมัติเป็นงานที่ทีมทำเอง (คอมเมนต์ข้อ 2) · ตัวอย่างไม่มีตารางนี้ แต่ ENG 5.3.1 มีส่วน Hardware and Infrastructure
- **บอกตรงๆ ว่าระบบรันที่ไหน:** ต้นแบบที่ใช้ AI จริงรันบนเครื่องของทีมและใช้ฐานข้อมูลบนคลาวด์ (ตรงกับ 1.7) · staging deploy อัตโนมัติแล้วแต่ยังใช้ fake AI และยังไม่ตรวจ token
- ข้อมูลจาก `specs/system/architecture.md` v1.3 (12 พ.ย.) และตรวจกับโค้ดบน `main` วันที่ 28 พ.ย. (ส่วนที่เปลี่ยนหลัง 12 พ.ย. ดูตารางที่มา)

---
## 3.3 สถาปัตยกรรมของระบบ

ระบบแบ่งเป็น 4 ส่วน ดังรูปที่ 3.2

![รูปที่ 3.2](../figures/fig-3-2-architecture.svg)

รูปที่ 3.2 สถาปัตยกรรมโดยรวมของระบบ (เส้นประคือส่วนที่อยู่ในแผน)

- **ส่วนติดต่อผู้ใช้:** เว็บแอปพลิเคชันที่พัฒนาด้วย Next.js และ TypeScript บน Vercel ใช้ผ่าน browser บนคอมพิวเตอร์หรือแท็บเล็ต แสดงสมการด้วย KaTeX มี canvas ให้เขียนคำตอบ และรับข้อความของ AI Tutor แบบ streaming ด้วย Server-Sent Events (SSE)
- **ส่วนประมวลผลหลัก:** FastAPI บน Google Cloud Run แบ่งโค้ดเป็นชั้น ได้แก่ routers ซึ่งรับ request และตรวจ token ของผู้ใช้ services ซึ่งประสานขั้นตอนของแต่ละงาน domain ซึ่งเป็น logic ของการเรียนทั้งหมดที่ไม่ติดต่อฐานข้อมูลหรือ AI จึงทดสอบได้ครบทุกกรณี math ซึ่งตรวจคำตอบด้วย SymPy ใน worker process พร้อมจำกัดเวลา และ db ซึ่งอ่านเขียนฐานข้อมูลด้วย token ของผู้ใช้
- **ส่วนเรียกใช้ AI:** AI gateway เลือก model ตามประเภทงานจากไฟล์ config ปัจจุบันใช้ Gemini ผ่าน Vertex AI มี prompt 17 ประเภทงานที่แยกไฟล์ตามหมายเลขรุ่น และมี fake provider สำหรับ automated test
- **ส่วนจัดเก็บข้อมูล:** Supabase ซึ่งรวมฐานข้อมูล PostgreSQL พร้อม pgvector สำหรับ embedding ระบบยืนยันตัวตน ที่เก็บไฟล์ และ Row-Level Security (หัวข้อ 3.9)

เมื่อ merge โค้ดเข้า branch หลัก ระบบ deploy ขึ้น staging โดยอัตโนมัติ (หัวข้อ 4.1) ในภาคการศึกษานี้ staging ยังใช้ fake provider แทน AI จริง ระบบต้นแบบที่ใช้ AI จริงจึงรันบนเครื่องของคณะผู้จัดทำและใช้ฐานข้อมูลบนคลาวด์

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
