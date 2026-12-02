// Text of the importance tag and the mastery stars (spec: specs/features/planner/self-rating-web.md §2.5).
export const topicStrings = {
  importanceHigh: "ออกบ่อย",
  importanceMid: "ออกบางครั้ง",
  importanceLow: "ไม่เคยออก",
  importanceLabel: (word: string) => `โอกาสออกสอบ: ${word}`,
  masteryLabel: (n: number) => `ความแม่น ${n} จาก 5 ดาว`,
  masteryUnknown: "ความแม่น —",
  starOption: (n: number) => `${n} ดาว`,
  masteryLegend: (name: string) => `ความแม่น: ${name}`,
} as const;
