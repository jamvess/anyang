# 2.5 ผลิตภัณฑ์และระบบที่เกี่ยวข้อง · ร่าง 1

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- รูปแบบตามเล่ม MediTrack+ และ NAS Agent: เล่าผลิตภัณฑ์ทีละย่อหน้า แล้วปิดด้วยตารางเปรียบเทียบ ✓/× ที่คอลัมน์สุดท้ายเป็นอ่านยัง?
- เลือก 5 ผลิตภัณฑ์ที่ครอบคลุมแต่ละส่วนของงานเรา: ถามตอบจากเอกสารของตัวเอง (Gemini Notebook) · AI ติวแบบไม่บอกคำตอบ (Khanmigo, ChatGPT study mode) · ถ่ายรูปโจทย์คณิต (Photomath) · ทบทวนแบบเว้นระยะ (Anki)
- **ข้อมูลทุกข้อมาจากหน้าเว็บทางการที่เปิดอ่านเมื่อ 28 พ.ย. 2569** · ความสามารถที่หน้าเว็บไม่ได้กล่าวถึง ใส่ × และอธิบายไว้ใต้ตาราง ไม่เดาจากความรู้เดิม
- คอลัมน์อ่านยัง? บอกตรงๆ ว่าส่วนไหนยังอยู่ระหว่างพัฒนา และไม่อ้างว่าดีกว่าผลิตภัณฑ์อื่นในทุกด้าน
- ❓ ภาพหน้าจอผลิตภัณฑ์: เล่มไทยทั้งสองเล่มใส่ภาพละผลิตภัณฑ์ · ถ้าหน้าพอ May เป็นคนเก็บภาพ

---

## 2.5 ผลิตภัณฑ์และระบบที่เกี่ยวข้อง

### 2.5.1 Gemini Notebook (เดิมชื่อ NotebookLM)

Gemini Notebook เป็นเครื่องมือของ Google สำหรับศึกษาเอกสาร ผู้ใช้อัปโหลดแหล่งข้อมูลได้หลายรูปแบบ เช่น PDF เว็บไซต์ วิดีโอ YouTube และ Google Slides แล้วถามคำถามได้ โดยคำตอบอ้างอิงแหล่งข้อมูลที่อัปโหลดพร้อมระบุตำแหน่งที่มา ระบบสร้างสื่อช่วยเรียนจากเอกสาร เช่น สรุปเนื้อหา แผนผังความคิด flashcard และแบบทดสอบที่เลือกระดับความยากได้ [Google 2026a; Google 2026b] อย่างไรก็ตาม ระบบจำความคืบหน้าเฉพาะภายในชุด flashcard แต่ละชุด ไม่ได้ติดตามความเข้าใจรายหัวข้อของผู้เรียนข้ามช่วงเวลา และไม่ได้ตรวจคำตอบที่ผู้เรียนเขียนเอง

### 2.5.2 Khanmigo

Khanmigo เป็น AI ติวของ Khan Academy ที่ออกแบบให้ไม่บอกคำตอบ แต่ชวนให้ผู้เรียนคิดหาคำตอบเอง และให้ feedback กับโค้ดที่ผู้เรียนเขียน [Khan Academy 2026] การติวทำบนเนื้อหาของ Khan Academy เท่านั้น ผู้เรียนไม่สามารถใช้กับเอกสารของรายวิชาตัวเองได้ และบัญชีผู้เรียนแบบเสียค่าบริการ (4 ดอลลาร์สหรัฐต่อเดือน) เปิดให้เฉพาะผู้ที่อาศัยในสหรัฐอเมริกา

### 2.5.3 ChatGPT Study Mode

Study mode เป็นโหมดการเรียนของ ChatGPT ที่เปิดตัวเมื่อเดือนกรกฎาคม 2025 โหมดนี้ใช้คำถามชวนคิด คำใบ้ และคำถามให้ผู้เรียนทบทวนตนเอง แทนการให้คำตอบทันที และมีแบบทดสอบพร้อม feedback [OpenAI 2025] ผู้ใช้แนบเอกสาร สไลด์ และรูปภาพเข้าบทสนทนาเพื่อถามเกี่ยวกับเนื้อหาได้ [OpenAI 2026] OpenAI ระบุข้อจำกัดว่าพฤติกรรมนี้มาจาก system instruction จึงอาจไม่สม่ำเสมอระหว่างบทสนทนา ผู้ใช้ปิดโหมดนี้ได้ระหว่างการสนทนา และการติดตามความก้าวหน้าข้ามบทสนทนายังเป็นงานในอนาคต

### 2.5.4 Photomath

