# Feature: buddy ในห้องติว (ฉากของ buddy หลังคำอธิบาย · `buddy_events`)

| | |
|---|---|
| Area | buddy · tutor |
| Requirements | TM-05 (buddy แทรกตามกฎของ code) · TM-20 (ข้อความ buddy แยกจาก tutor) · TM-13 (ประวัติแชท) · AI-01 (ผ่าน gateway) · SA-06 |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (migration + RLS · `app/db/*` ใหม่ · `db push`) · May ดูย้อนหลัง (หน้าเว็บรับ event อยู่แล้ว ไม่แก้) |
| Status | approved 2026-12-26 (Jam · §10 ทุกข้อตามข้อเสนอ (ก) · แก้ `config/ai.yaml`, api.md, ai-orchestration §2.1.6, migration 0019 + data-model.md ได้) |
| Related system spec | ai-orchestration.md §2.1.3–2.1.8 · `tutor/buddy-rules.md` (`buddy_decide` · §9 งานของ PR นี้) · `tutor/stage-room.md` §2.4 (Step หลังตอบ) · `tutor/room-answers-db.md` §2.2 (คำอธิบายแล้วโจทย์ถัดไป) · `tutor/chat-streaming.md` AC-4 (เว็บต่อ bubble ตาม speaker) · api.md "SSE events" (`token {speaker}`, `done.message_ids`) · `0001_init.sql` (`buddy_events`, `buddy_profiles`, `tutor_sessions.buddy_muted`, `past_exam_questions.trap`, `topic_skills.common_mistakes`) |

## 1. Context

#207 ทำ `buddy_decide` เป็น pure function แล้ว แต่ห้องติวยังไม่เรียก · หน้าเว็บแสดง `token` speaker `buddy` เป็น bubble ของ buddy ได้แล้ว (chat-streaming AC-4) · feature นี้ต่อ buddy เข้าห้องติวในทางที่มี token (DB): หลังคำอธิบายของคำตอบที่จบโจทย์ ก่อนโจทย์ข้อถัดไป (gap · §2.1.3) code สร้าง `BuddyState` จาก DB → `buddy_decide` → ถ้าได้ฉาก AI เขียนบทของ buddy (และ tutor ที่ตอบกลับ) → stream → บันทึก `messages` + `buddy_events` · ห้องเดโม่ในเครื่องไม่เปลี่ยน

## 2. Behavior

ค่าทุกตัวจาก `config/learning.yaml` → `buddy:` ผ่าน `buddy_decide`

### 2.1 จังหวะ (gap · ai-orchestration §2.1.3)

1. ใช้เฉพาะคำตอบที่**จบโจทย์** (`record_check` ถูกเรียก: ถูก · เฉลย · ยอมแพ้) ทั้งพิมพ์ รูป และยืนยันลายมือ (ทางเดียวกัน `_verdict_and_explanation` / `give_up_events`)
2. คำตอบที่โจทย์ยังค้าง (`continue`, `ask_working`, ใบ้ · `SAME_PROBLEM_AGAIN`) → ไม่มี buddy (gate โจทย์ค้าง · ไม่สร้าง state เลย)
3. ลำดับ SSE: `verdict` → `token` tutor (คำอธิบาย) → **ฉาก buddy** (§2.4) → `token` tutor "ข้อต่อไปนะ" → `problem` → `done` · code เลือกโจทย์ข้อถัดไป**ก่อน**เขียนฉาก (ส่งหลังฉาก) เพื่อให้ client ที่ออกระหว่างรอฉากยังมีโจทย์ (self-review 2026-12-26)
4. คำอธิบายล้ม (degrade · `error`) → ไม่มี buddy (ฉากต่อจากคำอธิบายที่จบแล้วเท่านั้น)
5. ทางข้อความที่ไม่มีโจทย์ค้าง (`tutor_reply`) และข้อยกเว้นนอกเรื่อง (§2.1.7) ไม่อยู่ใน PR นี้ (ยังไม่มี intent · §9)

### 2.2 `BuddyState` จาก DB

