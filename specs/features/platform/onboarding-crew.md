# Feature: Onboarding · เลือกติวเตอร์และเพื่อนติว (S04) · ปรับเองด้วยคำพูด (S05)

| | |
|---|---|
| Area | platform (หน้าเว็บ · persona) |
| Requirements | UM-03 (เลือก tutor จาก preset ≥ 3 พร้อมตัวอย่างประโยค), UM-04 (เลือก buddy หรือไม่ใช้), UM-05 (ปรับเองด้วยคำบรรยาย), UM-07 (ดูตัวอย่างประโยคก่อนบันทึก) |
| Owner | May |
| Reviewer | May (spec + test) · Jam ดูย้อนหลัง (`persona-extract.md` · API ที่ S05 เรียก) · Junior ดูย้อนหลัง (`PUT` ของ tutor/buddy profile) |
| Status | approved 2026-12-01 (May ok spec · §10 ใช้ข้อเสนอทุกข้อ) |
| Related system spec | `docs/design/use-cases.md` UC-01 ขั้น 5–7, A2, A3, E4, E5 · wireframe S04 (`/setup/crew`), S05 (`/setup/crew/custom`), S30 · `api.md` v1.25 Persona (`GET /personas/presets`, `POST /personas/extract`, `PUT /me/tutor-profile`, `PUT /me/buddy-profile`) · `specs/features/ai/persona-extract.md` (#178) · `ai-orchestration.md` §2.7 · `web-login.md` §2.3 (`apiFetch`) · `apps/web/CLAUDE.md` |

## 1. Context

UC-01 ให้ผู้ใช้ใหม่เลือกว่าจะติวกับใครก่อนตั้งค่าอื่น (wireframe S04 "ยังไม่ทันทำอะไร ก็ได้เลือกคนที่จะติวด้วยก่อน") · ตอนนี้สมัครแล้วไปหน้าหลักทันที ห้องติวใช้ติวเตอร์แบบเริ่มต้นเสมอ และไม่มีทางเลือก buddy · feature นี้ทำ 2 หน้า: S04 เลือกติวเตอร์และเพื่อนติวจาก preset (หรือไม่เอาเพื่อน) และ S05 ปรับเองด้วยคำบรรยายพร้อมดูตัวอย่างประโยคก่อนบันทึก · API ของ preset และการบันทึกยังเป็น stub (ไม่บันทึกจริง) · `POST /personas/extract` ใช้ AI จริงเมื่อมี token (#178)

## 2. Behavior

### 2.1 หน้า `/setup/crew` · S04 เลือกคนที่จะติวด้วย (`app/setup/crew/page.tsx` + `components/onboarding/CrewPicker.tsx`)

1. **เปิดหน้า** → `GET /personas/presets` ผ่าน `apiFetch` · ระหว่างรอ "กำลังโหลด…" · ล้ม (สถานะอื่นที่ไม่ใช่ `200`/`401` หรือ throw) → `role="alert"` "โหลดรายชื่อไม่สำเร็จ" + ปุ่ม "ลองอีกครั้ง" · `401` → `apiFetch` พาไปหน้า login
2. **หน้าตา** (wireframe S04):
   - หัว "จะติวกับใครดี" · คำอธิบาย "เปลี่ยนได้ทุกเมื่อ · ติวเตอร์คือคนสอน ส่วนเพื่อนติวคือคนนั่งติวเป็นเพื่อน"
   - กลุ่ม **"ติวเตอร์ · เลือก 1"** (`role="radiogroup"` ผ่าน `<fieldset>` + radio): การ์ดละ 1 preset ของ `tutors` ตามลำดับที่ API ส่ง · การ์ดแสดง `params.name` · `title` (เช่น "พี่กร · ใจเย็น") และ `sample` ในเครื่องหมายคำพูด
   - กลุ่ม **"เพื่อนติว · จะมีหรือไม่มีก็ได้"** (radio): การ์ดของ `buddies` แบบเดียวกัน + การ์ดสุดท้าย **"ไม่เอาเพื่อน"** · "ติวเงียบๆ คนเดียว" (UM-04 · UC-01 A2 · ไม่ใช่ preset ของ API)
   - ปุ่ม **"ปรับเอง"** และ **"ใช้สองคนนี้"**
3. **เลือกไว้ตอนเปิด:** ติวเตอร์ตัวแรกและเพื่อนติวตัวแรกที่ API ส่ง (Open question 1) · ถ้ามาจาก S05 ด้วย "ย้อนกลับ" ใช้ที่เลือกไว้ (§2.2 ข้อ 7)
4. **กด "ใช้สองคนนี้"** (UC-01 ขั้น 6–7):
   1. `PUT /me/tutor-profile` body `{params: <params ของ preset ที่เลือก>, description: null}`
   2. แล้ว `PUT /me/buddy-profile` body `{enabled: true, params: <params ของ preset>, description: null}` · เลือก "ไม่เอาเพื่อน" → `{enabled: false, params: null, description: null}`
   3. ระหว่างบันทึก: ปุ่มเป็น "กำลังบันทึก…" กดไม่ได้ (รวม "ปรับเอง") · กดซ้ำหรือ Enter ส่งครั้งเดียว
   4. ทั้งสองผ่าน → ไป `/` (หน้า S06 ยังไม่มี · Open question 3)
   5. ล้ม → `role="alert"` "บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง" · ที่เลือกไว้คงอยู่ · กดได้อีก (ส่งทั้งสองใหม่) · `401` → `apiFetch` จัดการ ไม่แสดง alert
5. **กด "ปรับเอง"** → ไป `/setup/crew/custom?tutor=<id>&buddy=<id หรือ none>` (ที่เลือกไว้ส่งไปเป็น preset ฐาน) · ไม่บันทึกอะไร

### 2.2 หน้า `/setup/crew/custom` · S05 ปรับเองด้วยคำพูด (`app/setup/crew/custom/page.tsx` + `components/onboarding/CrewDescribe.tsx`)

1. **เปิดหน้า** → `GET /personas/presets` (ใช้ `params` ของ preset ฐานตอนบันทึกส่วนที่ไม่ได้เล่า) · `tutor` ใน query ไม่มีหรือไม่ตรง id ใด → ใช้ติวเตอร์ตัวแรก · `buddy` ไม่มีหรือไม่ตรง → ตัวแรก · `buddy=none` → ไม่มีส่วนเพื่อนติว (Open question 2) · โหลดล้ม → แบบ §2.1 ข้อ 1
2. **หน้าตา** (wireframe S05): หัว "เล่าให้ฟังหน่อย อยากได้แบบไหน" · คำอธิบาย "เขียนเหมือนเล่าให้เพื่อนฟัง สั้นๆ ก็ได้ · อะไรที่ไม่ได้บอก AI เลือกให้เอง" · ส่วน **ติวเตอร์** และส่วน **เพื่อนติว** (ถ้ามี) · แต่ละส่วนมี:
   - ช่องพิมพ์หลายบรรทัด (มี label "ติวเตอร์ที่อยากได้" / "เพื่อนติวที่อยากได้")
   - "ลองเล่าเรื่องพวกนี้" · ติวเตอร์: ชื่อ และให้เรียกเราว่าอะไร · เสียงผู้ชายหรือผู้หญิง · พูดเป็นกันเอง หรือสุภาพ · สอนทีละขั้น ยกตัวอย่างก่อน หรือกระชับ · เวลาเราผิด อยากให้พูดตรงแค่ไหน · ตลกบ้างไหม ใช้อีโมจิไหม · เพื่อนติว: ชื่อ และให้เรียกเราว่าอะไร · ขี้สงสัย ขี้เล่น หรือขยัน · พูดบ่อยแค่ไหน · เสียงผู้ชายหรือผู้หญิง
   - ปุ่ม **"ดูตัวอย่าง"** (กดไม่ได้เมื่อช่องว่างหรือมีแต่ช่องว่าง)
   - ปุ่ม **"ย้อนกลับ"** และ **"บันทึกแล้วไปต่อ"** ท้ายหน้า
3. **กด "ดูตัวอย่าง"** → `POST /personas/extract` body `{kind, description: <ข้อความในช่องตามที่พิมพ์>, base_preset_id: <id ของ preset ฐานของส่วนนั้น>}` · ระหว่างรอ ปุ่มเป็น "กำลังแปลง…" กดไม่ได้
   - `200` → แสดง **"{params.name} จะพูดประมาณนี้"** + `sample` ในเครื่องหมายคำพูด · `refused` ไม่ว่าง → กล่อง **"ทำให้ไม่ได้: {refused คั่นด้วย ' · '}"** (UC-01 E4 · ไม่ใช่ error)
   - `503` (`persona_unavailable` · UC-01 E5 · wireframe S30) → `role="alert"` แสดง `error.message` ของ API (ไม่มี → "ตอนนี้แปลงไม่ได้ ลองใหม่ หรือใช้แบบสำเร็จรูปที่เลือกไว้ก่อนก็ได้") + ปุ่ม **"ลองใหม่"** (ส่งซ้ำ) และ **"ใช้แบบสำเร็จรูปที่เลือกไว้"** (§2.2 ข้อ 6) · ข้อความในช่องไม่หาย
   - `422` หรือ `429` → `role="alert"` แสดง `error.message` ของ API (ไม่มี → "แปลงไม่ได้ ลองแก้คำบรรยายแล้วลองใหม่") · `401` → `apiFetch`
   - สถานะอื่นหรือ throw → แบบ `503`
4. **แก้ข้อความหลังเห็นตัวอย่าง** → ตัวอย่างของส่วนนั้นหายไป (ไม่ตรงกับข้อความแล้ว) · กด "ดูตัวอย่าง" ใหม่ ส่งข้อความทั้งก้อน (api.md "ปรับต่อก็ส่ง `description` ใหม่ทั้งก้อน")
5. **กด "บันทึกแล้วไปต่อ"** (UM-07 · ต้องเห็นตัวอย่างก่อนบันทึก):
   - กดได้เมื่อ **ทุกส่วนที่มีข้อความมีตัวอย่างที่ตรงกับข้อความปัจจุบัน** และมีข้อความอย่างน้อย 1 ส่วน · ไม่งั้นกดไม่ได้ และมีข้อความใต้ปุ่ม "กด "ดูตัวอย่าง" ก่อนบันทึก"
   - ส่วนที่มีตัวอย่าง → `params` จาก `POST /personas/extract` + `description` = ข้อความที่ส่งไปแปลง · ส่วนที่ไม่ได้เขียน → `params` ของ preset ฐาน + `description: null`
   - `PUT /me/tutor-profile` `{params, description}` แล้ว `PUT /me/buddy-profile` `{enabled: true, params, description}` · ไม่มีส่วนเพื่อนติว (`buddy=none`) → `{enabled: false, params: null, description: null}`
   - ระหว่างบันทึก ปุ่มเป็น "กำลังบันทึก…" · ผ่าน → ไป `/` · ล้มแบบ §2.1 ข้อ 4.5
6. **"ใช้แบบสำเร็จรูปที่เลือกไว้"** (E5) → บันทึกแบบ §2.1 ข้อ 4 ด้วย preset ฐานทั้งสอง (ไม่สนข้อความ) แล้วไป `/`
7. **"ย้อนกลับ"** → ไป `/setup/crew?tutor=<id>&buddy=<id หรือ none>` · ไม่บันทึก (UC-01 A3 ข้อ 6) · S04 เลือกตาม query (§2.1 ข้อ 3)

### 2.3 Accessibility (NFR-A1)

radio ทุกตัวมี label (ชื่อ preset) และอยู่ใน `<fieldset>` ที่มี `<legend>` · ช่องพิมพ์มี label · คำแนะนำผูกด้วย `aria-describedby` · ตัวอย่างประโยคอยู่ใน `role="status"` · ข้อผิดพลาดใน `role="alert"` · ใช้คีย์บอร์ดได้ทุกปุ่ม

### 2.4 ข้อความ (`components/onboarding/strings.ts` · ใหม่)

| key | ข้อความ |
|---|---|
| `crewTitle` | จะติวกับใครดี |
| `crewIntro` | เปลี่ยนได้ทุกเมื่อ · ติวเตอร์คือคนสอน ส่วนเพื่อนติวคือคนนั่งติวเป็นเพื่อน |
| `tutors` | ติวเตอร์ · เลือก 1 |
| `buddies` | เพื่อนติว · จะมีหรือไม่มีก็ได้ |
| `noBuddy` / `noBuddyNote` | ไม่เอาเพื่อน / ติวเงียบๆ คนเดียว |
| `custom` / `useThese` | ปรับเอง / ใช้สองคนนี้ |
| `describeTitle` | เล่าให้ฟังหน่อย อยากได้แบบไหน |
| `describeIntro` | เขียนเหมือนเล่าให้เพื่อนฟัง สั้นๆ ก็ได้ · อะไรที่ไม่ได้บอก AI เลือกให้เอง |
| `tutorDescribe` / `buddyDescribe` | ติวเตอร์ที่อยากได้ / เพื่อนติวที่อยากได้ |
| `hintsTitle` | ลองเล่าเรื่องพวกนี้ |
| `preview` / `previewing` | ดูตัวอย่าง / กำลังแปลง… |
| `willSay(name)` | {name} จะพูดประมาณนี้ |
| `refused(list)` | ทำให้ไม่ได้: {list} |
| `extractDown` | ตอนนี้แปลงไม่ได้ ลองใหม่ หรือใช้แบบสำเร็จรูปที่เลือกไว้ก่อนก็ได้ |
| `extractRefused` | แปลงไม่ได้ ลองแก้คำบรรยายแล้วลองใหม่ |
| `retry` / `usePresets` | ลองใหม่ / ใช้แบบสำเร็จรูปที่เลือกไว้ |
| `back` / `saveNext` | ย้อนกลับ / บันทึกแล้วไปต่อ |
| `previewFirst` | กด "ดูตัวอย่าง" ก่อนบันทึก |
| `loading` / `loadFailed` / `retryLoad` | กำลังโหลด… / โหลดรายชื่อไม่สำเร็จ / ลองอีกครั้ง |
| `saving` / `saveFailed` | กำลังบันทึก… / บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง |

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input | `GET /personas/presets` → `PersonaPresets` | stub: tutor `tutor-gentle` (พี่กร), `tutor-concise` (พี่ตาล), `tutor-funny` (พี่โจ๊ก) · buddy `buddy-curious` (มีน), `buddy-playful` (ต้าร์) |
| Input | คำบรรยาย → `POST /personas/extract` → `PersonaDraft` | `{kind: "tutor", description: "อยากได้พี่ผู้หญิงชื่อพี่ตาล…", base_preset_id: "tutor-concise"}` → `{params, refused: ["ปรับความเร็วเสียง"], sample: "ผิดนะน้อง…"}` |
| Output | `PUT /me/tutor-profile` · `PUT /me/buddy-profile` | `{params: {...}, description: null}` · `{enabled: false, params: null, description: null}` |
| Output | หน้าถัดไป | `/` · หรือ `/setup/crew/custom?tutor=tutor-concise&buddy=none` |

## 4. Acceptance criteria

test ทั้งหมด mock `fetch` ของ `apiFetch` · ไม่เรียก AI หรือ API จริง · preset ใน test ใช้รูปแบบเดียวกับ stub

**S04**

- **AC-1 (UM-03)** Given presets 3 ติวเตอร์ 2 เพื่อนติว When เปิด `/setup/crew` Then เห็น "กำลังโหลด…" ก่อน แล้วเห็นกลุ่ม "ติวเตอร์ · เลือก 1" ที่มี radio 3 ตัวตามลำดับ API แต่ละตัวมีชื่อ + `title` และ `sample` · เรียก `GET /personas/presets` 1 ครั้งผ่าน `apiFetch` (มี `Authorization`)
- **AC-2 (UM-04)** Given เดียวกัน Then กลุ่ม "เพื่อนติว · จะมีหรือไม่มีก็ได้" มี radio 3 ตัว: 2 preset + "ไม่เอาเพื่อน" (ตัวสุดท้าย)
- **AC-3 (UM-03, UM-04)** Given เปิดหน้าโดยไม่มี query Then ติวเตอร์ตัวแรกและเพื่อนติวตัวแรกถูกเลือก · Given query `?tutor=tutor-funny&buddy=none` Then "พี่โจ๊ก" และ "ไม่เอาเพื่อน" ถูกเลือก · id ที่ไม่มี → ตัวแรก
- **AC-4 (UM-03, UM-04)** Given เลือก "พี่ตาล" และ "ต้าร์" When กด "ใช้สองคนนี้" Then `PUT /me/tutor-profile` body `{params: <params ของ tutor-concise>, description: null}` แล้ว `PUT /me/buddy-profile` body `{enabled: true, params: <params ของ buddy-playful>, description: null}` · ระหว่างรอ ปุ่ม "กำลังบันทึก…" กดไม่ได้ · ผ่านทั้งสอง → navigate `/`
- **AC-5 (UM-04 · UC-01 A2)** Given เลือก "ไม่เอาเพื่อน" When กด "ใช้สองคนนี้" Then `PUT /me/buddy-profile` body `{enabled: false, params: null, description: null}`
- **AC-6 (UM-03)** Given `PUT` ใดล้ม (`503` หรือ throw) Then alert "บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง" · ไม่ navigate · ที่เลือกคงอยู่ · กดอีกครั้งส่งทั้ง 2 `PUT` ใหม่ · `401` ไม่แสดง alert
- **AC-7 (UM-03)** Given `GET /personas/presets` ตอบ `503` (หรือ throw) Then alert "โหลดรายชื่อไม่สำเร็จ" + "ลองอีกครั้ง" · ไม่มี radio · กดลองอีกครั้งแล้ว `200` → เห็นการ์ด
- **AC-8 (UM-05)** Given เลือก "พี่ตาล" และ "ไม่เอาเพื่อน" When กด "ปรับเอง" Then navigate `/setup/crew/custom?tutor=tutor-concise&buddy=none` · ไม่มี `PUT`
- **AC-9 (UM-03)** Given กำลังบันทึก When กด "ใช้สองคนนี้" ซ้ำหรือ submit ซ้ำ Then `PUT /me/tutor-profile` ถูกเรียกครั้งเดียว

**S05**

- **AC-10 (UM-05)** Given query `?tutor=tutor-concise&buddy=buddy-curious` When เปิด `/setup/crew/custom` Then เห็นช่อง "ติวเตอร์ที่อยากได้" และ "เพื่อนติวที่อยากได้" พร้อมคำแนะนำ "ลองเล่าเรื่องพวกนี้" ผูกด้วย `aria-describedby` · ปุ่ม "ดูตัวอย่าง" ของแต่ละส่วนกดไม่ได้ตอนช่องว่าง · "บันทึกแล้วไปต่อ" กดไม่ได้
- **AC-11 (UM-05)** Given `buddy=none` Then ไม่มีช่อง "เพื่อนติวที่อยากได้"
- **AC-12 (UM-05, UM-07)** Given พิมพ์คำบรรยายติวเตอร์ When กด "ดูตัวอย่าง" Then `POST /personas/extract` body `{kind: "tutor", description: <ตามที่พิมพ์>, base_preset_id: "tutor-concise"}` · ระหว่างรอ ปุ่ม "กำลังแปลง…" · ได้ `{params: {name: "พี่ตาล", …}, refused: [], sample: "ผิดนะน้อง…"}` → `role="status"` "พี่ตาล จะพูดประมาณนี้" และ "“ผิดนะน้อง…”" · ไม่มีกล่องทำให้ไม่ได้
- **AC-13 (UM-05 · UC-01 E4)** Given extract ตอบ `refused: ["ปรับความเร็วเสียง", "พูดหยาบ"]` Then เห็น "ทำให้ไม่ได้: ปรับความเร็วเสียง · พูดหยาบ" · ไม่ใช่ `role="alert"` · บันทึกต่อได้
- **AC-14 (UM-07)** Given เห็นตัวอย่างของติวเตอร์แล้ว When แก้ข้อความในช่องติวเตอร์ Then ตัวอย่างหาย · "บันทึกแล้วไปต่อ" กดไม่ได้ · มีข้อความ "กด "ดูตัวอย่าง" ก่อนบันทึก"
- **AC-15 (UM-05, UM-07)** Given ติวเตอร์มีตัวอย่าง (params P · ข้อความ D) และไม่ได้เขียนเพื่อนติว When กด "บันทึกแล้วไปต่อ" Then `PUT /me/tutor-profile` `{params: P, description: D}` แล้ว `PUT /me/buddy-profile` `{enabled: true, params: <params ของ buddy-curious>, description: null}` → navigate `/`
- **AC-16 (UM-07)** Given เขียนทั้งสองส่วนแต่ดูตัวอย่างแค่ติวเตอร์ Then "บันทึกแล้วไปต่อ" กดไม่ได้ · ดูตัวอย่างเพื่อนติวแล้วกดได้ · บันทึกส่ง `description` ของทั้งสองส่วน และ buddy `enabled: true` พร้อม params ของตัวอย่าง
- **AC-17 (UM-05 · UC-01 E5)** Given extract ตอบ `503` `persona_unavailable` ที่มี `message` M Then alert แสดง M + ปุ่ม "ลองใหม่" และ "ใช้แบบสำเร็จรูปที่เลือกไว้" · ข้อความในช่องยังอยู่ · กด "ลองใหม่" ส่ง extract ซ้ำด้วยข้อความเดิม · `503` ที่ไม่มี message (หรือ throw) → ข้อความ `extractDown`
- **AC-18 (UM-05 · UC-01 E5)** Given หลัง `503` When กด "ใช้แบบสำเร็จรูปที่เลือกไว้" Then `PUT` ทั้งสองด้วย params ของ preset ฐานและ `description: null` (buddy=none → `enabled: false`) → navigate `/`
- **AC-19 (UM-05)** Given extract ตอบ `422` หรือ `429` ที่มี `message` M Then alert แสดง M · ไม่มีปุ่ม "ใช้แบบสำเร็จรูปที่เลือกไว้" · ไม่มี message → `extractRefused`
- **AC-20 (UM-05 · UC-01 A3 ข้อ 6)** Given query `?tutor=tutor-funny&buddy=none` When กด "ย้อนกลับ" Then navigate `/setup/crew?tutor=tutor-funny&buddy=none` · ไม่มี `PUT`
- **AC-21 (UM-05)** Given บันทึกจาก S05 แล้ว `PUT` ล้ม Then alert "บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง" · ข้อความและตัวอย่างยังอยู่ · ไม่ navigate
- **AC-a11y (NFR-A1)** radio ของติวเตอร์และเพื่อนติวหาได้ด้วย `getByRole("radio", {name})` ใน `group` ที่มีชื่อ "ติวเตอร์ · เลือก 1" / "เพื่อนติว · จะมีหรือไม่มีก็ได้" · ช่องพิมพ์หาได้ด้วย label
- **AC-boundary:** หน้าเว็บไม่มี threshold · ความยาวคำบรรยายสูงสุด (`guards.max_message_chars`) ตัดสินที่ API (`422 message_too_long` → AC-19)
- **AC-tenant (SA-06):** หน้าเว็บไม่อ่านหรือเขียน DB เอง · ทุก request ผ่าน `apiFetch` ที่แนบ token (AC-1 ตรวจ `Authorization`) · การแยกข้อมูลทดสอบที่ API เมื่อ Junior ต่อ DB

## 5. Data changes

ไม่มี

## 6. API / SSE changes

ไม่มี · ใช้ endpoint ตาม api.md v1.25 · type จาก `apps/web/lib/api-schema.ts` ที่มีอยู่ (`PersonaPresets`, `PersonaDraft`, `TutorProfileRequest`, `BuddyProfileRequest`)

## 7. AI calls

ไม่มีจากหน้าเว็บโดยตรง · `POST /personas/extract` เรียก `persona_extract` และ `persona_preview` ที่ API (`persona-extract.md`)

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/onboarding/CrewPicker.test.tsx` (ใหม่) | unit (component) | AC-1 ถึง AC-9, AC-a11y |
| `tests/onboarding/CrewDescribe.test.tsx` (ใหม่) | unit (component) | AC-10 ถึง AC-21 |
| ลองในเบราว์เซอร์ (worklog ขั้น 6) · บัญชีทดสอบ · S05 ใช้ AI จริง | manual | ทุก AC ที่เห็นบนจอ |

## 9. Out of scope

- **S06** ชื่อเล่น ระดับการศึกษา ภาษา · `PATCH /me/profile` รับแค่ชื่อ (#181) · หลังบันทึกจึงไป `/` แทน S06
- **พาไปหน้าที่ค้างหลัง login** (UC-01 E6 · `setup_step`) · `PUT` ยังเป็น stub `setup_step` จะเป็น `crew` ตลอด
- **ทางเข้าหน้า S04** (สมัครแล้วไป S04 · ลิงก์ในหน้าตั้งค่า) · Open question 3
- Google login (UM-02) · สวิตช์อ่านออกเสียงอัตโนมัติใน S05 (TM-09 · ยังไม่มีคอลัมน์ `auto_read`) · ฟังเสียงตัวอย่าง (UM-07 เลื่อนไปหลัง pilot)
- แก้ persona ทีหลังในหน้าตั้งค่า (UM-09 · ต่อจาก #182)

## 10. Open questions

ตัดสินแล้ว (May 2026-12-01 · ใช้ข้อเสนอทุกข้อ): ข้อ 1 เลือกตัวแรกไว้ · ข้อ 2 ซ่อนส่วนเพื่อนติวเมื่อ `buddy=none` · ข้อ 3 บันทึกแล้วไป `/` และรอบนี้เข้าด้วย URL · ข้อ 4 ข้อความตาม §2.4

1. **เลือกไว้ตอนเปิด S04:** wireframe ไม่ได้บอกว่าเปิดมาแล้วเลือกอะไรไว้ · ข้อเสนอ: ติวเตอร์ตัวแรกและเพื่อนติวตัวแรก ปุ่ม "ใช้สองคนนี้" จะกดได้ทันที · ทางอื่น: ยังไม่เลือก ต้องเลือกก่อนกด
2. **S05 เมื่อเลือก "ไม่เอาเพื่อน" ใน S04:** wireframe แสดงทั้งสองส่วน · ข้อเสนอ: ซ่อนส่วนเพื่อนติว (ผู้ใช้เลือกแล้วว่าไม่เอา) · ถ้าอยากได้เพื่อนติวค่อย "ย้อนกลับ" ไปเลือก
3. **ทางเข้าและทางออก:** หน้านี้ยังไม่มีทางเข้าจากหน้าอื่น และ S06 ยังไม่มี · ข้อเสนอ: (ก) หลังบันทึกไป `/` · (ข) ทางเข้าในรอบนี้คือพิมพ์ URL เอง (ใช้ demo และลองในเบราว์เซอร์) · รอบถัดไปเมื่อ DB พร้อม: สมัครแล้วไป S04 (ต้องแก้ `web-signup.md` และ test ที่ review แล้ว) + ลิงก์ "เปลี่ยนติวเตอร์และเพื่อนติว" ในหน้าตั้งค่า (#182)
4. **ข้อความใน §2.4** ใช้ได้ไหม (ส่วนใหญ่มาจาก wireframe S04, S05, S30)

## 11. Spec changes needed

ไม่มีใน `specs/system/` · `use-cases.md` UC-01 ขั้น 9 จะต่างจากของจริงชั่วคราว (หลัง S04/S05 ไป `/` ไม่ใช่ S06) · บันทึกไว้ใน §9 ไม่ต้องแก้ไฟล์
