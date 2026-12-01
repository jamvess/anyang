# Feature: ดาว = ความแม่นของผู้เรียน (1–5) · ผู้เรียนให้ดาวตัวเองได้ · ความพร้อมที่ประเมินเอง · ความสำคัญแสดงเป็นสี

| | |
|---|---|
| Area | planner |
| Requirements | PM-02, PM-03, TM-15, SA-06 · เสนอ **PM-08** ใหม่ และแก้ **SM-03** (§11 · `requirements.md` เป็นไฟล์แชร์) |
| Owner | Junior |
| Reviewer | Junior · **Jam** review ส่วนที่ติดป้าย 🔶 Jam (learning-model, planner, ค่าใน config) |
| Status | draft 2026-12-01 · แก้ 2026-12-01 รอบ 2 (เจตนาของ self-rating, ความพร้อมที่ประเมินเอง, planner ใช้ลำดับ) · รอบ 3 (ทีม: 5 ดาว ตาม advisor "1–5 · 1 อ่อน 5 แข็ง") |
| Related system spec | learning-model.md §1 (BKT), §4 (ระดับ, `mastery_eff`), §5 (readiness) · `planner.md` §2.3 · `topic-progress-db.md` §2.2 · `bkt-mastery.md` · api.md "`progress_card.topics[]`" · data-model.md (`topic_progress`) · `config/learning.yaml` → `bkt`, `levels`, `readiness` |

## 1. Context

advisor (goals 4–5) ขอให้ "ดาว" ที่ผู้เรียนเห็นบอก**ความแม่นของผู้เรียน**ในหัวข้อนั้น เป็น 1–5 (1 อ่อน · 5 แข็ง) และแก้เองได้ แทนความสำคัญจากข้อสอบเก่า ส่วนความสำคัญให้แสดงเป็นสี/ป้าย (หน้าเว็บของ May) · Junior ตัดสิน 2026-12-01 (Jam ให้เลือก · ทีมเลือก 5 ดาว): ดาวเริ่มที่ ★ · ผู้เรียนให้ดาวตัวเองได้ ซึ่งเป็นจุดเริ่มของ mastery แล้วการฝึกขยับต่อตามปกติ (ค่าล่าสุดชนะ) · ดาวสูงที่ให้เองไม่ทำให้ข้ามหัวข้อ planner ให้โจทย์เช็คสั้นก่อน · เก็บดาวที่ให้เองและเวลาไว้เทียบกับผลจริงทีหลัง

**เจตนา (Junior 2026-12-01):** self-rating คือ "ฉันรู้สึกพร้อมกับหัวข้อนี้แค่ไหนก่อนเข้าห้องติว" · จึง (1) ดาวของหัวข้อแสดงค่าที่ให้ทันที (2) การ์ดมี **ความพร้อมที่ประเมินเอง %** จาก self-rating ถ่วงน้ำหนักแบบเดียวกับความพร้อมจริง แสดงคู่กัน ส่วนความพร้อมจริงมาจากการฝึกเท่านั้น (3) planner ใช้ self-rating ที่ pending จัดลำดับ: หัวข้อที่ให้ดาวต่ำมาก่อน หัวข้อที่ให้ดาวสูงได้โจทย์เช็ค (🔶 Jam)

`topics.importance` (ดาวความสำคัญ 0–3 ของ `compute_importance`) **ใช้ภายในต่อเหมือนเดิม**: `d_target` (learning-model §4), `signal_r` ของ readiness, การเลือกหัวข้อของ planner · feature นี้เปลี่ยนแค่สิ่งที่ผู้เรียนเห็นว่า "ดาว" และเพิ่มดาวที่ผู้เรียนให้เอง

## 2. Behavior

ทุกค่าอ่านจาก `LearningConfig` (`config/learning.yaml`) · ไม่มีตัวเลขในโค้ด · จำนวนดาวสูงสุด (5) ก็มาจาก config (`self_rating.max_stars`)

### 2.1 ผู้เรียนให้ดาวตัวเอง (PM-08 ที่เสนอ)

1. `PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating` body `{stars: 1–5}` · ใช้ JWT ของผู้ใช้ (RLS `owner_rows` ของ `topic_progress` เดิม)
2. ตรวจก่อนเขียน: prep มองเห็นได้ (RLS) และ topic อยู่ใน prep นั้น · ไม่งั้น `404 not_found` · `stars` นอก 1–`max_stars` หรือไม่ใช่จำนวนเต็ม → `422 validation_error` · หัวข้อที่ตัดออก (`topics.status = 'excluded'`) → `409 topic_excluded` (§10 ข้อ 3 · ตัดสินแล้ว)
3. upsert แถว `topic_progress` (`user_id`, `topic_id`):
   - มีแถวอยู่แล้ว → แก้แค่ `self_rating = stars`, `self_rated_at = now()`, `self_checked_at = null` (ให้ดาวใหม่ = ต้องเช็คใหม่ · §2.6) · **ไม่แก้ `mastery`, `level`, `d_max`, `attempts_n`** (§10 ข้อ 1 · ตัดสินแล้ว)
   - ยังไม่มีแถว → insert แถวเริ่มต้นแบบเดียวกับที่ห้องติวสร้าง (`mastery = bkt.p_init`, `level = not_started`, `attempts_n = 0`, `d_max = 0`) พร้อม `self_rating`, `self_rated_at`
4. ให้ซ้ำได้ทุกเมื่อ · ค่าล่าสุดทับค่าเดิม (เก็บแค่ค่าล่าสุดกับเวลา · ไม่มีประวัติ · §9)
5. Response: แถวของหัวข้อนั้นในรูป `progress_card.topics[]` (§2.5) · DB ล่ม → `503 db_unavailable`

