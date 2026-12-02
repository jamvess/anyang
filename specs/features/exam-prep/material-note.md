# Feature: เขียนกำกับรายไฟล์ตอนอัปโหลด

| | |
|---|---|
| Area | exam-prep (หน้าเว็บ · หน้าอัปโหลด S09) |
| Requirements | CM-04 (note รายไฟล์) · ใช้ต่อใน SM-03 (ความสำคัญดูจาก note ที่ผู้ใช้เขียนกำกับไฟล์) |
| Owner | May |
| Reviewer | May (spec + test) · Jam ดูย้อนหลัง (note เข้า prompt ของ `classify_material` และ `merge_topics`) |
| Status | approved 2026-12-02 (May ok spec · §10 ใช้ข้อเสนอ) |
| Related system spec | `docs/design/use-cases.md` UC-02 ส่วนขยาย 2a · wireframe "ใส่ไฟล์พร้อมเขียนกำกับไปในตัว" (S09 · `anyang.app/new`) · `api.md` `POST /materials/{id}/uploaded` body `{user_note?}`, `Material.user_note` · `specs/features/exam-prep/materials-db.md` §2.4 (กฎของ note) · `specs/features/exam-prep/upload-page.md` §2.1 ข้อ 5.3 · `apps/api/app/services/ingestion.py` (`user_note` เข้า prompt ใน data block) |

## 1. Context

UC-02 ส่วนขยาย 2a ให้ผู้เรียนเขียนกำกับแต่ละไฟล์ เช่น "ของรุ่นพี่ คนละอาจารย์กับที่จะสอบ" เพื่อให้ AI จำแนกไฟล์และให้ความสำคัญของหัวข้อได้ตรงขึ้น · wireframe ให้เขียน "ตอนที่ยังจำได้" คือตอนใส่ไฟล์ · API รับ `user_note` ใน `POST /materials/{id}/uploaded` และระบบอ่านไฟล์ส่ง note เข้า prompt แล้ว แต่หน้าอัปโหลดส่ง body `{}` เสมอ (`upload-page.md` §2.1 ข้อ 5.3: "CM-04 อยู่ใน S5") · feature นี้เพิ่มช่องเขียนกำกับในแต่ละแถวของหน้าอัปโหลด

## 2. Behavior

### 2.1 ช่องเขียนกำกับ (`components/materials/UploadPage.tsx` · แก้ `upload-page.md` §2.1)

1. ใต้หัว "ใส่สิ่งที่จะใช้สอบ" มีบรรทัด "เขียนกำกับไว้ได้เลยถ้ามีอะไรอยากบอก AI · ไม่เขียนก็ได้" (wireframe)
2. ทุกแถวของไฟล์ที่ยังไม่ส่ง (`[data-file-row]`) มีช่องพิมพ์หลายบรรทัด 1 ช่อง:
   - placeholder "เขียนกำกับ (ไม่บังคับ)"
   - label สำหรับ screen reader "เขียนกำกับ {ชื่อไฟล์}" (ไม่แสดงบนจอ · ชื่อไม่ซ้ำกันเมื่อมีหลายไฟล์)
   - ค่าเริ่มต้นว่าง
3. ปุ่ม "เอาออก" เอาแถวและข้อความกำกับของแถวนั้นออกด้วย · แถวที่เหลือคงข้อความของตัวเอง
4. ระหว่างส่งและหลังส่ง ช่องของทุกแถวแก้ไม่ได้ (`disabled`) และยังแสดงข้อความที่เขียน · ไม่มีการแก้ note หลังส่ง (Out of scope)

### 2.2 ส่ง note ไปกับไฟล์ (แก้ `upload-page.md` §2.1 ข้อ 5.3)

1. `POST /materials/{material_id}/uploaded`:
   - ข้อความในช่องมีตัวอักษรที่ไม่ใช่ช่องว่างอย่างน้อย 1 ตัว → body `{"user_note": <ข้อความตามที่พิมพ์>}` (ไม่ตัดช่องว่างเอง · API ตัดและตรวจกฎตาม `materials-db.md` §2.4 ข้อ 1)
   - ว่างหรือมีแต่ช่องว่าง → body `{}` เหมือนเดิม (test ที่ review แล้ว `UploadPage.test.tsx` "CM03 sends one file after the other" ยังผ่าน)
