# สร้างเล่ม Progress Report เป็น Word

สร้าง `docs/report/progress-report-draft.docx` จากส่วนเนื้อหาในเล่ม (ระหว่าง `---` แรกกับ `---` ที่สอง) ของไฟล์ใน `docs/report/progress-draft/`

```bash
# จาก root ของ repo ใน Git Bash บน Windows
sh docs/report/build/make.sh
```

ต้องมี Node, Microsoft Word, `apps/api/.venv` (ใช้ pymupdf) และฟอนต์ TH SarabunPSK ในเครื่อง ไฟล์ชั่วคราวอยู่ใน `docs/report/build/out/` (ไม่เข้า git) และ script พิมพ์จำนวนหน้าของแต่ละส่วนออกมาทุกครั้ง

## ขั้นตอน

1. `render_figs.py` แปลงรูป SVG ใน `docs/report/figures/` เป็น PNG สำรอง สำหรับ Word รุ่นที่ไม่รองรับ SVG
2. `build.js` (docx-js) สร้าง docx ได้แก่ ปก ใบรับรอง ส่วนหน้า (เลขหน้า ก ข ค) บทที่ 1–5 และเอกสารอ้างอิง (เลขหน้า 1 2 3) โดยแปลง `[ผู้แต่ง ปี]` เป็น `[n]` ตามตาราง key ใน `6-references.md` และไฮไลต์ ❓ กับ `____` เป็นสีเหลือง
3. `inject.py` ใส่สมการ 3.2 เป็น OMML โดยตรง เพราะ Word สร้างสมการแบบ cases จากข้อความแล้วข้อความถัดไปเสีย
4. `finish.ps1` เปิดไฟล์ใน Word แล้วสร้างสมการอื่นจาก UnicodeMath ใส่สารบัญ สารบัญตาราง และสารบัญรูป จากนั้นอัปเดตเลขหน้า บันทึก และ export PDF
5. `split.py` นับหน้าของแต่ละส่วนจาก PDF
6. `finalize.py` เปลี่ยนชื่อฟอนต์เป็น TH Sarabun New ในไฟล์สุดท้าย

`gantt.py` วาดรูป 1.1 และ 1.2 จากตารางใน `progress-draft/1-5-gantt.md` (รันแยก: `apps/api/.venv/Scripts/python.exe docs/report/build/gantt.py .`)

## ข้อควรรู้

- **นับหน้าด้วย TH SarabunPSK:** ขนาดตัวอักษรเท่ากับ TH Sarabun New ถ้าเครื่องมี TH Sarabun New แล้ว รันด้วย `LAYOUT_FONT="TH Sarabun New" sh docs/report/build/make.sh`
- **สมการใหม่:** ต้องเพิ่ม UnicodeMath ของสมการนั้นใน `$eq` ของ `finish.ps1` โดยใช้เลขสมการเป็น key
- **รูปที่สูง:** ปรับความกว้างได้ที่ `FIG_SCALE` ใน `build.js` แต่ตัวอักษรในรูปตอนนี้เล็กประมาณ 6 pt แล้ว ไม่ควรย่อลงอีก
- **รูป placeholder:** บรรทัดที่ขึ้นต้นด้วย `> **[รูปที่ …]**` จะเป็นกล่องสีเทา เมื่อได้รูปจริง ให้วางไฟล์ SVG ใน `figures/` แล้วเปลี่ยนบรรทัดนั้นเป็น `![รูปที่ x.y](../figures/<ไฟล์>.svg)`
- **เล่มต้องไม่เกิน 50 หน้า โดยไม่นับภาคผนวก (Jam 3 ธ.ค.):** `split.py` พิมพ์ "without appendices" ให้ดูทุกครั้งที่แก้เนื้อหา
- **ไฟล์ที่ไม่อยู่ในเล่มแล้ว (3 ธ.ค.):** `2-3-ai-technology.md` (รวมเข้า 2.1 และ 2.2) และ `4-6-limitations.md` (รวมเข้า 4.5) · รายการไฟล์ของแต่ละบทอยู่ใน `CHAPTERS` ของ `build.js` · ภาคผนวกอยู่ใน `APPENDICES`
- **ภาพหน้าจอ PNG:** `![รูปที่ ก.1](../figures/<ไฟล์>.png)` วางเต็มความกว้าง สูงไม่เกิน 560 px
- **ตารางท้ายบท:** Word ต้องมีย่อหน้าว่างหลังตาราง `build.js` ย่อย่อหน้านั้นให้สูง 1 pt เมื่อตารางอยู่ท้ายบท ไม่อย่างนั้นย่อหน้าว่างอาจล้นไปเป็นหน้าว่าง 1 หน้า
- **ชื่อในแผนภูมิแกนต์:** ตารางใน `1-5-gantt.md` เขียน Jam, Junior, May ได้ `gantt.py` แปลงเป็นชื่อจริงตาม `OWNER`
- ถ้า Word ขึ้น error `80080005 Server execution failed` ให้รันซ้ำอีกครั้ง (Word ยังปิดตัวจากรอบก่อนไม่เสร็จ)