### 2.2 self-rating ที่ยัง "ค้าง" (pending)

- **pending** = `self_rated_at` ไม่ null และ (`last_seen_at` เป็น null หรือ `self_rated_at > last_seen_at`) · `last_seen_at` ห้องติวเขียนเฉพาะตอนบันทึก attempt ที่นับ (independent · `bkt.count_only_independent`) จึงแปลว่า "ยังไม่มี attempt ที่นับหลังให้ดาว" · เวลาเท่ากันพอดี = ไม่ pending
- **ตอนบันทึก attempt ที่นับครั้งถัดไป** (🔶 Jam · `room_db_state.py` / `progress_state` ของ `topic-progress-db.md`): ถ้า pending → BKT เริ่มจาก `self_rating.mastery_by_star[self_rating]` แทน `topic_progress.mastery` แล้วอัปเดตตาม learning-model §1 ตามปกติ · `d_max` และเพดาน `mastery_eff` คงเดิม (§4 ไม่แตะ · decision 1) · attempt นี้เขียน `last_seen_at` ใหม่ จึงไม่ pending อีก (ค่าล่าสุดชนะ)
- ผลคือ "self-rating ตั้ง mastery เริ่มต้น" ตามที่ตัดสิน แต่ `topic_progress.mastery` เก็บแค่ค่าที่มาจากการฝึกจริง จึง **readiness (PM-03) ไม่ขึ้นจาก self-rating** จนกว่าจะฝึก (decision 2) โดยไม่ต้องแก้สูตร readiness

### 2.3 ดาวที่แสดง (`mastery_stars` · 1–5)

ฟังก์ชัน pure ใน `app/domain/` (`mastery_stars(attempts_n, mastery_eff, self_rating, pending, cfg) -> 1..5`):

1. pending → `self_rating` (decision 1)
2. ยังไม่มี attempt ที่นับ (`attempts_n = 0` หรือยังไม่มีแถว) → ★ (ดาวเริ่มต้น · สอดคล้องกับ readiness ที่นับหัวข้อไม่มี attempt เป็น 0)
3. ไม่งั้น **5 ช่วงของ `mastery_eff`** (mastery หลังเพดานตามความยาก · learning-model §4 · ตัวเดียวกับที่คิด `level`) ตาม `self_rating.star_band_edges` = `[e2, e3, e4, e5]` (เรียงจากน้อยไปมาก): ★ ถ้า `mastery_eff < e2` · ★★ ถ้า `e2 ≤ mastery_eff < e3` · ★★★ ถ้า `e3 ≤ mastery_eff < e4` · ★★★★ ถ้า `e4 ≤ mastery_eff < e5` · ★★★★★ ถ้า `mastery_eff ≥ e5` (ขอบเป็นของดาวที่สูงกว่า)

- ใช้ `mastery_eff` ไม่ใช่ `mastery` ดิบ เพื่อให้เพดานตามความยากมีผลกับดาวเหมือนกับ `level` (ทำโจทย์ง่ายอย่างเดียวได้ดาวไม่เกินช่วงของ `bkt.weak_below`) · decision 1 "ไม่แตะเพดาน `d_max`"
- ดาวไม่ map จาก `level` 4 ระดับแล้ว (รอบ 3 · 4 ระดับลง 5 ดาวไม่ได้) · `level` ยังคิดเหมือนเดิม (`bkt-mastery.md`) และ `topics_not_passed` (PM-04) ยังนับจาก `level` · ดาวกับระดับอาจไม่ตรงกันพอดี (เช่น ★★★★★ แต่ยังไม่ `passed` เพราะ skill ยังไม่ครบ · §10 ข้อ 10)

### 2.4 ความพร้อมที่ประเมินเอง (`self_readiness` · PM-08 ที่เสนอ)

ฟังก์ชัน pure ใน `app/domain/` ข้าง `readiness` เดิม (`bkt.py` · learning-model §5) · ใช้น้ำหนักและการกรองเดียวกัน:

```
self_readiness = Σ_t (r_t × v(s_t)) ÷ Σ_t r_t        (กรองหัวข้อแบบเดียวกับ readiness: readiness.exclude_zero_star)
s_t  = topic_progress.self_rating ล่าสุด (1–5 · ไม่สนว่า pending หรือไม่ · เป็นสิ่งที่ผู้เรียนประเมิน ไม่ใช่ผลฝึก)
       ไม่มี self-rating → s_t = ★ (ดาวเริ่มต้น · §10 ข้อ 7)
v(s) = self_rating.mastery_by_star[s]               (สเกล 5 ดาวเดียวกับ §2.2 · สเกลเดียวกับ mastery ของ readiness จริง · §10 ข้อ 8)
```

- **ไม่มีหัวข้อไหนมี self-rating เลย → `null`** (ยังไม่ได้ประเมิน) · `Σ r_t = 0` → `0.0` เหมือน readiness เดิม
- **readiness เดิมไม่เปลี่ยน** (PM-03 · decision 2): มาจาก `mastery_eff` ของการฝึกจริงเท่านั้น (§2.2)
- ฝึกแล้ว `self_readiness` ไม่เปลี่ยนตามผลฝึก (ใช้ค่าที่ประเมิน) จนกว่าจะให้ดาวใหม่ · ส่วนดาวของหัวข้อเปลี่ยนไปตาม `mastery_eff` (§2.3) · สองตัวเลขที่ต่างกันคือสิ่งที่ต้องการเทียบ (self-assessment vs ผลจริง)

### 2.5 progress card (TM-15, TM-11)

`progress_card` และ `GET /exam-preps/{id}/progress` (schema เดียวกัน):

