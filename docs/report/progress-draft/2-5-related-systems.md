# 2.5 ผลิตภัณฑ์และระบบที่เกี่ยวข้อง · ร่าง 1

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `cd4f96b` · หัวข้อย่อยรวมกัน (2.1.3 ติวตัวต่อตัว + ตัวละครช่วยสอน · 2.2.2 mastery + ความพร้อม · 2.2.3 learning path · 2.3.4 ลายมือ + CAS) · ตัดภาพหน้าจอผลิตภัณฑ์ 2.3–2.7 · ตารางที่มาด้านล่างเขียนสำหรับฉบับเต็ม

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- รูปแบบตามเล่ม MediTrack+ และ NAS Agent: เล่าผลิตภัณฑ์ทีละย่อหน้า แล้วปิดด้วยตารางเปรียบเทียบ ✓/× ที่คอลัมน์สุดท้ายเป็นอ่านยัง?
- เลือก 5 ผลิตภัณฑ์ที่ครอบคลุมแต่ละส่วนของงานเรา: ถามตอบจากเอกสารของตัวเอง (Gemini Notebook) · AI ติวแบบไม่บอกคำตอบ (Khanmigo, ChatGPT study mode) · ถ่ายรูปโจทย์คณิต (Photomath) · ทบทวนแบบเว้นระยะ (Anki)
- **ข้อมูลทุกข้อมาจากหน้าเว็บทางการที่เปิดอ่านเมื่อ 28 พ.ย. 2569** · ความสามารถที่หน้าเว็บไม่ได้กล่าวถึง ใส่ × และอธิบายไว้ใต้ตาราง ไม่เดาจากความรู้เดิม
- คอลัมน์อ่านยัง? บอกตรงๆ ว่าส่วนไหนยังอยู่ระหว่างพัฒนา และไม่อ้างว่าดีกว่าผลิตภัณฑ์อื่นในทุกด้าน
- ❓ ภาพหน้าจอผลิตภัณฑ์: เล่มไทยทั้งสองเล่มใส่ภาพละผลิตภัณฑ์ · ถ้าหน้าพอ May เป็นคนเก็บภาพ

---

## 2.4 ผลิตภัณฑ์และระบบที่เกี่ยวข้อง

Gemini Notebook (เดิมชื่อ NotebookLM) ตอบคำถามจากเอกสารพร้อมอ้างอิงตำแหน่ง และสร้าง flashcard และแบบทดสอบได้ [Google 2026a; Google 2026b] Khanmigo ติวโดยชวนให้ผู้เรียนคิดเองแต่ใช้ได้เฉพาะเนื้อหาของ Khan Academy [Khan Academy 2026] ChatGPT Study Mode ใช้คำถามชวนคิดและแนบเอกสารได้ แต่พฤติกรรมกำหนดด้วยคำสั่งระบบ (system instruction) จึงอาจไม่สม่ำเสมอ [OpenAI 2025; OpenAI 2026] Photomath สแกนโจทย์แล้วแสดงวิธีทำ แต่ไม่ตรวจวิธีทำของผู้เรียน [Photomath 2026] และ Anki จัดรอบทบทวน flashcard ด้วย SM-2 หรือ FSRS แต่ผู้ใช้ต้องสร้างการ์ดเอง [Anki 2026] ตารางที่ 2.2 เปรียบเทียบความสามารถของระบบเหล่านี้ ซึ่งแต่ละระบบทำได้เฉพาะบางส่วนของการเตรียมสอบ

ตารางที่ 2.2 การเปรียบเทียบความสามารถกับระบบอ่านยัง?

| ความสามารถ | Gemini Notebook | Khanmigo | ChatGPT Study Mode | Photomath | Anki | อ่านยัง? |
|---|---|---|---|---|---|---|
| ใช้เอกสารของรายวิชาที่ผู้เรียนอัปโหลด | ✓ | × | ✓ | × | × | ✓ |
| สกัดขอบเขตและความสำคัญของหัวข้อจากข้อสอบเก่า | × | × | × | × | × | ✓ |
| ให้ผู้เรียนลงมือทำเองก่อนเห็นคำตอบ | × | ✓ | ✓ | × | × | ✓ |
| ตรวจวิธีทำของผู้เรียนทีละบรรทัด รวมถึงลายมือ | × | × | × | × | × | ✓ (คณิตศาสตร์) |
| ติดตามความเข้าใจรายหัวข้อข้ามช่วงเวลา | × | × | × | × | ◐ | ✓ |
| แสดงความพร้อมสอบเทียบกับวันสอบ | × | × | × | × | × | ✓ |
| ทบทวนแบบเว้นระยะ | × | × | × | × | ✓ | ○ |
| เพื่อนร่วมเรียน AI ในบทสนทนาเดียวกัน | × | × | × | × | × | ○ |

✓ มี (สำหรับอ่านยัง? คือใช้งานได้ในระบบต้นแบบ), ○ อยู่ในแผนภาคการศึกษาที่ 2, ◐ มีบางส่วน, × ไม่พบในหน้าเว็บทางการ (อ่านเมื่อ 28 พฤศจิกายน 2569)

---

## อ้างอิงที่ใช้ในหัวข้อนี้

