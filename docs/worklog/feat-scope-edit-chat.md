# แก้ขอบเขตผ่านแชท + change log + skill (SM-06, SM-07, SM-08, SM-12)

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/scope-edit-chat` |
| Checklist item | ขอบเขต: บันทึก `scope_changes` + change log (SM-06, SM-07, SM-08) · `topic_skills` (SM-12) |
| Status | in progress · 2026-12-01 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/scope/scope-edit-chat.md`: `POST /scope/chat` จริง (A8 `scope_edit` → code ตรวจ action ตาม ai-orchestration §2.3.6 → apply ลง draft → เขียน `scope_changes` → `scope_patch` → `token` → `done`) · `GET /scope/changes` จริง (api.md `ScopeChange`) · `exclude_skill` / `include_skill` บน `topic_skills.excluded` · กฎ `exclude` ⇔ `importance = 0` (api.md v1.20 ข้อ 1) · `add_topic` ได้ importance ตอนเพิ่ม · ที่เก็บประวัติแชท (api.md v1.11 ข้อ 4 · ถ้าต้องมี migration ใช้ `0013`) · prompt `scope_edit` v1 ใน §11 ติดป้าย **Jam review** · ไม่แก้ spec ที่แชร์เอง
- [x] 2. 🙋 Junior review spec + ตอบ §10 (ที่เก็บประวัติแชท · ค่าใน config ถ้ามี) · prompt และ eval เป็นของ Jam: ส่งส่วนที่ติดป้ายให้ Jam หรือ Jam มอบให้ตัดสิน
- [x] 3. 🤖 `/spec-to-tests` (domain: ตรวจ action ทุก op + ขอบเขตค่า · service: apply + `scope_changes` + patch · API: SSE ลำดับ event, change log, error · DB: RLS isolation)
- [x] 4. 🙋 Junior review test
- [x] 5. 🤖 `/implement-feature` · test ที่ review แล้ว (`test_scope_edit_api_contract.py`, `test_scope_api_contract.py`) ห้ามแก้
- [x] 6. 🙋 ถ้ามี `0013`: Junior ดู SQL → link `anyang-dev` เอง → `db push --remote --dry-run` → ok → `--remote --yes` → `migration list --remote` → unlink · แล้วรัน integration
- [ ] 7. 🤖 แก้ spec ที่แชร์ตามที่ ok ใน PR เดียวกัน · `/work-done`

## Definition of done

- spec `scope-edit-chat.md` approved (Junior) · prompt `scope_edit` v1 Jam ok (หรือ Jam มอบให้ตัดสิน)
- แก้ขอบเขตผ่านแชทได้ทั้ง 8 op · action ที่ไม่ผ่านการตรวจไม่ถูก apply และ AI ถามใหม่ (UC-02 E2)
- ทุกการแก้เขียน `scope_changes` · `GET /scope/changes` คืน change log ตาม api.md · `Scope.status` กลับเป็น draft หลังแก้
- ไม่มีตัวเลขในโค้ด · RLS isolation test ผ่าน (SA-06) · CI เขียว · contract test เดิมผ่านโดยไม่แก้

## Decisions

- 2026-12-01 · ตาราง `scope_changes` และ `topic_skills.excluded` มีแล้วใน `0001` · ingestion เขียน `topic_skills` แล้ว · งานนี้คือ endpoint จริง + ตรวจ action + เขียน log · migration เฉพาะถ้าที่เก็บประวัติแชทต้องใช้