- เพิ่ม **`self_readiness`** (number 0–1 หรือ null · §2.4) ระดับการ์ด ข้าง `readiness` เดิม
- `topics[]`: **ลบ `stars`** · เพิ่ม **`mastery_stars`** (1–5 · §2.3) และ **`importance`** (0–3 · ค่า `topics.importance` เดิมที่ `stars` เคยส่ง · กฎเดิม: ไม่ส่งหัวข้อที่ยังไม่ได้คำนวณ จึงไม่เป็น null) (decision 4)
- ตั้งใจไม่เก็บชื่อ `stars` ไว้ เพื่อให้หน้าเว็บเวอร์ชันเก่าล้มชัดๆ (type ไม่ตรง) แทนที่จะแสดงความสำคัญเป็นความแม่นแบบเงียบๆ
- ห้อง demo (`demo_room.py`) ส่ง field ใหม่เหมือนกัน เพื่อให้หน้าเว็บมี type เดียว (§10 ข้อ 4 · ตัดสินแล้ว): `mastery_stars` จากกฎ §2.3 ด้วย state ในเครื่อง · `importance` จากดาวเดิมของ demo · `self_readiness = null`
- **ต้อง deploy คู่กับหน้าเว็บของ May** (การ์ด 5 ดาว + สีความสำคัญ + ที่ให้ดาว + ความพร้อมที่ประเมินเองคู่กับความพร้อมจริง) · API PR merge แล้วต้องมี web PR ตามใน deploy เดียวกัน · จดใน handoff ของ PR

### 2.6 planner ใช้ self-rating ที่ pending (🔶 Jam · ร่างใน §11 · ยังไม่ทำใน feature นี้จนกว่า Jam ok)

ร่าง (แก้ `planner.md` §2.3 ขั้นที่ 2 · mode และการกรองผู้สมัครตามเดิม):

1. `PlanTopic` เพิ่ม `self_rating_pending: int | None` (= `self_rating` ถ้า pending · ไม่งั้น null) และ `self_checked: bool` (`self_checked_at` ไม่ null)
2. **ลำดับ:** ในผู้สมัครของ mode เดียวกัน หัวข้อที่ pending เรียงจากดาวน้อยไปมาก (★ ก่อน · ตาม `order_index` ภายในดาวเดียวกัน) · หัวข้อที่ไม่ได้ให้ดาว §10 ข้อ 9 · ยังเคารพ "ทำหัวข้อค้างให้จบก่อน" (ข้อ 2 เดิม) และ prerequisite ก่อน (SM-02 · ข้อ 5 เดิม)
3. **pending ที่ `self_rating ≥ planner.self_rating_check_from_stars`:** ไม่สอนเต็มก่อน · ให้โจทย์เช็ค `planner.self_rating_check_problems` ข้อที่ระดับเป้า (`d_target`) · `reason_code` ใหม่ `self_rating_check` · ผิด → BKT ลด mastery จากค่าเริ่มของดาวนั้น (§2.2) ดาวลด แล้วหัวข้อกลับเข้าลำดับปกติ · ถูกครบ → ห้องติวเขียน `self_checked_at = now()` แล้ว planner ทำตาม §10 ข้อ 2
4. เมื่อมี attempt ที่นับแล้ว (ไม่ pending) planner ใช้ `level`/`mastery_eff` ตามเดิม

## 3. Inputs and outputs

| | Type / schema | ตัวอย่าง |
|---|---|---|
| Input (API) | `PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating` · `{stars: 1–5}` · JWT | `{ "stars": 4 }` |
| Output (API) | `ProgressCardTopic` (§2.5) | `{id, name, mastery_stars: 4, importance: 2, level: "not_started", review_due: false, origin: "doc"}` |
| Input (domain) | `mastery_stars(attempts_n, mastery_eff, self_rating: int \| None, pending: bool, cfg)` · `is_pending(self_rated_at, last_seen_at)` · `self_readiness(topics: [(importance, signal_r, self_rating \| None)], cfg)` | `(3, 0.62, None, False)` · `[(3, 0.5, 5), (2, 0.5, None)]` |
| Output (domain) | int 1–5 · bool · float 0–1 หรือ null | `3` · `0.5 × 0.95 + 0.5 × 0.3 = 0.625` |
| DB | `topic_progress.self_rating smallint null (1–5)`, `self_rated_at timestamptz null`, `self_checked_at timestamptz null` | `4`, `2026-12-01T10:00Z`, null |

## 4. Acceptance criteria

ค่าใน config ที่เสนอ (§11 · Jam ok ก่อน): `self_rating.max_stars = 5` · `self_rating.mastery_by_star = {1: 0.3, 2: 0.4625, 3: 0.625, 4: 0.7875, 5: 0.95}` · `self_rating.star_band_edges = [0.38125, 0.54375, 0.70625, 0.86875]` · `planner.self_rating_check_from_stars = 4` · `planner.self_rating_check_problems = 1` · test อ่านค่าจาก config fixture

**ดาวที่แสดง (domain · PM-02, TM-15)**

