// Text of the delete account page (spec: specs/features/platform/delete-account.md §2.2, §2.3).
// One place, so May can review and change the wording.
export const deleteStrings = {
  title: "ลบบัญชี",
  lostIntro: "สิ่งที่จะหายไปทั้งหมด:",
  lost: "การเตรียมสอบทุกรายการ · ไฟล์ที่ใส่ไว้ · ประวัติแชทกับติวเตอร์ · ความคืบหน้าและดาวทุกหัวข้อ · ติวเตอร์และเพื่อนติวที่ตั้งไว้",
  noUndo: "ลบแล้วกู้คืนไม่ได้",
  phrase: "ลบบัญชี",
  input: "พิมพ์ “ลบบัญชี” เพื่อยืนยัน",
  submit: "ลบบัญชีถาวร",
  submitting: "กำลังลบ…",
  cancel: "ยกเลิก",
  stub: "ระบบยังลบบัญชีไม่ได้จริงตอนนี้ ข้อมูลของคุณยังอยู่ครบ",
  failed: "ลบบัญชีไม่สำเร็จ ข้อมูลยังอยู่ครบ ลองอีกครั้งนะ",
} as const;
