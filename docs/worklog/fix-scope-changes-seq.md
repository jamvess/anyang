# ลำดับแถว scope_changes ของข้อความเดียว (`0018` · SM-08)

| | |
|---|---|
| Owner | Junior |
| Branch | `fix/scope-changes-seq` |
| Checklist item | ขอบเขต: บันทึก `scope_changes` + change log (SM-06, SM-07, SM-08) · `topic_skills` (SM-12) |
| Status | in progress · 2026-12-02 |

## Plan

- [x] 1. 🤖 spec `scope-edit-chat.md` §2.8 ข้อ 2 เรียง `(created_at, seq)` · §5 แถว `0018` · AC-41 · §9 follow-up → ทำแล้ว · test แดง (SQL ของ `0018` + integration ลำดับแถว)
- [x] 2. 🙋 Junior review test
- [x] 3. 🤖 `0018_scope_changes_seq.sql` (`seq` identity · index · `apply_scope_edit` insert ตามลำดับของ `p_changes`) + `list_changes` `.order("seq")` · data-model.md · push → รอ CI api-integration เขียว
- [ ] 4. 🙋 Junior link `anyang-dev` → `migration list --remote` → `db push --remote --dry-run` → ok → push → unlink · แล้วรัน integration
- [ ] 5. 🤖 `/work-done` · ถาม Junior ก่อน merge

## Definition of done

- แถวของข้อความเดียวอ่านกลับจาก `GET /scope/changes` ตามลำดับที่ plan เขียน (แถวของผู้ใช้ก่อนแถว `system`) · `0018` บน anyang-dev · CI เขียว

## Decisions

- 2026-12-02 · self-review #188 ข้อ 3 (Junior): PR แยกทันทีหลัง #188 merge เพื่อไม่ให้ #191 ของ May รอ · CI api-integration เขียวก่อน link

## Next step

ข้อ 4: รอ CI api-integration เขียว → แสดง SQL เต็มของ `0018` → Junior link anyang-dev → `migration list --remote` → `db push --remote --dry-run` (ต้องเห็นแค่ 0018) → ok → push → unlink → รัน integration

## Waiting on

ไม่มี

## Notes for next time

- staging ได้ `0005`–`0018` ใน #120