- **AC-1 (TM-15)** Given ไม่มี self-rating และ `attempts_n > 0` When `mastery_eff` อยู่กลางแต่ละช่วงของ `star_band_edges` Then `mastery_stars` = 1, 2, 3, 4, 5 ตามช่วง
- **AC-boundary-band (TM-15)** ทุกขอบ `e` ใน `star_band_edges` (table-driven): `mastery_eff` = e − ε → ดาวของช่วงล่าง · = e → ดาวของช่วงบน · e + ε → ดาวของช่วงบน (ε = 0.001)
- **AC-1b (TM-15)** Given `attempts_n = 0` (หรือไม่มีแถว) และไม่ pending Then ★ ไม่ว่า `mastery` เป็นเท่าไร
- **AC-2 (PM-08)** Given self-rating = 5 ที่ pending และ `mastery_eff` อยู่ในช่วง ★ Then `mastery_stars = 5`
- **AC-3 (PM-08)** Given self-rating = 5 ที่ไม่ pending (มี attempt หลังให้ดาว) และ `mastery_eff` อยู่ในช่วง ★★★ Then `mastery_stars = 3`
- **AC-4 (PM-08)** Given self-rating = 1 ที่ pending และ `mastery_eff` อยู่ในช่วง ★★★★★ Then `mastery_stars = 1` (ให้ดาวต่ำกว่าก็ใช้ค่าที่ให้ · ค่าล่าสุดชนะ)
- **AC-config (TM-15)** When เปลี่ยน `star_band_edges` ใน config fixture Then ดาวเปลี่ยนตามโดยไม่แก้โค้ด · config ที่ขอบไม่เรียงจากน้อยไปมาก, จำนวนขอบ ≠ `max_stars − 1`, หรือ `mastery_by_star` ไม่ครบ 1–`max_stars` → validation error ตอนโหลด config
- **AC-consistent (PM-08)** สำหรับทุกดาว s: ค่าเริ่ม `mastery_by_star[s]` อยู่ในช่วงของดาว s ตาม `star_band_edges` (ให้ดาว s แล้วตอบถูก/ผิดครั้งแรกเริ่มจากช่วงเดียวกับที่ผู้เรียนเห็น)

**pending (domain · PM-08)**

- **AC-boundary-pending (PM-08)** Given `last_seen_at = T` When `self_rated_at` = T − 1 ms → ไม่ pending · = T → ไม่ pending · T + 1 ms → pending
- **AC-5 (PM-08)** Given `self_rated_at` ไม่ null และ `last_seen_at` null Then pending · Given `self_rated_at` null Then ไม่ pending ไม่ว่า `last_seen_at` เป็นอะไร

**BKT เริ่มจาก self-rating (🔶 Jam · PM-02)**

- **AC-6 (PM-02)** Given แถวที่ `mastery = 0.4` และ self-rating = 5 pending When บันทึก attempt ที่นับ (ถูก) Then BKT ใช้ค่าเริ่ม `mastery_by_star[5]` (ไม่ใช่ 0.4) · `last_seen_at` ใหม่ · หลังจากนั้นไม่ pending
- **AC-7 (PM-02)** Given self-rating = 5 pending When attempt ที่นับตอบผิด Then mastery = BKT ของคำตอบผิดจาก `mastery_by_star[5]` (ต่ำกว่าค่าเริ่ม) และ `mastery_stars` ลดตาม `mastery_eff` ใหม่ (ตอบผิดลดระดับ)
- **AC-8 (PM-02)** Given self-rating pending When attempt ไม่นับ (ไม่ independent) Then แถวไม่เปลี่ยน · ยัง pending
- **AC-9 (PM-02)** `d_max` และเพดาน `mastery_eff` ไม่เปลี่ยนจาก self-rating (ให้ ★★★★★ แล้ว `d_max` ยังเป็นค่าเดิม)

**readiness (PM-03)**

- **AC-10 (PM-03)** Given หัวข้อที่ยังไม่มี attempt ได้ self-rating = 5 Then readiness เท่าเดิม (หัวข้อที่ไม่มี attempt นับ 0 · learning-model §5)
- **AC-11 (PM-03)** Given หัวข้อที่มี attempt แล้ว (`mastery = 0.6`) ได้ self-rating = 5 Then `topic_progress.mastery` ยัง 0.6 และ readiness เท่าเดิมจนกว่าจะมี attempt ที่นับ

**ความพร้อมที่ประเมินเอง (PM-08 · unit)**

- **AC-20 (PM-08)** Given 2 หัวข้อ `signal_r` 0.5 และ 0.5 · self-rating 5 และ 1 Then `self_readiness` = 0.5 × `mastery_by_star[5]` + 0.5 × `mastery_by_star[1]`
- **AC-21 (PM-08)** Given 2 หัวข้อ `signal_r` 0.75 และ 0.25 · self-rating 4 และไม่มี Then `self_readiness` = 0.75 × `mastery_by_star[4]` + 0.25 × `mastery_by_star[1]` (ไม่ได้ให้ = ★)
- **AC-22 (PM-08)** Given ไม่มีหัวข้อไหนมี self-rating Then `self_readiness = null` · Given มี self-rating แต่ `Σ r = 0` Then `0.0`
- **AC-23 (PM-08)** Given หัวข้อ importance 0 (ตัดออก) มี self-rating 5 Then ไม่นับทั้งตัวตั้งและตัวหาร (`readiness.exclude_zero_star` เหมือน readiness)
- **AC-24 (PM-08)** Given self-rating 5 ที่ไม่ pending แล้ว (ฝึกแล้ว `mastery_eff` ต่ำ) Then `self_readiness` ยังใช้ 5 · `readiness` ใช้ `mastery_eff` ตามเดิม

**API (PM-08 · integration · Supabase ในเครื่อง)**

