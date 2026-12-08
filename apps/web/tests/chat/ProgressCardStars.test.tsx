import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ProgressCard, type ProgressCardData } from "@/components/chat/ProgressCard";

// Spec: specs/features/planner/self-rating-web.md §2.3 · AC-3, AC-4. Card data: apps/api/app/stubs/room.json (m0, #185).

const CARD: ProgressCardData = {
  days_left: 5,
  passed: 1,
  total: 4,
  readiness: 0.25,
  self_readiness: null,
  topics: [
    { id: "t1", name: "ตัวประกอบร่วม", mastery_stars: 5, importance: 1, level: "passed", review_due: false, origin: "doc" },
    { id: "t2", name: "ผลต่างกำลังสอง", mastery_stars: 3, importance: 3, level: "developing", review_due: false, origin: "doc" },
    { id: "t3", name: "กำลังสองสมบูรณ์", mastery_stars: 1, importance: 2, level: "not_started", review_due: false, origin: "doc" },
    { id: "t4", name: "แยกตัวประกอบพหุนามดีกรีสอง", mastery_stars: 2, importance: 3, level: "weak", review_due: true, origin: "doc" },
  ],
};
const SELF_EXPLAIN = "ความพร้อมที่คุณประเมินมาจากดาวที่คุณให้เอง ส่วนความพร้อมมาจากการทำโจทย์";

const rows = (el: HTMLElement) =>
  [...el.querySelectorAll<HTMLElement>("[data-topic]")].map((r) => ({
    name: r.querySelector("[data-topic-name]")?.textContent,
    tag: r.querySelector("[data-importance]")?.textContent ?? null,
    stars: r.querySelectorAll("[data-star-on]").length,
    label: r.querySelector('[aria-label^="ความแม่น"]')?.getAttribute("aria-label"),
    level: r.querySelector("[data-topic-level]")?.textContent,
  }));

afterEach(cleanup);

describe("ProgressCard · mastery stars and importance", () => {
  it("TM15 each row has its name, importance tag, mastery stars and level in API order (AC-3)", () => {
    const { getByRole } = render(<ProgressCard card={CARD} />);

    expect(rows(getByRole("group"))).toEqual([
      { name: "ตัวประกอบร่วม", tag: "สำคัญน้อย", stars: 5, label: "ความแม่น 5 จาก 5 ดาว", level: "ผ่าน" },
      { name: "ผลต่างกำลังสอง", tag: "สำคัญมาก", stars: 3, label: "ความแม่น 3 จาก 5 ดาว", level: "กำลังดี" },
      { name: "กำลังสองสมบูรณ์", tag: "สำคัญปานกลาง", stars: 1, label: "ความแม่น 1 จาก 5 ดาว", level: "ยังไม่เริ่ม" },
      { name: "แยกตัวประกอบพหุนามดีกรีสอง", tag: "สำคัญมาก", stars: 2, label: "ความแม่น 2 จาก 5 ดาว", level: "อ่อน" },
    ]);
  });

  it("PM08 a self readiness shows next to readiness with the line on how they differ (AC-4)", () => {
    const { getByRole } = render(<ProgressCard card={{ ...CARD, self_readiness: 0.404 }} />);

    const card = getByRole("group");
    expect(card.textContent).toContain("ความพร้อมที่คุณประเมิน");
    expect(card.textContent).toContain("40%");
    expect(card.textContent).toContain("25%");
    expect(card.textContent).toContain(SELF_EXPLAIN);
  });

  it("PM08 no self readiness: no self readiness box and no extra line; readiness as before (AC-4)", () => {
    const { getByRole } = render(<ProgressCard card={CARD} />);

    const card = getByRole("group");
    expect(card.textContent).not.toContain("ความพร้อมที่คุณประเมิน");
    expect(card.textContent).not.toContain(SELF_EXPLAIN);
    expect(card.textContent).toContain("25%");
  });
});
