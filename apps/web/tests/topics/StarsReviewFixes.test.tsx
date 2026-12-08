import { cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScopeReview } from "@/components/scope/ScopeReview";
import { ImportanceTag } from "@/components/topics/ImportanceTag";
import { MasteryStars, MasteryStarsInput } from "@/components/topics/MasteryStars";
import { loginRedirect } from "@/lib/auth";
import scopeFixture from "../fixtures/scope/scope-s12.json";

// Self-review of PR #187 (self-rating-web.md §2.1, §2.2, §2.4): screen readers read the labels,
// same-named topics keep their own stars, the picked star keeps focus while saving, and a saved
// rating with an unreadable body is not reported as a failure.

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-9" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const API = "http://api.test";
const PREP = "11111111-1111-4111-8111-111111111111";
const t3 = scopeFixture.topics.find((t) => t.id === "t3")!;

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  vi.spyOn(loginRedirect, "go").mockImplementation(vi.fn());
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("stars and tags · self-review fixes", () => {
  it("NFR-A1 read-only stars and the importance tag are images with their label; the glyphs are hidden", () => {
    const { getByRole, container } = render(
      <>
        <MasteryStars value={3} />
        <ImportanceTag value={3} />
      </>,
    );

    expect(getByRole("img", { name: "ความแม่น 3 จาก 5 ดาว" })).toBeTruthy();
    expect(getByRole("img", { name: "โอกาสออกสอบ: ออกบ่อย" })).toBeTruthy();
    container.querySelectorAll("[data-star]").forEach((s) => expect(s.getAttribute("aria-hidden")).toBe("true"));
  });

  it("PM08 two inputs for topics with the same name are separate radio groups", () => {
    const { getAllByRole } = render(
      <>
        <MasteryStarsInput topicName="ผลต่างกำลังสอง" value={2} onPick={vi.fn()} />
        <MasteryStarsInput topicName="ผลต่างกำลังสอง" value={4} onPick={vi.fn()} />
      </>,
    );

    const [a, b] = getAllByRole("group");
    const nameA = (within(a).getAllByRole("radio")[0] as HTMLInputElement).name;
    const nameB = (within(b).getAllByRole("radio")[0] as HTMLInputElement).name;
    expect(nameA).not.toBe(nameB);
    expect((within(a).getByRole("radio", { name: "2 ดาว" }) as HTMLInputElement).checked).toBe(true);
    expect((within(b).getByRole("radio", { name: "4 ดาว" }) as HTMLInputElement).checked).toBe(true);
  });

  it("NFR-A1 while saving, the picked star stays enabled so keyboard focus is kept", () => {
    const { getByRole } = render(<MasteryStarsInput topicName="t" value={4} disabled onPick={vi.fn()} />);

    expect((getByRole("radio", { name: "4 ดาว" }) as HTMLInputElement).disabled).toBe(false);
    expect((getByRole("radio", { name: "3 ดาว" }) as HTMLInputElement).disabled).toBe(true);
  });

  it("PM08 a save that worked but whose body cannot be read keeps the pick and shows no alert", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
        const key = `${(init.method ?? "GET").toUpperCase()} ${String(input).replace(API, "")}`;
        if (key === `GET /exam-preps/${PREP}/scope`) {
          return new Response(JSON.stringify(scopeFixture), { status: 200, headers: { "Content-Type": "application/json" } });
        }
        if (key === `PUT /exam-preps/${PREP}/topics/t3/self-rating`) return new Response("", { status: 200 });
        throw new Error(`unexpected ${key}`);
      }),
    );
    const utils = render(<ScopeReview prepId={PREP} navigate={vi.fn()} />);
    const group = await utils.findByRole("group", { name: `ความแม่น: ${t3.name}` });

    fireEvent.click(within(group).getByRole("radio", { name: "4 ดาว" }));

    await waitFor(() => expect((within(group).getByRole("radio", { name: "2 ดาว" }) as HTMLInputElement).disabled).toBe(false));
    expect((within(group).getByRole("radio", { name: "4 ดาว" }) as HTMLInputElement).checked).toBe(true);
    expect(utils.queryByRole("alert")).toBeNull();
  });
});