- 2026-12-01 · Junior: หลัง #185 "ดาว" = ความแม่นของผู้เรียน · spec นี้เขียนเรื่องความสำคัญเป็น **importance** ทุกที่ (ทั้งชื่อ field และคำ) · field เดิมของ API ที่ยังชื่อ `stars` (`ScopeTopic.stars`, `scope_changes.before/after {stars}`) เสนอใน §10 ไม่แก้เอง
- 2026-12-01 · §10 (Junior): 1 (ข) wire คง `stars` · log ใช้ `{importance}` · 2 `scope_messages` owner-only (`user_id`) แบบ `planner_decisions` + guard ข้าม tenant (#148) · 3 `apply_scope_edit` `security invoker` ห้าม definer + test ผู้ใช้อื่น apply กับ prep เราไม่ได้ · 6 key สั้น server map กลับและตรวจ · 7, 8, 10–13 ตามข้อเสนอ · 9 `"คุณบอกว่า{reason}"` / `"คุณปรับเอง"` · 14 `include_skill` อย่างเดียว แก้คำ SM-12 · 15 100/200 [C] Junior บอกกลุ่ม · **ข้อ 4, 5 รอ** · 🔶 Junior ถาม Jam
- 2026-12-01 · §10 ข้อ 4 (ก) ทั้งหมดหรือไม่เลย · ข้อ 5 (ก) ไม่มี AI call เพิ่ม · ข้อความเฉพาะเมื่อ code รู้เหตุผล (§2.2a: `unknown_topic`, `unknown_skill`, `topic_excluded` + ชื่อ, `duplicate_name`, `name_too_long`) ไม่งั้น `RETRY_MESSAGE` · ถ้อยคำให้ May · AC-12b: ไม่ส่ง `reply` ของ AI เลยเมื่อไม่ผ่าน · spec approved · prompt/eval แยกจนกว่า Jam ตอบ
- 2026-12-01 · test แดงถูกเหตุผล (ไม่มี `app/domain/scope_edit.py`, `app/db/scope_edit.py`, `0013`, config) · contract test เดิม 99 ผ่านไม่แตะ · เพิ่มใน spec §2.2: field ของแต่ละ op สำหรับกฎ "field เดียวกัน" · API test ต้องมีไฟล์ `prompts/scope_edit/v1.md` (🔶 Jam) และต้องเพิ่มใน `test_prompt_data_blocks.py` (test ที่ review แล้ว · ถาม Junior ตอน implement)
- 2026-12-01 · test review ok (Junior) · ถ้า Jam ยังไม่ตอบตอน implement: Claude ร่าง `prompts/scope_edit/v1.md` ติด 🔶 ให้ Jam ดูใน PR และลงทะเบียนใน `test_prompt_data_blocks.py` ได้ (ใส่ใน "Changed existing tests") · `0013` เสร็จแล้วแสดง SQL เต็มให้ Junior ดูก่อน link `anyang-dev`
- 2026-12-01 · implement รอบ 1 config (`ai.yaml` 1.29 · 1.28 ใช้ใน #185) · รอบ 2 domain `scope_edit.py` (62 ผ่าน · หัวข้อที่ importance ไม่เปลี่ยนคงเหตุผลเดิม ไม่ส่ง patch เปล่า) · `0013` เขียนแล้ว (test อ่าน SQL ผ่าน) **ยังไม่ push · รอ Junior ดู SQL**
- 2026-12-01 · รอบ 3 repository + service + router + prompt `scope_edit` v1 (🔶 Jam) · unit 2367 ผ่าน · ลงทะเบียน `scope_edit/v1` ใน `test_prompt_data_blocks.py` (Junior อนุญาต · ใส่ Changed existing tests) · ประวัติแชทเขียน `created_at` เพิ่มทีละ µs เพราะ insert เดียวได้ now() เท่ากัน
- 2026-12-01 · `0013` ขึ้น `anyang-dev` (ต้องวาง `0012` ของ #185 ชั่วคราว เพราะ remote มีแต่ main ไม่มี · ห้าม `migration repair` · บันทึกใน PR #188) · integration ล้ม AC-29: `confirmed_at` จากนาฬิกา API แต่ `scope_changes.created_at` จาก DB (DB เร็วกว่าเครื่องนี้ 0.6–0.8s) · Junior เลือก DB เป็นนาฬิกาเดียว → `0014` trigger (ขึ้น `anyang-dev` แล้ว) · integration 21 ผ่าน · รอบ red → green ที่ 4
- 2026-12-01 · #185 ปัญหาเดียวกัน (`self_rated_at`, `last_seen_at` จากนาฬิกา API คนละ instance ได้ · max-instances 2) · Junior เลือก 1+2: trigger ใช้ `now()` ของ DB + ห้องเขียนแบบเทียบค่า `self_rated_at` ที่อ่านมา (ลองซ้ำ 1 ครั้ง) · ทำหลัง #188 ก่อน #187 พร้อม · บอก May ว่า #185 มีแต่ commit ภายใน
- 2026-12-01 · ข้อ 7: api.md v1.27 (v1.26 = #185) · requirements.md v1.5 (v1.4 = #185 · SM-12 คำใหม่ `changed`) · data-model.md (`0013`, `0014`, ERD `scope_messages`) · scope-db.md §9 · stub `scope_changes.json` ใช้ `{importance}` ตาม api.md · ai-orchestration.md §2.3.6–2.3.7 เป็นข้อเสนอใน PR (🔶 Jam)

## Next step

`/work-done` · แล้วแก้ #185 (1+2) ก่อน #187 พร้อม

## Waiting on

- May: ถ้อยคำของข้อความถามใหม่ (§2.2a)
- Jam: prompt `scope_edit` v1 (ยังไม่มีโฟลเดอร์ใน `prompts/` แม้ `config/ai.yaml` อ้างถึง) และ eval ของ prompt
- May: หน้า S13/S14 ต่อ API จริง (หลัง merge)

## Notes for next time

- #185 (self-rating) รอ PR เว็บ #187 ของ May · ห้าม merge ก่อน
