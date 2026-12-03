# 2.2 การติดตามความรู้และการวางลำดับการเรียนรู้ · ร่าง 2

**ร่างย่อรอบ 2 (30 พ.ย.):** ย่อให้เล่ม Word จริง (TH Sarabun New 16 pt) ไม่เกิน 50 หน้านับรวมทุกส่วน · ฉบับก่อนย่อรอบนี้อยู่ใน git commit `cacc503`

**ร่างย่อ (30 พ.ย. · งบ 50 หน้านับรวมทุกส่วน):** เนื้อหาในเล่มย่อแล้ว · ฉบับเต็มก่อนย่ออยู่ใน git commit `cd4f96b` · หัวข้อย่อยรวมกัน (2.1.3 ติวตัวต่อตัว + ตัวละครช่วยสอน · 2.2.2 mastery + ความพร้อม · 2.2.3 learning path · 2.3.4 ลายมือ + CAS) · ตัดภาพหน้าจอผลิตภัณฑ์ 2.3–2.7 · ตารางที่มาด้านล่างเขียนสำหรับฉบับเต็ม

## อยากเล่าอะไร (ก่อนอ่านร่าง)

- หัวข้อนี้เป็นฐานทฤษฎีของการติดตามความก้าวหน้าและการวางลำดับการเรียน ซึ่งกรรมการถามถึงความน่าเชื่อถือ (คอมเมนต์ข้อ 1) · จึงเป็นหัวข้อเดียวในบทที่ 2 ที่ใช้งานวิจัยหนาแน่น
- เล่า 4 เรื่อง: ระบบรู้ได้อย่างไรว่าผู้เรียนเข้าใจแค่ไหน (BKT) · เมื่อไรนับว่าผ่าน (mastery learning) · บอกผู้เรียนว่าพร้อมแค่ไหน (readiness) · เรียนอะไรก่อนหลัง (learning path)
- **บอกตรงๆ ว่า BKT ไม่ใช่ model ที่แม่นที่สุด** (Gervet 2020) · เหตุผลที่ยังเลือกอยู่ในตาราง 2.6
- **ร่าง 2 (Jam 28 พ.ย.):** เปิดแต่ละหัวข้อด้วย "X คือ …" · ตัด Khajah, Pelánek ×2, Bull, Falmagne, Doroudi (เหลือ 6 งาน) · ข้อจำกัดเรื่องความยากของโจทย์เขียนจากสมการเอง ไม่ต้องอ้าง
- **รูปที่ต้องวาด:** รูปที่ 2.1 แผนภาพ BKT สองสถานะพร้อม p(T), p(G), p(S)

---

## 2.2 ข้อจำกัดของ LLM ที่มีผลต่อการออกแบบ

LLM เหมาะกับการเข้าใจข้อความ การอธิบาย และการสร้างเนื้อหา แต่มีข้อจำกัด 4 ข้อที่ระบบต้องรับมือ

- **สร้างเนื้อหาที่ฟังดูถูกแต่ผิด (hallucination) [Ji 2023]:** รวมถึงคำนวณหรือตรวจคณิตศาสตร์ผิด เพราะสร้างคำตอบจากรูปแบบของข้อความ ไม่ได้คำนวณตามกฎ ระบบจึงตรวจเฉลยและคำตอบที่แปลงเป็นนิพจน์ได้ด้วย SymPy [Meurer 2017]
- **ให้คำตอบเร็วเกินไป:** จากการทดลองกับนักเรียนเกือบ 1,000 คน กลุ่มที่เคยฝึกกับ GPT-4 แบบตอบให้ทันทีได้คะแนนต่ำกว่ากลุ่มที่ไม่เคยใช้ AI ร้อยละ 17 เมื่อสอบโดยไม่มี AI [Bastani 2025]
- **ทำตามคำสั่งที่แฝงมากับข้อมูล (prompt injection):** เป็นความเสี่ยงอันดับหนึ่งของแอปพลิเคชันที่ใช้ LLM [OWASP 2025] เช่น คำสั่งที่แฝงมากับไฟล์ที่ผู้ใช้อัปโหลด
- **อ่านลายมือผิดโดยไม่มีสัญญาณเตือน:** และอาจแก้คำตอบที่ผิดของผู้เรียนให้ถูกเอง ซึ่งพบจริงใน PoC (หัวข้อ 4.4)

---

## อ้างอิงที่ใช้ในหัวข้อนี้

| key | อ้างอิง | สิ่งที่ยืนยันแล้ว |
|---|---|---|
| Corbett 1995 | Corbett, A. T., & Anderson, J. R. (1995). Knowledge tracing: Modeling the acquisition of procedural knowledge. *User Modeling and User-Adapted Interaction, 4*(4), 253–278. https://doi.org/10.1007/BF01099821 | ⚠ ยังเปิดหน้า publisher ไม่ได้ · ใช้ปี 1995 ตาม DBLP (Springer ใช้ 1994) · อ้างเป็นต้นกำเนิดของ BKT เท่านั้น เนื้อหาเฉพาะอ้าง Slater 2018 |
| Slater 2018 | Slater, S., & Baker, R. S. (2018). Degree of error in Bayesian knowledge tracing estimates from differences in sample sizes. *Behaviormetrika*. | ✔ อ่าน preprint 28 พ.ย.: Cognitive Tutor (หน้า 2) · "p(S) = 0.10, p(G) = 0.30 (Corbett & Anderson, 1995)" กัน model degeneracy (หน้า 7) · 0.95 "almost always-used in systems that use BKT" (หน้า 13) · ❓ volume/หน้าของฉบับตีพิมพ์ |
| Gervet 2020 | Gervet, T., Koedinger, K., Schneider, J., & Mitchell, T. (2020). When is deep learning the best approach to knowledge tracing? *Journal of Educational Data Mining, 12*(3), 31–54. | `learning-path.md` ✔ |
| Kulik 1990 | Kulik, C.-L. C., Kulik, J. A., & Bangert-Drowns, R. L. (1990). Effectiveness of mastery learning programs: A meta-analysis. *Review of Educational Research, 60*(2), 265–299. | `learning-path.md` ✔ |
| Feng 2009 | Feng, M., Heffernan, N., & Koedinger, K. (2009). Addressing the assessment challenge with an online system that tutors as it assesses. *User Modeling and User-Adapted Interaction, 19*(3), 243–266. | `learning-path.md` ✔ |
| Kai 2018 | Kai, S., Almeda, M. V., Baker, R. S., Heffernan, C., & Heffernan, N. (2018). Decision tree modeling of wheel-spinning and productive persistence in skill builders. *Journal of Educational Data Mining, 10*(1), 36–71. | ✔ อ่านต้นฉบับ 28 พ.ย.: นิยามของ Beck & Gong (2013) = 10 opportunities ขึ้นไปโดยยังไม่ mastery · ASSISTments หยุดเมื่อครบ 10 ข้อในวันเดียว |

**ตัดออกในร่าง 2:** Khajah 2016, Pelánek 2017, Pelánek 2018, Bull 2016, Falmagne 2011, Doroudi 2019

## คำถามสำหรับร่างนี้

ไม่มี