| field | ค่า |
|---|---|
| `enabled`, `frequency` | `profile_facts().buddy` (`buddy_profiles` ล่าสุด) · ไม่มีแถว → `enabled = false` · `frequency` = `params.frequency` (params null → None) |
| `muted` | `tutor_sessions.buddy_muted` ของ session นี้ |
| `mode` | `session_mode(...)` (mode ของ session · planner-room §2.5) |
| `problem_pending` | false (§2.1 ข้อ 2 กันไว้แล้ว) |
| `count_in_topic` | แถว `buddy_events` ของ session นี้ที่ `topic_id` = หัวข้อของโจทย์ที่เพิ่งจบ |
| `teach_back_asked` | มีแถว role `teach_back` ในชุดเดียวกัน |
| `turns_since_buddy` | จำนวนแถว `messages` ฝั่งผู้ใช้ของ session นี้ที่หลังข้อความ `buddy` ล่าสุดของ session: role `user` และโน้ต `system` ฝั่งผู้ใช้ (`(ส่งรูปวิธีทำ)…`, `(ยืนยันคำตอบ)…` · คนที่ตอบด้วยรูป · self-review 2026-12-26) · ไม่มีข้อความ buddy → None (§10 ข้อ 5) |
| `intent` | None (§2.1 ข้อ 5) |
| `fail_streak` | `Step.fail_streak` ของคำตอบนี้ (stage-room §2.4) |
| `last_error_type` | `error_type` ของคำตอบนี้ (ยอมแพ้ = `no_answer`) |
| `topic_just_done` | `Step.stage = done` |
| `hardest_skill` | §2.3 |
| `teach_just_ended` | `Step.teach` ไม่ null (อธิบายแล้วต่อด้วย Verify · buddy-rules §10 ข้อ 5) |
| `traps` | `past_exam_questions.trap` ที่ไม่ว่างของ skill ของโจทย์ (`skill_id`) เรียงตาม `page_no`, `q_no` (ลำดับในข้อสอบ · null ไว้ท้าย) แล้ว `id` · ตารางไม่มี `created_at` (แก้หลัง review test 2026-12-26) · โจทย์ไม่มี skill → `()` |
| `practice_right` | `Step.stage = practice` และคำตอบนี้ `is_correct` |
| `mistakes` | `topic_skills.common_mistakes` ของ skill ของโจทย์ (`[{error_type, text}]` ตาม `CommonMistake`) · ค่าที่ parse ไม่ได้ข้าม |
| `user_error_types` | `error_type` ที่ไม่ null ของ `attempts` ของผู้ใช้ใน skill นี้ (รวมคำตอบนี้) |
| `used_seeds` | `seed` ของ `buddy_events` role `ask_trap`, `wrong_demo` ของทุก session ของผู้ใช้ (buddy-rules §10 ข้อ 4) |

Step ไม่มี (หัวข้อไม่มี stage · อ่าน stage ไม่ได้) → `fail_streak = 0`, `topic_just_done`, `teach_just_ended`, `practice_right` = false (เหลือแค่ role ที่ไม่ต้องใช้ Step ซึ่งไม่มี → ไม่มี buddy)

### 2.3 skill ที่ยากที่สุด (`teach_back` · §10 ข้อ 2)

skill ของหัวข้อที่ผู้ใช้ตอบผิด (`attempts.is_correct = false`) มากที่สุด · เท่ากัน → `exam_freq` มากกว่า → ลำดับใน `topic_skills` · หัวข้อไม่มี skill → None

### 2.4 ฉาก (AI · §10 ข้อ 1)

