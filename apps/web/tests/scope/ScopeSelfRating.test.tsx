import { act, cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loginRedirect } from "@/lib/auth";
import { ScopeReview } from "@/components/scope/ScopeReview";
import scopeFixture from "../fixtures/scope/scope-s12.json";

// Spec: specs/features/planner/self-rating-web.md §2.4 · AC-6 to AC-10, AC-a11y, AC-tenant.
// The page puts a MasteryStarsInput (group "ความแม่น: {name}") next to each topic that is not
// excluded, outside the row's toggle button, and saves with PUT /exam-preps/{prep}/topics/{id}/self-rating.

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-8" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const API = "http://api.test";
const PREP = "11111111-1111-4111-8111-111111111111";
const SCOPE_PATH = `/exam-preps/${PREP}/scope`;
const ratePath = (topic: string) => `/exam-preps/${PREP}/topics/${topic}/self-rating`;
const t3 = scopeFixture.topics.find((t) => t.id === "t3")!;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const progressTopic = (id: string, stars: number) => ({
  id,
  name: "x",
  mastery_stars: stars,
  importance: 3,
  level: "not_started",
  review_due: false,
  origin: "doc",
});

type Handler = () => Response | Promise<Response>;
type Call = { key: string; init: RequestInit };

function mockApi(routes: Record<string, Handler | Handler[]>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
      const key = `${(init.method ?? "GET").toUpperCase()} ${String(input).replace(API, "")}`;
      calls.push({ key, init });
      const route = routes[key];
      if (!route) throw new Error(`unexpected request ${key}`);
      const handler = Array.isArray(route) ? route.shift() : route;
      if (!handler) throw new Error(`no more responses for ${key}`);
      return handler();
    }),
  );
  return calls;
}

async function open(routes: Record<string, Handler | Handler[]> = {}, scope: unknown = scopeFixture) {
  const calls = mockApi({ [`GET ${SCOPE_PATH}`]: () => json(scope), ...routes });
  const utils = render(<ScopeReview prepId={PREP} navigate={vi.fn()} />);
  await waitFor(() => expect(utils.queryByText("กำลังโหลดขอบเขต…")).toBeNull());
  return { ...utils, calls };
}
const group = (utils: ReturnType<typeof render>, name: string) =>
  utils.getByRole("group", { name: `ความแม่น: ${name}` });
const star = (g: HTMLElement, n: number) => within(g).getByRole("radio", { name: `${n} ดาว` }) as HTMLInputElement;

let go: ReturnType<typeof vi.fn<(href: string) => void>>;
beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  go = vi.fn<(href: string) => void>();
  vi.spyOn(loginRedirect, "go").mockImplementation(go);
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ScopeReview · self-rating", () => {
  it("PM08 every topic that is not excluded has five star radios at one star; the hint shows once (AC-7)", async () => {
    const topics = scopeFixture.topics.map((t) => (t.id === "t5" ? { ...t, stars: 0 } : t));
    const utils = await open({}, { ...scopeFixture, topics });

    for (const t of topics.filter((x) => x.stars !== 0)) {
      const g = group(utils, t.name);
      expect(within(g).getAllByRole("radio")).toHaveLength(5);
      expect(star(g, 1).checked).toBe(true);
    }
    const cut = topics.find((x) => x.id === "t5")!;
    expect(utils.queryByRole("group", { name: `ความแม่น: ${cut.name}` })).toBeNull();
    expect(utils.getAllByText("ให้ดาวตัวเอง · 1 = ยังไม่แม่น 5 = แม่นมาก")).toHaveLength(1);
  });

  it("PM08 picking four stars sends one PUT with the token, locks the radios, then shows the API's stars (AC-8 · AC-tenant)", async () => {
    let release!: (r: Response) => void;
    const utils = await open({ [`PUT ${ratePath("t3")}`]: () => new Promise((r) => (release = r)) });
    const g = group(utils, t3.name);
    const toggle = utils.container.querySelector<HTMLElement>('[data-topic-id="t3"]')!;

    fireEvent.click(star(g, 4));

    await waitFor(() => expect(utils.calls.filter((c) => c.key === `PUT ${ratePath("t3")}`)).toHaveLength(1));
    const call = utils.calls.find((c) => c.key === `PUT ${ratePath("t3")}`)!;
    expect(JSON.parse(String(call.init.body))).toEqual({ stars: 4 });
    expect(new Headers(call.init.headers).get("Authorization")).toBe("Bearer t-8");
    expect(new Headers(call.init.headers).get("Content-Type")).toBe("application/json");
    expect(star(g, 4).checked).toBe(true);
    expect(star(g, 2).disabled).toBe(true);
    expect(toggle.getAttribute("aria-expanded")).toBe("false");

    await act(async () => release(json(progressTopic("t3", 4))));
    expect(star(g, 4).checked).toBe(true);
    expect(star(g, 2).disabled).toBe(false);
    expect(utils.queryByRole("alert")).toBeNull();
  });

  it("PM08 the stars shown after a save are the API's (AC-8)", async () => {
    const utils = await open({ [`PUT ${ratePath("t3")}`]: () => json(progressTopic("t3", 2)) });
    const g = group(utils, t3.name);

    fireEvent.click(star(g, 4));

    await waitFor(() => expect(star(g, 2).checked).toBe(true));
  });

  it.each([
    ["a 503", () => json({ error: { code: "db_unavailable", message: "x" } }, 503), "บันทึกดาวไม่ได้ ลองใหม่อีกครั้ง"],
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch")), "บันทึกดาวไม่ได้ ลองใหม่อีกครั้ง"],
    ["a 409 topic_excluded", () => json({ error: { code: "topic_excluded", message: "x" } }, 409), "หัวข้อนี้ถูกตัดออกแล้ว"],
  ])("PM08 %s puts the stars back and shows an alert; the radios work again (AC-9)", async (_what, reply, text) => {
    const utils = await open({ [`PUT ${ratePath("t3")}`]: [reply as Handler, () => json(progressTopic("t3", 3))] });
    const g = group(utils, t3.name);

    fireEvent.click(star(g, 4));

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain(text);
    expect(star(g, 1).checked).toBe(true);
    expect(star(g, 3).disabled).toBe(false);

    fireEvent.click(star(g, 3));
    await waitFor(() => expect(star(g, 3).checked).toBe(true));
  });

  it("PM08 a 401 shows no alert of this page (AC-9)", async () => {
    const utils = await open({
      [`PUT ${ratePath("t3")}`]: () => json({ error: { code: "invalid_token", message: "x" } }, 401),
    });

    fireEvent.click(star(group(utils, t3.name), 4));

    await waitFor(() => expect(go).toHaveBeenCalled());
    expect(utils.queryByRole("alert")).toBeNull();
  });

  it("SM09 confirming works without any rating (AC-10)", async () => {
    const utils = await open({ [`POST /exam-preps/${PREP}/scope/confirm`]: () => json({ status: "confirmed" }) });

    fireEvent.click(utils.getByRole("button", { name: "ยืนยันขอบเขตนี้" }));

    await waitFor(() =>
      expect(utils.calls.some((c) => c.key === `POST /exam-preps/${PREP}/scope/confirm`)).toBe(true),
    );
    expect(utils.calls.some((c) => c.key.startsWith("PUT "))).toBe(false);
  });
});
