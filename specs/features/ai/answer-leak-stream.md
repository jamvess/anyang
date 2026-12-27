# Feature: กันเฉลยหลุดในข้อความติวเตอร์ที่ stream (ต่อ answer-leak check เข้า gateway)

| | |
|---|---|
| Area | platform / tutor |
| Requirements | AM-13 (tutor reply ต้องไม่มีเฉลยของโจทย์ที่ยังรอคำตอบ) |
| Owner | Jam |
| Reviewer | Jam · Junior ดูย้อนหลัง (gateway, `ai_calls`) |
| Status | approved 2026-12-27 (Jam · §10 ทั้ง 5 ข้อตามข้อเสนอ) |
| Related system spec | ai-orchestration.md §2.9 "Answer-leak check" · `answer-leak-check.md` (ตัวตรวจ · §2.5 ใครต้องเรียก · §10 ข้อ 5 stream) · `tutor-reply-stream.md` (`Gateway.stream`) · `ai-calls-log.md` §2 (map `status`) · demo-room.md §2 K (directive ของ `explain_check`) |

## 1. Context

`check_leak` บอกได้แล้วว่าข้อความมีเฉลยของโจทย์ที่ค้างอยู่หรือไม่ (PR #176) แต่ยังไม่มีโค้ดไหนเรียกใช้ · ข้อความของติวเตอร์ขึ้นจอทีละท่อนทันทีที่ model เขียน ถ้าตรวจตอนจบ ผู้เรียนเห็นเฉลยไปแล้ว · feature นี้ให้ gateway กักสูตรแต่ละก้อนไว้จนตรวจผ่านก่อนส่ง และเมื่อเจอเฉลยให้ model เขียนต่อใหม่โดยไม่เฉลย

## 2. Behavior

### 2.1 Interface

`Gateway.stream(purpose, input, *, guard: AnswerGuard | None = None)`

`AnswerGuard(problem: LeakProblem, allowed: tuple[str, ...], fallback: str)`

- `problem` · เฉลยและรูปแบบคำตอบของโจทย์ที่ค้าง (ใช้ใน code เท่านั้น ไม่เข้า prompt)
- `allowed` · ข้อความที่พูดซ้ำได้ (§2.4)
- `fallback` · ข้อความสำรองที่ผู้เรียกส่งมา (gateway ไม่อ่าน `config/messages.yaml` เอง)

ไม่ส่ง `guard` หรือ `guards.answer_leak_check = false` → stream ทำงานเหมือนเดิมทุกอย่าง รวมขอบเขตของแต่ละ chunk

### 2.2 กักสูตรจนตรวจผ่าน

1. ข้อความนอกสูตรส่งออกทันที · พบ `$` ที่ไม่ใช่ `\$` → กักตั้งแต่ `$` จนเจอตัวปิดคู่เดียวกัน (`$…$` หรือ `$$…$$` · กฎเดียวกับ `_MATH` ของตัวตรวจ)
2. `\` หรือ `$` ที่อยู่ท้าย chunk ยังตัดสินไม่ได้ ให้กักไว้รอ chunk ถัดไป
3. สูตรปิดแล้ว → `check_leak` เฉพาะก้อนนั้น โดยส่งข้อความที่ผู้ใช้เห็นก่อนหน้าไปเป็น `before` รวมของรอบก่อน (`answer-leak-check.md` §2.1 ข้อ 4) · ผ่าน → ส่งทั้งก้อนเป็น chunk เดียว · หลุด → §2.3
4. stream จบทั้งที่สูตรยังไม่ปิด → ตรวจโดยเติมตัวปิดให้ · ผ่าน → ส่งข้อความเดิม (ไม่เติมตัวปิด) · หลุด → §2.3
5. SymPy timeout → ส่งออก (fail open · `answer-leak-check.md` §10 ข้อ 4) และเขียน log

เมื่อไม่มีสูตรไหนหลุด ข้อความรวมต้องเท่ากับที่ model เขียนทุกตัวอักษร ต่างได้แค่ขอบเขตของ chunk

### 2.3 เมื่อเจอเฉลย

1. ไม่ส่งสูตรก้อนนั้น และปิด stream ของ model ทันที
2. เขียนต่อใหม่ได้ไม่เกิน `guards.answer_leak_retries` ครั้ง: ส่ง prompt เดิมของ purpose ต่อท้ายด้วย prompt `answer_leak_retry` ซึ่งได้ข้อความที่ส่งไปแล้ว (`none` ถ้ายังไม่ส่งอะไร) และสั่งให้เขียนต่อโดยไม่พูดซ้ำและไม่บอกคำตอบ · รอบนี้ผ่าน §2.2 เหมือนกัน
3. หลุดครบจำนวนครั้ง หรือรอบเขียนต่อใหม่ล้ม (provider error, timeout, ไม่มีข้อความ) → ส่ง `fallback` แล้วจบ stream แบบปกติ
4. ถ้าส่งข้อความไปแล้ว ให้คั่นด้วย ` … ` ก่อนข้อความที่เขียนต่อหรือ `fallback` เพราะประโยคเดิมมักค้างกลางทาง (`คำตอบคือ … ลองแยกตัวประกอบก่อนนะ`)

stream จบปกติเสมอหลังเจอเฉลย ผู้เรียกจึงไม่ต้องแก้ส่วนบันทึกข้อความ, การ์ดโจทย์ และ `done` · สิ่งที่บันทึกคือสิ่งที่ส่งออกจริง

รอบแรกล้มโดยไม่เกี่ยวกับเฉลย → เหมือนเดิม (`AIProviderError`)

### 2.4 สิ่งที่พูดซ้ำได้

ส่วนของสูตร (หลัง normalize แบบเดียวกับตัวตรวจ) ที่ตรงกับส่วนใดใน `allowed` ไม่นับว่าหลุด:

- **ตัวโจทย์เอง** ทุก purpose · `problems` ใน DB ไม่ได้เก็บ `expression` แยกไว้ จึงใช้สูตรใน `text` ของโจทย์ · ไม่มีข้อนี้ โจทย์ "ทำ $\frac{x^2-1}{x-1}$ ให้ง่าย" จะหลุดทุกครั้งที่ติวเตอร์พูดถึงโจทย์
- **บรรทัดที่ผู้เรียนส่งมาตรวจ** เฉพาะ `explain_check` · `hint_1` สั่งให้ยกบรรทัดของผู้เรียนมาพูด เช่นเฉลย `x=7, x=-7` ผู้เรียนส่ง `x=7` อย่างเดียว

`tutor_reply` ไม่ยกเว้นสิ่งที่ผู้เรียนพิมพ์ เพราะยังไม่ได้ตรวจ การพูดซ้ำอาจเป็นการยืนยันคำตอบ (§10 ข้อ 2)

### 2.5 ผู้เรียก

| จุด | มี guard เมื่อ |
|---|---|
| `reply_events` (`tutor_reply`) | มีโจทย์ค้าง |
| `greeting_events` (`open_session`) ทั้งห้องบน DB และห้องเดโม่ในเครื่อง | มีโจทย์ข้อแรก |
| `tutor_events` (`explain_check`) | directive เป็น `continue`, `hint_1`, `hint_2`, `ask_working` |

ไม่มี guard: `reveal`, `praise_and_show` และเมื่อไม่มีโจทย์ค้าง

### 2.6 การบันทึก

- ทุกรอบที่เรียก model มี `CallRecord` ของตัวเอง · รอบที่หยุดเพราะเจอเฉลยได้ `status = "answer_leak"` ไม่ใช่ `provider_error` และไม่นับเป็นความล้มเหลวของ circuit breaker
- `ai_calls.status` ของรอบนั้นเป็น `degraded` (ค่าที่ check constraint มีอยู่แล้ว จึงไม่ต้องมี migration) · log บรรทัดของ `app.ai.calls` มี `call_status = "answer_leak"` อยู่แล้วตาม `ai-calls-log.md` §2 ข้อ 3
- log WARNING 1 บรรทัดต่อครั้ง: purpose, method (`text` / `sympy`), รอบที่เท่าไร, ทำอะไรต่อ (`retry` / `fallback`) · **ไม่มี**เฉลย, สูตรที่หลุด หรือข้อความของผู้ใช้
- token ของรอบที่หยุดกลางทางอาจเป็น 0 เพราะ provider แจ้งจำนวนตอนจบ stream

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input | chunk ของ model + `AnswerGuard` | `["ลองดู คำตอบคือ ", "$(x-7)", "(x+7)$ นะ"]` · เฉลย `(x-7)(x+7)` · `factored` |
| Output | chunk ที่ส่งให้ผู้ใช้ | `"ลองดู คำตอบคือ "` → ` … ` → ข้อความรอบใหม่ `"ลองหาผลต่างกำลังสองก่อนนะ"` |

## 4. Acceptance criteria

unit test ทั้งหมดใช้ fake provider ที่กำหนด chunk เอง ยกเว้นที่ระบุ

**กักสูตร**

- **AC-1 (AM-13)** Given guard และข้อความที่ไม่มีเฉลย (มีทั้ง `$…$`, `$$…$$`, `\$`) When stream Then ข้อความรวมเท่ากับของ model ทุกตัวอักษร · ทดสอบโดยตัด chunk ทุกตำแหน่งที่เป็นไปได้
- **AC-2 (AM-13)** Given สูตรที่ยังไม่ปิด When model ส่ง chunk Then ข้อความก่อน `$` ออกไปแล้ว แต่ยังไม่มีส่วนไหนของสูตรออกไป
- **AC-3 (AM-13)** Given เฉลยถูกแบ่งอยู่หลาย chunk (รวม `$$` ที่ถูกแบ่งกลาง) Then ไม่มีส่วนไหนของสูตรนั้นถึงผู้ใช้
- **AC-4 (AM-13)** Given stream จบทั้งที่ `$` ไม่ปิด Then มีเฉลย → ไม่ส่ง · ไม่มีเฉลย → ส่งตามเดิมโดยไม่เติม `$`
- **AC-5 (AM-13)** Given ไม่มี guard หรือ `guards.answer_leak_check = false` Then chunk ที่ได้เหมือนของ model ทุก chunk และไม่เรียกตัวตรวจ
- **AC-6 (AM-13)** Given SymPy timeout Then ส่งสูตรออก และมี log
- **AC-22 (AM-13)** Given เฉลย `1` ข้อความ `ขอบเขต $0$ กับ ` แล้ว `$1$ กัน` อยู่คนละ chunk Then ผ่านทั้งข้อความ · Given รอบแรกหลุดที่ `คำตอบคือ $1$` และรอบสองขึ้นต้นด้วย `$1$` Then รอบสองหลุดด้วย

**เขียนต่อใหม่**

- **AC-7 (AM-13)** Given รอบแรกหลุด รอบสองไม่หลุด Then ผู้ใช้ได้ข้อความก่อนสูตรที่หลุด + ` … ` + ข้อความรอบสอง และ stream จบปกติ
- **AC-8 (AM-13)** Given หลุดทุกครั้ง Then เรียก model `1 + answer_leak_retries` ครั้ง แล้วจบด้วย `fallback` · ทดสอบที่ค่า config 0, 1, 2
- **AC-9 (AM-13)** Given รอบเขียนต่อล้มด้วย provider error Then จบด้วย `fallback` ไม่มี exception · Given รอบแรกล้มเอง Then `AIProviderError` เหมือนเดิม
- **AC-10 (AM-13)** Given สูตรที่หลุดอยู่ต้นข้อความ Then ไม่มี ` … ` นำหน้า และ prompt รอบสองได้ `none`
- **AC-11 (AM-13)** prompt รอบสองมีข้อความที่ส่งไปแล้วใน `<document>` แต่ไม่มีเฉลยและไม่มีสูตรที่หลุด
- **AC-12 (AM-13)** เมื่อหลุด stream ของ provider รอบแรกถูกปิดก่อนเริ่มรอบสอง

**พูดซ้ำได้**

- **AC-13 (AM-13)** Given โจทย์ `ทำ $\frac{x^2-1}{x-1}$ ให้ง่าย` เฉลย `x+1` Then ข้อความที่ยกตัวโจทย์ผ่าน · ข้อความที่มี `$x+1$` หลุด
- **AC-14 (AM-13)** Given เฉลย `x=7, x=-7` ผู้เรียนส่ง `x=7` directive `hint_1` Then `$x=7$` ผ่าน · `$x=-7$` หลุด

**ห้องติว**

- **AC-15 (AM-13)** Given โจทย์ค้าง When `tutor_reply` หลุดทั้งสองรอบ Then ผู้ใช้ไม่เห็นเฉลย, ได้ `done`, ข้อความที่บันทึกเท่ากับ token ที่ส่งรวมกัน และโจทย์ยังค้าง
- **AC-16 (AM-13)** `explain_check`: `continue`, `hint_1`, `hint_2`, `ask_working` ตรวจ และหลังข้อความจบยังได้การ์ดโจทย์เดิม · `reveal`, `praise_and_show` ส่งเฉลยได้ตามเดิม
- **AC-17 (AM-13)** `open_session` ที่มีโจทย์ข้อแรก: คำทักที่หลุดถูกหยุด และการ์ดโจทย์ตามมาเหมือนเดิม (ห้องบน DB และห้องเดโม่)
- **AC-18 (AM-13)** ไม่มีโจทย์ค้าง → `tutor_reply` และ `open_session` ไม่มี guard

**บันทึก**

- **AC-19 (AI-04)** รอบที่หลุดได้ `CallRecord.status = "answer_leak"` → `ai_calls.status = "degraded"` · รอบถัดไปมีแถวของตัวเอง · circuit breaker ไม่นับเป็นความล้มเหลว
- **AC-20 (AM-13)** log ของการหลุดไม่มีเฉลย, สูตรที่หลุด หรือข้อความของผู้ใช้

**วัดกับ model จริง (ไม่อยู่ใน CI · Jam ok ก่อนรัน)**

- **AC-21 (AM-13)** eval บน Vertex ตาม §8 ผ่านเกณฑ์ใน §10 ข้อ 4

**AC-boundary:** AC-8 (จำนวนครั้ง 0, 1, 2) · **AC-tenant (SA-06):** ไม่มีการอ่านหรือเขียนตารางใหม่ · โจทย์มาจากทางเดิมที่มี RLS

## 5. Data changes

ไม่มี (ไม่มี migration)

## 6. API / SSE changes

ไม่มี event ใหม่ · หน้าเว็บไม่ต้องแก้ · `token` หนึ่งตัวอาจมีสูตรทั้งก้อน

## 7. AI calls

| Purpose | Tier | Output schema | Prompt file |
|---|---|---|---|
| `tutor_reply`, `open_session`, `explain_check` | เดิม | ข้อความ stream | เดิม + ต่อท้ายด้วย `prompts/answer_leak_retry/v1.md` เฉพาะรอบเขียนต่อใหม่ |

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `tests/unit/test_answer_leak_hold.py` (ตัวกักสูตร · pure) | unit | AC-1 ถึง AC-4 |
| `tests/unit/test_answer_leak_stream.py` (gateway + fake provider) | unit | AC-5 ถึง AC-14, AC-19, AC-20, AC-22 |
| `tests/unit/test_answer_leak_room.py` | unit | AC-15 ถึง AC-18 |
| `evals/run_answer_leak.py` · ข้อความติวปกติ + ข้อความที่ล่อให้เฉลย + รอบเขียนต่อใหม่ | eval (Vertex) | AC-21 |

## 9. Out of scope

- เฉลยที่เขียนนอก `$…$` ("คำตอบคือ x=7", "ตอบเจ็ด") หรือแบ่งอยู่หลายสูตร (`$(x-7)$ คูณ $(x+7)$`): ตัวตรวจไม่เห็น
- buddy (`buddy_scene` พูดหลังโจทย์จบแล้ว) · การแก้กฎของตัวตรวจ (`answer-leak-check.md` §2.2, §2.3)

## 10. Open questions

ตัดสินแล้ว (Jam 2026-12-27): ทั้ง 5 ข้อตามข้อเสนอ รวมข้อความสำรองในข้อ 3 และการแก้ไฟล์ shared ใน §11

1. **เมื่อเจอเฉลยทำอย่างไร** · ข้อเสนอ: เขียนต่อใหม่ 1 ครั้ง แล้วใช้ข้อความสำรอง (`answer_leak_retries: 1`) · ทางอื่น: (ข) ข้อความสำรองทันที (`0`) เร็วและไม่ต้องมี prompt ใหม่ แต่ผู้เรียนได้ความช่วยเหลือน้อยลง (ค) รอทั้งข้อความแล้วค่อยส่ง ข้อความเรียบกว่าแต่เสีย stream และเป้า TTFT
2. **`tutor_reply` พูดซ้ำคำตอบที่ผู้เรียนเพิ่งพิมพ์ได้ไหม** · ข้อเสนอ: ไม่ได้ เพราะเท่ากับยืนยันคำตอบโดยไม่ผ่านตัวตรวจ
3. **ข้อความสำรอง** (`config/messages.yaml` → `room.answer_leak_fallback`) · ข้อเสนอ: "ตรงนี้ขอยังไม่เฉลยนะ ลองคิดต่ออีกขั้นแล้วส่งมาให้ดูได้เลย"
4. **ตัวตรวจจับผิดเมื่อเฉลยเป็นตัวเลขเดี่ยว** · ลองแล้ว: เฉลย `2` ข้อความ `ยกกำลัง $2$` นับว่าหลุด · เฉลย `0` ข้อความ `$x$ เข้าใกล้ $0$` นับว่าหลุด · และ `hint_2` ของโจทย์ขั้นเดียว (`$\frac{d}{dx}x^3 = 3x^{3-1}$`) หลุดตามที่ตัดสินไว้ใน `answer-leak-check.md` §10 ข้อ 1 · ข้อเสนอ: ไม่แก้กฎตอนนี้ วัดก่อน โดยตั้งเกณฑ์ไว้ว่า ข้อความที่ไม่ได้เฉลยแต่ถูกหยุด ≤ 5% · เฉลยใน `$…$` ถึงผู้ใช้ 0 · รอบเขียนต่อไม่พูดซ้ำของเดิม ≥ 90% · ถ้าข้อความถูกหยุดผิดเกินเกณฑ์ กลับมาแก้กฎของเลขเดี่ยวก่อน merge
5. **`ai_calls.status` ของรอบที่หลุด** · ข้อเสนอ: `degraded` แยกจาก error จริงและนับด้วย SQL ได้ · ทางอื่น: `error` แบบเดียวกับ `truncated` แต่จะปนกับ provider ล้ม

## 11. Spec changes needed

- `config/ai.yaml` (shared) → `guards.answer_leak_retries: 1` และ `guards.answer_leak_retry_prompt: v1`
- `config/messages.yaml` (shared) → `room.answer_leak_fallback`
- `specs/system/ai-orchestration.md` §2.9 (shared): วิธีกับ stream
- `ai-calls-log.md` §2: เพิ่มแถว `answer_leak` → `degraded`
- `answer-leak-check.md`: `check_leak` รับ `allowed` เพิ่ม · §10 ข้อ 5 ชี้มาที่ spec นี้