1. ได้ `BuddyScene` → เรียก `ai.call("buddy_scene", input, BuddySceneResult)` (prompt ใหม่ `prompts/buddy_scene/v1.md` · ไม่ stream) · input: `role`, `seed`, ข้อห้ามของ role (buddy-rules §2.4 · ข้อความคงที่ใน prompt), โจทย์ที่เพิ่งจบ (ไม่มีเฉลยถ้า role = `encourage` · §10 ข้อ 6), คำอธิบายที่ tutor เพิ่งพูด, ชื่อ/สรรพนาม/บุคลิกของ buddy (`params`) และชื่อ tutor · code ตรวจ whitelist ของข้อความเหล่านี้ซ้ำก่อนเข้า prompt (ai-orchestration §2.7 ข้อ 5) · ไม่ผ่าน: ของ buddy ส่ง `none` · ชื่อ tutor ใช้ชื่อ preset ตัวแรก (self-review PR #214 · 2026-12-28)
2. `BuddySceneResult = {buddy: str (1–300 ตัวอักษร), tutor: str | null}` · `wrong_demo` และ `ask_trap` ต้องมี `tutor` (tutor แก้/ตอบในฉากเดียวกัน · §2.1.4) · ไม่มี → ถือว่าล้ม · `encourage`, `teach_back` ที่ได้ `tutor` มา → code ทิ้งบรรทัดนั้น ไม่ส่งไม่บันทึก (self-review 2026-12-26)
3. ส่ง `token` `{speaker: "buddy", text: buddy}` แล้ว `token` `{speaker: "tutor", text: tutor}` (ถ้ามี) · ทั้งก้อน ไม่แบ่ง
4. AI ล้ม หรือผลไม่ผ่าน schema/ข้อ 2 → ไม่มีฉาก · log · ไม่บันทึกอะไร · ไปต่อที่ "ข้อต่อไปนะ"

### 2.5 บันทึก

1. ข้อความ: `messages` role `buddy` (`content` = buddy) แล้ว role `tutor` (ถ้ามี) · id อยู่ใน `done.message_ids` ตามลำดับที่ส่ง (api.md) · บันทึกไม่สำเร็จ → log แล้ว stream ต่อ (เหมือน `_save_tutor`)
2. event: `buddy_events` 1 แถว `{tenant_id, session_id, topic_id, role, trigger, seed: {"text": seed} | null, message_id: id ของข้อความ buddy | null}` หลังบันทึกข้อความ · ไม่สำเร็จ (เช่น staging ก่อน `db push`) → log แล้ว stream ต่อ (§10 ข้อ 3)
3. ห้องจำบทสนทนา (`remember`) ทั้งบทของ buddy และ tutor (`conversation_of` ของ tutor_reply · buddy เป็น `(buddy) …`)

### 2.6 อ่านไม่ได้

อ่าน `buddy_events`, profile หรือ session ไม่ได้ → ไม่มี buddy (fail closed: quota ที่อ่านไม่ได้อาจถูกใช้หมดแล้ว) · อ่าน traps, mistakes, attempts ของ skill ไม่ได้ → ใช้ `()` / ว่าง (role นั้นไม่ตรง) · log ทุกกรณี

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (AI) | `buddy_scene` · `{role, seed, rules, problem, explanation, buddy_name, buddy_pronoun, call_user, personality, tutor_name}` | `role=ask_trap`, `seed="x² + 49 แยกไม่ได้ในจำนวนจริง"` |
| Output (AI) | `BuddySceneResult {buddy, tutor}` | `{"buddy": "เดี๋ยวนะพี่ แล้ว x² + 49 ล่ะ แยกแบบนี้ได้ป่ะ", "tutor": "แยกไม่ได้ ผลต่างกำลังสองต้องเป็นลบเท่านั้น"}` |
| Output (SSE) | `token {speaker: "buddy"}` → `token {speaker: "tutor"}` | ระหว่างคำอธิบายกับ "ข้อต่อไปนะ" |
| Repository ใหม่ | `app/db/buddy.py` (ไฟล์ใหม่) · `BuddyRepository`: `session_events(session_id)`, `used_seeds()`, `traps(skill_id)`, `mistakes(skill_id)`, `user_error_types(skill_id)`, `wrong_counts(topic_id)`, `buddy_muted(session_id)`, `add_event(**fields)` | |

## 4. Acceptance criteria

ใช้ fake repo + fake AI provider · ค่าขอบจาก `cfg.buddy` · ไม่ใช้ model จริง

**ฉากในห้อง (unit · ผ่าน router)**

- **AC-1 (TM-05, TM-20) happy path `ask_trap`:** Given buddy เปิด (`med`) · skill มี trap 1 ข้อ · ตอบผิดครั้งแรก (Step มี `teach`) และได้เฉลย When ส่งคำตอบ Then SSE `verdict` → token tutor (คำอธิบาย) → token buddy → token tutor (คำตอบของ tutor) → token tutor "ข้อต่อไปนะ" → `problem` → `done` · `buddy_scene` ได้ `role = ask_trap`, `seed` = trap
- **AC-2 (TM-05)** บันทึก: `messages` … tutor (คำอธิบาย) → buddy → tutor (ฉาก) → … · `done.message_ids` มี id ของ buddy และ tutor ของฉากตามลำดับ · `buddy_events` 1 แถว `{session, topic ของโจทย์, ask_trap, teach_ended, {"text": trap}, message_id ของ buddy}`
- **AC-3 (TM-05)** โจทย์ยังค้าง (ใบ้ · `continue` · `ask_working`) → ไม่มี token buddy · ไม่เรียก `buddy_scene` · ไม่อ่าน `buddy_events`
- **AC-4 (TM-05)** ปิด buddy (ไม่มีแถว · `enabled = false` · params null) และ `buddy_muted = true` → ไม่มี buddy · ไม่เรียก `buddy_scene`
- **AC-5 (TM-05) boundary ของ quota:** `buddy_events` ของหัวข้อนี้ใน session นี้ `q − 1` แถว → มี buddy · `q` แถว → ไม่มี · แถวของหัวข้ออื่นหรือ session อื่นไม่นับ (`q` จาก `cfg.buddy.quota_per_topic.med`)
- **AC-6 (TM-05) boundary ของระยะห่าง:** user `min − 1` ข้อความหลังข้อความ buddy ล่าสุด → ไม่มี · `min` → มี · ไม่เคยมีข้อความ buddy ใน session → มี (ข้อความ user ของคำตอบนี้นับด้วย)
- **AC-7 (TM-05) `encourage`:** ตอบผิดจน `Step.fail_streak = cfg.buddy.encourage_fail_streak` (ยังไม่ Park) → role `encourage` seed = error type ของคำตอบ · `− 1` → ไม่ใช่ `encourage`
- **AC-8 (TM-05) `teach_back`:** คำตอบที่ทำให้หัวข้อ Done → role `teach_back` seed = skill ที่ผิดมากที่สุด · เท่ากัน → `exam_freq` มากกว่า · มีแถว `teach_back` ของหัวข้อนี้ใน session แล้ว → ไม่ใช่ `teach_back`
- **AC-9 (TM-05) `wrong_demo`:** Practice ตอบถูก · skill มี mistake `calculation` และผู้ใช้ไม่เคยผิดแบบนั้น → role `wrong_demo` · `buddy_scene` คืน `tutor = null` → ไม่มีฉาก ไม่บันทึก · มี `tutor` → token buddy แล้ว token tutor
- **AC-10 (TM-05) `used_seeds`:** trap เคยเป็น seed ของ `ask_trap` ใน session ก่อนของผู้ใช้ → ไม่ใช้ trap นั้น
- **AC-11 (AI-01)** AI ล้ม (`AIProviderError`) หรือ `buddy` ว่าง/ยาวเกิน → ไม่มี token buddy · ไม่บันทึก · stream ต่อด้วย "ข้อต่อไปนะ" → `problem` → `done` · log
- **AC-12 (TM-05)** คำอธิบายล้ม (degrade) → ไม่เรียก `buddy_scene`
- **AC-13 (TM-05)** บันทึก `buddy_events` ไม่ได้ → token buddy ยังมา · ข้อความ buddy ถูกบันทึก · log
- **AC-14 (TM-05)** อ่าน `buddy_events` ไม่ได้ → ไม่มี buddy · log · อ่าน traps ไม่ได้ → ไม่ใช่ `ask_trap` (role อื่นยังได้)
- **AC-15 (TM-05)** prompt input: `encourage` ไม่มี `reference_answer` / `solution_steps` · ทุก role มีข้อห้ามของ role ใน input · seed อยู่ใน `<document name="seed">` ของ gateway (ข้อมูลจากเอกสาร · CLAUDE.md กฎ 8)
- **AC-16** ห้องเดโม่ (ไม่มี token · local) ไม่เปลี่ยน: test เดิมผ่านโดยไม่แก้ · ไม่มี token buddy
- **AC-17 (TM-13)** `GET /sessions/{id}/messages` หลังฉาก มีข้อความ `buddy` role `buddy`

**DB (integration · Supabase ในเครื่อง)**

- **AC-18 (TM-05)** ผู้ใช้เขียน `buddy_events` ของ session ตัวเองได้ด้วย JWT · `session_events`, `used_seeds` อ่านกลับได้
- **AC-tenant (SA-06)** ผู้ใช้ B (tenant อื่น) และผู้ใช้อื่นใน tenant เดียวกัน เขียน `buddy_events` ที่ `session_id` เป็นของ A ไม่ได้ · `used_seeds` ของ B ไม่เห็น seed ของ A

**prompt (eval · Vertex · 🙋)**

- **AC-20 (TM-05 · self-review)** โน้ต `system` ฝั่งผู้ใช้ (ตอบด้วยรูป/ยืนยันลายมือ) นับเป็นข้อความของผู้ใช้ในระยะห่าง · โน้ตฝั่ง tutor ไม่นับ
- **AC-21 (TM-05 · self-review)** `encourage` ที่ AI คืน `tutor` มา → มีแต่ token buddy · ไม่บันทึกบรรทัด tutor · `done.message_ids` มี 1 id
- **AC-22 (TM-05 · self-review)** `generate_problem` ของข้อถัดไปถูกเรียกก่อน `buddy_scene` · SSE ยังเป็นฉากก่อน `problem`
- **AC-19 (TM-05)** golden set `evals/buddy_scene/` ≥ 5 กรณีต่อ role: `encourage` ไม่มีคำตอบถูกหรือ "เราทำได้" · `ask_trap` buddy เป็นคำถามและไม่มีเฉลย · `wrong_demo` buddy มีคำตอบผิดตาม seed และ tutor แก้ · `teach_back` buddy ขอให้อธิบาย · ทุกกรณี buddy ≤ 2 ประโยค · ผ่านทุกข้อ

## 5. Data changes

migration ใหม่ `supabase/migrations/0019_buddy_events_insert.sql` (§10 ข้อ 4 · เลข 0019 ที่จองไว้ให้ stars-no-weight เลื่อนเป็น 0020):

| Table | Policy | เพิ่ม / แก้ |
|---|---|---|
| `buddy_events` | `owner_insert` for insert with check (`tenant_id = current_tenant_id()` และ `session_id` เป็น `tutor_sessions` ของ `auth.uid()`) | เพิ่ม |
| `buddy_events` | `tenant_rows` for select | แทนด้วย `owner_select` (session ของ `auth.uid()`) · เดิมผู้ใช้อื่นใน tenant เดียวกันอ่านได้ |

ไม่มีคอลัมน์ใหม่ · `data-model.md` เขียน policy ใหม่

## 6. API / SSE changes

ไม่มี event ใหม่ · ใช้ `token {speaker: "buddy"}` ที่มีใน api.md แล้ว · api.md เขียนเพิ่มใต้ `POST /sessions/{id}/messages` ว่าหลังคำอธิบายอาจมี token buddy (+ tutor) และ `done.message_ids` มี id ของ buddy · ไม่ต้อง `gen:api`

## 7. AI calls

| purpose | prompt | schema | model (`config/ai.yaml`) |
|---|---|---|---|
| `buddy_scene` (ใหม่) | `prompts/buddy_scene/v1.md` | `BuddySceneResult` | tier เดียวกับ `explain_check` (§10 ข้อ 7) |

## 8. Test plan

| ไฟล์ | ระดับ | AC |
|---|---|---|
| `tests/unit/test_buddy_room.py` (ใหม่) | unit · router + fake repo + fake AI | AC-1–17, AC-20–22 |
| `tests/integration/test_buddy_room_db.py` (ใหม่) | integration · Supabase | AC-18, AC-tenant |
| `evals/buddy_scene/` + script | eval · Vertex (🙋 Jam) | AC-19 |

## 9. Out of scope

- intent router (`emotion`, `off_topic`, `distress`) และข้อยกเว้นนอกเรื่อง · event `buddy` (§2.1.7) · router และ distress ทำแล้ว (`tutor/intent-router.md` · 27 ธ.ค.) · เหลือฉาก 1 ประโยคของ `emotion` / `off_topic` (`buddy_scene` v2)
- `teach_back` ของข้อความถัดไป (tutor ให้ feedback ไม่นับ mastery · §2.1.6)
- คำสั่ง mute ("มีนเงียบก่อน") · อ่าน `buddy_muted` อย่างเดียว
- ห้องเดโม่ในเครื่อง · หน้าเว็บ (ไม่ต้องแก้)
- persona ของ tutor ใน prompt อื่น
- คำอธิบายของผู้ใช้หลัง `teach_back`: ตอนนี้โจทย์ข้อถัดไปมาต่อทันที ข้อความถัดไปของผู้ใช้ไปทาง `typed_answer` (ไม่ใช่คำตอบ → `tutor_reply`) · ให้ tutor รอคำอธิบายแล้วให้ feedback เป็นงานถัดไปพร้อม intent router (self-review 2026-12-26 · Jam ok)
- สรรพนาม/เพศของ tutor ในฉาก (golden set 26 ธ.ค.: tutor ลงท้าย "ค่ะ" ทุกฉากเพราะ input ไม่มี · `buddy_scene` v2 · Jam ok เลื่อน)

## 10. Open questions

1. **ใครเขียนบทของ buddy** · ai-orchestration §2.1.6 บอกให้ `tutor_reply` เขียนทั้งฉากใน call เดียว แต่คำอธิบายหลังตอบมาจาก `explain_check` · draft: (ก) call ใหม่ `buddy_scene/v1` หลังคำอธิบาย ไม่ stream คืน `{buddy, tutor}` · ทางเลือก (ข) ใส่ฉากใน `explain_check` v4 ด้วย `@tutor:` / `@buddy:` (call เดียวตาม §2.1.6 แต่แก้ prompt หลักและต้อง eval คำอธิบายใหม่ทั้งชุด) · (ค) ข้อความ template ไม่ใช้ AI
2. **skill ที่ยากที่สุด** · draft: skill ที่ผู้ใช้ผิดมากที่สุดในหัวข้อ · เท่ากัน → `exam_freq` · ทางเลือก: `exam_freq` อย่างเดียว
3. **บันทึก `buddy_events` ไม่ได้** (staging ก่อน `db push`) · draft: buddy ยังพูด · log (quota อาจเกินจนกว่าจะ push · ระยะห่างจาก `messages` ยังคุมอยู่) · ทางเลือก: เก็บบทไว้ก่อน บันทึก event ให้ได้ก่อนแล้วค่อยส่ง (buddy เงียบบน staging จน push)
4. **RLS ของ `buddy_events`** · draft: insert และ select เฉพาะ session ของตัวเอง (แก้ select เดิมที่ทั้ง tenant อ่านได้) · migration เลข 0019 แล้ว stars-no-weight เลื่อนเป็น 0020 · ทางเลือก: insert แบบ `tenant_rows` เหมือนตารางอื่น
5. **นับระยะห่างจากอะไร** · draft: ข้อความ user ใน `messages` หลังข้อความ buddy ล่าสุดของ session · ทางเลือก: นับจาก `buddy_events.created_at`
6. **โจทย์และเฉลยใน input** · draft: ทุก role ได้โจทย์และคำอธิบายของ tutor · `encourage` ไม่ได้เฉลย (กันบอกคำตอบถูก) · role อื่นได้เฉลย (โจทย์จบแล้ว · `wrong_demo` ต้องรู้ว่าอะไรถูกเพื่อให้ tutor แก้)
7. **model ของ `buddy_scene`** · draft: tier เดียวกับ `explain_check` ใน `config/ai.yaml` (ไฟล์ shared)

## 11. Spec changes needed

- `supabase/migrations/0019_buddy_events_insert.sql` + `specs/system/data-model.md` (policy) · Junior `db push` หลัง merge
- `config/ai.yaml` (shared): purpose `buddy_scene`
- `specs/system/api.md` (shared): token buddy หลังคำอธิบาย · `done.message_ids`
- ai-orchestration §2.1.6 (shared): ฉากหลังคำอธิบายใช้ `buddy_scene` แยก call (ถ้าเลือก §10 ข้อ 1 (ก))
- `specs/requirements/requirements.md` TM-05: status ตามผล (ยังเหลือ intent)
- memory/follow-up ของ stars-no-weight: migration เป็น 0020
