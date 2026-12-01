# ดาว = ความแม่นของผู้เรียน (1–5) · ผู้เรียนให้ดาวตัวเองได้ · ความสำคัญเป็นสี

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/self-rating-stars` |
| Checklist item | (ใหม่ · เพิ่มใน S5 ของ Junior ตอน `/work-done`) ดาวเป็นความแม่น 1–5 + ผู้เรียนให้ดาวตัวเอง (advisor goals 4–5) |
| Status | in progress · 2026-12-01 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/planner/self-rating-stars.md`: `topic_progress.self_rating` (1–5) + `self_rated_at` + `self_checked_at` (migration `0012` · RLS เดิมของตาราง) · endpoint ให้ดาวตัวเอง · config ใหม่ (mastery เริ่มต้นต่อดาว · จำนวนโจทย์เช็คของ ★★★) · ดาวที่แสดง map จาก `level` · ใน §11 ร่างการแก้ `learning-model.md`, `planner.md`, `requirements.md` (SM-03 + requirement ใหม่) และ `api.md` · ติดป้าย **Jam review** ทุกส่วนที่เป็นของ Jam · ไม่แก้ spec ที่แชร์เอง
- [x] 2. 🙋 Junior review spec + ตอบ §10 · ส่งส่วนที่ติดป้ายให้ Jam (ค่าใน config เป็นการตัดสินของ Jam ตาม `roles.md`) · ประกาศในกลุ่มเพราะแตะ `requirements.md`, `api.md`, `config/learning.yaml`
- [x] 3. 🤖 `/spec-to-tests` (domain: map ดาว, mastery จาก self-rating · DB: repository + RLS isolation · API)
- [x] 4. 🙋 Junior review test
- [x] 5. 🤖 `/implement-feature`: migration `0012`, repository, endpoint, config + `settings.py`, `progress_card.stars` ใหม่ · ส่วน planner (โจทย์เช็คของ ★★★) ทำเฉพาะที่ Jam ok ใน spec
- [x] 6. 🙋 Junior `npx supabase db push` ขึ้น `anyang-dev` หลัง CI เขียว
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
- 2026-12-01 · Jam มอบส่วน 🔶 ทั้งหมดให้ Junior ตัดสิน · Junior: §10 ข้อ 2 เช็คถูก → `self_checked_at` + ไปท้ายคิว · ดาวยังแสดงค่าที่ให้จนกว่า attempt ที่นับครั้งถัดไป · 5 Claude ตรวจ prompt เอง (`open_session` อ่านดาวเป็นความสำคัญ → v3 เปลี่ยนชื่อ fact · `session_summary` ไม่เปลี่ยน · ไม่มี golden set ของ `open_session`) · 6 ค่าตามข้อเสนอ ป้าย [C] · 7 (ก) นับเป็น ★ (ตอบผ่านข้อ 9) · 8 สเกลเดียวกับ readiness · 9 ไม่ได้ให้ดาว = ★ · 10 ★★★★★ ต้อง passed ไม่งั้น ★★★★ · 11 check ใน SQL แบบ `0011` · planner pure function อยู่ใน feature นี้ ห้องติว (ให้โจทย์เช็ค, เขียน `self_checked_at`) ต่อพร้อม planner เข้าห้อง
- 2026-12-01 · Claude เพิ่ม (Jam ดูย้อนหลัง): prerequisite ที่ `self_checked` ถือว่าผ่าน ไม่ให้กฎ prerequisite ดึงกลับ (ไม่งั้นท้ายคิวไม่มีผล)
- 2026-12-01 · แก้ `learning-model.md` (v1.9: §1 self-rating เป็นค่าเริ่ม + ตาราง `mastery_by_star` · §2 ความสำคัญแสดงเป็นสี · §4 ดาวความแม่น 1–5 + ตาราง `star_band_edges`, `max_stars` · §5 self-rating ไม่เปลี่ยนความพร้อม + สูตร `self_readiness`) · `planner.md` (§2.3a ใหม่ + `reason_code` `self_rating_check`) · `topic-progress-db.md` (§2.2 ข้อ 1 ค่าเริ่มจาก self-rating · §2.3 ข้อ 4) ใน PR นี้ · **ต้องใส่รายการนี้ใน PR description ให้ Jam ดูย้อนหลัง**
- 2026-12-01 · test review ok (Junior) · ข้อ 10 ครอบด้วย `test_TM15_five_stars_need_passed` + `…_cap_does_not_touch_a_shown_self_rating`
- 2026-12-01 · **Changed existing tests (approved by Junior)** · ใส่ใน PR description: `test_progress_card_topics_contract.py` (`stars` → `mastery_stars` + `importance` · แถวที่ตรวจช่วง 0–3 ย้ายไป `importance` · ชื่อ test `…_stars_is_plain_integer` → `…_importance_is_plain_integer`) · `test_room_problems.py:78-79` และ `test_room_problems_api.py:237` (`"3 ดาว"` → `"ความสำคัญ 3/3"`) · เหตุผล: decision 4 ลบ `stars` และ §7 เลิกเรียกความสำคัญว่า "ดาว" · test ที่ skip `test_apimd_progress_card_zero_stars` ไม่แตะ (ปิดพร้อม api.md รอตัดสินข้อ 4 ตอน implement)
- 2026-12-01 · implement: 6 รอบ red → green ไม่มีรอบซ้ำ · unit 2336 ผ่าน เหลือ 1 แดง (`test_prompt_data_blocks.py` ต้องเพิ่ม `open_session/v3` ในรายการ prompt · test ที่ review แล้ว · รอ Junior อนุมัติ) · integration รอ `db push` 0012 ขึ้น `anyang-dev` (ในเครื่องไม่มี Docker) · การ์ดใช้ `stored_progress` (ไม่ใช่ค่าเริ่มจาก self-rating) เพื่อไม่ให้ readiness ขึ้น · `self_readiness` default None (contract test เดิมสร้างการ์ดไม่มี field นี้) · tight mode เรียงตามดาวที่ให้ภายในกลุ่มของ mode · ไม่ได้ `pnpm gen:api` (จะทำให้ web typecheck ของ PR นี้แดง · ให้ PR ของ May ทำ)
- 2026-12-01 · Junior: (1) อนุมัติเพิ่ม `open_session/v3` ใน `test_prompt_data_blocks.py` (อยู่ใน Changed existing tests) (2) `db push` ตามขั้นของ 0010/0011: แสดง SQL → Junior link `anyang-dev` เอง → `db push --remote --dry-run` → ok → `push --remote --yes` → `migration list --remote` → unlink (3) merge คู่: May แตก branch จาก `feat/self-rating-stars` ทำ `pnpm gen:api` + เว็บ · merge #185 ก่อนแล้วของ May ทันที
- 2026-12-01 · `0012` ขึ้น `anyang-dev` (dry-run → Junior ok → push --remote --yes → migration list ครบ 0001–0012 → unlink) · integration แดง 1 (repository ไม่ได้อ่านคอลัมน์ใหม่ การ์ดจาก DB จึงได้ ★) → แก้ `_PROGRESS_COLUMNS` / `_progress` → รอบที่ 7 · integration 16 ผ่าน (self-rating, topic_progress, room_problems, rls) · unit 2337 ผ่าน
- 2026-12-01 · ทำก่อน `scope_changes` / `topic_skills` · learning-model.md และ planner เป็นของ Jam: Claude ร่างแล้วติดป้ายให้ Jam review

## Next step

ข้อ 7: `/work-done` · PR description อยู่ที่ scratchpad `pr185.md` (ถ้าหาย ใช้ worklog นี้เขียนใหม่) · ประกาศกลุ่มก่อน merge (0012, config/*.yaml, requirements.md, api.md) · **ห้าม merge จนกว่า PR เว็บของ May พร้อม** แล้ว merge #185 ก่อนแล้วของ May ทันที

## Waiting on

- May: หน้าเว็บที่ deploy คู่กัน (`mastery_stars` 1–5, สี `importance`, ที่ให้ดาว, `self_readiness`) · API PR ห้าม deploy เดี่ยว

## Notes for next time

- `topics.importance` (ดาวความสำคัญเดิม · `compute_importance`) ยังใช้ภายในต่อ: `d_target`, `signal_r` ของ readiness, planner · เปลี่ยนแค่ความหมายของ "ดาว" ที่ผู้เรียนเห็น
- #120 ไม่ได้รอ May (login merge ใน #138 16 พ.ย.) · แก้ worklog ของ branch นั้นตอนกลับไปทำ
