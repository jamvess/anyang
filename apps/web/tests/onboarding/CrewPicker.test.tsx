import { cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loginRedirect } from "@/lib/auth";
import { CrewPicker } from "@/components/onboarding/CrewPicker";
import presets from "../fixtures/personas/presets.json";

// Spec: specs/features/platform/onboarding-crew.md §2.1 (S04) · AC-1 to AC-9, AC-a11y, AC-tenant.
// Interfaces expected (built by /implement-feature): components/onboarding/CrewPicker.tsx
// CrewPicker({ navigate, tutor?, buddy? }) — `tutor`/`buddy` are the ids from the page's query
// (`buddy` may be "none"); reads GET /personas/presets and saves PUT /me/tutor-profile then
// PUT /me/buddy-profile through apiFetch; texts in components/onboarding/strings.ts.
// presets.json is a copy of the API stub (apps/api/app/stubs/personas.json "presets").

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-4" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const API = "http://api.test";
const TUTORS = "ติวเตอร์ · เลือก 1";
const BUDDIES = "เพื่อนติว · จะมีหรือไม่มีก็ได้";
const [gentle, concise, funny] = presets.tutors;
const [curious, playful] = presets.buddies;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const fail = (status: number) => json({ error: { code: "x", message: "x" } }, status);

type Call = { method: string; path: string; init: RequestInit };
type Reply = () => Response | Promise<Response>;

/** Replies by "METHOD /path", in order per key; every request is recorded. */
function mockApi(routes: Record<string, Reply[]>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
      const method = init.method ?? "GET";
      const path = String(input).replace(API, "");
      calls.push({ method, path, init });
      const next = routes[`${method} ${path}`]?.shift();
      if (!next) throw new Error(`no reply left for ${method} ${path}`);
      return next();
    }),
  );
  return calls;
}
const ok = () => json({});
const puts = (calls: Call[]) => calls.filter((c) => c.method === "PUT");
const bodyOf = (call: Call) => JSON.parse(String(call.init.body));

async function open(props: { tutor?: string; buddy?: string } = {}, routes: Record<string, Reply[]> = {}) {
  const calls = mockApi({ "GET /personas/presets": [() => json(presets)], ...routes });
  const navigate = vi.fn();
  const utils = render(<CrewPicker navigate={navigate} {...props} />);
  const tutors = await utils.findByRole("group", { name: TUTORS });
  const buddies = utils.getByRole("group", { name: BUDDIES });
  return { ...utils, calls, navigate, tutors, buddies };
}
const radio = (group: HTMLElement, name: RegExp) => within(group).getByRole("radio", { name }) as HTMLInputElement;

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

