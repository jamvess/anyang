# เพิ่มไฟล์ทีหลัง (CM-05) · spec ทั้งเส้น

| | |
|---|---|
| Owner | May |
| Branch | `feat/add-files-later` |
| Checklist item | หน้าไฟล์: ยืนยัน/แก้ประเภทที่ AI เดาพร้อม confidence, note รายไฟล์, เพิ่มไฟล์ทีหลัง, ลบไฟล์ (CM-06, CM-04, CM-05, CM-10) |
| Status | in progress · 2026-12-08 |

## Plan

- [x] 1. 🤖 อ่านที่มา (UC-02 A9, wireframe S27/S36/S37, ai-orchestration §2.3.6, `ingestion.md`, `materials-db.md`, `upload-page.md`, `scope-chat-web.md` S14) แล้วสรุปคำถามที่ต้องตัดสิน
- [x] 2. 🙋 May ตัดสินเรื่องหน้าจอและ flow (ตอบผ่านตัวเลือก)
- [x] 3. 🤖 ร่าง spec `specs/features/exam-prep/add-files-later.md` จาก `_TEMPLATE.md`: ฝั่งเว็บ (ปุ่ม "เพิ่มไฟล์" บนการ์ด S27 → S36 ใส่ไฟล์ → S11 → S37 ยืนยันเฉพาะส่วนที่เปลี่ยน) + ฝั่ง API เป็น**ข้อเสนอ รอ Junior/Jam** (อ่านเฉพาะไฟล์ใหม่, รวมหัวข้อเข้า draft ใหม่โดยไม่ซ้ำ, บอกว่าอะไรเปลี่ยนเพราะไฟล์ใหม่)
- [x] 4. 🙋 May review spec
- [x] 5. 🤖 checklist: sub-bullet ใต้ข้อ "หน้าไฟล์" (CM-05 spec แล้ว รอ API) และใต้ข้อ "ห้องติว" (TM-11 หน้าเว็บพร้อม รอ API) · ร่างข้อความกลุ่มถึง Junior/Jam
- [ ] 6. 🙋 `/work-done` (docs อย่างเดียว ไม่มีโค้ด)

## Definition of done

- spec `add-files-later.md` ที่ May approve ส่วนหน้าจอ · ส่วน API ติดป้าย "ข้อเสนอ รอ Junior/Jam" พร้อมคำถามที่ต้องตอบ
- acceptance criteria ฝั่งเว็บพร้อมให้ `/spec-to-tests` เมื่อ API ตกลงแล้ว
- checklist มี sub-bullet ของ CM-05 และ TM-11 · ไม่ติ๊กข้อ "หน้าไฟล์" (ยังเหลือ CM-05 โค้ด และ CM-10)

## Decisions

- 2026-12-08 · TM-11 หน้าเว็บพร้อมแล้ว (progress-card AC-9) เหลือ API จับ intent + ติวเตอร์สรุป → ฝาก Junior/Jam (May เลือก)
- 2026-12-08 · May ตัดสินหน้าจอ (spec §10 ข้อ 1–4): ปุ่ม "เพิ่มไฟล์" เฉพาะหลังยืนยัน · S36 ใช้หน้าใส่ไฟล์เดิม · S37 ใช้หน้า S14 · การ์ดยังไปห้องติว + ป้ายลิงก์
- 2026-12-08 · CM-05 ทำแค่ปุ่มไม่ได้ เพราะ ingestion หลังยืนยันจะได้หัวข้อซ้ำ (`ingestion.md` §2.4 ข้อ 4, 6) → เขียน spec ทั้งเส้นก่อน (May เลือก)

## Next step

May พิมพ์ `/work-done` (docs อย่างเดียว)

## Waiting on

- Junior/Jam: ตัดสิน `add-files-later.md` §6, §7, §10 ข้อ 5–9 แล้วค่อยทำหน้าเว็บ CM-05 (`/spec-to-tests`)
- Junior/Jam: TM-11 ฝั่ง API (จับ "ขอดูความคืบหน้า" แล้วส่ง `progress_card` + สรุป)

## Notes for next time

- ingestion ตอนนี้: อ่านทุกไฟล์ที่ `kind_confirmed` แล้วเขียนหัวข้อชุดใหม่ ลบเฉพาะหัวข้อ `origin = 'doc'` ที่เป็น `draft`/`excluded` → หลังยืนยัน หัวข้อที่ยืนยันแล้วจะซ้ำ
