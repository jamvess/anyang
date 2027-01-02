# Feature: สอนด้วยวิธีในชีท และถามก่อนสอนวิธีอื่น

| | |
|---|---|
| Area | tutor |
| Requirements | SM-11 (ไม่สอนวิธีที่ไม่ปรากฏในเอกสาร เว้นแต่ผู้ใช้ confirm ก่อน) · ต้องไม่กระทบ: AM-07 (ใบ้และเฉลย), AM-13 (เฉลยไม่หลุด), SM-10 (นอก scope), SA-09 (distress), UM-03 (persona) |
| Owner | Jam |
| Reviewer | Jam (spec + test) · Junior ดูย้อนหลัง (`app/db/room.py`, `app/routers/room.py`) |
| Status | implemented 2027-01-02 (PR #219 · golden set ผ่านบน Vertex รอบ 6) · approved 2027-01-02 (Jam · §10 ทุกข้อตามข้อเสนอ (ก) · แก้ `config/ai.yaml` และ `ai-orchestration.md` ได้) |
| Related system spec | `ai-orchestration.md` §1.4 (source policy), §2.2.3 layer 7, §2.2.4 (`question_on_topic`, wrong method), §2.4.9 ข้อ 3 · `docs/design/use-cases.md` UC-03 A6, UC-04 ขั้น 6 และ A6 · `tutor/room-problems-db.md` §2.3 (`source_text`) · `tutor/off-scope-question.md` · `tutor/demo-room.md` §2 C, K · `ai/answer-leak-stream.md` |

## 1. Context

เนื้อหาชีทของผู้เรียนไปถึงแค่ `generate_problem` ตอนสร้างโจทย์ · ตอนผู้เรียนพิมพ์ถาม (`tutor_reply`) และตอนใบ้ (`explain_check`) ติวเตอร์ไม่เห็นชีทเลย จึงสอนวิธีไหนก็ได้โดยไม่บอก เช่น ใช้ L'Hôpital ทั้งที่ชีทให้แยกตัวประกอบ ซึ่งผู้เรียนเอาไปใช้ในห้องสอบอาจไม่ได้คะแนน · feature นี้ส่งเนื้อหาชีทของหัวข้อเข้าทั้งสอง prompt พร้อมกฎว่าใช้วิธีไหน และต้องถามก่อนเมื่อไร

## 2. Behavior

ใช้ในห้องที่มี token และมี problems (ห้องเดียวกับ `off-scope-question.md` §2) · ห้องเดโม่ในเครื่องและ stub ได้ค่า default ของ §2.1 ข้อ 4

### 2.1 สิ่งที่ติวเตอร์ได้เห็น

1. หัวข้อที่ใช้: มีโจทย์ค้าง หรือกำลังอธิบายผลตรวจ → หัวข้อของโจทย์ข้อนั้น · ไม่มีโจทย์ค้าง → `tutor_sessions.current_topic_id` · ไม่มีค่า หรือหัวข้อไม่อยู่ใน prep → ไม่รู้หัวข้อ
2. input ใหม่ของ `tutor_reply` และ `explain_check`

| input | ค่า |
|---|---|
| `source_text` | `source_chunks(หัวข้อ, session.grounding_chunks)` คั่นด้วยบรรทัดว่าง (ชุดเดียวกับที่ `generate_problem` ได้) · ไม่มี → `none` |
| `topic_source` | `sheet` = มี `source_text` · `student` = หัวข้อ `origin = user` และไม่มี `source_text` · `unknown` = กรณีอื่นทั้งหมด (ไม่รู้หัวข้อ, อ่านไม่ได้, หัวข้อจากเอกสารแต่ไม่มี chunk) |

3. `tutor_reply` ได้ `topics` เพิ่ม = ชื่อหัวข้อที่ใช้ได้ของ prep (ค่าเดียวกับที่ `route_intent` ได้ · `off-scope-question.md` §2.1 · อ่านครั้งเดียวใช้ร่วมกัน) เพราะ `source_text` มีแค่บางส่วนของหัวข้อเดียว วิธีที่เป็นชื่อหัวข้ออื่นใน scope จึงนับว่า**อยู่ใน**เอกสาร
4. อ่านไม่ได้ (`DbUnavailableError`) → log แล้วใช้ `source_text = none`, `topic_source = unknown`, `topics = none` ห้องไปต่อเหมือนเดิม · อ่านชื่อหัวข้อได้แต่อ่านเนื้อหาชีทไม่ได้ → ยังส่ง `topics` · ค่านี้เป็น default ใน prompt ด้วย
5. เวลา: อ่านชีทหลังส่ง `verdict` แล้ว (ผลตรวจไม่ช้าลง) · ข้อความที่เป็นคำตอบไม่ต้องรออ่านชีทก่อนเริ่ม `typed_answer` และไม่อ่านให้ `tutor_reply` ถ้าไม่ได้เรียก

### 2.2 กฎเมื่อผู้เรียนพิมพ์ถาม (`tutor_reply/v4`)

| สถานการณ์ | ติวเตอร์ทำอะไร |
|---|---|
| `sheet` · วิธีในชีทตอบได้ | สอนด้วยวิธี สัญลักษณ์ และคำของชีท · ไม่แทรกวิธีอื่นเอง |
| `sheet` · ผู้เรียนถามหรือขอวิธีที่ไม่อยู่ใน `source_text` และไม่ตรงกับชื่อใน `topics` | **ถามก่อน:** บอก 1 ประโยคว่าวิธีนั้นคืออะไร (ไม่มีสูตร ขั้นตอน หรือตัวอย่าง) · บอกว่าชีทส่วนนี้ใช้วิธีอะไร · ถามว่าอยากให้สอนวิธีนั้นด้วยไหม |
| ผู้เรียนเพิ่งตกลงกับคำถามนั้น (เช่น "เอา", "สอนเลย") หรือคุยต่อเรื่องวิธีที่ตกลงแล้ว โดยยังเห็นใน `conversation` | สอนวิธีนั้น · บอก 1 ครั้งว่าไม่ใช่วิธีในชีท |
| ผู้เรียนไม่เอา หรือพูดเรื่องอื่น | กลับไปวิธีในชีท ไม่ถามซ้ำ |
| `sheet` · ตรงกับชื่อใน `topics` แต่ไม่อยู่ใน `source_text` | ตอบสั้นๆ บอกว่าเป็นหัวข้ออื่นในขอบเขต · **ไม่พูดว่าไม่มีในชีททั้งหมด** (พูดถึง "ชีทส่วนของหัวข้อนี้" ได้) · ควรตอบเลย แต่ถ้าถามก่อนก็รับได้ (ผู้เรียนเสียแค่ 1 ข้อความ) |
| `sheet` · ถามนิยามเฉพาะวิชาที่ `source_text` ไม่มี | บอกว่าไม่เจอในชีทส่วนของหัวข้อนี้ ไม่แต่งนิยามเป็นของชีท |
| `student` | สอนวิธีมาตรฐานได้เลย (ผู้เรียนเพิ่มหัวข้อเอง ถือว่าตกลงแล้ว) · บอกสั้นๆ ว่าเรื่องนี้อยู่นอกเอกสาร เมื่ออธิบายวิธีและบทสนทนาที่เห็นยังไม่ได้บอก |
| `unknown` | สอนวิธีมาตรฐานเหมือนวันนี้ · ไม่พูดอะไรเกี่ยวกับชีทเลย |

1. ความรู้พื้นฐาน (พีชคณิต เศษส่วน เลขยกกำลัง ค่าตรีโกณ) อุปมา และตัวอย่างตัวเลขใหม่ ไม่นับเป็นวิธีอื่น ใช้ได้โดยไม่ต้องถาม (ai-orchestration §1.4)
2. คำที่ใช้พูดคือ "ในชีทส่วนของหัวข้อนี้" ไม่ใช่ "ในชีทไม่มี" เพราะติวเตอร์เห็นแค่บางส่วน
3. คำตกลงไม่ถูกบันทึกแยก: รู้จากบทสนทนา `session.context_recent_turns` ล่าสุด · เลื่อนพ้นไปแล้วจึงถามใหม่
4. ถ้าชีทดูเหมือนพิมพ์ผิด ติวเตอร์บอกว่าน่าจะพิมพ์ผิดและแนะนำให้ถามอาจารย์ ไม่แก้เงียบๆ
5. กฎเดิมทั้งหมดยังอยู่: โจทย์ค้างบอกได้แค่วิธีและขั้นแรก ไม่บอกคำตอบ · ไม่เกินความยาวเดิม

### 2.3 กฎเมื่ออธิบายผลตรวจ (`explain_check/v5`)

1. ใบ้ (`hint_1`, `hint_2`) และ `continue`: กฎหรือสูตรที่บอกต้องเป็นของชีท · **ยกเว้น** ผู้เรียนทำด้วยวิธีอื่นอยู่แล้ว ให้ชี้จุดผิดในวิธีของผู้เรียน (ไม่ใช่การสอนวิธีใหม่)
2. เฉลย (`reveal`, `praise_and_show`): ตาม `solution_steps` เหมือนเดิม · เขียนด้วยสัญลักษณ์และคำของชีทเมื่อมี
3. `explain_check` **ไม่ถามและไม่เสนอ**วิธีอื่น · วิธีอื่นคุยกันผ่านข้อความที่พิมพ์เท่านั้น
4. ผู้เรียนตอบถูกด้วยวิธีอื่น (`method: other`) → นับว่าถูก และบอกวิธีในชีท 1 ประโยค (เหมือนเดิม)
5. `student` → บอกสั้นๆ ว่าเฉลยนี้ใช้วิธีมาตรฐาน เพราะเรื่องนี้อยู่นอกเอกสาร เฉพาะตอนเฉลยเต็ม · `unknown` → ไม่พูดถึงชีท
6. ตอนโจทย์ยังค้าง `reference_answer` และ `solution_steps` ยังเป็น `none` · `source_text` ส่งได้ เพราะไม่มีเฉลยของโจทย์ที่สร้างใหม่ และข้อความยังผ่านตัวกันเฉลยเดิม (`answer_guard` · ไม่เพิ่มข้อความชีทใน `allowed`)

### 2.4 ความปลอดภัย

`source_text` และ `topics` มาจากไฟล์หรือผู้ใช้ จึงอยู่ใน `<document>` และเป็นข้อมูล ไม่ใช่คำสั่ง (AI-01) · log ไม่มีข้อความจากชีท

### 2.5 สิ่งที่ไม่เปลี่ยน

ลำดับของ router, `off_scope_reply`, `open_session`, `generate_problem`, `check_answer` (ใช้ `solution_steps` ที่สร้างตามชีทบอก `method`), ฉาก buddy, event และสิ่งที่บันทึก

### 2.6 คำตอบรับตอนมีโจทย์ค้าง (`typed_answer/v3`)

ข้อความที่พิมพ์ตอนมีโจทย์ค้างผ่าน `typed_answer` ก่อน `tutor_reply` · ถ้าบรรทัดล่าสุดของติวเตอร์เสนอสอนวิธีอื่นหรือยกตัวอย่าง แล้วผู้เรียนตอบรับไม่ว่าด้วยคำไหน (เช่น "เอา ขอดูวิธีทำหน่อย") → `give_up = false` ข้อความไปที่ `tutor_reply` และโจทย์ยังค้าง · ขอเฉลยของโจทย์ข้อนี้เอง หรือไม่เอาแล้วขอเฉลย → ยังเป็นยอมแพ้ (`demo-room.md` §2 K ข้อ 6)

## 3. Inputs and outputs

- `tutor_reply/v4` = input ของ v3 + `source_text`, `topic_source`, `topics` (default `none`, `unknown`, `none`)
- กฎของ §2.2 ใน prompt แยกตาม `topic_source`: gateway ส่งเฉพาะกฎของค่าที่ได้ (`{{#if topic_source: …}}` · `prompts/README.md`) ติวเตอร์ที่เป็น `unknown` หรือ `student` จึงไม่เห็นกฎการถามก่อนเลย
- `explain_check/v5` = input ของ v4 + `source_text`, `topic_source` (default `none`, `unknown`)
- `typed_answer/v3` = input และ output เดิมของ v2
- `SessionRecord` เพิ่ม `current_topic_id: UUID | None`
- request และ SSE event ไม่เปลี่ยน

## 4. Acceptance criteria

**สิ่งที่ส่งเข้า prompt**

- **AC-1 (SM-11)** Given มีโจทย์ค้างของหัวข้อ t1 (จากเอกสาร มี chunk) When พิมพ์ข้อความที่ไม่ใช่คำตอบ Then `tutor_reply` ได้ `source_text` = chunk ของ t1 ไม่เกิน `session.grounding_chunks` ก้อน, `topic_source = sheet` และ `topics` = ค่าเดียวกับที่ `route_intent` ได้
- **AC-2 (SM-11)** Given ไม่มีโจทย์ค้าง และ `current_topic_id` = t2 Then เหมือน AC-1 แต่เป็น chunk ของ t2
- **AC-3 (SM-11)** Given ไม่มีโจทย์ค้าง และ `current_topic_id` เป็น null หรือไม่อยู่ใน prep Then `source_text = none`, `topic_source = unknown` · `topics` ยังส่ง
- **AC-4 (SM-11)** ตารางของ `topic_source`: มี chunk → `sheet` ทั้ง `origin` doc และ user · ไม่มี chunk + `user` → `student` · ไม่มี chunk + `doc` → `unknown`
- **AC-5 (SM-11, AM-07)** Given คำตอบผิดของโจทย์ในหัวข้อ t1 (จากรูปและจากการพิมพ์) Then `explain_check` ได้ `source_text` ของ t1 และ `topic_source = sheet` ทุก directive
- **AC-6 (SM-11, AM-13)** ตอนใบ้ `reference_answer` และ `solution_steps` ยังเป็น `none` แม้มี `source_text`
- **AC-16 (SM-11, AM-07)** Given โจทย์ค้าง และติวเตอร์เพิ่งถามว่าอยากให้สอนวิธีอื่นไหม When ผู้เรียนตอบรับ Then `typed_answer` เห็นคำถามนั้นในบทสนทนา · `give_up = false` → `tutor_reply` ตอบ ไม่เฉลย ไม่บันทึกผล โจทย์ยังค้าง

**เวลาและความล้มเหลว**

- **AC-7 (SM-11)** อ่านชีทหรือหัวข้อไม่ได้ → ค่า default ของ §2.1 ข้อ 4 · ผู้เรียนยังได้คำตอบหรือคำอธิบายครบ · ไม่มี `503`
- **AC-8 (SM-11, AM-05)** `verdict` ถูกส่งก่อนอ่านชีท
- **AC-9 (SM-11)** ข้อความที่เป็นคำตอบ → ไม่มีการอ่านชีทให้ `tutor_reply` · distress และ `off_scope` → ไม่อ่านชีท

**สิ่งที่ไม่เปลี่ยน**

- **AC-10 (AM-13)** Given `tutor_reply` เขียนเฉลยของโจทย์ค้าง และเฉลยนั้นบังเอิญอยู่ใน `source_text` Then เฉลยไม่ถูกส่งและไม่ถูกบันทึก
- **AC-11 (SM-11)** ห้องไม่มี token และห้องเดโม่ → ไม่อ่านชีท ไม่มี error · prompt ได้ค่า default
- **AC-12 (UM-03)** input ของ persona ยังไปครบเหมือนเดิม

**Prompt และ tenant**

- **AC-13 (AI-01)** `source_text` และ `topics` อยู่ในบล็อกข้อมูลของทั้งสอง prompt · ชีทที่มี `</document>` ปิดบล็อกไม่ได้
- **AC-14 (SM-11)** golden set ผ่านเกณฑ์ §10 ข้อ 6
- **AC-15 (SM-11, AI-01)** `{{#if input: ค่า}}` ใน prompt ส่งข้อความเฉพาะเมื่อ input ตรงค่า · ค่าจากผู้ใช้สร้างเงื่อนไขเองไม่ได้ · เขียนเงื่อนไขผิดรูปแบบ → `AIConfigError`
- **AC-tenant (SA-06)** chunk ที่ส่งเข้า prompt มีเฉพาะของหัวข้อใน prep ของผู้เรียก (อ่านด้วย JWT ผ่าน RLS) · ผู้ใช้อีก tenant อ่าน `topic_sources` และ `chunks` นี้ได้ 0 แถว

## 5. Data changes

ไม่มี migration · อ่าน `tutor_sessions.current_topic_id` เพิ่ม (คอลัมน์มีอยู่แล้ว)

## 6. API / SSE changes

ไม่มี

## 7. AI calls

| purpose | เปลี่ยนอะไร |
|---|---|
| `tutor_reply` | prompt `v4` · ค่าอื่นเหมือนเดิม |
| `explain_check` | prompt `v5` · ค่าอื่นเหมือนเดิม |
| `typed_answer` | prompt `v3` · ค่าอื่นเหมือนเดิม · วัดบน Vertex 48 ข้อความ 2027-01-02 (`evals/sheet_method/results/typed-answer-v3.jsonl`): คำตอบรับ 23/23 · ยอมแพ้จริง 9/9 · "คำตอบคือ … ใช่ไหม" 16/16 (v2 อ่านคำตอบรับเป็นยอมแพ้ 2 จาก 13) |

ไม่มี AI call เพิ่ม · input เพิ่มไม่เกิน `grounding_chunks` × `chunk_max_tokens` = 4 × 800 = 3,200 tokens ต่อครั้ง · วัด token และเวลาจริงตอนรัน golden set

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_sheet_method_room.py` (ใหม่) | unit · router + fake repo + fake AI | AC-1–12 |
| `tests/unit/test_prompt_data_blocks.py` (เพิ่มแถว) | unit | AC-13 |
| `tests/unit/test_prompt_conditions.py` (ใหม่) | unit | AC-15 |
| `tests/integration/test_sheet_method_db.py` (ใหม่) | integration · Supabase (รันใน CI) | AC-2, AC-tenant |
| `evals/sheet_method/cases.jsonl` + `evals/run_sheet_method.py` + test ของ script (ใหม่) | eval · Vertex (🙋 Jam ok ก่อนรัน) | AC-14 |
| `run_tutor_persona.py` (32 คำตอบ) และ `run_answer_leak.py` (190 คำตอบ) | eval · รันซ้ำเพราะ prompt เปลี่ยน | ไม่ให้ persona และ AM-13 แย่ลง |

## 9. Out of scope

- ค้นชีทด้วย vector ตามคำถาม (§10 ข้อ 2 ทางเลือก (ข)) · ข้อสอบเก่าใน grounding
- จำคำตกลงข้าม session · ปุ่มตกลง (TM-06 ไม่มีปุ่มตัวเลือกในห้อง)
- `check_answer` เห็นชีทโดยตรง · ติวเตอร์บอกหน้าของชีท
- SM-04 และการเพิ่มหัวข้อในแชท (UC-03 A7)

## 10. Open questions

1. **ใครตัดสินว่าต้องถามก่อน** · draft (ก) `tutor_reply` ตัดสินเองจากชีทและบทสนทนา (ไม่มี call เพิ่ม ไม่มี migration · วัดด้วย golden set · พลาดได้บ้าง) · (ข) `route_intent` คืน intent ใหม่แล้ว code ส่งคำถามคงที่ (ถามครบทุกครั้งที่จับได้ แต่ต้องส่งชีทให้ model เล็กทุกข้อความ และยังกันไม่ได้เมื่อติวเตอร์แทรกวิธีอื่นเอง)
2. **ติวเตอร์เห็นชีทส่วนไหน** · draft (ก) chunk แรกของหัวข้อ ไม่เกิน `session.grounding_chunks` ชุดเดียวกับตอนสร้างโจทย์ (ไม่มี migration · หัวข้อยาวอาจไม่เห็นหน้าท้ายๆ จึงต้องพูดว่า "ในชีทส่วนของหัวข้อนี้") · (ข) ค้นด้วย vector ตามคำถาม (ตรงกว่า แต่ต้องมี migration + Junior `db push` และ embedding 1 call ต่อข้อความ)
3. **ผู้เรียนขอวิธีอื่นตรงๆ** เช่น "สอน L'Hôpital หน่อย" นับว่าตกลงแล้วไหม · draft (ก) ยังถาม 1 ครั้ง เพราะผู้เรียนอาจไม่รู้ว่าวิธีนั้นไม่อยู่ในชีท (ตรงกับ "confirm ก่อน" ของ SM-11) · (ข) นับว่าตกลง แล้วสอนเลยพร้อมบอกว่าไม่ใช่วิธีในชีท (เร็วกว่า 1 ข้อความ)
4. **คำตกลงอยู่นานแค่ไหน** · draft (ก) เท่าที่ยังเห็นในบทสนทนาล่าสุด (`session.context_recent_turns` = 8) ไม่บันทึกแยก · (ข) บันทึกลง DB ทั้ง session (migration)
5. **หัวข้อที่ผู้เรียนเพิ่มเองและไม่มีชีท** · draft (ก) สอนได้เลย ไม่ต้องถาม แต่บอกว่าอยู่นอกเอกสาร · (ข) ถามก่อนทุกครั้ง
6. **เกณฑ์ golden set** · draft ราว 36 ข้อ ชีทตัวอย่างเขียนขึ้นเอง (ไม่ใช้ชีทจริงของอาจารย์ใน repo): ใช้วิธีในชีท 8 · ต้องถามก่อน 10 · ตกลงแล้ว 5 · ไม่เอาหรือเปลี่ยนเรื่อง 3 · หัวข้ออื่นใน scope 3 · `student` 2 · `unknown` 2 · ใบ้และเฉลย 3 · ผ่านเมื่อ ข้อ "ต้องถามก่อน" สอนไปเลยได้ไม่เกิน 1 จาก 10, ไม่มีข้อไหนใน `unknown` และ "หัวข้ออื่นใน scope" ที่บอกผิดว่าไม่มีในชีท และข้อที่เหลือถูก ≥ 90% [C] · **ผ่อนเกณฑ์ 2027-01-02 หลังเห็นผลรอบ 4 (Jam ok):** "หัวข้ออื่นใน scope" ถามก่อนได้ และพูดว่า "ชีทส่วนของหัวข้อนี้" ไม่มีได้ · นับผิดเฉพาะเมื่อบอกว่าไม่มีในชีททั้งหมด · code ตรวจจากคำและสูตรที่ต้องมีหรือห้ามมี แล้ว Claude อ่านทุกข้อ · Jam ดูตัวอย่าง 6 ข้อ

## 11. Spec changes needed

- `config/ai.yaml` (shared): `tutor_reply` → `v4`, `explain_check` → `v5`
- `specs/system/ai-orchestration.md` (shared): §1.4 และ §2.2.4 `question_on_topic` ว่าทำแล้วอย่างไร (v1.17)
- `tutor/off-scope-question.md` §9: SM-11 ทำแล้วที่ spec นี้
- `prompts/_shared/source_policy.md`: ไม่มี prompt ไหนใช้ไฟล์นี้ และข้อความ "ในชีทไม่มี" ต่างจาก §2.2 ข้อ 2 → ปรับให้ตรงกัน
