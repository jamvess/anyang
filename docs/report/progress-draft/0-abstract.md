# บทคัดย่อ ไทย และอังกฤษ · ร่าง 1

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่าง 1 (30 พ.ย.):** เขียนหลังทุกบทย่อเสร็จ ตาม outline (ปัญหา → สิ่งที่สร้าง → ผลวัดหลัก → แผน · ไม่เกิน 1 หน้าต่อภาษา) · ตัวเลขทุกตัวมาจากบทที่ 4 · ไม่มีการอ้างอิงในบทคัดย่อ

---
## บทคัดย่อ

**หัวข้อโครงงาน:** อ่านยัง? : ระบบห้องติวเตรียมสอบด้วยปัญญาประดิษฐ์

**นักศึกษา:** นายเวสสภู สว่างวงษ์ ____ · นางสาวจันทรัศม์ แสงเหลา ____ · นางสาวมนสิชา คนเที่ยง ____

**อาจารย์ที่ปรึกษา:** ดร.สุเทพ มาดารัศมี **ปีการศึกษา:** 2569

**หลักสูตร:** วิศวกรรมศาสตรบัณฑิต สาขาวิชาวิศวกรรมคอมพิวเตอร์ คณะวิศวกรรมศาสตร์

นักศึกษาจำนวนมากเตรียมสอบด้วยการอ่านชีทซ้ำ ซึ่งได้ผลน้อยกว่าการฝึกทำโจทย์ ไม่รู้ว่าควรอ่านหัวข้อใดก่อน และเมื่อทำโจทย์ผิดก็ไม่มีใครชี้ว่าผิดที่ขั้นใด โครงงานนี้พัฒนา "อ่านยัง?" ห้องติวเตรียมสอบที่ผู้เรียนอัปโหลดชีท สไลด์ และข้อสอบเก่า แล้วติวกับ AI Tutor ในห้องแชทเดียว ระบบสกัดหัวข้อที่ต้องสอบ ให้ดาวความสำคัญจากข้อสอบเก่า และให้ผู้เรียนยืนยันขอบเขต จากนั้น AI Tutor เลือกหัวข้อ ให้โจทย์ ตรวจคำตอบที่พิมพ์หรือเขียนด้วยลายมือทีละบรรทัด และเมื่อตอบผิดจะชี้บรรทัดแรกที่ผิด แสดงวิธีทำ แล้วให้โจทย์แบบเดียวกันจนผู้เรียนทำได้เอง

หลักการออกแบบคือโปรแกรมเป็นผู้ตัดสินใจ ส่วน Large Language Model (LLM) ทำหน้าที่พูด การเลือกหัวข้อ ขั้นการสอน ดาวความสำคัญ ความเข้าใจ และความพร้อมสอบคำนวณด้วยโปรแกรมที่ทดสอบได้ ความเข้าใจประเมินด้วย Bayesian Knowledge Tracing ร่วมกับเพดานตามความยากของโจทย์ และความถูกต้องของคำตอบคณิตศาสตร์ตัดสินด้วย SymPy

ในภาคการศึกษาที่ 1 ระบบต้นแบบใช้งานได้ตั้งแต่สมัครสมาชิกจนจบการติว requirement ระดับ Must ใช้งานได้ 36 จาก 74 ข้อ ผลการวัดด้วยชุดข้อมูลของรายวิชา MTH10101 พบว่าการอ่านลายมือถูกร้อยละ 95.2 ของ 125 บรรทัด การตรวจคำตอบตรงกับเฉลยทั้ง 50 คำตอบ และหัวข้อ 3 ดาวตรงกับเฉลยร้อยละ 83 แต่การสกัดหัวข้อตรงเพียงร้อยละ 74 ซึ่งต่ำกว่าเกณฑ์ ระบบจึงให้ผู้เรียนยืนยันขอบเขตทุกครั้ง ในภาคการศึกษาที่ 2 คณะผู้จัดทำจะเชื่อมต่อ planner และ stage machine เข้ากับห้องติว และทดสอบกับผู้เรียน 3 ระยะ เพื่อวัด normalized gain และเทียบความพร้อมสอบกับคะแนนสอบจริง

**คำสำคัญ:** ระบบติวด้วยปัญญาประดิษฐ์ / Large Language Model / Bayesian Knowledge Tracing / การตรวจคำตอบอัตโนมัติ / การเตรียมสอบ

## Abstract

**Project Title:** Anyang? (อ่านยัง?): AI-Powered Study Room for Exam Preparation

**Students:** Mr. Vessapoo Sawangwong ____ · Miss ____ ____ · Miss ____ ____

**Advisor:** Dr. ____ ❓ **Academic Year:** 2026

**Program:** Bachelor of Engineering in Computer Engineering, Faculty of Engineering

Many students prepare for exams by rereading lecture notes, which is less effective than practice testing, and when they get a problem wrong, no one shows them where the mistake is. This project develops "Anyang?", a study room in which a learner uploads lecture notes and past exams, then studies with an AI Tutor in a single chat. The system extracts the exam topics, rates their importance from past exams, and asks the learner to confirm the scope. The AI Tutor selects topics, gives problems, and checks typed or handwritten answers line by line. When an answer is wrong, it points to the first wrong line, shows the solution, and gives a problem of the same kind until the learner can solve it alone.

The design principle is that code decides and the Large Language Model (LLM) speaks. Topic selection, teaching stages, mastery and exam readiness are computed by testable code, mastery uses Bayesian Knowledge Tracing capped by problem difficulty, and mathematical answers are judged by SymPy.

In the first semester, the prototype works from sign-up to the end of a session, and 36 of the 74 Must requirements work. On test sets from the course MTH10101, handwriting reading was correct on 95.2% of 125 lines, answer checking matched the key on all 50 answers, and 83% of the three-star topics matched, while topic extraction matched only 74%, so the learner always confirms the scope. In the second semester, the team will connect the planner and the stage machine and test the system with learners in three phases.

**Keywords:** AI tutoring / Large Language Model / Bayesian Knowledge Tracing / automated answer checking / exam preparation

---

## ที่มา (ตรวจ 30 พ.ย.)

| ข้อความ | ที่มา |
|---|---|
| ปัญหา 3 ข้อ | 1.1.1 ปัญหาข้อ 1–3 |
| ระบบและหลักการ | 1.3, 3.2, 3.5–3.8 |
| Must 36/74 | 4.2 ตาราง 4.3 |
| ลายมือ 95.2% · 125 บรรทัด · ตรวจคำตอบ 50/50 · 3 ดาว 83% · หัวข้อ 74% | 4.4 ตาราง 4.5 (P1, P2, P3) |
| แผน | 5.1 งาน 6.1 · 5.2 |
| ชื่อและอาจารย์ | `progress-facts.md` A |

## คำถามสำหรับร่างนี้

- ชื่อภาษาอังกฤษของสมาชิกและอาจารย์ และรหัสนักศึกษา ❓ ยังไม่มีในไฟล์ใด ใส่ ____ ไว้
- ชื่อโครงงานภาษาอังกฤษ: proposal ใช้ "AI-Powered Study Room for Exam Preparation" · ใส่ "Anyang?" นำหน้าไว้ ❓ ให้ Jam ยืนยันว่าจะใช้ชื่อทับศัพท์นี้หรือไม่
