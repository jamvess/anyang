# Feature: หน้าเว็บของดาวความแม่น 1–5 · ป้ายความสำคัญ · ให้ดาวตัวเอง (advisor goals 4–6)

| | |
|---|---|
| Area | planner (หน้าเว็บ · การ์ดความคืบหน้าและหน้า scope) |
| Requirements | PM-08 (เสนอใน #185 · ผู้เรียนให้ดาวตัวเอง), TM-15 (การ์ดความคืบหน้า), SM-03 (ความสำคัญ · แสดงเป็นป้ายแทนดาว), PM-03 (ความพร้อม) |
| Owner | May |
| Reviewer | May (spec + test) · Junior ดูย้อนหลัง (`self-rating-stars.md` · API ที่หน้านี้ใช้) |
| Status | approved 2026-12-02 (May ok spec · §10 ใช้ข้อเสนอทุกข้อ · อนุมัติแก้ test ที่ review แล้วตามข้อ 4) · แก้ 8 ธ.ค. คำบนป้ายความสำคัญ §2.1 + AC-1 (May · #195) |
| Related system spec | `specs/features/planner/self-rating-stars.md` (#185 · §2.1 `PUT …/self-rating`, §2.3 `mastery_stars`, §2.4 `self_readiness`, §2.5 การ์ด) · `api.md` v1.26 · `specs/features/tutor/progress-card.md` · `specs/features/scope/scope-review.md` · canvas ที่ทีมโอเค (https://claude.ai/artifact/Qs7CuQrZ72abmbTcp773hu · 1 ธ.ค.) · `apps/web/CLAUDE.md` |

## 1. Context

advisor (25 พ.ย.) ขอให้ดาวบอกว่าผู้เรียนเก่งหรืออ่อนในหัวข้อนั้น 1–5 ดาว ให้ผู้เรียนจิ้มดาวเองได้ เริ่มที่ 1 ดาว และให้ความสำคัญ (advisor เรียกว่าโอกาสออกสอบ · คำบนป้ายดู §2.1) เป็นเครื่องหมายอื่นที่ไม่ใช่ดาว · Junior ทำ API ใน #185: `progress_card.topics[]` เปลี่ยน `stars` (ความสำคัญ 0–3) เป็น `mastery_stars` (ความแม่น 1–5) + `importance` (0–3) และเพิ่ม `self_readiness` · `PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating` ให้ดาวตัวเอง · เป็น **breaking change** หน้าเว็บต้องเปลี่ยนใน deploy เดียวกัน · feature นี้แก้การ์ดความคืบหน้าและหน้า scope ตามแบบใน canvas

## 2. Behavior

### 2.1 ป้ายความสำคัญ (ใช้ทั้งการ์ดและหน้า scope · `components/topics/ImportanceTag.tsx` ใหม่)

| ค่า (`importance` ของการ์ด · `stars` ของ `GET /scope`) | ป้าย | หน้าตา |
|---|---|---|
| 3 | **สำคัญมาก** | พื้นส้มเข้ม ตัวอักษรขาว + ขีดสัญญาณ 3 ขีด |
| 2 | **สำคัญปานกลาง** | พื้นส้มอ่อน ตัวอักษรส้มเข้ม + ขีด 2 |
| 1 | **สำคัญน้อย** | พื้นเทา ตัวอักษรเทาเข้ม + ขีด 1 |
| 0 | ไม่มีป้าย (หน้า scope ใช้ป้าย "ตัดออก" เดิม) | — |
| อื่นๆ / null | ไม่มีป้าย | — |

**เปลี่ยน 8 ธ.ค. (May · `fix/importance-low-label`):** เดิม "ออกบ่อย / ออกบางครั้ง / ไม่เคยออก" · ระดับไม่ได้มาจากข้อสอบเก่าอย่างเดียว (ไม่มีข้อสอบเก่า → แบ่งตามจำนวนหน้า · ผู้ใช้ตั้งเอง เช่น "ไม่ค่อยออก" · `compute-importance.md` §2 ขั้น 2–3) คำเดิมจึงบอกผิดได้ · หน้าเว็บเลือกคำตามที่มาไม่ได้ (business logic) จึงใช้คำที่จริงทุกกรณี · ที่มาจริงอยู่ในเหตุผลข้างชื่อหัวข้อ · คำกลาง "สำคัญปานกลาง" ไม่ใช่ "สำคัญ" เพื่อไม่ให้เป็นส่วนของคำอื่น

- ป้ายบอกด้วยคำเสมอ ไม่ใช้สีอย่างเดียว (คนตาบอดสี) · ขีดสัญญาณเป็น `aria-hidden`
- `aria-label` ของป้าย = "ความสำคัญ: {คำ}"
- ค่ามาจาก API ตรงๆ หน้าเว็บไม่คำนวณ (`apps/web/CLAUDE.md`)

### 2.2 ดาวความแม่น (`components/topics/MasteryStars.tsx` ใหม่)

- ดาว 5 ดวง เต็มตาม `mastery_stars` · `MASTERY_STARS_MAX = 5` เป็นค่าการแสดงผลในหน้าเว็บ ตรงกับ `self_rating.max_stars` ของ API (ไม่มีใน response · Open question 1)
- **แบบอ่านอย่างเดียว** (การ์ด): `aria-label` = "ความแม่น {n} จาก 5 ดาว" · ค่านอก 1–5 → ดาวว่างทั้งหมด และ `aria-label` "ความแม่น —"
- **แบบกดได้** (หน้า scope · §2.4): กลุ่ม radio 5 ตัวใน `<fieldset>` ที่มี `<legend>` "ความแม่น: {ชื่อหัวข้อ}" · radio แต่ละตัวมีชื่อ "{n} ดาว" · เลือก n → ดาว 1..n เต็ม

### 2.3 การ์ดความคืบหน้า (`components/chat/ProgressCard.tsx` · แก้ `progress-card.md`)

1. แถวหัวข้อ: ชื่อ · ป้ายความสำคัญ (§2.1 จาก `importance`) · ดาวความแม่นแบบอ่านอย่างเดียว (§2.2 จาก `mastery_stars`) · ระดับ (`level`) ตามเดิม
2. ตัวเลขบนการ์ด: "ผ่านแล้ว" และ "ความพร้อม" ตามเดิม · เพิ่ม **"ความพร้อมที่คุณประเมิน {self_readiness × 100 ปัดเป็นจำนวนเต็ม}%"** ข้างความพร้อม เมื่อ `self_readiness` ไม่เป็น null · null → ไม่แสดงช่องนี้
3. บรรทัดอธิบายใต้ตัวเลขคงเดิม · เพิ่มบรรทัดเมื่อแสดง `self_readiness`: "ความพร้อมที่คุณประเมินมาจากดาวที่คุณให้เอง ส่วนความพร้อมมาจากการทำโจทย์"
4. ลำดับหัวข้อ ปุ่ม "อีก n หัวข้อ" และป้าย "ถึงรอบทวน" / "นอกเอกสาร" ตามเดิม
5. ไม่มีกล่อง "ควรเน้นต่อ" ของ canvas ในรอบนี้ (การเลือกว่าหัวข้อไหนควรเน้นต้องมาจาก API · Open question 3)

### 2.4 หน้า scope (`components/scope/ScopeReview.tsx` · แก้ `scope-review.md`)

1. ดาวความสำคัญเดิมของแต่ละหัวข้อเปลี่ยนเป็น **ป้ายความสำคัญ** (§2.1 จาก `topic.stars` ของ `GET /scope` ซึ่งยังเป็นความสำคัญ 0–3) · หัวข้อที่ตัดออก (0) อยู่ท้ายและจางตามเดิม ป้าย "ตัดออก" ตามเดิม
2. แต่ละหัวข้อที่ไม่ได้ตัดออกมี **ดาวความแม่นแบบกดได้** (§2.2) และข้อความเล็ก "ให้ดาวตัวเอง · 1 = ยังไม่แม่น 5 = แม่นมาก" ที่หัวรายการครั้งเดียว · หัวข้อที่ตัดออกไม่มีดาว
3. **ค่าเริ่มต้น** ★ (advisor ตอบแล้ว · ตรงกับ `self-rating-stars.md` §2.3 ข้อ 2) · `GET /scope` ไม่ส่งค่าที่เคยให้ (Open question 2) จึงแสดง ★ ทุกครั้งที่เปิดหน้า จนกว่าผู้ใช้จะกด
4. **กดดาว n** → `PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating` body `{stars: n}` ผ่าน `apiFetch` · แสดง n ทันที (ระหว่างรอ radio ของหัวข้อนั้นกดไม่ได้)
   - `200` → ใช้ `mastery_stars` จาก response เป็นค่าที่แสดง
   - ล้ม (`404`, `409`, `422`, `503`, throw) → กลับเป็นค่าก่อนกด · ข้อความ `role="alert"` ใต้หัวข้อ "บันทึกดาวไม่ได้ ลองใหม่อีกครั้ง" · `409 topic_excluded` → "หัวข้อนี้ถูกตัดออกแล้ว" · `401` → `apiFetch` จัดการ ไม่แสดง alert
   - กดซ้ำระหว่างรอไม่ได้ (radio ปิด) · ให้ดาวใหม่ได้ทุกเมื่อ ค่าล่าสุดชนะ
5. การให้ดาว **ไม่เกี่ยว** กับปุ่ม "ยืนยันขอบเขตนี้" · ยืนยันได้โดยไม่ให้ดาว
6. การคลิกที่ดาวไม่เปิด/ปิดรายละเอียดของหัวข้อ (ดาวอยู่นอกปุ่ม `aria-expanded` เดิม)

### 2.5 ข้อความ

- `components/topics/strings.ts` (ใหม่): `importanceHigh` "สำคัญมาก" · `importanceMid` "สำคัญปานกลาง" · `importanceLow` "สำคัญน้อย" · `importanceLabel(word)` "ความสำคัญ: {word}" · `masteryLabel(n)` "ความแม่น {n} จาก 5 ดาว" · `masteryUnknown` "ความแม่น —" · `starOption(n)` "{n} ดาว" · `masteryLegend(name)` "ความแม่น: {name}"
- `components/chat/strings.ts` เพิ่ม: `progressSelfReadinessLabel` "ความพร้อมที่คุณประเมิน" · `progressSelfExplain` "ความพร้อมที่คุณประเมินมาจากดาวที่คุณให้เอง ส่วนความพร้อมมาจากการทำโจทย์"
- `components/scope/strings.ts` เพิ่ม: `rateHint` "ให้ดาวตัวเอง · 1 = ยังไม่แม่น 5 = แม่นมาก" · `rateFailed` "บันทึกดาวไม่ได้ ลองใหม่อีกครั้ง" · `rateExcluded` "หัวข้อนี้ถูกตัดออกแล้ว" · ลบ `stars`, `starsUnknown` (ไม่ใช้แล้ว)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input | `progress_card` / `GET …/progress` → `ProgressCardEvent` | `{readiness: 0.25, self_readiness: 0.4, topics: [{name: "ผลต่างกำลังสอง", mastery_stars: 3, importance: 3, level: "developing", …}]}` |
| Input | `GET /exam-preps/{id}/scope` → `Scope` (`topics[].stars` = ความสำคัญ 0–3 เดิม) | `{topics: [{id: "t3", stars: 3, …}]}` |
| Output | `PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating` | `{stars: 4}` → `200 ProgressTopic {mastery_stars: 4, …}` |
| Output (จอ) | แถวการ์ด / แถว scope | "ผลต่างกำลังสอง · [สำคัญมาก] · ★★★☆☆ · กำลังดี" |

## 4. Acceptance criteria

test ทั้งหมดไม่เรียก API หรือ AI จริง (mock `fetch` · fixture SSE)

**ป้ายและดาว**

- **AC-1 (SM-03)** Given `importance` 3, 2, 1 Then ป้าย "สำคัญมาก", "สำคัญปานกลาง", "สำคัญน้อย" ตามลำดับ · แต่ละป้ายมี `aria-label` "ความสำคัญ: {คำ}" · Given 0, 4, null Then ไม่มีป้าย
- **AC-2 (TM-15)** Given `mastery_stars` 1, 3, 5 Then ดาวเต็ม 1, 3, 5 ดวงจาก 5 และ `aria-label` "ความแม่น n จาก 5 ดาว" · Given 0 หรือ 6 Then ดาวเต็ม 0 ดวง และ "ความแม่น —"

**การ์ดความคืบหน้า**

- **AC-3 (TM-15)** Given การ์ดของ stub ที่มี 4 หัวข้อ (mastery_stars, importance, level ต่างกัน) When render Then แต่ละแถวมีชื่อ ป้ายความสำคัญ ดาวความแม่น และระดับตรงกับข้อมูล · ลำดับตาม API · ไม่มี element ใดอ่าน `stars`
- **AC-4 (PM-08)** Given `self_readiness = 0.404` Then เห็น "ความพร้อมที่คุณประเมิน" "40%" และบรรทัดอธิบายความต่าง · Given `self_readiness = null` Then ไม่มีทั้งสองอย่าง · ความพร้อม (`readiness`) แสดงเหมือนเดิมทั้งสองกรณี
- **AC-5 (TM-15)** test เดิมของการ์ด (จำนวนวัน ผ่านแล้ว ความพร้อม ปุ่ม "อีก n หัวข้อ" ป้ายทวน/นอกเอกสาร การ์ดในแชท) ยังผ่านหลังเปลี่ยน fixture `stars` → `mastery_stars` + `importance` (Open question 4)

**หน้า scope**

- **AC-6 (SM-03)** Given scope ที่หัวข้อมี `stars` 3, 2, 1, 0 Then 3 หัวข้อแรกมีป้ายความสำคัญ §2.1 · หัวข้อ 0 อยู่ท้าย จาง มีป้าย "ตัดออก" ไม่มีป้ายความสำคัญ · ไม่มีดาวความสำคัญแบบเดิม (`[data-star-on]` ของความสำคัญ) เหลืออยู่
- **AC-7 (PM-08)** Given หน้า scope When render Then ทุกหัวข้อที่ไม่ตัดออกมีกลุ่ม radio "ความแม่น: {ชื่อ}" 5 ตัว ("1 ดาว"…"5 ดาว") ที่ "1 ดาว" ถูกเลือก · หัวข้อตัดออกไม่มีกลุ่มนี้ · มีข้อความ "ให้ดาวตัวเอง · 1 = ยังไม่แม่น 5 = แม่นมาก" 1 ครั้ง
- **AC-8 (PM-08)** Given หัวข้อ t3 When เลือก "4 ดาว" Then `PUT /exam-preps/{id}/topics/t3/self-rating` body `{stars: 4}` 1 ครั้งผ่าน `apiFetch` (มี `Authorization`) · ระหว่างรอ radio ของ t3 ปิด · `200` (`mastery_stars: 4`) → "4 ดาว" ถูกเลือก · ไม่เปิดรายละเอียดของหัวข้อ
- **AC-9 (PM-08)** Given `PUT` ตอบ `503` (หรือ throw) Then กลับเป็นค่าก่อนกด · alert "บันทึกดาวไม่ได้ ลองใหม่อีกครั้ง" · กดใหม่ได้ · Given `409 topic_excluded` Then alert "หัวข้อนี้ถูกตัดออกแล้ว" · Given `401` Then ไม่มี alert ของหน้านี้
- **AC-10 (SM-09)** Given ยังไม่ได้ให้ดาว When กด "ยืนยันขอบเขตนี้" Then ยืนยันได้ตามเดิม (test เดิมของการยืนยันยังผ่าน)
- **AC-a11y (NFR-A1)** ดาวแบบกดได้ใช้คีย์บอร์ดได้ (radio ใน fieldset · ลูกศรเลื่อนตัวเลือก) · ป้ายความสำคัญมีคำ ไม่ใช่สีอย่างเดียว
- **AC-boundary:** หน้าเว็บไม่มี threshold ของ learning model · ขอบของดาวและค่า 1–5 ตัดสินที่ API (`self-rating-stars.md` AC-1 ถึง AC-23) · หน้าเว็บทดสอบแค่ค่านอกช่วง (AC-2)
- **AC-tenant (SA-06):** หน้าเว็บไม่อ่านหรือเขียน DB เอง · `PUT` ผ่าน `apiFetch` (AC-8) · การแยก tenant ทดสอบที่ API (`self-rating-stars.md` AC-tenant)

## 5. Data changes

ไม่มี (คอลัมน์อยู่ใน `0012` ของ #185)

## 6. API / SSE changes

ไม่มีจากหน้าเว็บ · ใช้ตาม `self-rating-stars.md` §6 / api.md v1.26 · `apps/web/lib/api-schema.ts` generate ใหม่จาก API ของ #185 (`openapi-typescript` · ทำแล้วใน worklog ขั้น 1)

## 7. AI calls

ไม่มี

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/topics/TopicMarks.test.tsx` (ใหม่) · `tests/topics/StarsReviewFixes.test.tsx` (self-review) | unit | AC-1, AC-2, AC-a11y |
| `tests/chat/ProgressCardStars.test.tsx` (ใหม่) | unit | AC-3, AC-4 |
| `tests/scope/ScopeSelfRating.test.tsx` (ใหม่) | unit | AC-7 ถึง AC-10 · AC-6 อยู่ใน `ScopeReview.test.tsx` (test เดิมที่แก้) |
| test เดิมที่ review แล้ว (`ProgressCard.test.tsx`, `ScopeReview.test.tsx`, fixture `room_session_start.txt`, `scope-s12.json` · และที่ใช้ fixture เดียวกัน) | unit / integration | AC-5, AC-10 · ต้องแก้ตาม Open question 4 |
| ลองในเบราว์เซอร์ (worklog ขั้น 7 · ต้องมี `0012` บน `anyang-dev`) | manual | ทุก AC ที่เห็นบนจอ |

## 9. Out of scope

- กล่อง "ควรเน้นต่อ" (Open question 3)
- ให้ดาวในห้องติวหรือหน้าอื่นนอกหน้า scope
- ให้ดาวหลังยืนยัน scope แล้ว: ซ่อนไว้ตั้งแต่ PR #218 จนกว่า `GET /scope` จะส่งดาวจริง (`scope/scope-edit-entry.md` §2.2 ข้อ 5 · §10 ข้อ 2 ของไฟล์นี้)
- หน้า home แสดงความพร้อม (PM-04 · งานแยก)
- ห้องติวพูดถึงดาวที่ให้หรือให้โจทย์เช็ค (`self-rating-stars.md` §2.6 ข้อ 6 · ต่อเข้าห้องใน PR อื่น)

## 10. Open questions

ตัดสินแล้ว (May 2026-12-02 · ใช้ข้อเสนอทุกข้อ): ข้อ 1 `MASTERY_STARS_MAX = 5` ในหน้าเว็บ · ข้อ 2 รอบนี้ยอมรับ แล้วขอ Junior เพิ่ม `self_rating` ใน `GET /scope` · ข้อ 3 ไม่ทำกล่องควรเน้น · ข้อ 4 อนุมัติแก้ test ที่ review แล้วเฉพาะส่วนที่อ่าน `stars`

1. **จำนวนดาวสูงสุด 5 ในหน้าเว็บ:** API ไม่ส่ง `max_stars` มา · ข้อเสนอ: ใช้ค่าคงที่ของการแสดงผล `MASTERY_STARS_MAX = 5` ในหน้าเว็บ (แบบ `MAX_STARS = 3` เดิม) · ถ้าวันหนึ่ง config เปลี่ยน ต้องแก้สองที่ · ทางอื่น: ขอ Junior ส่ง `max_stars` ใน `ProgressCardEvent`
2. **หน้า scope ไม่รู้ดาวที่เคยให้:** `GET /scope` ไม่ส่ง self-rating และ `GET …/progress` ตอบ `409` ก่อนยืนยัน scope · เปิดหน้าใหม่จึงเห็น ★ ทุกหัวข้อแม้เคยให้แล้ว · ข้อเสนอ: รอบนี้ยอมรับ (ให้ดาวครั้งเดียวก่อนยืนยัน · ค่าล่าสุดชนะ) แล้วขอ Junior เพิ่ม `self_rating` ใน `GET /scope` topics ใน PR ถัดไป · ทางอื่น: ย้ายการให้ดาวไปที่การ์ดความคืบหน้า (หลังยืนยัน อ่านค่าได้)
3. **กล่อง "ควรเน้นต่อ"** ใน canvas: การตัดสินว่าหัวข้อไหนควรเน้น (สำคัญมากแต่ดาวน้อย) เป็น business logic ต้องมาจาก API · ข้อเสนอ: ไม่ทำรอบนี้ ขอ Junior/Jam ส่ง `focus_topic_ids` ทีหลัง
4. **test ที่ review แล้วที่ต้องแก้** (May ต้องอนุมัติ): `ProgressCard.test.tsx` (AC-2 "ดาวเต็ม 1, 3, 2, 3" อ่าน `stars`) · `ScopeReview.test.tsx` ("SM03 fills stars from the API with a star label", "stars %s shows no filled star and a dash label", "SM03 the page shows the API's stars even when the reason disagrees", ตัวที่นับ `[aria-label="0 ดาว"]`) · fixture `tests/fixtures/sse/room_session_start.txt` (`stars` → `mastery_stars` + `importance`) ซึ่ง `ChatRoomStream.test.tsx`, `ChatRoomProblemHistory.test.tsx`, `RoomPageHttp.test.tsx`, `RoomPageSessionEnd.test.tsx` ใช้ · ข้อเสนอ: แก้เฉพาะส่วนที่อ่าน `stars` ให้อ่านป้าย/ดาวแบบใหม่ ไม่แตะส่วนอื่น

## 11. Spec changes needed

1. **`progress-card.md`** (ไฟล์ของ May) §2: ดาว → ดาวความแม่น 1–5 + ป้ายความสำคัญ + ความพร้อมที่ประเมินเอง (อ้าง spec นี้)
2. **`scope-review.md`** (ไฟล์ของ May) §2: ดาวความสำคัญ → ป้าย · เพิ่มการให้ดาวตัวเอง (อ้าง spec นี้)
3. ไม่แก้ `specs/system/` (api.md แก้แล้วใน #185)
