import { cleanup, fireEvent, render, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ImportanceTag } from "@/components/topics/ImportanceTag";
import { MasteryStars, MasteryStarsInput } from "@/components/topics/MasteryStars";

// Spec: specs/features/planner/self-rating-web.md §2.1, §2.2 · AC-1, AC-2, AC-a11y.
// Interfaces expected (built by /implement-feature):
//   components/topics/ImportanceTag.tsx  ImportanceTag({ value }) — a span with data-importance, or nothing
//   components/topics/MasteryStars.tsx   MasteryStars({ value }) — read-only, filled stars carry data-star-on
//                                        MasteryStarsInput({ topicName, value, disabled?, onPick }) — 5 radios

afterEach(cleanup);

describe("ImportanceTag", () => {
  it.each([
    [3, "ออกบ่อย"],
    [2, "ออกบางครั้ง"],
    [1, "ไม่เคยออก"],
  ])("SM03 importance %s is the tag %s, labelled for screen readers (AC-1)", (value, word) => {
    const { container } = render(<ImportanceTag value={value} />);

    const tag = container.querySelector<HTMLElement>("[data-importance]")!;
    expect(tag.textContent).toBe(word);
    expect(tag.getAttribute("aria-label")).toBe(`โอกาสออกสอบ: ${word}`);
  });

  it.each([[0], [4], [null]])("SM03 importance %s shows no tag (AC-1)", (value) => {
    const { container } = render(<ImportanceTag value={value} />);

    expect(container.querySelector("[data-importance]")).toBeNull();
    expect(container.textContent).toBe("");
  });

  it("SM03 the three tags differ by word, not colour alone (AC-a11y)", () => {
    const words = [3, 2, 1].map((v) => {
      const { container } = render(<ImportanceTag value={v} />);
      const text = container.textContent;
      cleanup();
      return text;
    });
    expect(new Set(words).size).toBe(3);
  });
});

describe("MasteryStars", () => {
  it.each([[1], [3], [5]])("TM15 %s mastery stars fill that many of five, with a label (AC-2)", (value) => {
    const { container } = render(<MasteryStars value={value} />);

    expect(container.querySelectorAll("[data-star-on]")).toHaveLength(value);
    expect(container.querySelectorAll("[data-star]")).toHaveLength(5);
    expect(container.querySelector(`[aria-label="ความแม่น ${value} จาก 5 ดาว"]`)).toBeTruthy();
  });

  it.each([[0], [6]])("TM15 %s is out of range: no filled star and a dash label (AC-2)", (value) => {
    const { container } = render(<MasteryStars value={value} />);

    expect(container.querySelectorAll("[data-star-on]")).toHaveLength(0);
    expect(container.querySelector('[aria-label="ความแม่น —"]')).toBeTruthy();
  });
});

describe("MasteryStarsInput", () => {
  it("PM08 five radios named by star count in a group named for the topic; the value is checked (AC-7 · AC-a11y)", () => {
    const { getByRole } = render(<MasteryStarsInput topicName="ผลต่างกำลังสอง" value={2} onPick={vi.fn()} />);

    const group = getByRole("group", { name: "ความแม่น: ผลต่างกำลังสอง" });
    expect(group.tagName).toBe("FIELDSET");
    const radios = within(group).getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((r) => r.closest("label")?.textContent ?? r.getAttribute("aria-label"))).toHaveLength(5);
    expect((within(group).getByRole("radio", { name: "2 ดาว" }) as HTMLInputElement).checked).toBe(true);
    expect(group.querySelectorAll("[data-star-on]")).toHaveLength(2);
  });

  it("PM08 picking a star calls onPick with its count; disabled radios do not (AC-8)", () => {
    const onPick = vi.fn();
    const { getByRole, rerender } = render(<MasteryStarsInput topicName="t" value={1} onPick={onPick} />);

    fireEvent.click(getByRole("radio", { name: "4 ดาว" }));
    expect(onPick).toHaveBeenCalledWith(4);

    rerender(<MasteryStarsInput topicName="t" value={1} disabled onPick={onPick} />);
    expect((getByRole("radio", { name: "5 ดาว" }) as HTMLInputElement).disabled).toBe(true);
  });
});