2. ข้อความกำกับของแต่ละไฟล์ไปกับไฟล์นั้นเท่านั้น (ไม่สลับแถว แม้มีการ "เอาออก" ก่อนส่ง)
3. **หน้าเว็บไม่ตรวจกฎของ note เอง** (ความยาวสูงสุดอยู่ใน `config/ai.yaml` → `guards.max_message_chars` ซึ่งหน้านี้ไม่รู้ค่า · แบบเดียวกับ `settings-page.md` §10 ข้อ 1)
4. `POST …/uploaded` ตอบ `422` ขณะที่แถวนั้นมีข้อความกำกับ → ข้อความสีแดงในแถว "เขียนกำกับยาวเกินไปหรือมีตัวอักษรที่ใช้ไม่ได้" แทน "อัปโหลดไม่สำเร็จ" · แล้วไปไฟล์ถัดไปตามเดิม (Open question 1) · `422` เมื่อไม่มีข้อความกำกับ และ error อื่น → ตามเดิม (`upload-page.md` §2.1 ข้อ 6)

### 2.3 Accessibility (NFR-A1)

ช่องพิมพ์มี label ที่ไม่ซ้ำกัน · ใช้คีย์บอร์ดได้ · ข้อความผิดพลาดของแถวใช้แบบเดิมของหน้า

### 2.4 ข้อความ (`components/materials/strings.ts` · เพิ่ม)

| key | ข้อความ |
|---|---|
| `noteIntro` | เขียนกำกับไว้ได้เลยถ้ามีอะไรอยากบอก AI · ไม่เขียนก็ได้ |
| `notePlaceholder` | เขียนกำกับ (ไม่บังคับ) |
| `noteLabel(name)` | เขียนกำกับ {name} |
| `noteRefused` | เขียนกำกับยาวเกินไปหรือมีตัวอักษรที่ใช้ไม่ได้ |

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input | ข้อความในช่องของแต่ละแถว | `"  ของรุ่นพี่ คนละอาจารย์กับที่จะสอบ "` |
| Output | `POST /materials/{id}/uploaded` body (`MaterialUploadedRequest`) | `{"user_note": "  ของรุ่นพี่ คนละอาจารย์กับที่จะสอบ "}` หรือ `{}` |

## 4. Acceptance criteria

test ทั้งหมด mock `fetch` · ไม่เรียก API จริง