- **AC-12 (PM-08)** Given หัวข้อที่ยังไม่มีแถว `topic_progress` When `PUT … {stars: 2}` Then `200` · แถวใหม่ `mastery = bkt.p_init`, `level = not_started`, `self_rating = 2`, `self_rated_at` ไม่ null, `self_checked_at` null · response `mastery_stars = 2`
- **AC-13 (PM-08)** Given แถวที่มีอยู่ (`mastery = 0.6`, `level = developing`, `attempts_n = 4`, `self_checked_at` ไม่ null) When `PUT … {stars: 4}` Then แก้แค่ `self_rating`, `self_rated_at` และ `self_checked_at = null` · `mastery`, `level`, `d_max`, `attempts_n` เท่าเดิม
- **AC-14 (PM-08)** When ให้ดาวซ้ำ 5 แล้ว 1 Then `self_rating = 1` และ `self_rated_at` ใหม่กว่าครั้งแรก
- **AC-15 (PM-08)** `stars` = 0, `max_stars + 1` (6), 2.5, `"3"`, ไม่มี field → `422 validation_error` · แถวไม่เปลี่ยน · `stars` = 1 และ 5 → `200` (ขอบ)
- **AC-16 (PM-08)** topic ไม่อยู่ใน prep, prep ไม่มี, หรือ prep ของคนอื่น → `404 not_found` · หัวข้อที่ตัดออก → `409 topic_excluded`
- **AC-17 (PM-08)** ไม่มี token (เมื่อ `AUTH_REQUIRED`) → `401` ตาม `api-auth.md`
- **AC-db (PM-08)** insert/update `self_rating` = 0 หรือ 6 ตรงที่ DB → check ล้ม · `self_rating` ไม่ null แต่ `self_rated_at` null → check ล้ม

**progress card (TM-15, TM-11)**

- **AC-18 (TM-15)** `progress_card.topics[]` และ `GET /progress` มี `mastery_stars` และ `importance` · **ไม่มี `stars`** · ระดับการ์ดมี `self_readiness` (null ได้) ข้าง `readiness` · ทุก field ต้องมีและไม่มี field อื่น (กฎเดิมของ api.md)
- **AC-19 (TM-15)** `importance` = `topics.importance` ของหัวข้อ (ค่าเดียวกับที่ `stars` เคยส่ง)
- **AC-demo (TM-15)** การ์ดของห้อง demo มี field ชุดเดียวกัน · `self_readiness = null`

**tenant (SA-06)**

- **AC-tenant (SA-06)** Given ผู้ใช้ A ให้ดาวหัวข้อ When ผู้ใช้ B (tenant อื่น) อ่าน `topic_progress` ตรงผ่าน PostgREST หรือ `PUT` ด้วย `topic_id` ของ A Then B ไม่เห็นแถวของ A และได้ `404` · แถวของ A ไม่เปลี่ยน

## 5. Data changes

| Table | Column / index / policy | เพิ่ม / แก้ |
|---|---|---|
| `topic_progress` | `self_rating smallint null check (self_rating between 1 and 5)` | เพิ่ม · migration `0012_topic_progress_self_rating.sql` · 5 = `self_rating.max_stars` · check อยู่ใน SQL แบบ `planner_decisions.mode` ของ `0011` (§10 ข้อ 11 · ตัดสินแล้ว) |
| `topic_progress` | `self_rated_at timestamptz null` | เพิ่ม · `0012` |
| `topic_progress` | `check ((self_rating is null) = (self_rated_at is null))` | เพิ่ม · `0012` |
| `topic_progress` | `self_checked_at timestamptz null` · เวลาที่ตอบโจทย์เช็คของดาวสูงถูกครบ · ให้ดาวใหม่ล้างเป็น null (§2.1) · ห้องติวเขียน (§2.6 · ใช้ตาม §10 ข้อ 2 ของ Jam) | เพิ่ม · `0012` (Junior ตัดสิน 2026-12-01) |
| `topic_progress` | policy `owner_rows` เดิม (tenant + `user_id = auth.uid()`) | ไม่แก้ · ใช้ test isolation |

ไม่มีตารางใหม่ · แถวเก่าได้ null ทุกคอลัมน์ใหม่ (ไม่มี self-rating) · Junior `db push` ขึ้น `anyang-dev` หลัง merge

## 6. API / SSE changes

| Endpoint / event | Request | Response |
|---|---|---|
| `PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating` (ใหม่) | `{stars: 1–5}` | `200 ProgressCardTopic` · `401` · `404 not_found` · `409 topic_excluded` · `422 validation_error` · `503 db_unavailable` |
| SSE `progress_card` (แก้) | — | เพิ่ม `self_readiness` · `topics[]`: ลบ `stars` · เพิ่ม `mastery_stars` (1–5), `importance` (0–3) · **breaking** |
| `GET /exam-preps/{id}/progress` (แก้) | — | รูปเดียวกับ event · **breaking** |

`apps/web/lib/api-schema.ts` generate ใหม่ (`pnpm gen:api`) · หน้าเว็บที่อ่าน `stars` ต้องแก้ใน PR ของ May ที่ deploy คู่กัน

## 7. AI calls

ไม่มี · (`open_session` ได้ facts ของการ์ดจาก code · ถ้า prompt พูดถึง "ดาว" ต้องตรวจคำว่ายังหมายถึงอะไร · §10 ข้อ 5)

## 8. Test plan

