# หน้าไฟล์: แก้ประเภทที่ AI เดา (CM-06 ส่วนแก้)

| | |
|---|---|
| Owner | May |
| Branch | `feat/material-kind-edit` |
| Checklist item | หน้าไฟล์: ยืนยัน/แก้ประเภทที่ AI เดาพร้อม confidence, note รายไฟล์, เพิ่มไฟล์ทีหลัง, ลบไฟล์ (CM-06, CM-04, CM-05, CM-10) |
| Status | in progress · 2026-12-02 |

## Plan

- [x] 1. 🤖 spec `specs/features/exam-prep/material-kind-edit.md` จาก `upload-page.md` §2.1.2, api.md `POST /materials/confirm`, wireframe S10
- [x] 2. 🙋 May review spec (หน้าตาตัวเลือกประเภท · ปุ่ม "ถูกหมดแล้ว ข้ามเลย" เอาไหม)
- [x] 3. 🤖 tests จาก acceptance criteria → 🙋 May review tests
- [x] 4. 🤖 ทำหน้า: ตัวเลือกประเภทต่อไฟล์ (ค่าเริ่มที่ AI เดา) · ส่ง `kind` ที่เลือกใน `POST …/materials/confirm`
- [x] 5. 🙋 ลองในเบราว์เซอร์ (สร้าง prep → อัปโหลด → แก้ประเภท 1 ไฟล์ → ยืนยัน) · ผ่าน 2 ธ.ค. (May) · เพิ่มกรอบโฟกัสของปุ่มประเภท (keyboard)

## Definition of done

- CM-06: ผู้ใช้ยืนยันหรือแก้ประเภทที่ AI เดาได้ก่อนเริ่มอ่านไฟล์ · ประเภทที่เลือกถูกส่งไปกับ confirm
- lint, typecheck, test, build ผ่าน
- checklist: ข้อนี้ยังไม่ติ๊ก (เหลือ CM-05, CM-10) · เพิ่ม sub-bullet ว่าแก้ประเภทเสร็จ

## Decisions

- 2026-12-02 · API ไม่ต้องแก้: `POST /exam-preps/{id}/materials/confirm` รับ `{id, kind}` ของแต่ละไฟล์อยู่แล้ว

- 2026-12-02 · May: ปุ่ม "แก้" แล้วค่อยเปิดตัวเลือก · ครบ 5 ประเภท · ไม่มีปุ่ม "ถูกหมดแล้ว ข้ามเลย"

- 2026-12-02 · ได้คำตอบของ confirm แล้วพับตัวเลือกที่เปิดอยู่ (ที่เลือกไว้ยังอยู่) · เพิ่มใน spec §2 ข้อ 8

## Next step

May พิมพ์ `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- `feat/scope-chat-web` (#191) paused รอ #188 · `feat/settings-nickname` (#182) รอ Junior ok