describe("CrewPicker · load", () => {
  it("UM03 shows loading, then three tutors in API order with name, title and sample (AC-1 · AC-tenant)", async () => {
    let finish!: (r: Response) => void;
    const calls = mockApi({ "GET /personas/presets": [() => new Promise((r) => (finish = r))] });
    const utils = render(<CrewPicker navigate={vi.fn()} />);

    expect(utils.getByText("กำลังโหลด…")).toBeTruthy();
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(new Headers(calls[0].init.headers).get("Authorization")).toBe("Bearer t-4");

    finish(json(presets));
    const tutors = await utils.findByRole("group", { name: TUTORS });
    const names = within(tutors)
      .getAllByRole("radio")
      .map((r) => (r.closest("label") ?? r.parentElement)!.textContent ?? "");
    expect(names).toHaveLength(3);
    [gentle, concise, funny].forEach((p, i) => {
      expect(names[i]).toContain(p.params.name);
      expect(names[i]).toContain(p.title);
      expect(names[i]).toContain(p.sample);
    });
  });

  it("UM04 the buddy group has the two presets and then no buddy, last (AC-2)", async () => {
    const { buddies } = await open();

    const options = within(buddies).getAllByRole("radio");
    expect(options).toHaveLength(3);
    expect(options[0].closest("label")!.textContent).toContain(curious.params.name);
    expect(options[1].closest("label")!.textContent).toContain(playful.params.name);
    expect(options[2].closest("label")!.textContent).toContain("ไม่เอาเพื่อน");
    expect(options[2].closest("label")!.textContent).toContain("ติวเงียบๆ คนเดียว");
  });

  it.each([
    ["no query", {}, gentle.params.name, curious.params.name],
    ["the query", { tutor: funny.id, buddy: "none" }, funny.params.name, "ไม่เอาเพื่อน"],
    ["unknown ids", { tutor: "nope", buddy: "nope" }, gentle.params.name, curious.params.name],
  ])("UM03 UM04 with %s, the right tutor and buddy are picked (AC-3)", async (_what, props, tutor, buddy) => {
    const { tutors, buddies } = await open(props);

    expect(radio(tutors, new RegExp(tutor)).checked).toBe(true);
    expect(radio(buddies, new RegExp(buddy)).checked).toBe(true);
    expect(within(tutors).getAllByRole("radio").filter((r) => (r as HTMLInputElement).checked)).toHaveLength(1);
    expect(within(buddies).getAllByRole("radio").filter((r) => (r as HTMLInputElement).checked)).toHaveLength(1);
  });

  it.each([
    ["a 503", () => fail(503)],
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch"))],
  ])("UM03 loading fails on %s: an alert and a retry, no cards; retry shows them (AC-7)", async (_what, first) => {
    mockApi({ "GET /personas/presets": [first as Reply, () => json(presets)] });
    const utils = render(<CrewPicker navigate={vi.fn()} />);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain("โหลดรายชื่อไม่สำเร็จ");
    expect(utils.queryAllByRole("radio")).toHaveLength(0);

    fireEvent.click(utils.getByRole("button", { name: "ลองอีกครั้ง" }));
    await utils.findByRole("group", { name: TUTORS });
    expect(utils.queryByRole("alert")).toBeNull();
  });
});