| Test | ระดับ | ครอบคลุม AC |
|---|---|---|
| `test_TM15_mastery_stars_from_mastery_eff_bands` (parametrize) | unit | AC-1, AC-1b |
| `test_TM15_mastery_stars_band_boundaries` (parametrize ทุกขอบ −ε, =, +ε) | unit | AC-boundary-band |
| `test_PM08_pending_self_rating_overrides_mastery` (parametrize) | unit | AC-2, AC-3, AC-4 |
| `test_TM15_star_bands_from_config` + `test_PM08_self_rating_config_invalid_fails_at_load` (ใน `test_settings.py`) | unit | AC-config |
| `test_PM08_self_rating_start_mastery_is_in_its_own_band` | unit | AC-consistent |
| `test_PM08_pending_boundary` (parametrize −1 ms, =, +1 ms) | unit | AC-boundary-pending |
| `test_PM08_pending_without_attempt_or_rating` | unit | AC-5 |
| `test_PM02_counted_attempt_starts_from_self_rating` 🔶 | unit | AC-6, AC-7, AC-9 |
| `test_PM02_uncounted_attempt_keeps_self_rating_pending` 🔶 | unit | AC-8 |
| `test_PM03_self_rating_does_not_raise_readiness` | unit | AC-10, AC-11 |
| `test_PM08_self_readiness_weighted_by_signal_r` (parametrize) | unit | AC-20, AC-21 |
| `test_PM08_self_readiness_null_and_zero_weight` | unit | AC-22, AC-23 |
| `test_PM08_self_readiness_keeps_rating_after_practice` | unit | AC-24 |
| `test_PM08_self_rating_creates_progress_row` | integration | AC-12 |
| `test_PM08_self_rating_keeps_mastery_and_clears_check` | integration | AC-13 |
| `test_PM08_latest_self_rating_wins` | integration | AC-14 |
| `test_PM08_self_rating_validation` (parametrize) | integration (API · fake DB ได้) | AC-15 |
| `test_PM08_self_rating_not_found_and_excluded` | integration | AC-16 |
| `test_PM08_self_rating_requires_token` | integration | AC-17 |
| `test_PM08_self_rating_db_checks` | integration (DB) | AC-db |
| `test_TM15_progress_card_has_mastery_stars_and_importance` | unit (schema) + integration | AC-18, AC-19 |
| `test_TM15_demo_card_uses_new_fields` | unit | AC-demo |
| `test_SA06_self_rating_isolated_between_tenants` | integration (RLS) | AC-tenant |

planner (§2.6) ไม่มี test ใน feature นี้ · Jam เพิ่ม AC ใน `planner.md` เมื่อ ok

## 9. Out of scope

- planner จัดลำดับตาม self-rating และโจทย์เช็คของดาวสูง (§2.6) · ร่างให้ Jam · ทำใน PR ของ Jam หรือ PR ต่อจากนี้เมื่อ Jam ok · feature นี้แค่เพิ่มคอลัมน์ `self_checked_at` และล้างค่าเมื่อให้ดาวใหม่
- หน้าเว็บ: การ์ด 5 ดาว `mastery_stars`, สีของ `importance`, ที่ให้ดาว, `self_readiness` คู่กับ `readiness` (May · ต้อง deploy คู่กัน)
- หน้า home (PM-04) แสดง `self_readiness` ด้วยไหม (May · ตาม flow หน้าจอ)
- ประวัติ self-rating ทุกครั้ง (เก็บแค่ค่าล่าสุด + เวลา) · การวิเคราะห์ self-assessment เทียบผลจริง (หลัง Alpha · ใช้ `self_rating`, `self_rated_at` กับ `attempts`)
- ลบ self-rating (ตั้งกลับเป็น "ไม่ได้ให้")
- เปลี่ยน `compute_importance`, `topics.importance` หรือหน้า S12 ที่ผู้ใช้แก้ความสำคัญ (SM-09 คงเดิม)

## 10. Open questions

**ตัดสินแล้ว** (Junior 2026-12-01 · Jam มอบให้):

