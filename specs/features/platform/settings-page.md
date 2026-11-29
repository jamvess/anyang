# Feature: หน้าตั้งค่า · ชื่อที่ให้ติวเตอร์เรียก (เป้าข้อ 2 ของ advisor · ฝั่งเว็บ)

| | |
|---|---|
| Area | platform (หน้าเว็บ) |
| Requirements | UM-08 (ชื่อเล่น), UM-09 (แก้ setting ได้ตลอดหลังสมัคร) |
| Owner | May |
| Reviewer | May (spec + test) · Junior ดูย้อนหลัง (เจ้าของ `display-name.md` · API ที่หน้านี้เรียก) |
| Status | approved 2026-11-29 (May ok spec · §10 ใช้ข้อเสนอทุกข้อ) |
| Related system spec | `specs/features/platform/display-name.md` (#181 · `GET` และ `PATCH /me/profile` · §2.3 กฎของชื่อ · §9 "หน้าตั้งค่า (May)") · `api.md` v1.25 `Profile`, `PATCH /me/profile` (อยู่บน branch ของ #181) · `prep-list-page.md` §2.1 ข้อ 6 (หัวหน้า home) · `web-login.md` §2.3 (`apiFetch` แนบ token, 401 → หน้า login) · `web-signup.md` §2.1 ข้อ 6 (กฎที่ backend ตัดสิน หน้าเว็บไม่ตั้งเอง) · `apps/web/CLAUDE.md` |

## 1. Context

advisor ขอให้ติวเตอร์เรียกผู้ใช้ด้วยชื่อแทน "คุณ" และให้ผู้ใช้ตั้งชื่อเองได้ · Junior ทำ API ใน #181 (`PATCH /me/profile` ที่รับ `nickname`) และห้องติวอ่าน `profiles.nickname` อยู่แล้ว (`display-name.md` §2.4) แต่ยังไม่มีหน้าให้ผู้ใช้ตั้งชื่อ · UM-09 เขียนว่ายังไม่มีหน้าตั้งค่าใน wireframe · feature นี้เพิ่มหน้า `/settings` ที่มีช่องเดียวคือ "ชื่อที่ให้ติวเตอร์เรียก" และลิงก์จากหัวหน้า home · ภาษา, ระดับการศึกษา และ persona เพิ่มในหน้านี้ทีหลัง (§9)

## 2. Behavior

### 2.1 หน้า `/settings` (`app/settings/page.tsx` + `components/settings/SettingsForm.tsx`)

1. **เปิดหน้า** → `GET /me/profile` ผ่าน `apiFetch` (แนบ token ของผู้ใช้) · ระหว่างรอแสดง "กำลังโหลด…"
2. **โหลดได้ (`200`)** → แสดงฟอร์ม:
   - หัวหน้า "ตั้งค่า" · ลิงก์ "กลับหน้าหลัก" → `/`
   - ช่อง **"ชื่อที่ให้ติวเตอร์เรียก"** (`type="text"`, มี label, `autoComplete="nickname"`) · ค่าเริ่ม = `nickname` จาก API **ตามที่ได้มา** (null → ช่องว่าง) · placeholder "คุณ"
   - คำอธิบายใต้ช่อง (`aria-describedby`): "เว้นว่างไว้ ติวเตอร์จะเรียกว่า "คุณ""
   - ปุ่ม **"บันทึก"**
3. **โหลดไม่ได้** (สถานะอื่นที่ไม่ใช่ `200` และ `401`, หรือ throw) → `role="alert"` "โหลดการตั้งค่าไม่สำเร็จ" + ปุ่ม "ลองอีกครั้ง" (เรียก `GET` ใหม่) · ไม่แสดงฟอร์ม · `401` → `apiFetch` พาไปหน้า login เอง (`web-login.md` §2.3) หน้านี้ไม่แสดงอะไรเพิ่ม
4. **กดบันทึก** → `PATCH /me/profile` body `{nickname: <ข้อความในช่องตามที่พิมพ์>}` · หน้าเว็บ**ไม่ตัดช่องว่างและไม่ตรวจกฎเอง** · API ตัดช่องว่าง ตัดสินกฎ และเก็บค่าว่างเป็น `null` (`display-name.md` §2.3) · ระหว่างรอ: ปุ่มกดไม่ได้และเขียนว่า "กำลังบันทึก…" (กันส่งซ้ำ)
5. **บันทึกได้ (`200`)** → ช่องแสดง `nickname` ที่ API ตอบกลับ (ตัดช่องว่างแล้ว · null → ว่าง) · `role="status"` "บันทึกแล้ว ห้องติวที่เปิดใหม่จะใช้ชื่อนี้" · ถ้าได้ `null` ข้อความเป็น "บันทึกแล้ว ติวเตอร์จะเรียกว่า "คุณ"" · ปุ่มกดได้อีก
6. **บันทึกไม่ได้** · ข้อความในช่องคงไว้ตามที่พิมพ์ · ปุ่มกดได้อีก · ข้อความใน `role="alert"`:

   | กรณี | ข้อความ |
   |---|---|
   | `422` | ชื่อใช้ได้เฉพาะตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง และต้องไม่ยาวเกินไป (Open question 1) |
   | `401` | ไม่แสดง · `apiFetch` พาไปหน้า login |
   | สถานะอื่น (`404`, `503`, …) หรือ throw | บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง |

7. ข้อความบันทึกแล้ว / ผิดพลาดหายเมื่อผู้ใช้พิมพ์ในช่องอีกครั้ง
8. **ชื่อที่ผิดกฎอยู่แล้ว** (เช่นชื่อจาก Google ที่มี `-` หรือ `'` · `display-name.md` AC-10) แสดงในช่องตามที่เก็บ · กดบันทึกโดยไม่แก้ → `422` → ข้อ 6 · ผู้ใช้แก้แล้วบันทึกใหม่ (`display-name.md` §9)

### 2.2 หัวหน้า home (แก้ `prep-list-page.md` §2.1 ข้อ 6)

หัวหน้า home มีลิงก์ **"ตั้งค่า"** → `/settings` อยู่ก่อนลิงก์ "ออกจากระบบ" · ไม่เปลี่ยนอย่างอื่น

### 2.3 Accessibility (NFR-A1)

ช่องมี label · คำอธิบายผูกด้วย `aria-describedby` · ปุ่มและลิงก์ใช้คีย์บอร์ดได้ · ผลบันทึกอยู่ใน `role="status"` · ข้อผิดพลาดอยู่ใน `role="alert"`

### 2.4 ข้อความ (`components/settings/strings.ts` · ใหม่ · `components/preps/strings.ts` เพิ่ม `settings`)

| key | ข้อความ |
|---|---|
| `title` | ตั้งค่า |
| `back` | กลับหน้าหลัก |
| `loading` | กำลังโหลด… |
| `loadFailed` | โหลดการตั้งค่าไม่สำเร็จ |
| `retry` | ลองอีกครั้ง |
| `nickname` | ชื่อที่ให้ติวเตอร์เรียก |
| `nicknamePlaceholder` | คุณ |
| `nicknameHint` | เว้นว่างไว้ ติวเตอร์จะเรียกว่า "คุณ" |
| `save` | บันทึก |
| `saving` | กำลังบันทึก… |
| `saved` | บันทึกแล้ว ห้องติวที่เปิดใหม่จะใช้ชื่อนี้ |
| `savedCleared` | บันทึกแล้ว ติวเตอร์จะเรียกว่า "คุณ" |
| `invalid` | ชื่อใช้ได้เฉพาะตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง และต้องไม่ยาวเกินไป |
| `saveFailed` | บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง |
| `settings` (preps) | ตั้งค่า |

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (โหลด) | `GET /me/profile` → `Profile` | `{"nickname": null, "education_level": null, "explain_language": "th", "auto_read": false, "setup_step": "crew"}` |
| Input (ผู้ใช้) | ข้อความในช่อง | `"  ปาล์ม "` |
| Output (บันทึก) | `PATCH /me/profile` body `{nickname: string}` | `{"nickname": "  ปาล์ม "}` |
| Output (หน้าจอ) | ช่องแสดงค่าที่ API ตอบ + ข้อความ status | ช่อง "ปาล์ม" · "บันทึกแล้ว ห้องติวที่เปิดใหม่จะใช้ชื่อนี้" |

## 4. Acceptance criteria

test ทั้งหมด mock `apiFetch` · ไม่ใช้ API หรือ AI จริง

- **AC-1 (UM-09)** Given `GET /me/profile` ตอบ `nickname: "ปาล์ม"` When เปิด `/settings` Then เห็น "กำลังโหลด…" ก่อน แล้วเห็นช่องชื่อ "ชื่อที่ให้ติวเตอร์เรียก" ที่มีค่า "ปาล์ม" · มีปุ่ม "บันทึก" และลิงก์ "กลับหน้าหลัก" → `/` · เรียก `apiFetch("/me/profile")` 1 ครั้ง
- **AC-2 (UM-08)** Given `nickname: null` When เปิดหน้า Then ช่องว่าง · placeholder "คุณ" · คำอธิบาย "เว้นว่างไว้ ติวเตอร์จะเรียกว่า "คุณ"" ผูกกับช่องด้วย `aria-describedby`
- **AC-3 (UM-08)** Given โหลดแล้ว When พิมพ์ "  ปาล์ม " แล้วกดบันทึก Then เรียก `PATCH /me/profile` body `{"nickname": "  ปาล์ม "}` (ไม่ตัดช่องว่างเอง) · ระหว่างรอ ปุ่มเป็น "กำลังบันทึก…" และกดไม่ได้ · API ตอบ `nickname: "ปาล์ม"` → ช่องเป็น "ปาล์ม" · `role="status"` "บันทึกแล้ว ห้องติวที่เปิดใหม่จะใช้ชื่อนี้"
- **AC-4 (UM-09)** Given ช่องมี "ปาล์ม" When ลบจนว่างแล้วกดบันทึก Then body `{"nickname": ""}` · API ตอบ `nickname: null` → ช่องว่าง · status "บันทึกแล้ว ติวเตอร์จะเรียกว่า "คุณ""
- **AC-5 (UM-08)** Given ใดๆ When กดบันทึกแล้ว API ตอบ `422` Then `role="alert"` แสดงข้อความ `invalid` · ช่องคงข้อความที่พิมพ์ · ปุ่มกดได้อีก · ไม่มี status "บันทึกแล้ว"
- **AC-6 (UM-09)** Given ใดๆ When บันทึกแล้วได้ `503`, `404` หรือ `apiFetch` throw Then alert "บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง" · ช่องคงข้อความที่พิมพ์ · ปุ่มกดได้อีก
- **AC-7 (UM-09)** Given `GET` ตอบ `503` (หรือ `404` หรือ throw) When เปิดหน้า Then alert "โหลดการตั้งค่าไม่สำเร็จ" + ปุ่ม "ลองอีกครั้ง" · ไม่มีช่องชื่อ · กดลองอีกครั้งแล้ว `GET` ตอบ `200` → เห็นฟอร์ม
- **AC-8 (UM-09 · web-login.md §2.3)** Given `GET` หรือ `PATCH` ตอบ `401` Then หน้านี้ไม่แสดง alert ของตัวเอง (`apiFetch` จัดการพาไปหน้า login)
- **AC-9 (UM-09 · display-name.md AC-10)** Given `nickname: "Mary-Jane O'Neil"` When เปิดหน้า Then ช่องแสดง "Mary-Jane O'Neil" ตามที่ได้ · กดบันทึกโดยไม่แก้แล้ว API ตอบ `422` → ข้อความ `invalid` (AC-5)
- **AC-10 (UM-09)** Given บันทึกสำเร็จหรือผิดพลาดแล้ว When พิมพ์ในช่องอีก 1 ตัว Then ข้อความ status / alert หาย
- **AC-11 (UM-09)** Given กดบันทึกแล้วกำลังรอ When กดปุ่มอีกครั้ง (หรือกด Enter) Then `PATCH` ถูกเรียกครั้งเดียว
- **AC-12 (UM-09)** Given หน้า home When render Then หัวหน้ามีลิงก์ "ตั้งค่า" → `/settings` อยู่ก่อนลิงก์ "ออกจากระบบ" · ลิงก์ "ออกจากระบบ" ยังอยู่ (`prep-list-page.md` AC-7)
- **AC-a11y (NFR-A1)** ช่องหาได้ด้วย label "ชื่อที่ให้ติวเตอร์เรียก" · ปุ่มหาได้ด้วยชื่อ "บันทึก" · กด Enter ในช่องแล้วบันทึก (ปุ่มอยู่ใน `<form>`)
- **AC-boundary:** หน้าเว็บไม่มี threshold ของตัวเอง · ความยาวสูงสุด (`guards.max_persona_text_chars`) ทดสอบที่ API (`display-name.md` AC-boundary) · หน้าเว็บแค่แสดงผล `422` (AC-5)
- **AC-tenant (SA-06):** หน้าเว็บไม่อ่านหรือเขียน DB เอง · ทุก request ไปผ่าน `apiFetch` ที่แนบ token ของผู้ใช้ (AC-1, AC-3 ตรวจว่าเรียกผ่าน `apiFetch`) · การแยกข้อมูลระหว่าง tenant ทดสอบที่ API (`display-name.md` AC-tenant)

## 5. Data changes

ไม่มี

## 6. API / SSE changes

ไม่มี · ใช้ `GET /me/profile` และ `PATCH /me/profile` ตาม `display-name.md` (#181 · api.md v1.25) · `apps/web/lib/api-schema.ts` generate ใหม่ด้วย `pnpm gen:api` หลัง #181 มี route `PATCH` (ห้ามเขียน type เอง)

## 7. AI calls

ไม่มี

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/settings/SettingsForm.test.tsx` (ใหม่) · mock `apiFetch` | unit (component) | AC-1 ถึง AC-11, AC-a11y |
| `tests/preps/PrepListSettingsLink.test.tsx` (ใหม่ · ไม่แก้ `PrepList.test.tsx` ที่ review แล้ว) | unit (component) | AC-12 |
| ลองในเบราว์เซอร์ (ขั้น 6 ของ worklog) · ตั้งชื่อ → เปิดห้องใหม่ → หัวห้องและคำทักใช้ชื่อ · ลบชื่อ → "คุณ" | manual | AC-3, AC-4 + `display-name.md` AC-11 |

## 9. Out of scope

- **ภาษาที่ใช้อธิบาย** · `PATCH` ยังไม่รับ `explain_language` (`display-name.md` §9) · เพิ่มในหน้านี้เมื่อ API รับ (May ตัดสิน 2026-11-29)
- ระดับการศึกษา, อ่านออกเสียงอัตโนมัติ, persona ของ tutor และ buddy (UM-03 ถึง UM-05) · หน้า onboarding S06 (S5)
- เตือนเมื่อออกจากหน้าโดยยังไม่บันทึก
- ชื่อในห้องติวที่เปิดอยู่แล้ว (ใช้ชื่อใหม่เมื่อเปิดห้องใหม่ · `display-name.md` §2.4)

## 10. Open questions

ตัดสินแล้ว (May 2026-11-29 · ใช้ข้อเสนอทุกข้อ): ข้อ 1 (ก) ไม่ตรวจเอง แสดงผล `422` · ข้อ 2 ข้อความตาม §2.4 · ข้อ 3 ลิงก์ที่หน้า home อย่างเดียว

1. **หน้าเว็บตรวจกฎของชื่อเองไหม** · `display-name.md` §9 เขียนว่า "ตรวจในหน้าเว็บด้วยกฎ §2.3 (… ไม่เกิน `max` ตัว)" แต่หน้าเว็บไม่มีค่า `max` (`guards.max_persona_text_chars` อยู่ใน `config/ai.yaml` และ `Profile` ไม่ส่งมา) · ใส่ 20 ในหน้าเว็บเอง = ตัวเลขซ้ำสองที่ ถ้าเปลี่ยน config หน้าเว็บจะผิด · ทางเลือก: (ก) **ไม่ตรวจเอง ให้ API ตัดสินแล้วแสดงผล `422`** แบบกฎรหัสผ่านใน `web-signup.md` · ข้อความบอกกฎตัวอักษรแต่ไม่บอกจำนวน ("ต้องไม่ยาวเกินไป") (ข้อเสนอ · spec นี้เขียนตามนี้) · (ข) ขอ Junior เพิ่ม `limits.max_nickname_chars` ใน `Profile` (แบบ `Room.limits`) แล้วหน้าเว็บตรวจและบอกจำนวน · ต้องแก้ api.md และ test ของ #181
2. **ข้อความ** ในตาราง §2.4 ใช้ได้ไหม · โดยเฉพาะ "ชื่อที่ให้ติวเตอร์เรียก" และ "ห้องติวที่เปิดใหม่จะใช้ชื่อนี้"
3. **ลิงก์ "ตั้งค่า"** อยู่ที่หัวหน้า home อย่างเดียวพอไหม หรือควรมีในห้องติวด้วย (ข้อเสนอ: home อย่างเดียว · ห้องติวไม่มีหัวหน้าแบบนี้)

## 11. Spec changes needed

1. **`prep-list-page.md`** (ไฟล์ของ May) §2.1 ข้อ 6: เพิ่มลิงก์ "ตั้งค่า" → `/settings` ก่อน "ออกจากระบบ" · §2.3 เพิ่ม key `settings`
2. **`display-name.md`** (ของ Junior · อยู่ใน #181) §9 "หน้าตั้งค่า": ถ้าเลือก Open question 1 (ก) ต้องแก้ประโยค "ตรวจในหน้าเว็บด้วยกฎ §2.3" เป็น "หน้าเว็บแสดงผล `422` ไม่ตรวจเอง" · ต้องบอก Junior ก่อน
3. ไม่แก้ `specs/system/` และ `config/`
