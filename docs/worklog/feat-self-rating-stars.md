# ดาว = ความแม่นของผู้เรียน (1–3) · ผู้เรียนให้ดาวตัวเองได้ · ความสำคัญเป็นสี

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/self-rating-stars` |
| Checklist item | (ใหม่ · เพิ่มใน S5 ของ Junior ตอน `/work-done`) ดาวเป็นความแม่น 1–3 + ผู้เรียนให้ดาวตัวเอง (advisor goals 4–5) |
| Status | in progress · 2026-12-01 |

## Plan

- [ ] 1. 🤖 `/spec-feature` → `specs/features/planner/self-rating-stars.md`: `topic_progress.self_rating` + `self_rated_at` (migration `0012` · RLS เดิมของตาราง) · endpoint ให้ดาวตัวเอง · config ใหม่ (mastery เริ่มต้นต่อดาว · จำนวนโจทย์เช็คของ ★★★) · ดาวที่แสดง map จาก `level` · ใน §11 ร่างการแก้ `learning-model.md`, `planner.md`, `requirements.md` (SM-03 + requirement ใหม่) และ `api.md` · ติดป้าย **Jam review** ทุกส่วนที่เป็นของ Jam · ไม่แก้ spec ที่แชร์เอง
- [ ] 2. 🙋 Junior review spec + ตอบ §10 · ส่งส่วนที่ติดป้ายให้ Jam (ค่าใน config เป็นการตัดสินของ Jam ตาม `roles.md`) · ประกาศในกลุ่มเพราะแตะ `requirements.md`, `api.md`, `config/learning.yaml`
- [ ] 3. 🤖 `/spec-to-tests` (domain: map ดาว, mastery จาก self-rating · DB: repository + RLS isolation · API)
- [ ] 4. 🙋 Junior review test
- [ ] 5. 🤖 `/implement-feature`: migration `0012`, repository, endpoint, config + `settings.py`, `progress_card.stars` ใหม่ · ส่วน planner (โจทย์เช็คของ ★★★) ทำเฉพาะที่ Jam ok ใน spec
- [ ] 6. 🙋 Junior `npx supabase db push` ขึ้น `anyang-dev` หลัง CI เขียว
- [ ] 7. 🤖 แก้ spec ที่แชร์ตามที่ ok ใน PR เดียวกัน · `pnpm gen:api` · `/work-done`

## Definition of done

- spec `self-rating-stars.md` approved (Junior) · ส่วนของ Jam (learning-model, planner, ค่า config) Jam ok
- เก็บ self-rating + เวลาที่ตั้ง ใน `topic_progress` · RLS isolation test ผ่าน (SA-06)
- ผู้เรียนตั้งดาวผ่าน API ได้ · mastery เริ่มต้นมาจาก config · ฝึกแล้วค่าล่าสุดชนะ
- `progress_card.stars` = ความแม่น 1–3 (map จาก `level`) · ความสำคัญยังส่งให้หน้าเว็บทำสี (May)
- ไม่มีตัวเลขในโค้ด · CI เขียว · `0012` ขึ้น `anyang-dev`

## Decisions

- 2026-12-01 · Junior ตัดสิน (Jam ให้เลือก): ดาว 1–3 = ความแม่นของหัวข้อ เริ่ม ★ · ผู้เรียนให้ดาวเองได้ → ตั้ง mastery เริ่มต้น (ค่าต่อดาวใน config) แล้วฝึกขยับตามปกติ · ค่าล่าสุดชนะ · ★★★ ที่ให้เอง → planner ให้โจทย์เช็คสั้น (จำนวนใน config) ไม่ข้าม · ตอบผิดลดระดับ · เก็บ self-rating + เวลา เพื่อเทียบ self-assessment กับผลจริงทีหลัง · ความสำคัญจากข้อสอบเก่าแสดงเป็นสี (May)
- 2026-12-01 · ทำก่อน `scope_changes` / `topic_skills` · learning-model.md และ planner เป็นของ Jam: Claude ร่างแล้วติดป้ายให้ Jam review

## Next step

รอ Junior ok แผน · แล้วทำข้อ 1 (`/spec-feature`)

## Waiting on

- Jam: review ส่วนที่ติดป้ายใน spec (ข้อ 2)

## Notes for next time

- `topics.importance` (ดาวความสำคัญเดิม · `compute_importance`) ยังใช้ภายในต่อ: `d_target`, `signal_r` ของ readiness, planner · เปลี่ยนแค่ความหมายของ "ดาว" ที่ผู้เรียนเห็น
- #120 ไม่ได้รอ May (login merge ใน #138 16 พ.ย.) · แก้ worklog ของ branch นั้นตอนกลับไปทำ
