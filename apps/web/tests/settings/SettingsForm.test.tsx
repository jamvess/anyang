import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loginRedirect } from "@/lib/auth";
import { SettingsForm } from "@/components/settings/SettingsForm";

// Spec: specs/features/platform/settings-page.md §2.1 · AC-1 to AC-11, AC-a11y, AC-tenant.
// Interfaces expected (built by /implement-feature): components/settings/SettingsForm.tsx
// SettingsForm() reads GET /me/profile and saves PATCH /me/profile through apiFetch;
// texts in components/settings/strings.ts. The page never checks the name rule itself (§10 item 1);
// a 422 shows the API's Thai message (changed 1 Dec · May ok · §10).

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-9" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const API = "http://api.test";
const LABEL = "ชื่อที่ให้ติวเตอร์เรียก";

const profile = (nickname: string | null) => ({
  nickname,
  education_level: null,
  explain_language: "th",
  auto_read: false,
  setup_step: "crew",
});
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const error = (status: number, code: string, message = "x") => json({ error: { code, message } }, status);
// The Thai message the API sends for a refused name (display-name.md §2.3 item 1b); the page shows it as it is.
const NAME_RULE = "ชื่อใช้ได้แค่ตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง ยาวไม่เกิน 20 ตัว (นับสระและวรรณยุกต์ด้วย)";
const FALLBACK = "ชื่อใช้ได้เฉพาะตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง และต้องไม่ยาวเกินไป";

type Call = { url: string; init: RequestInit };
type Reply = () => Response | Promise<Response>;

/** One reply per request, in order; every request is recorded. */
function mockApi(...replies: Reply[]) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
      calls.push({ url: String(input), init });
      const next = replies.shift();
      if (!next) throw new Error(`no reply left for ${init.method ?? "GET"} ${String(input)}`);
      return next();
    }),
  );
  return calls;
}
const patches = (calls: Call[]) => calls.filter((c) => c.init.method === "PATCH");
const bodyOf = (call: Call) => JSON.parse(String(call.init.body));

async function openLoaded(nickname: string | null, ...afterLoad: Reply[]) {
  const calls = mockApi(() => json(profile(nickname)), ...afterLoad);
  const utils = render(<SettingsForm />);
  const field = (await utils.findByLabelText(LABEL)) as HTMLInputElement;
  return { ...utils, calls, field };
}
const save = (utils: ReturnType<typeof render>) =>
  fireEvent.click(utils.getByRole("button", { name: "บันทึก" }));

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

describe("SettingsForm · load", () => {
  it("UM09 shows loading, then the saved name, a save button and a link home (AC-1 · AC-tenant)", async () => {
    let finish!: (r: Response) => void;
    const calls = mockApi(() => new Promise((r) => (finish = r)));
    const utils = render(<SettingsForm />);

    expect(utils.getByText("กำลังโหลด…")).toBeTruthy();
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0].url).toBe(`${API}/me/profile`);
    expect(calls[0].init.method ?? "GET").toBe("GET");
    expect(new Headers(calls[0].init.headers).get("Authorization")).toBe("Bearer t-9");

    finish(json(profile("ปาล์ม")));
    const field = (await utils.findByLabelText(LABEL)) as HTMLInputElement;
    expect(field.value).toBe("ปาล์ม");
    expect(utils.getByRole("button", { name: "บันทึก" })).toBeTruthy();
    expect(utils.getByRole("link", { name: "กลับหน้าหลัก" }).getAttribute("href")).toBe("/");
    expect(utils.getByRole("heading", { name: "ตั้งค่า" })).toBeTruthy();
  });

  it("UM08 no name yet: an empty field with the placeholder คุณ and the hint tied to it (AC-2)", async () => {
    const { field, getByText } = await openLoaded(null);

    expect(field.value).toBe("");
    expect(field.getAttribute("placeholder")).toBe("คุณ");
    const hint = getByText('เว้นว่างไว้ ติวเตอร์จะเรียกว่า "คุณ"');
    expect(hint.id).not.toBe("");
    expect(field.getAttribute("aria-describedby")?.split(" ")).toContain(hint.id);
  });

  it("UM09 a name that breaks the rule is shown as stored, and saving it unchanged shows the rule (AC-9)", async () => {
    const utils = await openLoaded("Mary-Jane O'Neil", () => error(422, "validation_error", NAME_RULE));

    expect(utils.field.value).toBe("Mary-Jane O'Neil");
    save(utils);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain(NAME_RULE);
    expect(bodyOf(patches(utils.calls)[0])).toEqual({ nickname: "Mary-Jane O'Neil" });
  });

  it.each([
    ["a 503", () => error(503, "db_unavailable")],
    ["a 404", () => error(404, "not_found")],
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch"))],
  ])("UM09 loading fails on %s: an alert and a retry, no field; retry loads the form (AC-7)", async (_what, fail) => {
    mockApi(fail as Reply, () => json(profile("ปาล์ม")));
    const utils = render(<SettingsForm />);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain("โหลดการตั้งค่าไม่สำเร็จ");
    expect(utils.queryByLabelText(LABEL)).toBeNull();

    fireEvent.click(utils.getByRole("button", { name: "ลองอีกครั้ง" }));
    const field = (await utils.findByLabelText(LABEL)) as HTMLInputElement;
    expect(field.value).toBe("ปาล์ม");
    expect(utils.queryByRole("alert")).toBeNull();
  });

  it("UM09 a 401 on load shows no alert of its own: apiFetch goes to the login page (AC-8)", async () => {
    mockApi(() => error(401, "invalid_token"));
    const utils = render(<SettingsForm />);

    await waitFor(() => expect(go).toHaveBeenCalled());
    expect(utils.queryByRole("alert")).toBeNull();
    expect(utils.queryByText("โหลดการตั้งค่าไม่สำเร็จ")).toBeNull();
  });
});

