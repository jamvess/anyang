# DB ของ planner: `planner_decisions` + เก็บ stage ของ session

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/planner-db` |
| Checklist item | DB ของ planner: `planner_decisions` + เก็บ stage ของ session (TM-04, TM-18) |
| Status | in progress · 2026-11-30 |

## สิ่งที่มีอยู่แล้ว (สำรวจ 30 พ.ย.)

- `0001_init.sql` มีตาราง `planner_decisions` แล้ว (`session_id`, `mode`, `decision jsonb`, `reason_code`, `inputs jsonb`) · RLS เปิด · policy **select อย่างเดียว** (เหมือน `ai_calls`, `buddy_events` ที่เขียนด้วย service role · `app/db/ai_calls.py`)
- `tutor_sessions` มี `stage` (probe/teach/verify/practice/done/park), `mode`, `current_topic_id` แล้ว · `topic_progress` มี `stage`, `fail_streak`, `skill_coverage`, `parked_reason`, `parked_at` แล้ว (stage-machine.md §5)
- domain เสร็จแล้วของ Jam: `app/domain/planner.py` (#166 · ต้องการ `previous_mode` · AC-4) · `app/domain/stage_machine.py` (#168 · ผู้เรียกเก็บ `stage`, `fail_streak` · ต้องนับ `problems_today` ต่อ skill)
- planner.md §11: Junior ทำ `planner_decisions` + เก็บ mode ครั้งก่อนของ prep · การต่อเข้าห้องติวเป็นของ Jam (PR ถัดไป)

## Plan

- [x] 1. 🤖 (30 พ.ย. · draft) `/spec-feature TM-04 TM-18` → `specs/features/planner/planner-db.md` · repository ที่ Jam เรียกตอนต่อห้องติว: บันทึก decision 1 แถว/การตัดสิน · อ่าน `previous_mode` ของ prep · อ่าน/เขียน `stage`, `mode`, `current_topic_id` ของ session · อ่าน/เขียน `topic_progress.stage`, `fail_streak`, `parked_*` · นับ `problems_today` ต่อ skill (วันกรุงเทพ) · ใส่คำถามที่ต้องตัดสินใน §10
- [x] 2. 🙋 (30 พ.ย. · approved) Junior review spec + ตอบ §10 (คาดว่า: เขียน `planner_decisions` ด้วย service role แบบ `ai_calls` หรือเพิ่ม insert policy ผ่าน JWT ผู้ใช้ · `previous_mode` อ่านจาก `planner_decisions` ล่าสุดหรือ `tutor_sessions.mode` · ต้องมี migration ไหม เช่น index `(session_id, created_at)`)
- [x] 3. 🤖 (30 พ.ย. · red) `/spec-to-tests` → unit (fake client) + integration บน `anyang-dev` + isolation ของ `planner_decisions` (SA-06)
- [x] 4. 🙋 (30 พ.ย. · ok) Junior review test · เพิ่ม comment ใน `_same_tenant_user` ว่าพึ่ง JWT hook ที่เลือก membership แรกสุด
- [x] 5. 🤖 (30 พ.ย. · green) `/implement-feature` จน green · ruff · pytest ทั้งหมด · `app/db/planner.py` + `0010` · unit 2265 ผ่าน · integration 106 ผ่านบน CI (Supabase ในเครื่องของ CI apply `0010` แล้ว) · ในเครื่องไม่มี Docker จึงไม่ได้รัน integration เอง
- [x] 6. 🙋 (30 พ.ย. · Junior ok SQL · count = 0 บน dev · `db push` ขึ้น `anyang-dev` แล้ว · `migration list` 0001–0010 ตรงกัน · unlink แล้ว · staging ตรวจทีหลังพร้อม 0005–0010) Junior review SQL แล้ว `npx supabase db push` ขึ้น `anyang-dev` (ก่อน merge เพื่อให้ integration เขียว · Junior ขอดู SQL ก่อน push) · บอกกลุ่ม (migration/RLS)
- [x] 7. 🤖 (30 พ.ย. · ใน PR #183 body) handoff ให้ Jam ใน PR: ฟังก์ชันไหนเรียกตอนไหนในห้องติว

## Definition of done

- Jam เรียก repository เดียวได้ครบ: บันทึก planner decision, อ่าน `previous_mode`, อ่าน/เขียน stage ของ session และหัวข้อ, นับ `problems_today` ต่อ skill
- `planner_decisions` ของ tenant อื่นอ่านไม่ได้ (isolation test · SA-06)
- ไม่มีค่าคงที่ใน code (วัน/เวลาจาก config หรือ spec)
- CI ผ่าน · `/code-review` แล้ว · ถ้ามี migration: `data-model.md` อัปเดต

## Decisions

- 2026-11-30 · Junior: เริ่มข้อนี้หลัง #181, #180 เพราะ Jam รอต่อ planner + stage machine เข้าห้องติว
- 2026-11-30 · Junior (ก่อนร่าง spec): เขียนด้วย JWT ผู้ใช้ + insert policy ไม่ใช้ service role · `previous_mode` = แถว decision ล่าสุดของ prep ไม่มีคอลัมน์แยก · index ตาม hot path · กัน FK ข้าม tenant (#148) ในของใหม่ · อ่าน domain ของ Jam (#166, #168) ก่อน
- 2026-11-30 · พบตอนร่าง: `planner_decisions` ไม่มี `user_id` (policy tenant ให้คนอื่นใน tenant อ่าน inputs ได้) และไม่มี `exam_prep_id` → spec §2.2 เพิ่มทั้งคู่ใน `0010` · `problems_today` ใช้ index เดิมของ `attempts` ได้ ไม่เพิ่ม index
- 2026-11-30 · Junior §10: (1) เขียน `tutor_sessions.mode` เป็นข้อมูลอย่างเดียว การตัดสินอ่านจาก `planner_decisions` ล่าสุด (2) ออกจาก Park ล้าง `parked_*` (3) `problems_today` นับแถว `problems` ที่ให้ไปวันนี้ใน session ของผู้ใช้ (`problems.session_id → tutor_sessions.user_id`) โจทย์ที่ข้ามก็นับ · เพิ่ม index `problems (topic_id, created_at)` (4) `app/db/planner.py` แยก · §11: `data-model.md` ok · `ai-orchestration.md` v1.10 ร่างใน PR นี้ Junior บอก Jam ก่อน merge
- 2026-11-30 · `/spec-to-tests`: spec §2.5 ข้อ 2 เพิ่ม: `save_topic_stage` update ก่อน · ไม่มีแถว → insert ที่ `mastery = bkt.p_init` (`mastery` not null ไม่มี default · upsert จะทับ mastery) · AC-12 ตรวจ mastery ของแถวใหม่

## Next step

บอกกลุ่มเรื่อง migration/RLS ของ `0010` · ข้อ 7 handoff อยู่ใน PR body แล้ว → `/work-done` · ก่อน merge ต้องได้ ok จาก Jam (ด้านล่าง)

## Waiting on

- Junior: ตรวจ `select count(*) from planner_decisions` = 0 บน `anyang-staging` ก่อน push 0005–0010 ขึ้น staging
- Jam: ok `ai-orchestration.md` v1.10 (§2.5.7, §3.2) และ `stage-machine.md` §11 เรื่อง `problems_today` (Junior บอกก่อน merge)

## Notes for next time

- รัน pytest จาก `apps/api` ด้วย `env -u AI_PROVIDER -u APP_ENV -u AUTH_REQUIRED uv run pytest …`
