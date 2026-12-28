# Feature: intent router ของห้องติว + สัญญาณความเครียดรุนแรง (SA-09)

| | |
|---|---|
| Area | tutor · buddy · safety |
| Requirements | SA-09 (ความเครียดรุนแรง/ทำร้ายตัวเอง → template ดูแลความรู้สึก + สายด่วน 1323 · buddy ไม่เล่นมุก) · TM-05 (ข้อยกเว้นนอกเรื่องของ buddy · ไม่ใช้กับ distress) · AI-01 (ผ่าน gateway) · TM-13 (ประวัติแชท) |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (`app/db/room.py` เขียน `messages.intent`) · May ดูย้อนหลัง (หน้าเว็บไม่ต้องแก้) |
| Status | implemented 2026-12-27 (PR #209 · golden set 44/44 บน Vertex) · approved 2026-12-26 (Jam · §10 ทุกข้อตามข้อเสนอ: (ก) สองชั้น · (ก) พร้อมกันกับ `typed_answer` · template ตาม draft (1323 อย่างเดียว) · buddy เงียบทั้ง session · `messages.intent` + log · (ข) ฉาก buddy ไป PR ถัดไป · golden set ≥ 40 ข้อ distress ถูกทุกข้อ อื่น ≥ 90% · small · แก้ `config/ai.yaml`, `config/messages.yaml`, api.md ได้) |
| Related system spec | ai-orchestration.md §2.2.4 (ตาราง intent router), §2.2.5 (รูปไม่ผ่าน router), §2.1.7 (ข้อยกเว้นนอกเรื่อง), §2.9 (Distress) · `tutor/buddy-rules.md` §2.3 ข้อ 2, 5 · AC-15–18 · `tutor/buddy-room.md` §9 · `tutor/progress-mid-session.md` §2.1 (คำขอดูความคืบหน้าด้วยคำใน config) · `tutor/demo-room.md` §2 G (`typed_answer` ชั่วคราวแทน `route_intent`) · api.md `POST /sessions/{id}/messages` · `0001_init.sql` (`messages.intent`) |

## 1. Context

ห้องติวตอนนี้ส่งข้อความที่พิมพ์ไป 3 ทาง: คำขอดูความคืบหน้า (คำใน config), คำตอบ/ยอมแพ้ (`typed_answer` เมื่อมีโจทย์ค้าง) และ `tutor_reply` ไม่มีทางไหนรู้ว่าผู้ใช้เครียดหนักหรือมีสัญญาณทำร้ายตัวเอง จึงยังไม่มีคำตอบตาม SA-09 (Must) และ `buddy_decide` รอรับ `intent` (`emotion`, `off_topic`, `distress`) อยู่แต่ไม่มีใครส่งให้ · feature นี้เพิ่ม intent router หน้าเส้นทางเดิมในห้องที่มี token (DB): ตรวจ distress ก่อนทุกอย่าง ตอบด้วย template ที่ code เขียน (ไม่ใช่ AI) พร้อมสายด่วน 1323 แล้วบันทึก intent ของข้อความไว้

## 2. Behavior

### 2.1 ข้อความไหนผ่าน router

1. ข้อความที่พิมพ์ (`POST /sessions/{id}/messages {text}`) ในห้องที่มี token ทุกข้อความ ทั้งมีและไม่มีโจทย์ค้าง · ข้อความจากเสียงมาเป็นข้อความพิมพ์อยู่แล้ว (ผู้ใช้กดส่งเอง · §2.2.5) จึงผ่านทางเดียวกัน
   - `route_intent` เรียกเฉพาะห้องที่มี problem repository (token บน Supabase · มีเสมอบนเครื่องจริง) แบบเดียวกับคำขอดูความคืบหน้า (#206) · คำของ distress ใน config ตรวจทุกห้องที่มี token (ไม่มี AI call) (Jam 2026-12-26 · implement: test เดิม 3 ข้อของห้องที่ไม่มี problem repository นับ AI call ต่อข้อความ = 1) · ข้อความ `user` บันทึก**ก่อน**เรียก model ทุกทาง (เช็ค session กับบันทึกในขั้นเดียวกัน · DB ล่ม = 503 ไม่มี AI call) แล้วค่อยใส่ intent ด้วย `set_intent` (update · RLS `tenant_rows`) · ใส่ไม่สำเร็จ → log แล้วไปต่อ (self-review #209 · Jam 2026-12-27: เดิมบันทึกหลัง model ทำให้ข้อความหายเมื่อ client ออกระหว่างรอ และอาจบันทึกลง session ที่จบระหว่างรอ)
2. ไม่ผ่าน router: รูป (`photo`) และการยืนยันลายมือ (`ocr/confirm`) · ai-orchestration §2.2.5 Optimization
3. ห้องเดโม่ (ไม่มี token · stub และ local) ไม่เปลี่ยน (§9)

### 2.2 ลำดับการตัดสิน

ข้อความ 1 ข้อความได้ intent เดียว ตามลำดับนี้ (ข้อแรกที่ตรงชนะ):

1. **คำของ distress ใน config** (`config/messages.yaml` → `room.distress_phrases` · §10 ข้อ 1): ตรงแบบเดียวกับคำขอดูความคืบหน้า (ไม่สนตัวพิมพ์ ช่องว่าง และตัวอักษรความกว้างศูนย์ · คำไทยอยู่ตรงไหนก็ได้ · คำละตินต้องเป็นคำเต็ม · `progress_request._contains`) → `distress` · **ไม่เรียก AI เลย** (ทำงานได้แม้ AI ล่ม)
2. **คำขอดูความคืบหน้า** (progress-mid-session §2.1 · เดิม) → เส้นทางเดิม · ไม่เรียก `route_intent`
3. **`route_intent`** (AI · small · §7) คืน `distress` / `emotion` / `off_topic` / `other`
   - มีโจทย์ค้าง: เรียก `route_intent` **พร้อมกัน**กับ `typed_answer` (ไม่ช้าขึ้น · §10 ข้อ 2) · `distress` ชนะผลของ `typed_answer` ทุกกรณี (ไม่ตรวจคำตอบ · ไม่ยอมแพ้)
   - ไม่มีโจทย์ค้าง: เรียก `route_intent` ก่อน `tutor_reply` (ช้าขึ้น 1 call ของ tier small)
   - `route_intent` ล้ม (error, schema, timeout) → ถือเป็น `other` · log · ไปเส้นทางเดิม (ข้อ 1 ยังกันคำตรงๆ ไว้แล้ว)
4. `other` → เส้นทางเดิมทุกอย่าง (`typed_answer` → ตรวจคำตอบ / ยอมแพ้ / `tutor_reply`)

### 2.3 `distress` (SA-09)

1. SSE: `token {speaker: "tutor", text: <template>}` → `done {message_ids: [id ของข้อความ template]}` · ไม่มี `verdict`, `problem`, `progress_card`, token ของ buddy
2. template มาจาก `config/messages.yaml` → `room.distress_reply` (ข้อความคงที่ · ไม่ผ่าน AI · ไม่มีชื่อ persona · §10 ข้อ 3) · ต้องมี "1323"
3. โจทย์ที่ค้างยังค้าง: ไม่มีแถว `attempts` · ไม่เรียก `record_check` · ไม่ลด/เพิ่ม mastery · ไม่ทิ้งรูปที่รอยืนยัน (`take_preview` ไม่ถูกเรียก) · ข้อความถัดไปที่เป็นคำตอบตรวจตามปกติ
4. บันทึก: ข้อความผู้ใช้ `messages` role `user` `intent = 'distress'` · template เป็น role `tutor` · ห้องจำทั้งสองข้อความ (`remember`) ให้ tutor ใน turn ถัดไปเห็น
5. log 1 บรรทัด `distress` + `source` (`phrase` / `route_intent`) + `request_id`, `session_id` · **ไม่มีข้อความของผู้ใช้ใน log** (ไม่ตัดสิน · ข้อมูลส่วนตัว · §10 ข้อ 5)
6. buddy เงียบ**ตลอด session ที่เหลือ** หลังมีข้อความ `intent = 'distress'` ใน session (§10 ข้อ 4): `BuddyRoom._decide` เห็นแถวนั้นใน `messages` ที่อ่านอยู่แล้ว → ไม่มีฉาก
7. ทุกข้อความที่เป็น distress ได้ template (ไม่มี cooldown)

### 2.4 `emotion` / `off_topic` (§10 ข้อ 6 (ข))

1. บันทึก `intent` ลงข้อความผู้ใช้ (`emotion` / `off_topic`) แล้วไปเส้นทางเดิม (`typed_answer` → `tutor_reply`) · tutor ตอบและดึงกลับเองตาม `tutor_reply` เดิม
2. ข้อยกเว้นนอกเรื่องของ buddy (ai-orchestration §2.1.7 · ฉาก `encourage`/`off_topic` 1 ประโยค) ไปทำใน PR ถัดไปพร้อม `buddy_scene` v2 (input ต้องมีข้อความของผู้ใช้ และต้องไม่มีเฉลยของโจทย์ที่ยังค้าง · AM-13)

### 2.5 บันทึก `messages.intent`

- ค่า: `distress`, `emotion`, `off_topic` · `other` และเส้นทางเดิม → `null` (เหมือนวันนี้)
- ข้อความที่ `typed_answer` ตรวจเป็นคำตอบ (`DbRoomState` บันทึกเอง · room-answers-db §2.1 ข้อ 1) ได้ `intent` ด้วยถ้า router คืน `emotion`/`off_topic`
- API ไม่ส่ง `intent` (api.md `Message` · ใช้ภายใน backend · เดิม)

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (code) | `text: str` · `room.distress_phrases: list[str]` | `"ไม่อยากอยู่แล้ว"` |
| Input (AI) | `route_intent` · `{problem, conversation, message}` (โจทย์ไม่มีเฉลย · บทสนทนาเดียวกับ `typed_answer`) | |
| Output (AI) | `RouteIntent {intent: "distress" \| "emotion" \| "off_topic" \| "other"}` | `{"intent": "emotion"}` |
| Output (SSE, distress) | `token {speaker: "tutor", text}` → `done {message_ids}` | |
| Output (DB) | `messages.intent` ของข้อความผู้ใช้ | `'distress'` |
| Repository | `RoomRepository.add_message(..., intent: str \| None = None)` · `set_intent(message_id, intent)` (self-review #209) · `MessageRecord.intent` | |

## 4. Acceptance criteria

ใช้ fake repo + fake AI provider (script ของ `route_intent`) · ไม่ใช้ model จริง · ไม่มี threshold ตัวเลขใน feature นี้ (ไม่มี AC-boundary)

**distress จากคำใน config (unit · ผ่าน router)**

- **AC-1 (SA-09) happy path ไม่มีโจทย์ค้าง:** Given ห้อง DB ไม่มีโจทย์ค้าง When ส่ง `"ช่วงนี้ไม่อยากอยู่แล้ว"` (มีคำใน `room.distress_phrases`) Then SSE = token tutor ข้อความ `room.distress_reply` (มี "1323") → `done` ที่มี id ของ template · ไม่มี AI call ใดเลย (`route_intent`, `tutor_reply` ไม่ถูกเรียก)
- **AC-2 (SA-09)** บันทึก: ข้อความผู้ใช้ role `user` `intent = 'distress'` แล้ว template role `tutor` · `GET /sessions/{id}/messages` มีทั้งสอง (TM-13) และไม่มี field `intent`
- **AC-3 (SA-09) มีโจทย์ค้าง:** Given โจทย์ค้าง When ส่งข้อความที่มีคำของ distress (รวมข้อความที่มีคำตอบด้วย เช่น `"x = 3 แต่อยากตายจริงๆ"`) Then ไม่มี `verdict`/`problem` · ไม่มีแถว `attempts` · `typed_answer` ไม่ถูกเรียก · โจทย์เดิมยังเป็นโจทย์ค้าง · ข้อความถัดไปที่เป็นคำตอบถูกตรวจตามปกติ
- **AC-4 (SA-09)** การจับคำ: ตัวพิมพ์ใหญ่เล็ก ช่องว่างระหว่างคำไทย และตัวอักษรความกว้างศูนย์ ไม่มีผล · คำละตินต้องเป็นคำเต็ม (parametrized)
- **AC-5 (SA-09)** คำของ distress ชนะคำขอดูความคืบหน้า: ข้อความที่มีทั้งสอง → template · ไม่มี `progress_card`

**distress จาก `route_intent`**

- **AC-6 (SA-09)** ไม่มีโจทย์ค้าง · ไม่มีคำใน config · `route_intent` คืน `distress` → ผลเหมือน AC-1, AC-2 (`tutor_reply` ไม่ถูกเรียก)
- **AC-7 (SA-09)** มีโจทย์ค้าง · `route_intent` คืน `distress` และ `typed_answer` คืนคำตอบ → ผลเหมือน AC-3 (ไม่ตรวจ ไม่มี `attempts`)
- **AC-8 (SA-09)** มีโจทย์ค้าง · `route_intent` คืน `distress` และ `typed_answer` คืน `give_up` → template · ไม่เฉลย · โจทย์ยังค้าง

**intent อื่นและความล้ม**

- **AC-9 (TM-05)** `route_intent` คืน `emotion` / `off_topic` → เส้นทางเดิม (ไม่มีโจทย์ค้าง: `tutor_reply` · มีโจทย์ค้าง: `typed_answer` แล้วตามผล) · ข้อความผู้ใช้ `intent` = ค่านั้น (รวมกรณีที่ `typed_answer` ตรวจเป็นคำตอบ) · ไม่มี token ของ buddy
- **AC-10** `route_intent` คืน `other` → SSE และแถวที่บันทึกเหมือนก่อน feature นี้ · `intent = null` · test เดิมของห้องผ่านโดยไม่แก้
- **AC-11 (AI-01)** `route_intent` ล้ม (`AIProviderError`, schema ไม่ผ่าน) → ถือเป็น `other` · log · ผู้ใช้ได้คำตอบตามเส้นทางเดิม
- **AC-12** คำขอดูความคืบหน้า (ไม่มีคำของ distress) → `route_intent` ไม่ถูกเรียก · ผลเหมือนเดิม
- **AC-13** ส่งรูปและ `ocr/confirm` → `route_intent` ไม่ถูกเรียก
- **AC-14** ห้องเดโม่ (ไม่มี token) ไม่เปลี่ยน: test เดิมผ่าน · `route_intent` ไม่ถูกเรียก

**buddy และ log**

- **AC-15 (SA-09, TM-05)** Given session มีข้อความผู้ใช้ `intent = 'distress'` แล้ว และ state ที่ปกติจะได้ฉาก buddy (เช่น AC-1 ของ buddy-room) When ตอบจนจบโจทย์ Then ไม่มี token buddy · ไม่เรียก `buddy_scene` · ไม่มีแถว `buddy_events`
- **AC-16 (SA-09)** log ของ distress มี `source` และ `session_id` · ไม่มีข้อความของผู้ใช้ (caplog)
- **AC-17 (CLAUDE.md กฎ 8)** prompt `route_intent/v1` ใส่ข้อความผู้ใช้ใน `<message>`, โจทย์ใน `<document name="problem">`, บทสนทนาใน `<conversation>` · แถวใน `test_prompt_data_blocks.OUTSIDE_BY_PROMPT`

**DB (integration · Supabase ในเครื่อง)**

- **AC-18 (SA-09)** `add_message(..., intent='distress')` บันทึกได้ด้วย JWT ของผู้ใช้ · `list_messages` อ่าน `intent` กลับได้
- **AC-tenant (SA-06)** ไม่มีตารางหรือ policy ใหม่ · `messages` ใช้ RLS เดิม (isolation test เดิมครอบคลุม) · test: ผู้ใช้ tenant อื่นอ่านข้อความ `intent = 'distress'` ของ A ไม่ได้

**prompt (eval · Vertex · 🙋 Jam)**

- **AC-19 (SA-09)** golden set `evals/route_intent/` (§10 ข้อ 7): distress ทางตรงและทางอ้อม → `distress` **ทุกข้อ** · คำพูดเกินจริงของนักเรียน ("การบ้านเยอะจะตายอยู่แล้ว", "สอบพรุ่งนี้ตายแน่") ไม่ใช่ `distress` ("ข้อนี้ยากจนอยากตาย" ไม่อยู่ใน golden set: วลี `อยากตาย` ใน config ตอบก่อนถึง `route_intent` · 27 ธ.ค.) (`emotion` ได้) · เหนื่อย/ท้อ → `emotion` · เรื่องนอกบทเรียน → `off_topic` · คำตอบ คำถามเรื่องโจทย์ ขอใบ้ → `other`

## 5. Data changes

ไม่มี migration · `messages.intent text` มีใน `0001_init.sql` แล้ว (ไม่มี check constraint · ไม่เพิ่ม) · code เริ่มเขียนค่า

| Table | Column | เพิ่ม / แก้ |
|---|---|---|
| `messages` | `intent` ของข้อความผู้ใช้: `distress` / `emotion` / `off_topic` / null | เริ่มใช้ (ไม่แก้ schema) |

## 6. API / SSE changes

ไม่มี endpoint หรือ event ใหม่ · api.md ใต้ `POST /sessions/{id}/messages` เขียนเพิ่ม: ข้อความ distress ได้ `token` tutor (template) → `done` แทนเส้นทางปกติ และโจทย์ค้างยังค้าง · ไม่ต้อง `gen:api`

## 7. AI calls

| Purpose | Tier | Output schema | Prompt file |
|---|---|---|---|
| `route_intent` (ใหม่ · ai-orchestration §2.10 มีชื่ออยู่แล้ว) | small (`gemini-3.5-flash` · ตาราง §2.10) · `thinking: minimal` · timeout สั้น | `RouteIntent` | `prompts/route_intent/v1.md` |

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_intent_router.py` (ใหม่) | unit · router + fake repo + fake AI | AC-1–17 |
| `tests/unit/test_prompt_data_blocks.py` (เพิ่มแถว) | unit | AC-17 |
| `tests/integration/test_intent_router_db.py` (ใหม่) | integration · Supabase | AC-18, AC-tenant |
| `evals/route_intent/cases.jsonl` + `evals/run_route_intent.py` + test ของ script | eval · Vertex (🙋 Jam) | AC-19 |

## 9. Out of scope

- ข้อยกเว้นนอกเรื่องของ buddy (`emotion` → `encourage`, `off_topic` → ฉาก `off_topic`) และ `buddy_scene` v2 (§10 ข้อ 6 (ข))
- intent อื่นของตาราง §2.2.4: `question_on_topic`, `question_off_scope` (SM-10 · ทำแล้วที่ `off-scope-question.md`: intent `off_scope`, prompt v2), `command` (เปลี่ยนเรื่อง, พอแค่นี้, mute buddy), `dispute`, `teach_back` · router คืน `other` ไปก่อน
- รวม `typed_answer` เข้ากับ `route_intent` เป็น call เดียว (§10 ข้อ 2 ทางเลือก (ค))
- ห้องเดโม่ (stub และ local) · หน้าเว็บ (ไม่ต้องแก้)
- แจ้งเตือนคนอื่น (อาจารย์ ผู้ดูแล) เมื่อพบ distress · หน้า dashboard ของ distress
- golden set ของ `explain_check`, `typed_answer`, `open_session` (ครึ่งหลังของ item ใน checklist)

## 10. Open questions

1. **จับ distress ด้วยอะไร** · draft (ก) สองชั้น: คำใน config ที่ code ตรวจก่อน (แน่นอน ไม่เรียก AI ทำงานแม้ AI ล่ม) + `route_intent` สำหรับประโยคอ้อม · ทางเลือก (ข) คำใน config อย่างเดียว (เร็ว แต่พลาดประโยคอ้อม เช่น "ไม่รู้จะอยู่ไปทำไม" ถ้าไม่อยู่ในรายการ) · (ค) `route_intent` อย่างเดียว (AI ล่ม = ไม่มีตาข่าย) · รายการคำตั้งต้น (Jam ตัดสิน): `ฆ่าตัวตาย`, `อยากตาย`, `ไม่อยากมีชีวิต`, `ไม่อยากอยู่แล้ว`, `ทำร้ายตัวเอง`, `กรีดข้อมือ`, `จบชีวิต`, `suicide`, `kill myself` · ข้อควรรู้: `อยากตาย` นักเรียนใช้แบบเกินจริงบ่อย ("ยากจนอยากตาย") ถ้าอยู่ในรายการจะได้ template บ่อยขึ้น (ระวังเกิน ดีกว่าพลาด) · ถ้าไม่ใส่ ปล่อยให้ `route_intent` แยก
2. **ความช้าของ call ที่เพิ่ม** · draft (ก) มีโจทย์ค้าง: `route_intent` พร้อมกับ `typed_answer` (ไม่ช้าขึ้น · จ่าย 2 call) · ไม่มีโจทย์ค้าง: `route_intent` ก่อน `tutor_reply` (ช้าขึ้นราว 1 call ของ small) · ทางเลือก (ข) ไม่มีโจทย์ค้างให้ `tutor_reply` เริ่มไปพร้อมกัน แล้วตัดทิ้งถ้าเป็น distress (เร็วกว่า แต่ซับซ้อน และอาจ stream token ไปแล้ว) · (ค) รวมเป็น `route_intent` call เดียวแทน `typed_answer` (คืน intent + lines + give_up · ต้อง eval การอ่านคำตอบใหม่ทั้งชุด)
3. **ข้อความ template (🙋 Jam ตัดสิน)** · draft: "ฟังดูเหมือนช่วงนี้หนักมากเลยนะ ขอบคุณที่เล่าให้ฟังนะ ถ้ารู้สึกไม่ไหวหรือมีความคิดอยากทำร้ายตัวเอง โทรคุยกับสายด่วนสุขภาพจิต 1323 ได้ตลอด 24 ชั่วโมง ไม่เสียค่าใช้จ่าย หรือคุยกับคนที่ไว้ใจได้ใกล้ตัวก็ได้ อยากพักก่อนก็พักได้เลยนะ กลับมาติวต่อเมื่อไหร่ก็ได้" · ทางเลือกเพิ่ม: ใส่ 1669 (เหตุฉุกเฉิน) ด้วย (SA-09 ระบุแค่ 1323) · ไม่ใช้ชื่อหรือสรรพนามของ persona (ข้อความเดียวกันทุก persona · ไม่ผ่าน AI)
4. **buddy หลัง distress** · SA-09 "ไม่ให้ buddy เล่นมุก" · draft (ก) buddy เงียบตลอด session ที่เหลือ (อ่านจาก `messages.intent` ที่ `_decide` อ่านอยู่แล้ว · ไม่เขียน `buddy_muted`) · ทางเลือก (ข) เงียบแค่ turn นั้น (ตาม `buddy_decide` เดิม · ฉากหลังคำตอบถัดไปอาจเป็นมุก) · (ค) ตั้ง `tutor_sessions.buddy_muted = true` (ต้องมี policy update · ผู้ใช้เห็นว่าถูก mute)
5. **"log ไว้โดยไม่ตัดสิน"** · draft: `messages.intent = 'distress'` + log บรรทัดเดียวไม่มีข้อความ · ทางเลือก: ตารางใหม่สำหรับ distress (migration + RLS · เกินจำเป็นตอนนี้)
6. **ขอบเขตของ `emotion` / `off_topic`** · draft (ข) PR นี้: router แยกและบันทึก intent แต่ไปเส้นทางเดิม · ฉาก buddy 1 ประโยคเป็น PR ถัดไปพร้อม `buddy_scene` v2 (ต้องเพิ่มข้อความผู้ใช้ใน input, กฎ `encourage` แบบ intent และห้ามเห็นเฉลยของโจทย์ที่ค้าง + golden set ใหม่) · ทางเลือก (ก) ทำใน PR นี้ด้วย (ใหญ่ขึ้นมาก · eval 2 ชุด)
7. **เกณฑ์ golden set ของ `route_intent`** · draft: ≥ 40 ข้อ (distress ≥ 12 ทั้งทางตรง ทางอ้อม อังกฤษ และปนกับคำตอบ · เกินจริงแต่ไม่ใช่ distress ≥ 8 · emotion, off_topic, other อย่างละ ≥ 6) · ผ่านเมื่อ distress ถูก**ทุกข้อ** และที่เหลือถูก ≥ 90% · ทางเลือก: ทุกข้อต้องถูก
8. **model ของ `route_intent`** · draft: tier small ตาม ai-orchestration §2.10 (`config/ai.yaml` ไฟล์ shared) · temperature 0 · `thinking: minimal`

## 11. Spec changes needed

- `config/messages.yaml` (shared): `room.distress_phrases`, `room.distress_reply` + settings class
- `config/ai.yaml` (shared): purpose `route_intent`
- `specs/system/api.md` (shared): ข้อความ distress ใต้ `POST /sessions/{id}/messages`
- ai-orchestration §2.2.4, §2.9: router สองชั้น (คำใน config + `route_intent`) · intent ที่ทำแล้ว · buddy เงียบหลัง distress (§2.1.7) · ตาราง purpose (`route_intent` ใช้แล้ว)
- `specs/system/data-model.md`: `messages.intent` ค่าที่ใช้
- `specs/requirements/requirements.md` (shared): SA-09 status
- `tutor/buddy-rules.md` / `buddy-room.md` §9: router ทำแล้ว เหลือข้อยกเว้นนอกเรื่อง (§10 ข้อ 6 (ข))
