# ภาคผนวก ข ดัชนีเอกสาร SRS SDS STS · ร่าง 1

**ร่าง 1 (3 ธ.ค. · Claude):** ตาม feedback อาจารย์ข้อ 5 ("Provide a master index and repository references") · Jam เลือก 3 ธ.ค.: เล่มนี้ใส่ดัชนีชี้ไฟล์ใน repo · เอกสารทางการตามโครงสร้าง ISO/IEC/IEEE 29148 (SRS) และ IEEE 1016 (SDS) + traceability matrix เสร็จก่อนนำเสนอ 14 ธ.ค. · ไฟล์ดัชนีใน repo ยังไม่มี → ต้องสร้าง `specs/README.md` ฉบับดัชนี

---

## ภาคผนวก ข ดัชนีเอกสาร SRS SDS และ STS

เอกสารทั้ง 3 ชุดเก็บใน git repository ของโครงงานในรูปไฟล์ Markdown เพื่อให้แก้ไขพร้อมโค้ดและตรวจย้อนได้ทุกครั้ง ไม่ได้รวมเป็นเอกสารเล่มเดียว ตารางด้านล่างระบุตำแหน่งของแต่ละส่วน (path นับจาก root ของ repository)

| ชุด | เนื้อหา | ตำแหน่งใน repository | สถานะ |
|---|---|---|---|
| SRS | requirement 91 ข้อพร้อมรหัส ระดับความสำคัญ และสถานะ | `specs/requirements/requirements.md` | ร่าง |
| SRS | ลำดับการใช้งาน กรณีทางเลือก และ acceptance criteria รายความสามารถ | `specs/features/` (47 ไฟล์) | ร่าง |
| SDS | สถาปัตยกรรมและการติดตั้ง | `specs/system/architecture.md`, `infra/` | ร่าง |
| SDS | ฐานข้อมูล | `specs/system/data-model.md`, `supabase/migrations/` | ร่าง |
| SDS | API และ SSE | `specs/system/api.md` | ร่าง |
| SDS | การออกแบบ AI การจัดการบทสนทนา การตรวจคำตอบ AI Buddy และ planner | `specs/system/ai-orchestration.md`, `prompts/`, `config/ai.yaml` | ร่าง |
| SDS | learning model และค่าคงที่ | `specs/system/learning-model.md`, `config/learning.yaml` | ร่าง |
| SDS | หน้าจอ | `docs/design/wireframe.html` | ร่าง |
| STS | กลยุทธ์การทดสอบ | `specs/system/test-strategy.md` | ร่าง |
| STS | automated test | `apps/api/tests/`, `apps/web/` (ไฟล์ `*.test.tsx`) | ใช้งานอยู่ |
| STS | ชุดข้อมูลทดสอบ AI และรายงาน PoC | `evals/`, `specs/poc/reports/` | ใช้งานอยู่ |
| ทุกชุด | ดัชนีและ traceability matrix | `specs/README.md` | ธันวาคม 2569 |

---

## หมายเหตุ

- `specs/README.md` มีอยู่แล้วแต่ยังไม่ใช่ดัชนีตามตารางนี้ · ต้องปรับเป็น master index + traceability matrix (งาน 6.7)
