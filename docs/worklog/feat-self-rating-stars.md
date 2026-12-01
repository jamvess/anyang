# ดาว = ความแม่นของผู้เรียน (1–5) · ผู้เรียนให้ดาวตัวเองได้ · ความสำคัญเป็นสี

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/self-rating-stars` |
| Checklist item | (ใหม่ · เพิ่มใน S5 ของ Junior ตอน `/work-done`) ดาวเป็นความแม่น 1–5 + ผู้เรียนให้ดาวตัวเอง (advisor goals 4–5) |
| Status | in progress · 2026-12-01 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/planner/self-rating-stars.md`: `topic_progress.self_rating` (1–5) + `self_rated_at` + `self_checked_at` (migration `0012` · RLS เดิมของตาราง) · endpoint ให้ดาวตัวเอง · config ใหม่ (mastery เริ่มต้นต่อดาว · จำนวนโจทย์เช็คของ ★★★) · ดาวที่แสดง map จาก `level` · ใน §11 ร่างการแก้ `learning-model.md`, `planner.md`, `requirements.md` (SM-03 + requirement ใหม่) และ `api.md` · ติดป้าย **Jam review** ทุกส่วนที่เป็นของ Jam · ไม่แก้ spec ที่แชร์เอง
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
- `progress_card.topics[].mastery_stars` = ความแม่น 1–5 (ช่วงของ `mastery_eff` · ขอบใน config) · `importance` ส่งให้หน้าเว็บทำสี (May) · `self_readiness` บนการ์ด
- ไม่มีตัวเลขในโค้ด · CI เขียว · `0012` ขึ้น `anyang-dev`

## Decisions

- 2026-12-01 · Junior ตัดสิน (Jam ให้เลือก): ดาว 1–3 = ความแม่นของหัวข้อ เริ่ม ★ · ผู้เรียนให้ดาวเองได้ → ตั้ง mastery เริ่มต้น (ค่าต่อดาวใน config) แล้วฝึกขยับตามปกติ · ค่าล่าสุดชนะ · ★★★ ที่ให้เอง → planner ให้โจทย์เช็คสั้น (จำนวนใน config) ไม่ข้าม · ตอบผิดลดระดับ · เก็บ self-rating + เวลา เพื่อเทียบ self-assessment กับผลจริงทีหลัง · ความสำคัญจากข้อสอบเก่าแสดงเป็นสี (May)
- 2026-12-01 · §10 ข้อ 1–4 (Junior): แสดง self-rating จนกว่ามี attempt หลังให้ดาว ไม่แตะ `d_max` · ไม่ดัน readiness · map not_started/weak→★ developing→★★ passed→★★★ · ลบ `stars` ใช้ `mastery_stars` + `importance` · deploy คู่กับเว็บของ May
- 2026-12-01 · เจตนา (Junior รอบ 2): self-rating = รู้สึกพร้อมแค่ไหนก่อนเข้าห้อง · ดาวแสดงทันที · เพิ่ม `self_readiness` บนการ์ด (ถ่วง `signal_r` เหมือน readiness) คู่กับ readiness จริงที่มาจากการฝึกเท่านั้น · planner ใช้ self-rating ที่ pending จัดลำดับ (ต่ำก่อน · ★★★ ได้โจทย์เช็ค · 🔶 Jam)
- 2026-12-01 · รอบ 3 (ทีม · advisor "1–5"): **5 ดาว** · self-rating 1–5 เริ่ม 1 · `mastery_stars` จาก `mastery_eff` 5 ช่วง ขอบใน config (แทนการ map 4 ระดับ) · `mastery_by_star` 5 ค่าจาก `p_init` ถึง `mastery_threshold` · โจทย์เช็คตั้งแต่ `self_rating_check_from_stars` (เสนอ 4) · `self_readiness` ใช้สเกล 5 ดาว
- 2026-12-01 · §10 ข้อ 1, 3, 4 ตามข้อเสนอ (Junior) · เพิ่ม `self_checked_at` ใน `0012`
- 2026-12-01 · ทำก่อน `scope_changes` / `topic_skills` · learning-model.md และ planner เป็นของ Jam: Claude ร่างแล้วติดป้ายให้ Jam review

## Next step

ข้อ 2 (🙋 Junior): ตอบ §10 ข้อ 7 (และข้อ 11) ของ `specs/features/planner/self-rating-stars.md` · ส่งข้อความถึง Jam (§10 ข้อ 2, 5, 6, 8, 9, 10 + แถว 🔶 ใน §11) · ข้อ 2 และ 6 ของ Jam ต้องได้ก่อน `/spec-to-tests`

## Waiting on

- Jam: §10 ข้อ 2, 5, 6, 8, 9, 10 และแถว 🔶 ใน §11 ของ `self-rating-stars.md`
- May: หน้าเว็บที่ deploy คู่กัน (`mastery_stars`, สี `importance`, ที่ให้ดาว, `self_readiness`)

## Notes for next time

- `topics.importance` (ดาวความสำคัญเดิม · `compute_importance`) ยังใช้ภายในต่อ: `d_target`, `signal_r` ของ readiness, planner · เปลี่ยนแค่ความหมายของ "ดาว" ที่ผู้เรียนเห็น
- #120 ไม่ได้รอ May (login merge ใน #138 16 พ.ย.) · แก้ worklog ของ branch นั้นตอนกลับไปทำ
