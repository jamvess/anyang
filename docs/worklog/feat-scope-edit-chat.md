# แก้ขอบเขตผ่านแชท + change log + skill (SM-06, SM-07, SM-08, SM-12)

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/scope-edit-chat` |
| Checklist item | ขอบเขต: บันทึก `scope_changes` + change log (SM-06, SM-07, SM-08) · `topic_skills` (SM-12) |
| Status | in progress · 2026-12-01 |

## Plan

- [ ] 1. 🤖 `/spec-feature` → `specs/features/scope/scope-edit-chat.md`: `POST /scope/chat` จริง (A8 `scope_edit` → code ตรวจ action ตาม ai-orchestration §2.3.6 → apply ลง draft → เขียน `scope_changes` → `scope_patch` → `token` → `done`) · `GET /scope/changes` จริง (api.md `ScopeChange`) · `exclude_skill` / `include_skill` บน `topic_skills.excluded` · กฎ `exclude` ⇔ `importance = 0` (api.md v1.20 ข้อ 1) · `add_topic` ได้ importance ตอนเพิ่ม · ที่เก็บประวัติแชท (api.md v1.11 ข้อ 4 · ถ้าต้องมี migration ใช้ `0013`) · prompt `scope_edit` v1 ใน §11 ติดป้าย **Jam review** · ไม่แก้ spec ที่แชร์เอง
- [ ] 2. 🙋 Junior review spec + ตอบ §10 (ที่เก็บประวัติแชท · ค่าใน config ถ้ามี) · prompt และ eval เป็นของ Jam: ส่งส่วนที่ติดป้ายให้ Jam หรือ Jam มอบให้ตัดสิน
- [ ] 3. 🤖 `/spec-to-tests` (domain: ตรวจ action ทุก op + ขอบเขตค่า · service: apply + `scope_changes` + patch · API: SSE ลำดับ event, change log, error · DB: RLS isolation)
- [ ] 4. 🙋 Junior review test
- [ ] 5. 🤖 `/implement-feature` · test ที่ review แล้ว (`test_scope_edit_api_contract.py`, `test_scope_api_contract.py`) ห้ามแก้
- [ ] 6. 🙋 ถ้ามี `0013`: Junior ดู SQL → link `anyang-dev` เอง → `db push --remote --dry-run` → ok → `--remote --yes` → `migration list --remote` → unlink · แล้วรัน integration
- [ ] 7. 🤖 แก้ spec ที่แชร์ตามที่ ok ใน PR เดียวกัน · `/work-done`

## Definition of done

- spec `scope-edit-chat.md` approved (Junior) · prompt `scope_edit` v1 Jam ok (หรือ Jam มอบให้ตัดสิน)
- แก้ขอบเขตผ่านแชทได้ทั้ง 8 op · action ที่ไม่ผ่านการตรวจไม่ถูก apply และ AI ถามใหม่ (UC-02 E2)
- ทุกการแก้เขียน `scope_changes` · `GET /scope/changes` คืน change log ตาม api.md · `Scope.status` กลับเป็น draft หลังแก้
- ไม่มีตัวเลขในโค้ด · RLS isolation test ผ่าน (SA-06) · CI เขียว · contract test เดิมผ่านโดยไม่แก้

## Decisions

- 2026-12-01 · ตาราง `scope_changes` และ `topic_skills.excluded` มีแล้วใน `0001` · ingestion เขียน `topic_skills` แล้ว · งานนี้คือ endpoint จริง + ตรวจ action + เขียน log · migration เฉพาะถ้าที่เก็บประวัติแชทต้องใช้

- 2026-12-01 · Junior: หลัง #185 "ดาว" = ความแม่นของผู้เรียน · spec นี้เขียนเรื่องความสำคัญเป็น **importance** ทุกที่ (ทั้งชื่อ field และคำ) · field เดิมของ API ที่ยังชื่อ `stars` (`ScopeTopic.stars`, `scope_changes.before/after {stars}`) เสนอใน §10 ไม่แก้เอง

## Next step

ข้อ 1: `/spec-feature` scope-edit-chat (อ่าน ai-orchestration §2.3.6–2.3.7, api.md v1.11 + v1.20, data-model, `routers/scope.py`, `db/scope.py`, `test_scope_edit_api_contract.py`)

## Waiting on

- Jam: prompt `scope_edit` v1 (ยังไม่มีโฟลเดอร์ใน `prompts/` แม้ `config/ai.yaml` อ้างถึง) และ eval ของ prompt
- May: หน้า S13/S14 ต่อ API จริง (หลัง merge)

## Notes for next time

- #185 (self-rating) รอ PR เว็บ #187 ของ May · ห้าม merge ก่อน
