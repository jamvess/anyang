// Text of the settings page (spec: specs/features/platform/settings-page.md §2.4). One place, so
// May can review and change the wording. The name rule itself comes from the API (§2.1 item 6).
export const settingsStrings = {
  title: "ตั้งค่า",
  back: "กลับหน้าหลัก",
  loading: "กำลังโหลด…",
  loadFailed: "โหลดการตั้งค่าไม่สำเร็จ",
  retry: "ลองอีกครั้ง",
  nickname: "ชื่อที่ให้ติวเตอร์เรียก",
  nicknamePlaceholder: "คุณ",
  nicknameHint: 'เว้นว่างไว้ ติวเตอร์จะเรียกว่า "คุณ"',
  save: "บันทึก",
  saving: "กำลังบันทึก…",
  saved: "บันทึกแล้ว ห้องติวที่เปิดใหม่จะใช้ชื่อนี้",
  savedCleared: 'บันทึกแล้ว ติวเตอร์จะเรียกว่า "คุณ"',
  invalid: "ชื่อใช้ได้เฉพาะตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง และต้องไม่ยาวเกินไป",
  saveFailed: "บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง",
} as const;
