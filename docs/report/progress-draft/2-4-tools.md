# 2.4 เครื่องมือและเทคโนโลยีที่ใช้พัฒนา · ร่าง 1

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `cd4f96b` · หัวข้อย่อยรวมกัน (2.1.3 ติวตัวต่อตัว + ตัวละครช่วยสอน · 2.2.2 mastery + ความพร้อม · 2.2.3 learning path · 2.3.4 ลายมือ + CAS) · ตัดภาพหน้าจอผลิตภัณฑ์ 2.3–2.7 · ตารางที่มาด้านล่างเขียนสำหรับฉบับเต็ม

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- ตัวอย่างใส่หัวข้อเครื่องมือในบทที่ 2 · rubric มีเกณฑ์ Tool Selection → บอก**ทางเลือกที่พิจารณาและเหตุผลที่เลือก** ไม่ใช่แค่รายชื่อ
- เครื่องมือ AI เลือกจาก**ผลการวัดจริง** (PoC) ไม่ได้เลือกตามความนิยม → จุดแข็งของเรา
- ทางเลือกที่ไม่เคยพิจารณาจริง ไม่เขียน (ช่อง "—" หรือ ❓ ให้เจ้าของส่วนเติม)
- บอกตรงๆ ว่าใช้ Claude Code ช่วยเขียนโค้ด (Teamwork & Ethics)
- รายละเอียดสถาปัตยกรรมอยู่ใน 3.2 · ที่นี่บอกแค่ว่าใช้อะไรและทำไม

---
## 2.4 เครื่องมือและเทคโนโลยีที่ใช้พัฒนา

ทีมเลือกเครื่องมือจากความเหมาะกับงาน ความคุ้นเคยของทีม และค่าใช้จ่ายในช่วงพัฒนา ส่วน model ของ AI เลือกจากผลการวัดด้วย PoC (หัวข้อ 4.4) ดังตารางที่ 2.1

ตารางที่ 2.1 เครื่องมือและเทคโนโลยีที่ใช้พัฒนา

| ส่วน | เครื่องมือที่ใช้ | ทางเลือกที่พิจารณา | เหตุผลที่เลือก |
|---|---|---|---|
| Frontend | Next.js, TypeScript, KaTeX | — | ทีมคุ้นเคย deploy บน Vercel ได้ง่าย และแสดงสมการได้เร็ว |
| Backend | FastAPI (Python), Pydantic | — | ใช้ SymPy ได้โดยตรง และ Pydantic ตรวจ structured output ของ LLM ได้ [Google 2025] |
| Streaming | Server-Sent Events | WebSocket | แชทส่งข้อมูลทิศทางเดียวจาก server จึงเพียงพอ และใช้บน Cloud Run ได้ง่ายกว่า |
| ฐานข้อมูล | Supabase (PostgreSQL, pgvector, Auth, Storage) | — | รวมฐานข้อมูล การค้นด้วย vector การยืนยันตัวตน และการเก็บไฟล์ และแยกข้อมูลด้วย Row-Level Security |
| Hosting | Vercel และ Google Cloud Run | — | Cloud Run ลด instance ถึงศูนย์ได้ และอยู่ใกล้ Vertex AI |
| LLM | Gemini 3.5 Flash ผ่าน Vertex AI | Gemini ผ่าน AI Studio · Claude | ผ่านเกณฑ์ของ PoC และไม่ติดโควตา 20 คำขอต่อวันของ free tier |
| การอ่านลายมือ | Gemini 3.5 Flash-Lite | Claude · Mathpix | อ่านถูกร้อยละ 95.2 ของบรรทัด (P1) |
| Embedding | Gemini Embedding 768 มิติ | 3072 มิติ · BGE-M3 | ค้นหน้าที่ตอบคำถามได้ 19 จาก 20 ข้อ ดีกว่าทางเลือกอื่น (P3) |
| ตรวจคำตอบคณิตศาสตร์ | SymPy | ให้ LLM ตัดสินเอง | ตัดสินความเท่ากันได้แน่นอน (หัวข้อ 2.3.4) |
| Retrieval และการควบคุม AI | เขียนเอง | LangChain, LlamaIndex | โมดูลเล็ก ทดสอบง่าย และควบคุม prompt ได้ทั้งหมด |
| CI/CD | GitHub Actions, Google Cloud Build | — | test ทุก pull request และ deploy อัตโนมัติ |
| ผู้ช่วยเขียนโค้ด | Claude Code | — | เขียนโค้ดตาม spec และ test ที่สมาชิกตรวจแล้ว (หัวข้อ 4.1) |

---

## ที่มา

| ข้อความ | ที่มา | |
|---|---|---|
| stack และเหตุผลสั้นๆ | `specs/system/architecture.md` "Tech stack (ตกลงแล้ว)" | ✔ |
| SSE แทน WebSocket · ไม่ใช้ LangChain / LlamaIndex | `CLAUDE.md` rule 7, 9 · `architecture.md` | ✔ |
| free tier 20 request/วัน → Vertex | `specs/poc/reports/P2.md` บรรทัด 54 · fact sheet I | ✔ |
| thinking low vs minimal: 3.87 s, 6.51 บาท vs 1.20 s, 1.73 บาท | `P4-lite.md` (ในเครื่อง · สมมติ 45 ข้อความต่อ session) | ⚠ ยังไม่วัดบน staging |
| P1 flash-lite 95.2% · ไม่ได้ทดสอบ Claude/Mathpix เพราะงบ | `P1.md` บรรทัด 18, 24, 38 | ✔ |
| P3b 768 = 19/20 · 3072 = 18/20 · bge-m3 = 9/20 | `P3.md` บรรทัด 44–48 | ✔ |
| Claude Code ช่วยเขียน · สมาชิก review test ก่อน implement · self-review ก่อน merge | `CLAUDE.md` "How we work" · `roles.md` Dev tools | ✔ |

## อ้างอิงที่ใช้ในหัวข้อนี้

| key | อ้างอิง | สิ่งที่ยืนยันแล้ว |
|---|---|---|
| Google 2025 | Google. (2025). Structured output. *Gemini API documentation*. https://aistudio.google.com/docs/structured-output | ✔ 28 พ.ย. "generate responses that adhere to a provided JSON Schema" · ❓ วันที่เข้าถึงใส่ตอนรวมเล่ม |

## คำถามสำหรับร่างนี้

1. **ช่องทางเลือกที่ไม่เคยเทียบจริง:** ใส่ "—" (Jam 28 พ.ย.: เล่มไทยไม่มีคอลัมน์นี้เลย ไม่ต้องรอ May และ Junior)
2. **ผู้ช่วยเขียนโค้ด:** ใส่ Claude Code (Jam 28 พ.ย.) · → 4.1 ต้องมีย่อหน้าอธิบายการตรวจ test และผลงานก่อน merge (บันทึกใน `5-1-remaining.md` แล้ว)