describe("SettingsForm · save", () => {
  it("UM08 sends what was typed, untrimmed; shows saving, then the name the API kept (AC-3 · AC-tenant)", async () => {
    let finish!: (r: Response) => void;
    const utils = await openLoaded(null, () => new Promise((r) => (finish = r)));

    fireEvent.change(utils.field, { target: { value: "  ปาล์ม " } });
    save(utils);

    await waitFor(() => expect(patches(utils.calls)).toHaveLength(1));
    const call = patches(utils.calls)[0];
    expect(call.url).toBe(`${API}/me/profile`);
    expect(new Headers(call.init.headers).get("Content-Type")).toBe("application/json");
    expect(new Headers(call.init.headers).get("Authorization")).toBe("Bearer t-9");
    expect(bodyOf(call)).toEqual({ nickname: "  ปาล์ม " });
    const busy = utils.getByRole("button", { name: "กำลังบันทึก…" });
    expect(busy).toHaveProperty("disabled", true);

    finish(json(profile("ปาล์ม")));
    const status = await utils.findByRole("status");
    expect(status.textContent).toContain("บันทึกแล้ว ห้องติวที่เปิดใหม่จะใช้ชื่อนี้");
    expect(utils.field.value).toBe("ปาล์ม");
    expect(utils.getByRole("button", { name: "บันทึก" })).toHaveProperty("disabled", false);
  });

  it("UM09 clearing the name sends an empty string; a null back says the tutor says คุณ (AC-4)", async () => {
    const utils = await openLoaded("ปาล์ม", () => json(profile(null)));

    fireEvent.change(utils.field, { target: { value: "" } });
    save(utils);

    const status = await utils.findByRole("status");
    expect(status.textContent).toContain('บันทึกแล้ว ติวเตอร์จะเรียกว่า "คุณ"');
    expect(bodyOf(patches(utils.calls)[0])).toEqual({ nickname: "" });
    expect(utils.field.value).toBe("");
  });

  it.each([
    ["the API's message", () => error(422, "validation_error", NAME_RULE), NAME_RULE],
    ["the page's rule when there is no message", () => json({ error: { code: "validation_error" } }, 422), FALLBACK],
    ["the page's rule when the body is not JSON", () => new Response("bad", { status: 422 }), FALLBACK],
  ])("UM08 a 422 shows %s, keeps what was typed, and the button works again (AC-5)", async (_what, reply, shown) => {
    const utils = await openLoaded(null, reply as Reply);

    fireEvent.change(utils.field, { target: { value: "ปาล์ม!" } });
    save(utils);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain(shown);
    expect(utils.field.value).toBe("ปาล์ม!");
    expect(utils.getByRole("button", { name: "บันทึก" })).toHaveProperty("disabled", false);
    expect(utils.queryByRole("status")).toBeNull();
  });

  it.each([
    ["a 503", () => error(503, "db_unavailable")],
    ["a 404", () => error(404, "not_found")],
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch"))],
  ])("UM09 saving fails on %s: try again later, what was typed stays (AC-6)", async (_what, fail) => {
    const utils = await openLoaded(null, fail as Reply);

    fireEvent.change(utils.field, { target: { value: "ปาล์ม" } });
    save(utils);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain("บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง");
    expect(utils.field.value).toBe("ปาล์ม");
    expect(utils.getByRole("button", { name: "บันทึก" })).toHaveProperty("disabled", false);
  });

  it("UM09 a 401 on save shows no alert of its own: apiFetch goes to the login page (AC-8)", async () => {
    const utils = await openLoaded(null, () => error(401, "invalid_token"));

    fireEvent.change(utils.field, { target: { value: "ปาล์ม" } });
    save(utils);

    await waitFor(() => expect(go).toHaveBeenCalled());
    expect(utils.queryByRole("alert")).toBeNull();
  });

  it.each([
    ["saved", () => json(profile("ปาล์ม")), "status"],
    ["failed", () => error(503, "db_unavailable"), "alert"],
  ] as const)("UM09 typing again clears the %s message (AC-10)", async (_what, reply, role) => {
    const utils = await openLoaded(null, reply);

    fireEvent.change(utils.field, { target: { value: "ปาล์ม" } });
    save(utils);
    await utils.findByRole(role);

    fireEvent.change(utils.field, { target: { value: "ปาล์มม" } });
    expect(utils.queryByRole(role)).toBeNull();
  });

  it("UM09 pressing save or Enter again while saving sends one PATCH (AC-11)", async () => {
    let finish!: (r: Response) => void;
    const utils = await openLoaded(null, () => new Promise((r) => (finish = r)));

    fireEvent.change(utils.field, { target: { value: "ปาล์ม" } });
    save(utils);
    await waitFor(() => expect(patches(utils.calls)).toHaveLength(1));
    fireEvent.click(utils.getByRole("button", { name: "กำลังบันทึก…" }));
    fireEvent.submit(utils.field.closest("form")!);

    finish(json(profile("ปาล์ม")));
    await utils.findByRole("status");
    expect(patches(utils.calls)).toHaveLength(1);
  });

  it("NFR-A1 the field is inside a form, so Enter in it saves (AC-a11y)", async () => {
    const utils = await openLoaded(null, () => json(profile("ปาล์ม")));

    fireEvent.change(utils.field, { target: { value: "ปาล์ม" } });
    const form = utils.field.closest("form");
    expect(form).not.toBeNull();
    fireEvent.submit(form!);

    await utils.findByRole("status");
    expect(patches(utils.calls)).toHaveLength(1);
  });
});
