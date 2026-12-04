# บทคัดย่อ ไทย และอังกฤษ · ร่าง 1

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่าง 1 (30 พ.ย.):** เขียนหลังทุกบทย่อเสร็จ ตาม outline (ปัญหา → สิ่งที่สร้าง → ผลวัดหลัก → แผน · ไม่เกิน 1 หน้าต่อภาษา) · ตัวเลขทุกตัวมาจากบทที่ 4 · ไม่มีการอ้างอิงในบทคัดย่อ

---

## บทคัดย่อ

<!-- infotable -->
| | |
|---|---|
| หัวข้อปริญญานิพนธ์ | อ่านยัง? : ระบบห้องติวเตรียมสอบด้วยปัญญาประดิษฐ์ |
| หน่วยกิต | 3 |
| ผู้เขียน | 66070501051 นายเวสสภู สว่างวงษ์<br>66070501070 นางสาวจันทรัศม์ แสงเหลา<br>66070501080 นางสาวมนสิชา คนเที่ยง |
| อาจารย์ที่ปรึกษา | รศ.ดร.สุเทพ มาดารัศมี |
| หลักสูตร | วิศวกรรมศาสตรบัณฑิต |
| สาขาวิชา | วิศวกรรมคอมพิวเตอร์ |
| ภาควิชา | วิศวกรรมคอมพิวเตอร์ |
| คณะ | วิศวกรรมศาสตร์ |
| ปีการศึกษา | 2569 |

การเตรียมสอบมักน่าเบื่อและต้องทำตามลำพัง ผู้เรียนจึงผัดวัน หมดแรงจูงใจ และไม่รู้ว่าพร้อมสอบหรือยัง โครงงานนี้พัฒนา "อ่านยัง?" ห้องติวที่ผู้เรียนอัปโหลดชีทและข้อสอบเก่าแล้วเริ่มติวได้ทันทีกับ AI Tutor ซึ่งอธิบาย ให้กำลังใจ และปรับตามสิ่งที่ผู้เรียนอยากเรียน โดยมี AI Buddy เป็นเพื่อนร่วมเรียนที่เลือกเปิดได้ ระบบสกัดหัวข้อพร้อมดาวความสำคัญจากข้อสอบเก่า ให้ฝึกโจทย์ดัดแปลงจากข้อสอบเก่าจนทำโจทย์ที่ไม่เคยเห็นได้เอง ตรวจคำตอบที่พิมพ์หรือเขียนด้วยลายมือทีละบรรทัดและสอนทันทีเมื่อผิด และบอกหัวข้อที่ยังอ่อนและระดับความพร้อมสอบ Large Language Model (LLM) ทำหน้าที่เข้าใจผู้เรียน อธิบาย และสร้างโจทย์ ส่วนโปรแกรมดูแลสถานะของการติว บังคับกติกา ตรวจผลลัพธ์ของ LLM และคำนวณความก้าวหน้าด้วย Bayesian Knowledge Tracing โดยคำตอบคณิตศาสตร์ตรวจด้วย SymPy

ในภาคการศึกษาที่ 1 ระบบต้นแบบใช้งานได้ตั้งแต่สมัครสมาชิกจนจบการติว และ PoC แสดงว่าการอ่านลายมือ การตรวจคำตอบคณิตศาสตร์ การนำเข้าเอกสาร และการแยกข้อมูลผู้ใช้ทำได้จริง ภาคการศึกษาที่ 2 จะพิสูจน์การสร้างโจทย์ดัดแปลง AI Buddy และวิชาประเภทอื่นก่อน แล้วพัฒนาให้ครบและประเมินกับผู้เรียนทั้งด้านประสบการณ์และผลการเรียน

**คำสำคัญ:** ระบบติวด้วยปัญญาประดิษฐ์, เพื่อนร่วมเรียน AI, การสร้างโจทย์อัตโนมัติ, Large Language Model, การเตรียมสอบ

## Abstract

<!-- infotable -->
| | |
|---|---|
| Project Title | Anyang? (อ่านยัง?): AI-Powered Study Room for Exam Preparation |
| Credits | 3 |
| Members | 66070501051 Vessapoo Sawangwong<br>66070501070 Jantarat Saenglao<br>66070501080 Monsicha Kontieng |
| Project Advisor | Assoc. Prof. Suthep Madarasmi, Ph.D. |
| Program | Bachelor of Engineering |
| Field of Study | Computer Engineering |
| Department | Computer Engineering |
| Faculty | Engineering |
| Academic Year | 2026 |

Exam preparation is often tedious and lonely: students put off studying, lose motivation and are unsure whether they are ready. This project develops "Anyang?", a study room where a learner uploads notes and past exams and starts studying right away with an AI Tutor that explains, encourages and follows the learner's requests, with an optional AI Buddy. The system extracts exam topics and rates their importance from past exams, gives practice with variations of past exam questions until the learner solves unseen ones alone, checks typed or handwritten answers line by line, teaches after mistakes, and shows weak topics and readiness. The Large Language Model (LLM) understands the learner, explains and generates problems; application code manages state, enforces policies, validates LLM output and computes progress with Bayesian Knowledge Tracing, and SymPy checks math answers.

In the first semester, the prototype works from sign-up to the end of a session, and proofs of concept showed that handwriting reading, math checking, document processing and data isolation are feasible. Next semester, the team will first demonstrate question variation, the AI Buddy and other subjects, then complete the system and evaluate it with learners.

**Keywords:** AI tutoring, study companion, question generation, exam preparation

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

- รหัสนักศึกษาและชื่อภาษาอังกฤษของสมาชิก ✔ Jam ส่งให้ 1 ธ.ค. · ชื่อภาษาอังกฤษของอาจารย์ที่ปรึกษา ✔ Suthep Madarasmi, Ph.D. (Jam 1 ธ.ค.)
- ชื่อโครงงานภาษาอังกฤษ: proposal ใช้ "AI-Powered Study Room for Exam Preparation" · ใส่ "Anyang?" นำหน้าไว้ ❓ ให้ Jam ยืนยันว่าจะใช้ชื่อทับศัพท์นี้หรือไม่
