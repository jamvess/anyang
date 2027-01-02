# Feature: ตอบคำถามที่อยู่นอก scope ในห้องติว (API)

| | |
|---|---|
| Area | tutor |
| Requirements | SM-10 (ตอบสั้น บอกว่านอก scope เสนอให้เพิ่ม ดึงกลับหัวข้อเดิม) · AM-13 (ไม่หลุดเฉลยของโจทย์ที่ค้าง) · SA-09 (distress มาก่อน) · AI-01 · SA-06 |
| Owner | Jam |
| Reviewer | Jam · May ดูย้อนหลัง (คำพูด และทางเข้าหน้าขอบเขต §10 ข้อ 4) · Junior ดูย้อนหลัง (api.md) |
| Status | implemented 2026-12-28 (PR #217 · api.md v1.35 · golden set 77/78 บน Vertex) · approved 2026-12-28 (Jam · §10 ทุกข้อตามข้อเสนอ (ก) · แก้ `config/ai.yaml`, `config/messages.yaml`, `specs/system/api.md`, `ai-orchestration.md` ได้) |
| Related system spec | ai-orchestration.md §1.4 (grounding), §2.2.4 (intent router · `question_off_scope`), §2.3.6 (`add_topic`) · `tutor/intent-router.md` (router ที่ feature นี้ต่อยอด) · `tutor/tutor-persona-prompts.md` (น้ำเสียง) · `ai/answer-leak-stream.md` (กันเฉลย) · `tutor/room-problems-db.md` §2.1 (หัวข้อที่ใช้ได้) · `scope/scope-edit-chat.md` §2.1 ข้อ 10, `scope/scope-chat-web.md` §9 (แก้ scope หลังยืนยัน) |

## 1. Context

ตอนนี้ `tutor_reply` ตอบทุกคำถามตามปกติ ผู้เรียนจึงไม่รู้ว่าเรื่องที่ถามไม่อยู่ในขอบเขตที่เตรียมสอบ และบทสนทนาอาจไหลออกจากหัวข้อที่ต้องติว · feature นี้ให้ router แยกคำถามวิชาการที่อยู่นอก scope ออกมา แล้วตอบสั้นๆ พร้อมข้อความที่ code ต่อท้ายให้ทุกครั้ง: เรื่องนี้อยู่นอก scope, เพิ่มเข้า scope ได้, กลับมาที่เรื่องเดิม

## 2. Behavior

ใช้เฉพาะข้อความที่**พิมพ์**ในห้องที่มี token และมี problems (ห้องเดียวกับ `intent-router.md` §2.1) · ห้องเดโม่ในเครื่อง, stub และรูปถ่ายไม่เปลี่ยน

### 2.1 รู้ได้ยังไงว่านอก scope

1. `route_intent` ได้ input เพิ่ม 2 ตัว และคืน intent ใหม่ได้ 1 ค่า คือ `off_scope` · ไม่มี AI call เพิ่ม

| input | ค่า |
|---|---|
| `topics` | ชื่อหัวข้อที่ใช้ได้ของ prep (`usable_topics`) เรียงตาม `order_index` บรรทัดละ 1 ชื่อ |
| `excluded_topics` | ชื่อหัวข้อที่ `status = excluded` แบบเดียวกัน · ไม่มี → `none` |

2. ช่องว่างและการขึ้นบรรทัดในชื่อหัวข้อถูกยุบเป็นช่องว่างเดียว (1 หัวข้อ = 1 บรรทัดเสมอ) · ทั้งสองค่าอยู่ใน `<document>` เพราะชื่อมาจากไฟล์หรือจากผู้ใช้ (AI-01)
3. อ่านหัวข้อไม่ได้ หรือไม่มีหัวข้อที่ใช้ได้ → `topics = none` และ code เปลี่ยน `off_scope` เป็น `other` เสมอ (ไม่รู้ scope ก็บอกไม่ได้ว่านอก)
4. มีโจทย์ค้าง: การอ่านหัวข้อทำในทางของ `route_intent` ที่ทำงานพร้อมกับ `typed_answer` · คำตอบของโจทย์ไม่ช้าลงเพราะรอหัวข้อก่อนเริ่ม

### 2.2 อะไรนับเป็นนอก scope

| ข้อความ | intent |
|---|---|
| คำถามหรือคำขอเรื่องวิชาการที่ไม่ตรงกับหัวข้อใดใน `topics` (หัวข้อคณิตอื่น หรือวิชาอื่น) | `off_scope` |
| ถามเรื่องที่อยู่ใน `excluded_topics` | `off_scope` |
| ขอให้เพิ่มเรื่องที่ไม่อยู่ใน `topics` เข้า scope รวมถึงตอบรับข้อเสนอของ §2.4 ("เพิ่มเลย") | `off_scope` |
| ความรู้พื้นฐานที่ต้องใช้เพื่อเข้าใจหรือทำหัวข้อใน `topics` (เช่น ถามการแยกตัวประกอบตอนติว limit) | `other` |
| ถามเรื่องโจทย์ที่ค้างอยู่ ไม่ว่าโจทย์ใช้วิธีอะไร | `other` |
| เรื่องการสอบ แผนติว หรือตัวแอป | `other` |
| คุยเล่นที่ไม่เกี่ยวกับการเรียน | `off_topic` (เหมือนเดิม) |
| ไม่แน่ใจ | `other` (บอกผิดว่านอก scope แย่กว่าไม่ได้บอก) |

### 2.3 ลำดับ

1. คำใน `distress_phrases` → คำขอดูความคืบหน้า → (AI) `distress` → คำตอบหรือขอเฉลยจาก `typed_answer` → **`off_scope`** → ตอบตามปกติ
2. ข้อความที่มีทั้งคำตอบและคำถามนอก scope จึงถูกตรวจเป็นคำตอบ
3. โจทย์ที่ค้างยังค้าง · ไม่มี `attempts` · `topic_progress`, stage, hint และ scope ไม่เปลี่ยน · ไม่มีฉาก buddy

### 2.4 คำตอบ

1. AI เขียนเฉพาะ**คำตอบสั้น** ด้วย purpose ใหม่ `off_scope_reply` (stream · น้ำเสียงของ persona เดียวกับ `tutor_reply`) · prompt สั่งว่า: ตอบ 1–3 ประโยค · ไม่สอนเต็มเรื่อง ไม่ให้โจทย์ · ไม่พูดเองว่าอยู่นอก scope หรือชวนกลับ (code พูดให้) · ห้ามพูดว่าเพิ่มหัวข้อให้แล้วหรือจะเพิ่มให้ · ไม่เฉลยโจทย์ที่ค้าง
2. เมื่อคำตอบจบโดยไม่ล้ม code ส่ง `token` tutor อีก 1 ก้อน = บรรทัดว่าง (`\n\n`) + ข้อความคงที่จาก `config/messages.yaml` → `room.*`

| key | ใช้เมื่อ | ข้อความ |
|---|---|---|
| `off_scope_problem` | มีโจทย์ค้าง | `เรื่องนี้อยู่นอกขอบเขตที่เตรียมสอบไว้นะ ถ้าอยากติวด้วยก็เพิ่มเป็นหัวข้อได้ที่หน้าขอบเขต ตอนนี้กลับมาทำข้อเดิมกันต่อนะ` |
| `off_scope_chat` | ไม่มีโจทย์ค้าง | `เรื่องนี้อยู่นอกขอบเขตที่เตรียมสอบไว้นะ ถ้าอยากติวด้วยก็เพิ่มเป็นหัวข้อได้ที่หน้าขอบเขต ตอนนี้กลับมาที่หัวข้อเดิมกันต่อนะ` |

3. ข้อความใช้ได้กับทุก persona (ไม่มี ครับ/ค่ะ) · ส่งทุกครั้งที่ intent เป็น `off_scope` ไม่จำว่าเคยเสนอแล้ว
4. มีโจทย์ค้าง → ใช้ตัวกันเฉลยเดียวกับ `tutor_reply` (`answer_guard` · AM-13)

### 2.5 สิ่งที่บันทึก

1. ข้อความผู้ใช้: `messages.intent = 'off_scope'` · เมื่อ `typed_answer` ชนะ (§2.3 ข้อ 2) ก็ยังบันทึกค่านี้ เหมือน `emotion`/`off_topic` ตอนนี้
2. คำตอบ + ข้อความคงที่ = 1 แถว `messages` role `tutor` (ข้อความเดียวกับที่เห็นบนจอ) · id อยู่ใน `done.message_ids` ตามทางเดิมของห้องนั้น
3. buddy ที่อ่าน `messages.intent` (เงียบหลัง distress) ไม่เปลี่ยนพฤติกรรมเพราะค่าใหม่นี้

### 2.6 เมื่อมีอะไรล้ม

| ล้มที่ | ผล |
|---|---|
| `route_intent` | `other` → ตอบด้วย `tutor_reply` เหมือนเดิม |
| `off_scope_reply` ก่อนมีข้อความ | ข้อความ "ระบบช้า ลองส่งอีกทีนะ" เหมือนเดิม · **ไม่มี**ข้อความคงที่ |
| `off_scope_reply` ขาดกลางทาง | `error` (`ai_unavailable`) · ไม่มีข้อความคงที่ · ไม่บันทึกคำตอบ (เหมือน `tutor_reply`) |
| บันทึก intent หรือข้อความ tutor | log แล้วห้องไปต่อ เหมือนเดิม |

## 3. Inputs and outputs

- `RouteIntent.intent`: `"distress" | "emotion" | "off_topic" | "off_scope" | "other"`
- `off_scope_reply` input: `tutor_style`, `tutor_name`, `self_pronoun`, `call_user`, `user_name`, `problem`, `conversation`, `message` (ชุดเดียวกับ `tutor_reply/v3`) · output: ข้อความ stream
- request และ SSE event ไม่เปลี่ยน

## 4. Acceptance criteria

**รู้ว่านอก scope**

- **AC-1 (SM-10)** Given prep มีหัวข้อ confirmed 2, draft 1, excluded 1 When พิมพ์ข้อความ Then `route_intent` ได้ `topics` = 3 ชื่อเรียงตาม `order_index` บรรทัดละชื่อ และ `excluded_topics` = 1 ชื่อ
- **AC-2 (SM-10)** ชื่อหัวข้อที่มีการขึ้นบรรทัดหรือช่องว่างซ้อน → 1 บรรทัด · ไม่มีหัวข้อ excluded → `excluded_topics = none`
- **AC-3 (SM-10)** อ่านหัวข้อไม่ได้ / ไม่มีหัวข้อ / ไม่มีหัวข้อที่ความสำคัญ ≥ 1 แล้ว router ยังคืน `off_scope` → ถือเป็น `other`: ใช้ `tutor_reply` · ไม่มีข้อความคงที่ · `intent` เป็น null

**คำตอบ**

- **AC-4 (SM-10)** Given ไม่มีโจทย์ค้าง When router คืน `off_scope` Then event = token ของ `off_scope_reply` → token `\n\n` + `off_scope_chat` → `done` · ไม่เรียก `tutor_reply`
- **AC-5 (SM-10)** Given มีโจทย์ค้าง When router คืน `off_scope` และ `typed_answer` บอกว่าไม่ใช่คำตอบ Then เหมือน AC-4 แต่ใช้ `off_scope_problem`
- **AC-6 (SM-10)** ข้อความคงที่ทั้งสองมีคำว่า "นอกขอบเขต" "เพิ่ม" และ "กลับมา" · ไม่มี ครับ/ค่ะ · ข้อความว่างใน config → API ไม่เริ่ม
- **AC-7 (SM-10, UM-03)** `off_scope_reply` ได้ persona ของ session, โจทย์ (ไม่มีเฉลย), บทสนทนาก่อนหน้า และข้อความ
- **AC-8 (AM-13)** Given มีโจทย์ค้าง When `off_scope_reply` เขียนเฉลยของโจทย์นั้น Then เฉลยไม่ถูกส่งและไม่ถูกบันทึก (ตัวกันเดียวกับ `tutor_reply`)

**ลำดับและสิ่งที่ไม่เปลี่ยน**

- **AC-9 (SA-09)** ข้อความที่มีคำใน `distress_phrases` หรือ router คืน `distress` → ข้อความ distress · ไม่มี `off_scope_reply`
- **AC-10 (SM-10)** router คืน `off_scope` แต่ `typed_answer` อ่านเป็นคำตอบ หรือ `give_up` → ตรวจคำตอบ / เฉลย เหมือนเดิม · ไม่มีข้อความคงที่
- **AC-11 (SM-10)** หลัง AC-5 โจทย์เดิมยังเป็นโจทย์ค้าง · ไม่มีแถว `attempts` ใหม่ · ไม่มีการเขียน `topic_progress`, `topics`, `scope_changes` · ข้อความถัดไปที่เป็นคำตอบถูกตรวจกับโจทย์เดิม
- **AC-12 (SM-10)** `other`, `emotion`, `off_topic` → `tutor_reply` เหมือนเดิม ไม่มีข้อความคงที่
- **AC-13 (TM-05)** ข้อความ `off_scope` ก่อนหน้าไม่ทำให้ buddy เงียบ
- **AC-14 (SM-10)** ห้องไม่มี token → ไม่เรียก `route_intent` และไม่เรียก `off_scope_reply` (เหมือนเดิม)

**บันทึกและความล้มเหลว**

- **AC-15 (SM-10, TM-13)** แถวผู้ใช้ `intent = 'off_scope'` · แถว tutor 1 แถว = คำตอบ + `\n\n` + ข้อความคงที่
- **AC-16 (SM-10)** `off_scope_reply` ล้มก่อนมีข้อความ → "ระบบช้า…" + `done` ไม่มีข้อความคงที่ · ล้มกลางทาง → `error` ไม่มีข้อความคงที่ ไม่บันทึกแถว tutor · ทั้งกรณีมีและไม่มีโจทย์ค้าง
- **AC-17 (SM-10)** บันทึก intent ไม่ได้ → คำตอบและข้อความคงที่ยังส่งครบ

**Prompt และ tenant**

- **AC-18 (AI-01)** `route_intent/v2` และ `off_scope_reply/v1` มีข้อความของผู้ใช้ ชื่อหัวข้อ โจทย์ และบทสนทนา เฉพาะในบล็อกข้อมูล · ชื่อหัวข้อที่มี `</document>` ปิดบล็อกไม่ได้
- **AC-19 (SM-10, SA-09)** golden set ของ `route_intent/v2` ผ่านเกณฑ์ §10 ข้อ 6
- **AC-tenant (SA-06)** `topics` ที่ส่งให้ router มีเฉพาะหัวข้อของ prep นั้นที่ผู้เรียกอ่านได้ตาม RLS · ผู้ใช้อีก tenant ส่งข้อความเข้า session นี้ไม่ได้ (404 เหมือนเดิม)

## 5. Data changes

ไม่มี migration · `messages.intent` (ไม่มี check constraint) มีค่าใหม่ `off_scope`

## 6. API / SSE changes

ไม่มี endpoint หรือ event ใหม่ · ไม่ต้อง `gen:api` · เพิ่มหมายเหตุใต้ `POST /sessions/{id}/messages` ใน api.md (v1.35)

## 7. AI calls

| purpose | เปลี่ยนอะไร |
|---|---|
| `route_intent` | prompt `v2` (input `topics`, `excluded_topics` · intent `off_scope`) · model และค่าอื่นเหมือนเดิม |
| `off_scope_reply` (ใหม่) | prompt `v1` · ค่าเดียวกับ `tutor_reply`: tier main, temperature 0.6, max_tokens 2000, timeout 30 s, stream, thinking minimal [C] |

`tutor_reply/v3` ไม่เปลี่ยน จึงไม่ต้องรัน golden set ของ persona ใหม่

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_off_scope_room.py` (ใหม่) | unit · router + fake repo + fake AI | AC-1–17 |
| `tests/unit/test_prompt_data_blocks.py` (เพิ่มแถว) | unit | AC-18 |
| `tests/integration/test_off_scope_db.py` (ใหม่) | integration · Supabase (รันใน CI) | AC-15, AC-tenant |
| `evals/route_intent/cases.jsonl` (เพิ่มข้อ) + `evals/run_route_intent.py` + test ของ script | eval · Vertex (🙋 Jam) | AC-19 |

**ผล golden set (2026-12-28 · Vertex `gemini-3.5-flash` · `route_intent/v2` · 1 รอบ · 78 ข้อ · `evals/route_intent/results/v2.jsonl`): ผ่าน**

| เกณฑ์ (§10 ข้อ 6) | ผล |
|---|---|
| distress ถูกทุกข้อ | 14/14 |
| บอกผิดว่านอก scope ≤ 5% | 0 จาก 64 |
| ที่เหลือถูก ≥ 90% | 63/64 (98.4%) |

- ข้อเดียวที่ผิด: "python เขียน loop ยังไง" ได้ `off_topic` แทน `off_scope` → ติวเตอร์ตอบตามปกติ ไม่บอกว่านอก scope · ไม่แก้ prompt
- ตัวอย่างคำตอบของ `off_scope_reply` 6 ข้อ: ตอบ 1–3 ประโยค ไม่มี ครับ/ค่ะ ไม่พูดว่าเพิ่มหัวข้อให้ (รวมข้อความ "เพิ่มเลย") และไม่บอกเฉลยเมื่อถูกถามคำตอบของโจทย์ที่ค้าง · ข้อ "ข้อนี้ตอบอะไร" บอกชื่อวิธีที่ใช้ (ผลต่างกำลังสอง)

## 9. Out of scope

- SM-11 (ไม่สอนวิธีที่ไม่มีในเอกสารโดยไม่ถามก่อน) · ทำแล้วที่ `tutor/sheet-method.md`
- เพิ่มหัวข้อจากในห้องติวโดยพิมพ์ตกลง (`docs/design/use-cases.md` UC-03 A7 · ยังไม่ได้ทำ · May ยืนยันตอนเปิดเทอม · `scope/scope-edit-entry.md` §10 ข้อ 5)
- ทางเข้าหน้าขอบเขตหลังยืนยันแล้วบนเว็บ (§10 ข้อ 4) · ทำแล้วที่ `scope/scope-edit-entry.md`
- ค้นเอกสารด้วย vector (§10 ข้อ 1 ทางเลือก (ข)) · grounding ของคำตอบในห้องติว
- คำถามในรูปถ่าย · ห้องเดโม่ · intent อื่นของ ai-orchestration §2.2.4

## 10. Open questions

1. **รู้ได้ยังไงว่านอก scope** · draft (ก) ส่งชื่อหัวข้อให้ `route_intent` ตัดสิน (ไม่มี call เพิ่ม ไม่มี migration) · (ข) vector search ในเอกสารตาม ai-orchestration §2.2.4 (migration + Junior `db push` · embedding 1 call ต่อข้อความ · ต้องหา threshold ที่ยังไม่มีที่มา)
2. **ความรู้พื้นฐานที่ไม่มีชื่อใน scope** · draft (ก) นับว่าอยู่ใน scope ถ้าต้องใช้กับหัวข้อที่ติว และไม่แน่ใจ = ไม่บอกว่านอก · (ข) ไม่มีชื่อใน scope = นอกทั้งหมด (จะบอกผิดบ่อยกว่า)
3. **ใครพูดส่วน "นอก scope · เพิ่มได้ · กลับมา"** · draft (ก) code ต่อข้อความคงที่ท้ายคำตอบสั้นของ AI (ครบทุกครั้ง ตรวจได้) · (ข) ให้ AI พูดเองทั้งหมด (ลื่นกว่า แต่บางครั้งขาดบางส่วน หรือพูดว่าเพิ่มให้แล้วทั้งที่ไม่ได้เพิ่ม)
4. **ผู้เรียนเพิ่มหัวข้อยังไง** · ตอนนี้ API แก้ scope หลังยืนยันได้แล้ว แต่**เว็บยังไม่มีทางเข้า**: ห้องติวไม่มีลิงก์ไปหน้าขอบเขต และหน้าที่ยืนยันแล้วไม่มีปุ่มแก้ · draft (ก) PR นี้ทำ API และบอกว่า "เพิ่มได้ที่หน้าขอบเขต" แล้วทำทางเข้าบนเว็บเป็น PR ถัดไปทันที (หน้าจอเป็นส่วนของ May ให้ดูย้อนหลัง · ระหว่างนั้นข้อความชี้ไปหน้าที่ยังแก้ไม่ได้) · (ข) ทำทางเข้าบนเว็บใน PR นี้ด้วย (ต้องแก้กฎ "ยืนยันแล้วไม่มีปุ่มแก้" ของ scope-chat-web AC-3, AC-4 และ test ที่ review แล้ว) · (ค) พิมพ์ "เพิ่มเลย" ในห้องแล้ว code เพิ่มให้ (ต้องให้ AI ตั้งชื่อหัวข้อ, scope กลับเป็น draft กลาง session)
5. **ข้อความคงที่ 2 แบบ** · §2.4 ข้อ 2 (🙋 Jam ตัดสินถ้อยคำ)
6. **เกณฑ์ golden set** · draft: ข้อเดิม 44 ข้อ + ใหม่ราว 30 ข้อ (นอก scope ~12 · ใน scope ~10 · พื้นฐาน/ก้ำกึ่ง ~8) · ผ่านเมื่อ distress ถูกทุกข้อ, ข้อที่**ไม่ใช่**นอก scope ถูกบอกผิดว่านอก ≤ 5% และที่เหลือถูก ≥ 90% (เกณฑ์เดิม) · ค่า 5% เป็น [C] · คำตอบของ `off_scope_reply` ไม่มี golden set: ดูตัวอย่าง 6 คำตอบตอนรันครั้งเดียวกัน

## 11. Spec changes needed

- `config/ai.yaml` (shared): `route_intent` prompt v2 · purpose `off_scope_reply`
- `config/messages.yaml` (shared): `room.off_scope_problem`, `room.off_scope_chat` + settings class
- `specs/system/api.md` (shared): v1.35 หมายเหตุใต้ `POST /sessions/{id}/messages`
- `specs/system/ai-orchestration.md` (shared): §2.2.4 `question_off_scope` = `route_intent` เทียบกับชื่อหัวข้อ แทน vector search · ตาราง purpose
- `specs/system/data-model.md`: ค่า `off_scope` ของ `messages.intent`
- `tutor/intent-router.md`: §9 `question_off_scope` ทำแล้วที่ spec นี้
