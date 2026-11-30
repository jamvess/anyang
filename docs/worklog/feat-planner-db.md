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

- [ ] 1. 🤖 `/spec-feature TM-04 TM-18` → `specs/features/planner/planner-db.md` · repository ที่ Jam เรียกตอนต่อห้องติว: บันทึก decision 1 แถว/การตัดสิน · อ่าน `previous_mode` ของ prep · อ่าน/เขียน `stage`, `mode`, `current_topic_id` ของ session · อ่าน/เขียน `topic_progress.stage`, `fail_streak`, `parked_*` · นับ `problems_today` ต่อ skill (วันกรุงเทพ) · ใส่คำถามที่ต้องตัดสินใน §10
- [ ] 2. 🙋 Junior review spec + ตอบ §10 (คาดว่า: เขียน `planner_decisions` ด้วย service role แบบ `ai_calls` หรือเพิ่ม insert policy ผ่าน JWT ผู้ใช้ · `previous_mode` อ่านจาก `planner_decisions` ล่าสุดหรือ `tutor_sessions.mode` · ต้องมี migration ไหม เช่น index `(session_id, created_at)`)
- [ ] 3. 🤖 `/spec-to-tests` → unit (fake client) + integration บน `anyang-dev` + isolation ของ `planner_decisions` (SA-06)
- [ ] 4. 🙋 Junior review test
- [ ] 5. 🤖 `/implement-feature` จน green · ruff · pytest ทั้งหมด
- [ ] 6. 🙋 (ถ้ามี migration) Junior review SQL แล้ว `npx supabase db push` ขึ้น `anyang-dev` หลัง merge · บอกกลุ่ม (migration/RLS)
- [ ] 7. 🤖 handoff ให้ Jam ใน PR: ฟังก์ชันไหนเรียกตอนไหนในห้องติว

## Definition of done

- Jam เรียก repository เดียวได้ครบ: บันทึก planner decision, อ่าน `previous_mode`, อ่าน/เขียน stage ของ session และหัวข้อ, นับ `problems_today` ต่อ skill
- `planner_decisions` ของ tenant อื่นอ่านไม่ได้ (isolation test · SA-06)
- ไม่มีค่าคงที่ใน code (วัน/เวลาจาก config หรือ spec)
- CI ผ่าน · `/code-review` แล้ว · ถ้ามี migration: `data-model.md` อัปเดต

## Decisions

- 2026-11-30 · Junior: เริ่มข้อนี้หลัง #181, #180 เพราะ Jam รอต่อ planner + stage machine เข้าห้องติว

## Next step

ข้อ 1: `/spec-feature TM-04 TM-18` อ่าน `specs/features/planner/planner.md` (§2, AC-4, §10–11), `specs/features/tutor/stage-machine.md` (§2.1, §3, §5, §10–11), ai-orchestration §2.5.7, `app/db/room.py`, `app/db/ai_calls.py` แล้วร่าง `specs/features/planner/planner-db.md`

## Waiting on

ไม่มี

## Notes for next time

- รัน pytest จาก `apps/api` ด้วย `env -u AI_PROVIDER -u APP_ENV -u AUTH_REQUIRED uv run pytest …`
