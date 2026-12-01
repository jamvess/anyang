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
## 2.2 การติดตามความรู้และการวางลำดับการเรียนรู้

### 2.2.1 Bayesian Knowledge Tracing

Bayesian Knowledge Tracing (BKT) [Corbett 1995] ประมาณความรู้ของผู้เรียนจากประวัติการตอบ โดยมองว่าความรู้ในแต่ละทักษะมีสองสถานะ คือ "ยังไม่รู้" และ "รู้แล้ว" ดังรูปที่ 2.1 และใช้ parameter 4 ตัว ได้แก่ p(L₀) ความน่าจะเป็นที่รู้อยู่แล้วก่อนทำข้อแรก p(G) โอกาสตอบถูกทั้งที่ยังไม่รู้ (guess) p(S) โอกาสตอบผิดทั้งที่รู้แล้ว (slip) และ p(T) โอกาสเรียนรู้หลังทำแต่ละข้อ (transit)

![รูปที่ 2.1](../figures/fig-2-1-bkt-states.svg)

รูปที่ 2.1 สองสถานะของ BKT และ parameter ที่เชื่อมระหว่างสถานะ

หลังผู้เรียนตอบแต่ละข้อ BKT ปรับความน่าจะเป็นที่ผู้เรียนรู้แล้ว p(L) ด้วยทฤษฎีบทของ Bayes ตามสมการที่ 2.1 และ 2.2 แล้วเพิ่มโอกาสที่ผู้เรียนเรียนรู้จากข้อนั้นตามสมการที่ 2.3

$$p(L \mid \text{ถูก}) = \frac{p(L)\,(1 - p(S))}{p(L)\,(1 - p(S)) + (1 - p(L))\,p(G)} \tag{2.1}$$

$$p(L \mid \text{ผิด}) = \frac{p(L)\,p(S)}{p(L)\,p(S) + (1 - p(L))\,(1 - p(G))} \tag{2.2}$$

$$p(L_{next}) = p(L \mid \text{คำตอบ}) + (1 - p(L \mid \text{คำตอบ}))\,p(T) \tag{2.3}$$

ระบบที่ใช้ BKT เกือบทั้งหมดถือว่าผ่านเมื่อ p(L) ถึง 0.95 และจำกัด p(G) ไม่เกิน 0.30 และ p(S) ไม่เกิน 0.10 เพื่อป้องกันไม่ให้ค่าที่ประมาณได้ขัดกับความหมายของ parameter [Slater 2018] แม้ logistic regression และ Deep Knowledge Tracing ทำนายได้แม่นกว่าเมื่อเทียบบน 9 ชุดข้อมูล [Gervet 2020] แต่ parameter ของ BKT มีความหมายชัดเจนและตั้งค่าได้โดยยังไม่มีข้อมูลผู้เรียน

### 2.2.2 Mastery Learning และความพร้อมสอบ

Mastery learning คือการเรียนหัวข้อหนึ่งจนผ่านเกณฑ์ก่อนไปหัวข้อถัดไป ซึ่งทำให้คะแนนสอบดีขึ้น โดยเฉพาะกับผู้เรียนที่อ่อน [Kulik 1990] แต่ BKT ใช้เพียงว่าตอบถูกหรือผิด ไม่ได้คำนึงถึงความยากของโจทย์ ผู้เรียนที่ตอบโจทย์ง่ายถูกหลายข้อจึงอาจผ่านทั้งที่ยังไม่เคยทำโจทย์ระดับข้อสอบ ส่วนความพร้อมสอบต้องคำนวณจากผลการทำโจทย์จริง เพราะผู้เรียนมักประเมินตนเองสูงเกินจริง (หัวข้อ 2.1.1) และข้อมูลระหว่างการติวทำนายคะแนนสอบได้ [Feng 2009]

### 2.2.3 การวางลำดับการเรียนรู้ (Learning Path)

Learning path คือลำดับหัวข้อที่ผู้เรียนควรเรียน โดยหัวข้อพื้นฐาน (prerequisite) ต้องเรียนก่อน ปัญหาหนึ่งคือการติดวน (wheel-spinning) ซึ่งนิยามว่าทำโจทย์ทักษะเดียวกันตั้งแต่ 10 ข้อขึ้นไปโดยยังไม่ผ่าน ระบบติว ASSISTments จึงหยุดให้ทำโจทย์ชุดเดิมเมื่อครบ 10 ข้อในวันเดียว [Kai 2018]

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
