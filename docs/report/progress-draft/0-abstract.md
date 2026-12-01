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
| อาจารย์ที่ปรึกษา | ดร.สุเทพ มาดารัศมี |
| หลักสูตร | วิศวกรรมศาสตรบัณฑิต |
| สาขาวิชา | วิศวกรรมคอมพิวเตอร์ |
| ภาควิชา | วิศวกรรมคอมพิวเตอร์ |
| คณะ | วิศวกรรมศาสตร์ |
| ปีการศึกษา | 2569 |

นักศึกษาจำนวนมากเตรียมสอบด้วยการอ่านชีทซ้ำ ซึ่งได้ผลน้อยกว่าการฝึกทำโจทย์ ไม่รู้ว่าควรอ่านหัวข้อใดก่อน และเมื่อทำโจทย์ผิดก็ไม่มีผู้ชี้ว่าผิดที่ขั้นตอนใด โครงงานนี้พัฒนา "อ่านยัง?" ห้องติวเตรียมสอบที่ผู้เรียนอัปโหลดชีท สไลด์ และข้อสอบเก่า แล้วติวกับ AI Tutor ในห้องแชทเดียว ระบบสกัดหัวข้อที่ต้องสอบพร้อมดาวความสำคัญจากข้อสอบเก่าให้ผู้เรียนยืนยัน จากนั้น AI Tutor ให้โจทย์และตรวจคำตอบที่พิมพ์หรือเขียนด้วยลายมือทีละบรรทัด เมื่อตอบผิด ระบบชี้บรรทัดแรกที่ผิด แสดงวิธีทำ และให้โจทย์แบบเดียวกันจนผู้เรียนทำได้เอง หลักการออกแบบคือแยกการตัดสินใจออกจากการสร้างข้อความ การเลือกหัวข้อ ขั้นการสอน ความเข้าใจ และความพร้อมสอบ คำนวณด้วยโปรแกรมที่ให้ผลแน่นอนและทดสอบได้ โดยประเมินความเข้าใจด้วย Bayesian Knowledge Tracing และจำกัดค่าสูงสุดตามระดับความยากของโจทย์ที่ทำถูก คำตอบคณิตศาสตร์ตรวจด้วย SymPy ส่วน Large Language Model (LLM) ใช้อ่านเอกสารและลายมือ และเรียบเรียงคำอธิบาย

ในภาคการศึกษาที่ 1 ระบบต้นแบบใช้งานได้ตั้งแต่สมัครสมาชิกจนจบการติว requirement ระดับ Must ใช้งานได้ 36 จาก 74 ข้อ และการตรวจคำตอบคณิตศาสตร์ตรงกับเฉลยทั้ง 50 คำตอบในชุดข้อมูลทดสอบ ภาคการศึกษาที่ 2 จะเชื่อมการวางลำดับการเรียนเข้ากับห้องติว และทดสอบกับผู้เรียน 3 ระยะ

**คำสำคัญ:** ระบบติวด้วยปัญญาประดิษฐ์, Large Language Model, Bayesian Knowledge Tracing, การตรวจคำตอบอัตโนมัติ, การเตรียมสอบ

## Abstract

<!-- infotable -->
| | |
|---|---|
| Project Title | Anyang? (อ่านยัง?): AI-Powered Study Room for Exam Preparation |
| Credits | 3 |
| Members | 66070501051 Vessapoo Sawangwong<br>66070501070 Jantarat Saenglao<br>66070501080 Monsicha Kontieng |
| Project Advisor | Suthep Madarasmi, Ph.D. |
| Program | Bachelor of Engineering |
| Field of Study | Computer Engineering |
| Department | Computer Engineering |
| Faculty | Engineering |
| Academic Year | 2026 |

Many students prepare for exams by rereading notes, which works less well than practice testing, and no one shows them where their mistakes are. This project develops "Anyang?", a study room where a learner uploads notes and past exams, confirms the exam topics that the system extracts and rates, and studies with an AI Tutor in one chat. The tutor checks typed or handwritten answers line by line; for a wrong answer, it shows the first wrong line and the solution, then gives similar problems until the learner solves one alone. The design separates decisions from text generation: deterministic, testable code computes topic selection, teaching stages, mastery (Bayesian Knowledge Tracing, capped by the difficulty of the problems solved) and exam readiness, and SymPy checks math answers, while the Large Language Model (LLM) reads documents and handwriting and phrases explanations.

In the first semester, the prototype runs from sign-up to the end of a tutoring session, 36 of 74 Must requirements work, and math answer checking matched all 50 answers in the test set. Next semester, the team will connect learning-path planning to the tutoring room and test the system with learners in three phases.

**Keywords:** AI tutoring, Large Language Model, Bayesian Knowledge Tracing, automated answer checking, exam preparation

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