Photomath เป็นแอปพลิเคชันคณิตศาสตร์ที่ให้ผู้ใช้สแกนโจทย์ แล้วแสดงวิธีทำทีละขั้นตอน บางโจทย์มีหลายวิธีให้เลือก ครอบคลุมคณิตศาสตร์ตั้งแต่ระดับประถมถึงมหาวิทยาลัย [Photomath 2026] แอปพลิเคชันนี้แก้โจทย์ให้ผู้ใช้ แต่ไม่ได้ตรวจวิธีทำที่ผู้เรียนเขียนเอง ซึ่งงานของ Bastani และคณะ (หัวข้อ 2.3.1) ชี้ว่าการได้คำตอบทันทีอาจทำให้ผู้เรียนเรียนรู้น้อยลง

### 2.5.5 Anki

Anki เป็นโปรแกรม flashcard ที่ใช้หลักการฝึกดึงความรู้และการทบทวนแบบเว้นระยะ (หัวข้อ 2.1.1 และ 2.1.2) โดยจัดตารางทบทวนแต่ละการ์ดด้วยอัลกอริทึม SM-2 หรือ FSRS [Anki 2026] ผู้ใช้ต้องสร้างการ์ดเอง และ Anki ไม่มีการติวหรือการตรวจวิธีทำ

### 2.5.6 การเปรียบเทียบ

ตารางที่ 2.2 เปรียบเทียบความสามารถของผลิตภัณฑ์ข้างต้นกับระบบอ่านยัง?

ตารางที่ 2.2 การเปรียบเทียบความสามารถระหว่างผลิตภัณฑ์ที่เกี่ยวข้องกับระบบอ่านยัง?

| ความสามารถ | Gemini Notebook | Khanmigo | ChatGPT Study Mode | Photomath | Anki | อ่านยัง? |
|---|---|---|---|---|---|---|
| ใช้เอกสารของรายวิชาที่ผู้เรียนอัปโหลด | ✓ | × | ✓ | × | × | ✓ |
| สกัดขอบเขตการสอบและความสำคัญของหัวข้อจากข้อสอบเก่า | × | × | × | × | × | ✓ |
| ติวในบทสนทนาโดยให้ผู้เรียนลงมือทำเองก่อนเห็นคำตอบ | × | ✓ | ✓ | × | × | ✓ |
| ตรวจวิธีทำที่ผู้เรียนเขียนเองทีละบรรทัด รวมถึงลายมือ | × | × | × | × | × | ✓ (คณิตศาสตร์) |
| ติดตามความเข้าใจรายหัวข้อข้ามช่วงเวลา | × | × | × | × | ◐ (รายการ์ด) | ✓ |
| แสดงความพร้อมสอบเทียบกับวันสอบ | × | × | × | × | × | ✓ |
| ทบทวนแบบเว้นระยะ | × | × | × | × | ✓ | อยู่ระหว่างพัฒนา |
| เพื่อนร่วมเรียน AI ในบทสนทนาเดียวกัน | × | × | × | × | × | อยู่ระหว่างพัฒนา |

✓ มี · ◐ มีบางส่วน · × ไม่พบในหน้าเว็บทางการที่เปิดอ่านเมื่อ 28 พฤศจิกายน 2569
จากตารางที่ 2.2 ผลิตภัณฑ์แต่ละตัวทำได้ดีเฉพาะบางส่วนของการเตรียมสอบ Gemini Notebook ใช้เอกสารของผู้เรียนได้แต่ไม่ได้ติวและติดตามความเข้าใจ ChatGPT Study Mode ใช้เอกสารของผู้เรียนและติวแบบไม่บอกคำตอบได้ แต่ไม่ได้กำหนดขอบเขตการสอบจากข้อสอบเก่าและยังไม่ได้ติดตามความเข้าใจข้ามบทสนทนา Khanmigo ติวแบบไม่บอกคำตอบได้ แต่ใช้ได้เฉพาะเนื้อหาของ Khan Academy ส่วน Photomath และ Anki ทำหน้าที่เฉพาะด้าน ระบบอ่านยัง? รวมส่วนเหล่านี้ไว้ในห้องติวเดียว คือ ใช้เอกสารและข้อสอบเก่าของรายวิชากำหนดขอบเขต ติวโดยตรวจวิธีทำของผู้เรียน และติดตามความเข้าใจจนถึงวันสอบ ทั้งนี้ ผลิตภัณฑ์ข้างต้นเป็นผลิตภัณฑ์ที่มีผู้ใช้จริงจำนวนมาก ส่วนระบบอ่านยัง? ยังเป็นต้นแบบ และการตรวจคำตอบแบบแน่นอนด้วย SymPy ใช้ได้เฉพาะคำตอบที่เป็นนิพจน์ทางคณิตศาสตร์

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