describe("CrewPicker · save", () => {
  it("UM03 UM04 use these two: saves the chosen presets' params, shows saving, then goes home (AC-4)", async () => {
    let finish!: (r: Response) => void;
    const utils = await open(
      {},
      { "PUT /me/tutor-profile": [() => new Promise((r) => (finish = r))], "PUT /me/buddy-profile": [ok] },
    );

    fireEvent.click(radio(utils.tutors, new RegExp(concise.params.name)));
    fireEvent.click(radio(utils.buddies, new RegExp(playful.params.name)));
    fireEvent.click(utils.getByRole("button", { name: "ใช้สองคนนี้" }));

    await waitFor(() => expect(puts(utils.calls)).toHaveLength(1));
    expect(puts(utils.calls)[0].path).toBe("/me/tutor-profile");
    expect(bodyOf(puts(utils.calls)[0])).toEqual({ params: concise.params, description: null });
    expect(new Headers(puts(utils.calls)[0].init.headers).get("Content-Type")).toBe("application/json");
    expect(utils.getByRole("button", { name: "กำลังบันทึก…" })).toHaveProperty("disabled", true);
    expect(utils.getByRole("button", { name: "ปรับเอง" })).toHaveProperty("disabled", true);

    finish(ok());
    await waitFor(() => expect(utils.navigate).toHaveBeenCalledWith("/"));
    expect(puts(utils.calls)[1].path).toBe("/me/buddy-profile");
    expect(bodyOf(puts(utils.calls)[1])).toEqual({ enabled: true, params: playful.params, description: null });
  });

  it("UM04 no buddy saves the buddy turned off (AC-5)", async () => {
    const utils = await open({}, { "PUT /me/tutor-profile": [ok], "PUT /me/buddy-profile": [ok] });

    fireEvent.click(radio(utils.buddies, /ไม่เอาเพื่อน/));
    fireEvent.click(utils.getByRole("button", { name: "ใช้สองคนนี้" }));

    await waitFor(() => expect(utils.navigate).toHaveBeenCalledWith("/"));
    expect(bodyOf(puts(utils.calls)[1])).toEqual({ enabled: false, params: null, description: null });
  });

  it.each([
    ["the tutor save fails", { "PUT /me/tutor-profile": [() => fail(503), ok], "PUT /me/buddy-profile": [ok] }],
    [
      "the buddy save fails",
      { "PUT /me/tutor-profile": [ok, ok], "PUT /me/buddy-profile": [() => Promise.reject(new TypeError("x")), ok] },
    ],
  ])("UM03 when %s: an alert, no navigation, the picks stay, and a retry sends both again (AC-6)", async (_w, routes) => {
    const utils = await open({}, routes as Record<string, Reply[]>);

    fireEvent.click(radio(utils.tutors, new RegExp(funny.params.name)));
    fireEvent.click(utils.getByRole("button", { name: "ใช้สองคนนี้" }));

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain("บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง");
    expect(utils.navigate).not.toHaveBeenCalled();
    expect(radio(utils.tutors, new RegExp(funny.params.name)).checked).toBe(true);

    const before = puts(utils.calls).length;
    fireEvent.click(utils.getByRole("button", { name: "ใช้สองคนนี้" }));
    await waitFor(() => expect(utils.navigate).toHaveBeenCalledWith("/"));
    expect(puts(utils.calls).slice(before).map((c) => c.path)).toEqual(["/me/tutor-profile", "/me/buddy-profile"]);
  });

  it("UM03 a 401 on save shows no alert of its own (AC-6)", async () => {
    const utils = await open({}, { "PUT /me/tutor-profile": [() => fail(401)] });

    fireEvent.click(utils.getByRole("button", { name: "ใช้สองคนนี้" }));

    await waitFor(() => expect(go).toHaveBeenCalled());
    expect(utils.queryByRole("alert")).toBeNull();
    expect(utils.navigate).not.toHaveBeenCalled();
  });

  it("UM05 describe-it-myself goes to the custom page with the picks and saves nothing (AC-8)", async () => {
    const utils = await open();

    fireEvent.click(radio(utils.tutors, new RegExp(concise.params.name)));
    fireEvent.click(radio(utils.buddies, /ไม่เอาเพื่อน/));
    fireEvent.click(utils.getByRole("button", { name: "ปรับเอง" }));

    expect(utils.navigate).toHaveBeenCalledWith(`/setup/crew/custom?tutor=${concise.id}&buddy=none`);
    expect(puts(utils.calls)).toHaveLength(0);
  });

  it("UM03 pressing use-these again or submitting again while saving sends one tutor PUT (AC-9)", async () => {
    let finish!: (r: Response) => void;
    const utils = await open(
      {},
      { "PUT /me/tutor-profile": [() => new Promise((r) => (finish = r))], "PUT /me/buddy-profile": [ok] },
    );

    fireEvent.click(utils.getByRole("button", { name: "ใช้สองคนนี้" }));
    await waitFor(() => expect(puts(utils.calls)).toHaveLength(1));
    fireEvent.click(utils.getByRole("button", { name: "กำลังบันทึก…" }));
    const form = utils.tutors.closest("form");
    if (form) fireEvent.submit(form);

    finish(ok());
    await waitFor(() => expect(utils.navigate).toHaveBeenCalled());
    expect(puts(utils.calls).filter((c) => c.path === "/me/tutor-profile")).toHaveLength(1);
  });
});

describe("CrewPicker · a11y", () => {
  it("NFR-A1 tutors and buddies are radios in named groups (AC-a11y)", async () => {
    const { tutors, buddies } = await open();

    expect(tutors.tagName).toBe("FIELDSET");
    expect(buddies.tagName).toBe("FIELDSET");
    expect(within(tutors).getAllByRole("radio")).toHaveLength(3);
    expect(within(buddies).getAllByRole("radio")).toHaveLength(3);
  });
});
