# หน้าลบบัญชี (UM-10)

| | |
|---|---|
| Owner | May |
| Branch | `feat/delete-account` |
| Checklist item | หน้าลบบัญชี (UM-10) |
| Status | in progress · 2026-12-08 |

## Plan

- [x] 1. 🤖 อ่านที่มา (requirements UM-10, api.md `DELETE /me` + รอตัดสินข้อ 6, `web-login.md` ออกจากระบบ, `settings-page.md` ของ #182, use-cases) แล้วสรุปเรื่องที่ต้องตัดสิน (ยังไม่มี wireframe ของหน้านี้)
- [x] 2. 🙋 May ตัดสินหน้าจอและ flow (ทางเข้า, วิธียืนยัน, ข้อความ) ผ่านตัวเลือก
- [x] 3. 🤖 spec `specs/features/platform/delete-account.md` → 🙋 May review
- [x] 4. 🤖 tests จาก AC (Vitest · mock `DELETE /me` + supabase signOut) → 🙋 May review
- [x] 5. 🤖 implement จน test ผ่าน · lint, typecheck, build
- [ ] 6. 🙋 May ลองในเบราว์เซอร์กับ stub (ยังไม่ลบจริง)
- [ ] 7. 🙋 `/work-done`

## Definition of done

- UM-10 ฝั่งหน้าเว็บ: ผู้ใช้หาทางลบบัญชีได้ ยืนยันชัดเจนก่อนลบ เรียก `DELETE /me` แล้วออกจากระบบ
- ทำงานกับ stub (`X-Stub`) · ลบจริงรอ Junior (api.md รอตัดสินข้อ 6)
- spec + test ที่ May review · lint, typecheck, test, build ผ่าน

## Decisions

- 2026-12-08 · May ตัดสิน (spec §10 ข้อ 1–4): หน้าแยก `/settings/delete-account` ลิงก์ท้าย home ก่อน แล้วย้ายไป settings หลัง #182 · ยืนยันด้วยการพิมพ์ "ลบบัญชี" · ลบแล้วไป `/login?deleted=1` · stub (`X-Stub`) บอกตรงๆ ว่ายังไม่ลบจริง ไม่ออกจากระบบ
- 2026-12-08 · เลือกงานนี้เพราะเป็น Must ที่เดินต่อได้ (งาน S5 ที่เหลือรอ API ทั้งหมด) · ทำกับ stub ก่อนแบบ #191

## Next step

ขั้น 6: May ลองหน้า /settings/delete-account ในเบราว์เซอร์กับ stub (ลิงก์ "ลบบัญชี" ล่างหน้าแรก)

## Waiting on

- Junior: `DELETE /me` ลบจริง (`auth.users` ด้วย service role + ไฟล์ใน Storage · api.md รอตัดสินข้อ 6)

## Notes for next time

- หน้าตั้งค่า `/settings` อยู่ใน #182 ยังไม่ merge (รอ Junior ok CORS)