- **AC-1 (CM04)** Given เลือก 2 ไฟล์ When render Then หน้ามีบรรทัด "เขียนกำกับไว้ได้เลยถ้ามีอะไรอยากบอก AI · ไม่เขียนก็ได้" · แต่ละแถวมีช่อง label "เขียนกำกับ {ชื่อไฟล์}" placeholder "เขียนกำกับ (ไม่บังคับ)" ค่าว่าง
- **AC-2 (CM04)** Given 2 ไฟล์ · เขียนกำกับไฟล์ที่ 2 ว่า "  ของรุ่นพี่ คนละอาจารย์ " ไฟล์ที่ 1 ไม่เขียน When กด "ส่งทั้งหมดให้ AI อ่าน" Then `uploaded` ของไฟล์ที่ 1 body `{}` · ของไฟล์ที่ 2 body `{"user_note": "  ของรุ่นพี่ คนละอาจารย์ "}`
- **AC-3 (CM04)** Given เขียนกำกับมีแต่ช่องว่างและขึ้นบรรทัดใหม่ When ส่ง Then body `{}`
- **AC-4 (CM04)** Given 3 ไฟล์ เขียนกำกับไฟล์ที่ 2 และ 3 ต่างกัน When กด "เอาออก" ไฟล์ที่ 2 แล้วส่ง Then ไฟล์ที่ 3 ส่งข้อความของไฟล์ที่ 3 · ไฟล์ที่ 1 ส่ง `{}`
- **AC-5 (CM04)** Given กดส่งแล้ว When กำลังส่งและหลังส่งเสร็จ Then ช่องเขียนกำกับทุกแถวกดแก้ไม่ได้ และยังแสดงข้อความเดิม
- **AC-6 (CM04)** Given แถวที่มีข้อความกำกับ When `uploaded` ตอบ `422` Then แถวนั้นแสดง "เขียนกำกับยาวเกินไปหรือมีตัวอักษรที่ใช้ไม่ได้" · ไฟล์ถัดไปยังถูกส่ง · Given แถวที่ไม่มีข้อความกำกับ When `uploaded` ตอบ `422` Then แสดง "อัปโหลดไม่สำเร็จ" ตามเดิม
- **AC-7 (CM04 · regression)** test เดิมของหน้าอัปโหลดผ่านโดยไม่แก้ (รวม body `{}` เมื่อไม่มี note)
- **AC-boundary:** หน้าเว็บไม่มี threshold · ความยาวสูงสุดตัดสินที่ API (`materials-db.md` §2.4 ข้อ 1) · หน้าเว็บทดสอบแค่การแสดงผลของ `422` (AC-6)
- **AC-tenant (SA-06):** หน้าเว็บไม่อ่านหรือเขียน DB เอง · `uploaded` ผ่าน `apiFetch` เหมือนเดิม (test เดิมตรวจ `Authorization`)

## 5. Data changes

ไม่มี (`materials.user_note` มีแล้ว)

## 6. API / SSE changes

ไม่มี · ใช้ `POST /materials/{id}/uploaded` body `{user_note?}` ตาม api.md

## 7. AI calls

ไม่มีจากหน้าเว็บ · note เข้า `classify_material` และ `merge_topics` ที่ API ใน data block แล้ว (`ingestion.py`)

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/materials/UploadNote.test.tsx` (ใหม่) | unit (component) | AC-1 ถึง AC-6 |
| `tests/materials/UploadPage.test.tsx` (เดิม · review แล้ว · ไม่แก้) | unit | AC-7 |
| ลองในเบราว์เซอร์ (worklog ขั้น 6) | manual | AC-2 + note ขึ้นใน `GET /materials` |

## 9. Out of scope

- แก้หรือลบ note หลังส่ง (ไม่มี endpoint แก้ไฟล์)
- แสดง note ในรายการไฟล์ที่ส่งแล้ว (S10) และหน้าความคืบหน้า (S11)
- ลากไฟล์มาวาง (wireframe "ลากไฟล์มาวางเพิ่ม")
- ลบไฟล์ (CM-10 · รอ `DELETE` จริงของ Junior)

## 10. Open questions

ตัดสินแล้ว (May 2026-12-02): ข้อ 1 แสดงข้อความในแถว ไม่ส่งซ้ำ · ข้อ 2 ข้อความตาม §2.4

1. **`422` ของ note หลังอัปโหลดไฟล์ไปแล้ว:** ไฟล์อยู่ใน Storage แล้ว แต่ยังไม่ได้แจ้ง `uploaded` · หน้าอัปโหลดเดิมไม่มีปุ่มส่งซ้ำของแถวที่ล้ม · ข้อเสนอ: รอบนี้แสดงข้อความในแถว และให้ผู้ใช้เพิ่มไฟล์ใหม่ (note ยาวเกิน 2,000 ตัวอักษรเกิดได้ยาก) · ทางอื่น: ส่ง `uploaded` ซ้ำโดยไม่มี note (ได้ไฟล์แต่เสีย note)
2. **ข้อความ** ในตาราง §2.4 ใช้ได้ไหม (2 ข้อแรกมาจาก wireframe)

## 11. Spec changes needed

1. **`upload-page.md`** (ไฟล์ของ May) §2.1 ข้อ 5.3: body `{}` → ตาม `material-note.md` §2.2 · §9: เอา "note รายไฟล์ (CM-04)" ออกจาก out of scope
2. ไม่แก้ `specs/system/`
