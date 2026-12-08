# ป้ายความสำคัญ: สำคัญมาก / สำคัญปานกลาง / สำคัญน้อย

| | |
|---|---|
| Owner | May |
| Branch | `fix/importance-low-label` |
| Checklist item | หน้าเว็บดาวความแม่น 1–5 + สีความสำคัญ + ให้ดาวตัวเอง + ความพร้อมที่ประเมินเอง (advisor goals 4–6 · คู่กับ #185 · PM-08, TM-15, SM-03) |
| Status | in progress · 2026-12-08 |

## Plan

- [x] 1. 🙋 May เลือกคำของป้าย (ตอบผ่านตัวเลือก)
- [x] 2. 🤖 แก้ `components/topics/strings.ts` + คำที่คาดหวังใน test (May ok แก้ test ที่ review แล้ว) + spec ของ May (`self-rating-web.md`, `scope-review.md`, `scope-chat-web.md`, `add-files-later.md`)
- [x] 3. 🙋 May ดู diff แล้ว ok (8 ธ.ค. · ไม่ติ๊ก S4 demo) (หน้า scope + การ์ดความคืบหน้า) แล้ว `/work-done`

## Definition of done

- ป้ายระดับ 3/2/1 เป็น "สำคัญมาก" / "สำคัญปานกลาง" / "สำคัญน้อย" ทุกหน้า (S12, S13, S14, การ์ดความคืบหน้า) · `aria-label` "ความสำคัญ: {คำ}"
- spec ของ May ตรงกับคำใหม่ พร้อมเหตุผลที่เปลี่ยน
- lint, typecheck, test, build ผ่าน

## Decisions

- 2026-12-08 · ระดับไม่ได้มาจากข้อสอบเก่าอย่างเดียว (ไม่มีข้อสอบเก่า → แบ่งตามจำนวนหน้า · ผู้ใช้ตั้งเอง) "ไม่เคยออก" จึงบอกผิดได้ · หน้าเว็บเลือกคำตามที่มาไม่ได้ (business logic) → ใช้คำความสำคัญ (May เลือก)
- 2026-12-08 · คำกลาง "สำคัญปานกลาง" ไม่ใช่ "สำคัญ" เพราะเป็นส่วนของคำอื่น ทำให้ test `toContain` อ่อนลงเงียบๆ (May เลือก)
- 2026-12-08 · May ok แก้คำที่คาดหวังใน test ที่ review แล้ว: TopicMarks, StarsReviewFixes, ProgressCardStars, ScopeReview, ScopePatch, ScopeChanges, ScopeEditChat (+ ScopeChatReviewFixes ที่ Claude เขียน) · ไม่แตะสิ่งที่ test ตรวจ · ไม่แตะ `reason` ใน fixture และ "ยังไม่เคยออกในข้อสอบเก่า"

## Next step

May ดูป้ายในเบราว์เซอร์ แล้ว `/work-done`

## Waiting on

ไม่มี

## Notes for next time

- spec ระบบ (`compute-importance.md`, `ai-orchestration.md`, `learning-model.md`) ใช้ "ไม่เคยออก" เป็นคำอธิบายกฎ ไม่ใช่ป้าย → ไม่แก้