| key | อ้างอิง | สิ่งที่ยืนยันแล้ว (28 พ.ย. 2569) |
|---|---|---|
| Google 2026a | Google. Learn about Gemini Notebook. *Gemini Notebook Help*. https://support.google.com/gemininotebook/answer/16164461 | ✔ "upload PDFs, websites, YouTube videos, audio files, Google Docs, or Google Slides" · "grounded information … with clear in-line citations" · study guides, mind maps, audio overviews · ใช้ได้ในประเทศไทย · notebooklm.google redirect ไป notebook.google |
| Google 2026b | Google. Generate flashcards or quizzes in Gemini Notebook. *Gemini Notebook Help*. https://support.google.com/gemininotebook/answer/16958963 | ✔ ระดับ easy/medium/hard · ปุ่ม Explain และ Hint · "will remember your progress" ภายในชุด flashcard · ไม่พบการติดตามความเข้าใจระยะยาวหรือการตรวจลายมือ |
| Khan Academy 2026 | Khan Academy. Khanmigo for learners. https://www.khanmigo.ai/learners | ✔ "never gives you the answer" · "tutoring on every exercise, video, and article on Khan Academy" · $4/เดือน · "live in the United States" · feedback กับโค้ด JS, HTML, Python, SQL · ไม่พบการอัปโหลดเอกสารหรือรูป · ⚠ หน้า support.khanacademy.org เปิดไม่ได้ (403) · ไม่ได้ยืนยันระบบ mastery ของ Khan Academy จึงใส่ × ตามหลัก "ไม่พบในหน้าที่อ่าน" |
| OpenAI 2025 | OpenAI. (2025, July 29). Introducing study mode in ChatGPT. https://openai.com/index/chatgpt-study-mode/ | ✔ "Socratic questioning, hints, and self-reflection prompts … instead of providing answers outright" · "custom system instructions" → "inconsistent behavior and mistakes across conversations" · "toggle study mode on and off" · "progress tracking across conversations" อยู่ในงานอนาคต · ⚠ หน้าไม่ได้กล่าวถึงการอัปโหลดไฟล์ · หน้า help center 404 |
| OpenAI 2026 | OpenAI. Uploading files and audio to ChatGPT. *OpenAI Help Center*. https://help.openai.com/en/articles/8555545-file-uploads-faq | ✔ "work with documents, spreadsheets, presentations, images, and audio files you attach to a conversation" · PDF, DOCX, PPTX · Free plan อัปโหลดได้ 3 ไฟล์ต่อวัน · ไม่ได้กล่าวถึง study mode โดยตรง (Jam 28 พ.ย.: ใส่ ✓ เพราะ study mode อยู่ใน ChatGPT) |
| Photomath 2026 | Photomath. https://photomath.com/ | ✔ scan → step-by-step · "multiple methods" · elementary through college · ไม่พบการตรวจวิธีทำของผู้เรียน · ⚠ หน้าไม่ได้ระบุเจ้าของบริษัท จึงไม่เขียน |
| Anki 2026 | Anki manual: Background. https://docs.ankiweb.net/manual/background · https://apps.ankiweb.net/ | ✔ "active recall testing and spaced repetition" · SM-2 และ FSRS · ไม่พบ AI หรือการตรวจคำตอบ |

## ภาพหน้าจอ (Jam 28 พ.ย.: ใส่ · หาไม่ได้ใส่ placeholder)

ตอนรวมเล่มวางรูปไว้ท้ายย่อหน้าของแต่ละผลิตภัณฑ์ พร้อมบรรทัด "ที่มา: URL" แบบเล่ม NAS Agent · ตอนนี้ทุกรูปเป็น placeholder เพราะต้องเปิด browser จับภาพเอง

| รูป | ผลิตภัณฑ์ | หน้าที่จะจับภาพ | สถานะ |
|---|---|---|---|
| 2.3 | Gemini Notebook | หน้าถามตอบที่มี citation หรือหน้าแบบทดสอบ · https://notebook.google/ | ❓ placeholder |
| 2.4 | Khanmigo | ภาพจากหน้า https://www.khanmigo.ai/learners | ❓ placeholder |
| 2.5 | ChatGPT Study Mode | ภาพจากหน้าประกาศ https://openai.com/index/chatgpt-study-mode/ | ❓ placeholder |
| 2.6 | Photomath | ภาพจาก https://photomath.com/ | ❓ placeholder |
| 2.7 | Anki | ภาพจาก https://apps.ankiweb.net/ | ❓ placeholder |

## คำถามสำหรับร่างนี้

ไม่มี

## ความเห็นของ May (1 ธ.ค. · ให้ Jam แก้ เพราะเป็นไฟล์ที่ Jam เขียน)

1. **Khanmigo · "ติดตามความเข้าใจรายหัวข้อข้ามช่วงเวลา" ×** · Khan Academy มีระบบ mastery ที่คนรู้จักทั่วไป กรรมการอาจทักว่าไม่ยุติธรรม · เสนอ ◐ + หมายเหตุใต้ตาราง "ติดตามบนบทเรียนของ Khan Academy ไม่ใช่เอกสารของผู้เรียน" (ถ้าหาหน้าทางการยืนยันไม่ได้ ใส่หมายเหตุว่ายังไม่ได้ยืนยัน)
2. **Gemini Notebook · ช่องเดียวกัน ×** · อ้างอิง Google 2026b บอกว่าจำความคืบหน้าภายในชุด flashcard · Anki ได้ ◐ (รายการ์ด) · เสนอ ◐ (ภายในชุด) ให้ใช้เกณฑ์เดียวกัน
3. **แถว "ใบ้ก่อนบอกคำตอบ" และ "ตรวจวิธีทำทีละบรรทัด" ของอ่านยัง?** · คงไว้ เพราะเล่มรายงานสถานะตอนนี้ · advisor 25 พ.ย. แนะนำว่าตอบถูกให้ไปต่อเลย ไม่ต้องขอวิธีทำ (goal 1) ถ้าทีมเปลี่ยน ต้องแก้แถวนี้ในเล่มเทอมหน้า
4. **ภาพหน้าจอ 2.3–2.7** · เล่มเกินงบ 1.5 หน้า · เสนอตัดทั้งชุด · Jam ตัดสิน
