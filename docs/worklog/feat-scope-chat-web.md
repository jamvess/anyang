# หน้า scope: แก้ผ่านแชท + change log (หน้าเว็บ)

| | |
|---|---|
| Owner | May |
| Branch | `feat/scope-chat-web` |
| Checklist item | หน้า scope: แก้ผ่านแชทแล้วรายการอัปเดตทันที + change log (SM-06, SM-07, SM-08) |
| Status | in progress · 2026-12-08 · May ลองของจริงเอง (ไม่รอ Junior) |

## Plan

- [x] 1. 🤖 spec `specs/features/scope/scope-chat-web.md` (S13 แชทแก้ขอบเขต + S14 สรุปสิ่งที่แก้) จาก `scope-edit-chat.md` ของ Junior (#188), api.md v1.11 และ wireframe S13/S14
- [x] 2. 🙋 May review spec (และถ้อยคำข้อความถามใหม่ §2.2a ของ #188 ที่ให้ May ตัดสิน)
- [x] 3. 🤖 tests จาก acceptance criteria (Vitest, mock fetch + SSE fixture) → 🙋 May review tests
- [x] 4. 🤖 S13: "ขอแก้ก่อน" เปิดแชท · `POST /scope/chat` (SSE) · `scope_patch` เปลี่ยนรายการทันที + ป้าย "เมื่อสักครู่" · ปุ่ม "แก้เสร็จแล้ว"
- [x] 5. 🤖 S14: `GET /scope/changes` → สรุป before → after + เหตุผล · "ย้อนไปแก้อีก" / "ยืนยัน แล้วเริ่มติว" (`POST /scope/confirm` เดิม)
- [ ] 6. 🙋 ลองในเบราว์เซอร์ (stub ก่อน · ของจริงหลัง #188 merge) · 7 ธ.ค. merge main (#188 เข้าแล้ว) · `api-schema.ts` ตรงกับ API แล้ว
  - 2026-12-02 · stub ผ่าน (May): ปุ่ม ขอแก้ก่อน, แชท, กำลังคิด…, จอแคบ, แก้เสร็จแล้ว → S14, ย้อนไปแก้อีก · เหลือ: ของจริง (ป้ายเปลี่ยนทันที, S14 มีค่าก่อน → หลัง)

## Definition of done

- SM-06: แก้ขอบเขตด้วยการพิมพ์ในแชทได้ โดยไม่ต้องหาปุ่มแก้ (เสียงอยู่นอก scope · api.md v1.11 ข้อ 5)
- SM-07: ทุก `scope_patch` เปลี่ยนรายการหัวข้อทันทีระหว่างแชท
- SM-08: หน้าสรุป change log พร้อมเหตุผล แล้วกดยืนยันก่อนเริ่มติว
- lint, typecheck, test, build ผ่าน

## Decisions

- 2026-12-02 · merge `origin/feat/self-rating-stars` (#185 + #187) เข้า branch นี้ (May เลือก) · PR นี้ merge หลัง #185
- 2026-12-02 · May: S13 เป็นโหมดของหน้า scope · ผู้พูด "ติวเตอร์" · ใช้ถ้อยคำร่างของ Junior ใน #188 §2.2a · ok แก้ test ที่ review แล้ว ScopeReview.test.tsx:372 (ปุ่มกดได้)
- 2026-12-02 · May ok แก้ test ScopeChanges "confirm sends once" เพิ่ม `await settle()` ก่อนปล่อยคำตอบ (request ออกหลังอ่าน token)
- 2026-12-02 · ทำหน้าเว็บกับ stub ของ api.md v1.11 ก่อน · #188 ของ Junior ยังไม่ merge · type ของ API ใช้จาก `api-schema.ts` ที่มีอยู่ (stub)

## Next step

(สำหรับ Junior หรือ May) ลองของจริงในเบราว์เซอร์ แล้ว `/work-done`:
1. API: `cd apps/api; APP_ENV=local AI_PROVIDER=live AUTH_REQUIRED=true GOOGLE_CLOUD_PROJECT=anyang-513006 GOOGLE_CLOUD_LOCATION=global AI_MODEL_OVERRIDE= uv run fastapi run app/main.py` · เว็บ: `cd apps/web; NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm dev`
2. ใช้ prep ที่มี**ชีท**และยังไม่ยืนยันขอบเขต (prep ที่มีแต่ข้อสอบเก่าหาหัวข้อไม่ได้ · ingestion AC-20) → หน้าขอบเขต → "ขอแก้ก่อน"
3. หัวข้อที่เป็น "ออกบางครั้ง" หรือ "ไม่เคยออก": พิมพ์ "หัวข้อ <ชื่อ> อาจารย์เน้นมาก" → ป้ายเป็น "ออกบ่อย" ทันที + บรรทัดม่วง "… → ออกบ่อย · เมื่อสักครู่"
4. "หัวข้อ <ชื่อ> ไม่ต้องเรียน" → "ตัดออก" + ย้ายไปท้าย
5. "แก้เสร็จแล้ว" → S14 มีค่าก่อน → หลังจริง + "เพราะ…" · "ยืนยัน แล้วเริ่มติว" → ห้องติว
6. ผ่าน → ติ๊กขั้น 6 → `/work-done` (self-review ทำแล้ว · ดูหัวข้อ Self-review · checklist ข้อ "หน้า scope: แก้ผ่านแชท…" ของ May ติ๊กได้)

## Done today (2026-12-07)

- merge main (#185, #188, #190, #192) เข้า branch นี้ ไม่มี conflict · `pnpm exec openapi-typescript` จาก API ของ branch นี้ → `api-schema.ts` ไม่เปลี่ยน (ตรงกับ #188 แล้ว)
- แก้ test `KindEditReviewFixes.test.tsx` ที่ flaky (ของ #192 · Claude เขียน ไม่ใช่ที่ review แล้ว) ให้ poll รอ test
- web: lint 0 error · typecheck · test 634 · build ผ่าน
- ลองของจริงครั้งแรก: ส่งแชทได้ AI ตอบ (`scope_edit` ok) · หัวข้อที่เป็น 3 อยู่แล้ว → ไม่มี patch (ถูก) แต่ AI ตอบว่าปรับแล้ว (ดู Notes)
- ยังไม่ได้ลอง: ป้ายเปลี่ยนจริง, ตัดออก, S14 ค่าจริง, ยืนยัน → ห้องติว

## Done today (2026-12-02)

- merge #185 (+ #187) เข้า branch นี้ (May เลือก) · PR นี้ merge หลัง #185
- spec `specs/features/scope/scope-chat-web.md` (May ตัดสิน §10 ข้อ 1–3) + `scope-review.md` ชี้มาที่ spec ใหม่
- tests 53 ตัว (ScopeEditChat, ScopePatch, ScopeChanges) · May review · แก้ test ที่ review แล้ว 2 จุด (May ok)
- S13 (`ScopeChat.tsx`, โหมดแก้ใน `ScopeReview.tsx`) · S14 (`ScopeChanges.tsx`, route `/preps/[id]/scope/changes`)
- ลองกับ stub ในเบราว์เซอร์ผ่าน (May) · self-review แก้ 8 ข้อ (`ScopeChatReviewFixes.test.tsx`)
- web: lint 0 error · typecheck · test 619 · build ผ่าน

## Self-review (ทำก่อน /work-done · 2 ธ.ค.)

`/code-review high` บน diff ของ branch นี้ (base #185) · 9 ข้อ · แก้ 8 (test `tests/scope/ScopeChatReviewFixes.test.tsx` 9 ตัว): reload เก่าทับ patch ใหม่ · stream ขาดหลัง patch ไม่มีคำตอบ → ข้อความ aiDown · ส่งไม่ผ่านไม่ทับข้อความที่พิมพ์ใหม่ · 401 ล็อกปุ่มส่ง · โหลดใหม่ล้าง alert / 404 · แก้เสร็จแล้วรีเซ็ตแชทและบรรทัดเมื่อสักครู่ · ข้อสอบที่ไม่เข้าหัวข้อแสดงในโหมดแก้ · S14 แสดงซ้ำไม่ทิ้งสรุปและล้าง error เก่า · ไม่แก้ 1: S14 นับจำนวนหัวข้อในหน้าเว็บ (spec §2.5 ข้อ 5 อนุญาต · นับเพื่อแสดง)

## Waiting on

- Junior: ลองของจริง (ขั้น 6) แทน May (May ok 7 ธ.ค.) · ยืนยันว่า migration `0013`, `0017` (และ `0018` ของ #193) ขึ้น anyang-dev แล้ว ไม่งั้นแชทของจริง error
- Junior/Jam: คำตอบของ AI เมื่อ action ไม่เปลี่ยนอะไร (ดู Notes) · `error` ใน `IngestionStep` (งานแยก)

## Notes for next time

- 7 ธ.ค. ลองของจริง: AI ตอบ "ปรับเป็นระดับ 3 แล้ว" ทั้งที่หัวข้อเป็น 3 อยู่แล้ว (no-op · ไม่มี patch ถูกตาม #188 AC-10) → แจ้ง Junior/Jam ให้ code ตอบแทน reply เมื่อไม่มีอะไรเปลี่ยน
- 7 ธ.ค. นอกงานนี้: prep ที่มีแต่ข้อสอบเก่า → ขั้นหาหัวข้อล้ม (ingestion AC-20 · NO_SHEET) แต่ `IngestionStep` ไม่มี `error` S11 จึงโชว์แค่ ✕ + ลองใหม่ที่ล้มซ้ำ → ขอ Junior เพิ่ม `error` แล้ว May ทำหน้าเว็บ (งานแยก)

- stub บน main ส่ง patch ของ topic_id ที่ไม่มีใน prep จริง และ `before`/`after` key `stars` → กับ stub ป้ายไม่เปลี่ยน, S14 ขึ้น "เปลี่ยนแล้ว" (ปกติ)
- ใน test: อย่าเรียก `findByRole` ข้างใน `act(...)` (ค้างจน timeout) · request ออกหลังอ่าน token จึงต้อง `settle()` ก่อนปล่อยคำตอบที่ค้างไว้

- `scope_patch.changes.stars` บน wire ยังหมายถึง importance (แสดงเป็นป้าย ImportanceTag ไม่ใช่ดาว)
- ไม่มี endpoint อ่านประวัติแชท: รีเฟรชแล้วแชทว่าง