- รอบ 1: ดาว = ความแม่น เริ่ม ★ · ให้เองได้ ตั้ง mastery เริ่มต้น ค่าล่าสุดชนะ · ดาวสูงที่ให้เองได้โจทย์เช็ค · เก็บค่า + เวลา · (decision 1) แสดง self-rating จนกว่าจะมี attempt หลังให้ดาว ไม่แตะเพดาน `d_max` · (decision 2) self-rating ไม่ดัน readiness จนกว่าจะฝึกจริง · (decision 4) ลบ `stars` ใช้ `mastery_stars` + `importance` · deploy คู่กับหน้าเว็บของ May
- รอบ 2: self-rating = "รู้สึกพร้อมแค่ไหนก่อนเข้าห้อง" · ความพร้อมที่ประเมินเองแยกจากความพร้อมจริง · planner ใช้ self-rating ที่ pending จัดลำดับ
- รอบ 3 (ทีม · advisor "1–5 · 1 อ่อน 5 แข็ง"): **5 ดาว** · self-rating 1–5 เริ่ม 1 · ดาวที่แสดงคิดจาก mastery 5 ช่วง ขอบใน config (แทน decision 3 เดิมที่ map 4 ระดับลง 3 ดาว) · `mastery_by_star` 5 ค่าจาก `p_init` ถึง `mastery_threshold` · โจทย์เช็คเริ่มที่ดาวที่ตั้งได้ (`self_rating_check_from_stars`) · `self_readiness` ใช้สเกล 5 ดาวเดียวกัน
- ข้อ 1 · self-rating ไม่เขียน `mastery` ทันที เป็นค่าเริ่มของ attempt ถัดไป (§2.2)
- ข้อ 3 · ให้ดาวหัวข้อที่ตัดออก → `409 topic_excluded`
- ข้อ 4 · ห้อง demo ใช้ field ใหม่เหมือนกัน (§2.5) · และเพิ่ม `self_checked_at` ใน `0012` (§5)
- ข้อ 11 · `mastery_stars` คิดจาก `mastery_eff` (ไม่ใช่ `mastery` ดิบ · ตรงกับ `level`) · check `self_rating between 1 and 5` อยู่ใน SQL แบบเดียวกับ check ของ `planner_decisions.mode` ใน `0011` (#183): ช่วงค่าเป็นโครงสร้าง ไม่ใช่ threshold · เปลี่ยน `self_rating.max_stars` ต้องมี migration ใหม่ · test ใน `test_settings.py` ยืนยันว่า config = 5 ตรงกับ check

**ยังเปิด:**

2. **🔶 Jam · ดาวสูงที่ให้เองแล้วตอบโจทย์เช็คถูก ทำอะไรต่อ** (§2.6 ข้อ 3) · ตามกฎเดิมระดับยังไม่ถึง `passed` (ต้องครอบคลุม skill ทุกตัวที่ออกสอบ + `d_max ≥ d_target` · TM-16) จึง (ก) ดาวที่แสดงหลังตอบถูกมาจาก `mastery_eff` ซึ่งเพดานตามความยากอาจกดไว้ (ทำถูกที่ระดับเป้า 1 ข้อ: ไม่มีเพดาน · ดาวจึงตามค่า BKT) และ (ข) planner ยังเลือกหัวข้อนี้มาสอนตามลำดับปกติ ซึ่งเท่ากับไม่ได้ "ข้าม" · ทางเลือก: (ก) ยอมตามกฎเดิม: เช็คแค่ช่วยให้ BKT เริ่มสูง · (ข) `self_checked_at` ไม่ null → planner ถือว่า "ผ่านจากการประเมินตัวเอง" ไปท้ายคิว (เหมือนหัวข้อผ่าน) จนถึงรอบทวน/Final · **ข้อเสนอ: (ข)** เพราะตรงกับเจตนา "ไม่ข้ามแต่เช็คสั้น" · คอลัมน์มีใน `0012` แล้ว (Junior) · กฎ planner เป็นของ Jam
5. **🔶 Jam · prompt ที่พูดถึง "ดาว"** (`open_session`, `session_summary` ได้ facts ของการ์ด) · ตรวจว่า prompt อ่าน `stars` เป็นความสำคัญหรือไม่ · ถ้าใช่ facts ต้องเปลี่ยนชื่อเป็น `importance` และถ้าจะให้ tutor พูดถึงความแม่นต้องส่ง `mastery_stars` (prompt version ใหม่ + eval) ใน PR เดียวกันหรือก่อน deploy
6. **🔶 Jam · ค่าใน config** (threshold เป็นการตัดสินของ Jam):
   - `mastery_by_star`: ★ = `bkt.p_init` (0.3) · ★★★★★ = `bkt.mastery_threshold` (0.95) · ค่ากลางแบ่งเท่ากัน 4 ช่วง (ช่วงละ (0.95 − 0.3) ÷ 4 = 0.1625): ★★ = 0.4625 · ★★★ = 0.625 · ★★★★ = 0.7875 · ป้าย [calc] → [C] หลัง Alpha เทียบ self-rating กับผลจริง
   - `star_band_edges`: กึ่งกลางระหว่างค่าเริ่มของดาวติดกัน = 0.38125, 0.54375, 0.70625, 0.86875 [calc] · ข้อดี: ให้ดาว s แล้วค่าเริ่มอยู่ในช่วงของดาว s พอดี (AC-consistent) · ผลข้างเคียง: เพดาน `bkt.weak_below` (0.5) อยู่ในช่วง ★★ จึงหัวข้อที่ทำแค่โจทย์ง่ายกว่าเป้า 2 ขั้นได้ไม่เกิน ★★ · เพดานขาด 1 ขั้น (0.725) อยู่ในช่วง ★★★★ · ★★★★★ ต้องทำถูกที่ระดับเป้าและ mastery ≥ 0.86875 (ยังไม่ใช่ `passed` · ข้อ 10)
   - `self_rating_check_from_stars: 4` [C] · `self_rating_check_problems: 1` [C]
7. **หัวข้อที่ไม่ได้ให้ดาวใน `self_readiness`** (§2.4)
   - **ปัญหา:** `self_readiness` = Σ(r × ค่าของดาวที่ให้) ÷ Σr ต้องรู้ว่าหัวข้อที่ผู้เรียน**ยังไม่ได้ให้ดาว**นับอย่างไร
   - **ข้อเสนอ (ก): นับเป็น ★** (ดาวเริ่มต้น · `mastery_by_star[1]` = 0.3) ทั้งตัวตั้งและตัวหาร · ตรงกับดาวที่แสดงบนการ์ด (หัวข้อที่ไม่ได้ให้ดาวก็แสดง ★) · ตัวเลขจึงตอบ "ถ้าเชื่อดาวที่เห็นบนการ์ด พร้อมแค่ไหน" · ทั้งค่าเป็น `null` เมื่อยังไม่ได้ให้ดาวเลยสักหัวข้อ (ไม่โชว์ตัวเลขที่มาจากค่าเริ่มต้นล้วน)
   - **ทางเลือก (ข): นับเฉพาะหัวข้อที่ให้ดาว** (ไม่อยู่ทั้งตัวตั้งและตัวหาร) · ตัวเลขตอบ "หัวข้อที่ประเมินแล้ว พร้อมแค่ไหน" · ข้อเสีย: ถ้าให้ดาวแค่หัวข้อที่มั่นใจ (เช่น ให้ ★★★★★ หัวข้อเดียวจาก 8) ได้ 95% ทั้งที่ยังไม่ได้ประเมินอีก 7 หัวข้อ จึงสูงเกินจริง และเทียบกับ readiness จริงที่นับทุกหัวข้อไม่ได้ตรง
   - **ทางเลือก (ค): นับเป็น 0** (เหมือน readiness จริงที่นับหัวข้อไม่มี attempt เป็น 0) · ต่ำกว่า (ก) เพราะ ★ ที่ให้เองมีค่า 0.3 แต่ไม่ได้ให้ = 0 · ผลคือ "ให้ ★ เอง" กับ "ไม่ได้ให้" ต่างกัน ทั้งที่การ์ดแสดง ★ เหมือนกัน
   - ตัวอย่าง 2 หัวข้อ r = 0.5 เท่ากัน ให้ ★★★★★ หัวข้อเดียว: (ก) 0.5 × 0.95 + 0.5 × 0.3 = **62.5%** · (ข) **95%** · (ค) 0.5 × 0.95 = **47.5%**
8. **🔶 Jam · ค่าของดาวใน `self_readiness`** · เสนอใช้ `mastery_by_star` (สเกล 5 ดาวเดียวกับ mastery ของความพร้อมจริง จึงเทียบกันได้ · ★ = 0.3 ไม่ใช่ 0) · ทางเลือก: สเกลเส้นตรง ★ = 0 … ★★★★★ = 1 (ช่วงละ 0.25 · อ่านง่ายกว่า แต่ไม่ตรงสเกลกับความพร้อมจริง) ซึ่งต้องเป็น key ใหม่ `self_rating.readiness_by_star`
9. **🔶 Jam · หัวข้อที่ไม่ได้ให้ดาวใน planner** อยู่ตรงไหนของลำดับ pending ★ → ★★★ · เสนอ: ถือเป็น ★ (ดาวเริ่มต้น) จึงอยู่กลุ่มเดียวกับ ★ ตาม `order_index`
10. **🔶 Jam · ★★★★★ กับ `passed`** · ดาวมาจาก `mastery_eff` อย่างเดียว ส่วน `passed` ต้องครบ skill ด้วย (TM-16) จึงมี ★★★★★ ที่ยังไม่ `passed` ได้ (และ `passed` ที่ mastery ลดลงหลังทวนผิดก็อาจไม่ใช่ ★★★★★) · ทางเลือก: (ก) ยอมให้ต่างกัน (การ์ดแสดงทั้งดาวและระดับ) · (ข) ★★★★★ เฉพาะเมื่อ `passed` (ไม่ `passed` สูงสุด ★★★★) · **ข้อเสนอ: (ข)** ให้ดาวเต็มมีความหมายเดียวกับ "ผ่าน"


## 11. Spec changes needed

| ไฟล์ | แก้อะไร | เจ้าของ · สถานะ |
|---|---|---|
| `specs/requirements/requirements.md` (แชร์) | **PM-08 ใหม่** "ผู้เรียนให้ดาวความแม่นของตัวเองรายหัวข้อ 1–5 ได้ (1 อ่อน · 5 แข็ง) · เป็นค่าเริ่มของ mastery · ระบบเก็บค่ากับเวลา และแสดงความพร้อมที่ประเมินเอง % คู่กับความพร้อมจากการฝึก" (Must · S12/S24) · **SM-03** "กำหนด importance เป็นดาว 1 ถึง 3" → "กำหนด importance 0–3 จากข้อสอบเก่าและ note · แสดงเป็นสี/ป้าย ไม่ใช่ดาว" (status `changed`) · **TM-15** "(หัวข้อ ดาว ระดับ ความพร้อม %)" → "ดาวความแม่น 1–5 ... ความพร้อม % และความพร้อมที่ประเมินเอง %" | Junior เสนอ · ประกาศกลุ่มก่อน merge |
| `specs/system/api.md` (แชร์) | endpoint ใหม่ §6 · `progress_card` เพิ่ม `self_readiness` · ตาราง `progress_card.topics[]`: ลบ `stars` เพิ่ม `mastery_stars` (1–5), `importance` · ปิด "รอตัดสินข้อ 4" ของ `stars` · error `topic_excluded` · version ใหม่ | Junior · ประกาศกลุ่ม |
| `specs/system/data-model.md` | แถว `0012` (`self_rating`, `self_rated_at`, `self_checked_at`) | Junior |
| `config/learning.yaml` (แชร์) 🔶 Jam | section ใหม่ `self_rating: {max_stars: 5, mastery_by_star: {1..5}, star_band_edges: [4 ค่า]}` + `planner.self_rating_check_from_stars: 4`, `planner.self_rating_check_problems: 1` พร้อมป้าย [calc]/[C] · version 1.9 · `levels` ไม่เปลี่ยน | ค่าเป็นของ Jam · รอ Jam ok |
| `apps/api/app/settings.py` | `SelfRatingConfig` + validator: ขอบเรียงจากน้อยไปมาก, จำนวนขอบ = `max_stars − 1`, `mastery_by_star` ครบ 1–`max_stars` และอยู่ใน [0, 1] (AC-config) | Junior (ใน feature นี้) |
| `specs/system/learning-model.md` 🔶 Jam | §1: self-rating เป็นค่าเริ่มของ BKT ของ attempt ถัดไป (§2.2) · §4: ดาวที่ผู้เรียนเห็น 1–5 = ช่วงของ `mastery_eff` หรือ self-rating ที่ pending (§2.3) · §5: readiness ไม่เปลี่ยน + สูตร `self_readiness` (§2.4) · ตารางที่มาของตัวเลขใหม่ · §2 ชื่อ "ดาวความสำคัญ" → "ความสำคัญ (แสดงเป็นสี)" | Jam review |
| `specs/features/planner/planner.md` 🔶 Jam | §2.1 `PlanTopic` เพิ่ม `self_rating_pending`, `self_checked` · §2.3 ลำดับ pending จากดาวน้อยไปมาก และโจทย์เช็คเมื่อ `≥ self_rating_check_from_stars` (§2.6 · ขึ้นกับ §10 ข้อ 2, 9) · `reason_code` ใหม่ `self_rating_check` | Jam review |
| `specs/features/planner/topic-progress-db.md` 🔶 Jam | §2.2: attempt ที่นับเริ่มจาก `mastery_by_star` เมื่อ pending (AC-6–9) · ห้องติวเขียน `self_checked_at` เมื่อตอบเช็คถูกครบ | Jam review |
| `specs/features/scope/scope-review.md` / หน้าเว็บ (May) | ดาวในหน้า S12 ยังเป็นความสำคัญที่ผู้ใช้แก้ได้ (SM-09) หรือเปลี่ยนเป็นสี · การ์ด 5 ดาว · May ตัดสินหน้าจอ | May |
