# แก้ขอบเขตผ่านแชท + change log + skill (SM-06, SM-07, SM-08, SM-12)

| | |
|---|---|
| Owner | Junior |
| Branch | `feat/scope-edit-chat` |
| Checklist item | ขอบเขต: บันทึก `scope_changes` + change log (SM-06, SM-07, SM-08) · `topic_skills` (SM-12) |
| Status | in progress · 2026-12-02 |

## Plan

- [x] 1. 🤖 `/spec-feature` → `specs/features/scope/scope-edit-chat.md`: `POST /scope/chat` จริง (A8 `scope_edit` → code ตรวจ action ตาม ai-orchestration §2.3.6 → apply ลง draft → เขียน `scope_changes` → `scope_patch` → `token` → `done`) · `GET /scope/changes` จริง (api.md `ScopeChange`) · `exclude_skill` / `include_skill` บน `topic_skills.excluded` · กฎ `exclude` ⇔ `importance = 0` (api.md v1.20 ข้อ 1) · `add_topic` ได้ importance ตอนเพิ่ม · ที่เก็บประวัติแชท (api.md v1.11 ข้อ 4 · ถ้าต้องมี migration ใช้ `0013`) · prompt `scope_edit` v1 ใน §11 ติดป้าย **Jam review** · ไม่แก้ spec ที่แชร์เอง
- [x] 2. 🙋 Junior review spec + ตอบ §10 (ที่เก็บประวัติแชท · ค่าใน config ถ้ามี) · prompt และ eval เป็นของ Jam: ส่งส่วนที่ติดป้ายให้ Jam หรือ Jam มอบให้ตัดสิน
- [x] 3. 🤖 `/spec-to-tests` (domain: ตรวจ action ทุก op + ขอบเขตค่า · service: apply + `scope_changes` + patch · API: SSE ลำดับ event, change log, error · DB: RLS isolation)
- [x] 4. 🙋 Junior review test
- [x] 5. 🤖 `/implement-feature` · test ที่ review แล้ว (`test_scope_edit_api_contract.py`, `test_scope_api_contract.py`) ห้ามแก้
- [x] 6. 🙋 ถ้ามี `0013`: Junior ดู SQL → link `anyang-dev` เอง → `db push --remote --dry-run` → ok → `--remote --yes` → `migration list --remote` → unlink · แล้วรัน integration
- [x] 7. 🤖 แก้ spec ที่แชร์ตามที่ ok ใน PR เดียวกัน (api.md v1.27 → v1.28)
- [x] 8. 🤖 review ของ #188 (a)–(d) + นาฬิกา `scope_messages` → `0017` (ขึ้น `anyang-dev` แล้ว 2026-12-02)
- [ ] 9. 🤖 `/work-done` ต่อ: self-review findings (ดู Next step) → PR body → `gh pr ready 188` · **ห้าม merge** จนกว่า #185 → #187 พร้อม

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

- 2026-12-02 · review ของ #188 (Junior): (a) หัวข้อที่ exclude ได้ `REASON_EXCLUDED` · (b)(c) `0017`: lock prep + `p_expected` → `PT409` · insert เฉพาะ `is_new` เสมอแม้ `p_expected` null · ห้องตอบ `scope_changed` · (d) `StrictBool` · (e) `scope_messages` นาฬิกา DB + `seq` · `p_expected default null` เพื่อ test เดิมที่ review แล้ว → follow-up ทำให้ required (spec §9) · `0016` (#185) และ `0017` ขึ้น `anyang-dev` แล้ว (remote 0001–0017) · integration 24 ผ่าน · CI เขียว
- 2026-12-02 · `/work-done` เริ่มแล้ว: merge main (#189) · commit 4ffe9b3 · `/code-review high` ได้ 8 ข้อ ยังไม่แก้ (ดู Next step)

## Next step

ทำ `/work-done` ของ #188 ต่อจาก self-review (**ห้าม merge**):
1. แก้ข้อ 1 (important): `routers/scope.py` `scope_chat` ไม่มี auth และไม่ได้ห่อ `ai_call_context` → ส่ง `auth` เข้า `services/scope_edit.chat_events` แล้วห่อ `gateway.call("scope_edit", ...)` ด้วย `with ai_call_context(auth.tenant_id, auth.user_id)` + unit test ใหม่ (ห้ามแก้ test ที่ review แล้ว)
2. แก้ข้อ 7 (nit): `topics_text` เรียง skill ตาม string (`t1.s10` ก่อน `t1.s2`) → เรียงตามลำดับของ `keys_of`
3. รอ Junior ตอบ (ถามไว้แล้ว 2026-12-02): ข้อ 2 `thinking: low` ให้ `scope_edit` ใน `config/ai.yaml` (ไฟล์แชร์ · ของ Jam) · ข้อ 3 `0018` เพิ่ม `seq` ให้ `scope_changes` (PR นี้หรือ follow-up · ต้อง CI → link → push อีกรอบ) · ข้อ 4 แถว `system` เมื่อ importance ของหัวข้อที่ `reorder` เปลี่ยน (แก้ spec §2.3 ข้อ 9) · ข้อ 5 `exclude` แตะ field importance (แก้ spec §2.2)
4. อธิบายใน PR ไม่แก้: ข้อ 6 (ตั้งค่าเดิมไม่เป็น `user` ตาม §2.1 ข้อ 8 / AC-10) · ข้อ 8 (ไม่มี `evals/scope_edit/` · Jam ตัดสินตาม §11)
5. รัน check → commit `fix: self-review findings` → push → PR body (Self-review, web test flaky 1/5, evals, follow-up `p_expected`) → `gh pr edit 188 --body-file` → `gh pr ready 188` → ร่างข้อความกลุ่ม (migration 0013/0014/0017, api.md v1.28) → ลบ worklog นี้

## Waiting on

- Junior: ตอบข้อ 2, 3, 4, 5 ของ self-review
- Jam: prompt `scope_edit` v1, eval, `thinking` ใน `ai.yaml`
- May: ถ้อยคำข้อความถามใหม่ (§2.2a รวม `scope_changed`) · #187 (ก่อน merge #185 แล้วจึง #188)

## Notes for next time

- ลำดับ merge: #185 → #187 (May) → #188 · ห้าม `gh pr merge` โดยไม่ถาม Junior
- `0017` ขึ้น `anyang-dev` แล้ว · ชื่อ index เดิม `scope_messages_exam_prep_id_created_at_idx` ถูกต้อง (Junior เช็คใน SQL Editor)
- #190 (ปิด #184, test ของ Jam กรอง tenant_id) CI เขียว รอ Junior ok merge · worktree wt184 ใน scratchpad ลบหลัง merge
- worktree wt185 (`feat/self-rating-stars`) ยังอยู่
- งานถัดไปหลัง #188: #120 (`chore/staging-live-auth`) · worklog ของมัน Next step เก่า (login merge แล้วใน #138) · แก้ตอน resume
- pytest: `env -u AI_PROVIDER -u APP_ENV -u AUTH_REQUIRED -u GOOGLE_CLOUD_PROJECT -u GOOGLE_CLOUD_LOCATION uv run pytest -q -p no:cacheprovider`
