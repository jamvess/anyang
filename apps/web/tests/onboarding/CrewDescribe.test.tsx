import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loginRedirect } from "@/lib/auth";
import { CrewDescribe } from "@/components/onboarding/CrewDescribe";
import presets from "../fixtures/personas/presets.json";

// Spec: specs/features/platform/onboarding-crew.md §2.2 (S05, S30) · AC-10 to AC-21, AC-a11y.
// Interfaces expected (built by /implement-feature): components/onboarding/CrewDescribe.tsx
// CrewDescribe({ navigate, tutor?, buddy? }) — ids from the page's query (`buddy` may be "none");
// reads GET /personas/presets, previews with POST /personas/extract, saves PUT /me/tutor-profile
// then PUT /me/buddy-profile through apiFetch; texts in components/onboarding/strings.ts.

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-5" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const API = "http://api.test";
const TUTOR_BOX = "ติวเตอร์ที่อยากได้";
const BUDDY_BOX = "เพื่อนติวที่อยากได้";
const [, concise, funny] = presets.tutors;
const [curious] = presets.buddies;
const TUTOR_TEXT = "อยากได้พี่ผู้หญิงชื่อพี่ตาล พูดสั้นๆ ตรงประเด็น เสียงพูดเร็วนิดนึง";
const BUDDY_TEXT = "เพื่อนชื่อมีน ชอบถามเวลาไม่เข้าใจ หยาบได้นิดหน่อย";
const tutorDraft = { params: { ...concise.params }, refused: [] as string[], sample: "ผิดนะน้อง เครื่องหมายหลุด เดี๋ยวทำให้ดู" };
const buddyDraft = { params: { ...curious.params }, refused: ["พูดหยาบ"], sample: "เดี๋ยวดิ ตรงนี้ทำไมเป็นลบอะ" };

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const fail = (status: number, message?: string) =>
  json({ error: message === undefined ? { code: "x" } : { code: "x", message } }, status);

type Call = { method: string; path: string; init: RequestInit };
type Reply = () => Response | Promise<Response>;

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
const of = (calls: Call[], method: string, path: string) => calls.filter((c) => c.method === method && c.path === path);
const bodyOf = (call: Call) => JSON.parse(String(call.init.body));

async function open(props: { tutor?: string; buddy?: string }, routes: Record<string, Reply[]> = {}) {
  const calls = mockApi({ "GET /personas/presets": [() => json(presets)], ...routes });
  const navigate = vi.fn();
  const utils = render(<CrewDescribe navigate={navigate} {...props} />);
  const tutorBox = (await utils.findByLabelText(TUTOR_BOX)) as HTMLTextAreaElement;
  return { ...utils, calls, navigate, tutorBox };
}
/** The preview button of a section: the first for the tutor, the second for the buddy. */
const previewButtons = (utils: ReturnType<typeof render>) =>
  utils.getAllByRole("button", { name: /^(ดูตัวอย่าง|กำลังแปลง…)$/ }) as HTMLButtonElement[];
const saveButton = (utils: ReturnType<typeof render>) =>
  utils.getByRole("button", { name: /^(บันทึกแล้วไปต่อ|กำลังบันทึก…)$/ }) as HTMLButtonElement;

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

describe("CrewDescribe · page", () => {
  it("UM05 two boxes with their hints; preview and save are off while empty (AC-10 · AC-a11y)", async () => {
    const utils = await open({ tutor: concise.id, buddy: curious.id });

    const buddyBox = utils.getByLabelText(BUDDY_BOX);
    for (const box of [utils.tutorBox, buddyBox]) {
      const ids = (box.getAttribute("aria-describedby") ?? "").split(" ").filter(Boolean);
      expect(ids.length).toBeGreaterThan(0);
      const hint = ids.map((id) => document.getElementById(id)?.textContent ?? "").join(" ");
      expect(hint).toContain("ชื่อ และให้เรียกเราว่าอะไร");
    }
    expect(utils.getAllByText("ลองเล่าเรื่องพวกนี้").length).toBe(2);
    expect(previewButtons(utils)).toHaveLength(2);
    previewButtons(utils).forEach((b) => expect(b.disabled).toBe(true));
    expect(saveButton(utils).disabled).toBe(true);

    fireEvent.change(utils.tutorBox, { target: { value: "   " } });
    expect(previewButtons(utils)[0].disabled).toBe(true);
  });

  it("UM05 no buddy chosen: no buddy box (AC-11)", async () => {
    const utils = await open({ tutor: concise.id, buddy: "none" });

    expect(utils.queryByLabelText(BUDDY_BOX)).toBeNull();
    expect(previewButtons(utils)).toHaveLength(1);
  });

  it("UM05 back goes to the picker with the same picks and saves nothing (AC-20)", async () => {
    const utils = await open({ tutor: funny.id, buddy: "none" });

    fireEvent.click(utils.getByRole("button", { name: "ย้อนกลับ" }));

    expect(utils.navigate).toHaveBeenCalledWith(`/setup/crew?tutor=${funny.id}&buddy=none`);
    expect(utils.calls.filter((c) => c.method === "PUT")).toHaveLength(0);
  });
});

describe("CrewDescribe · preview", () => {
  it("UM05 UM07 preview sends the text and the base preset, shows converting, then the sample (AC-12)", async () => {
    let finish!: (r: Response) => void;
    const utils = await open(
      { tutor: concise.id, buddy: curious.id },
      { "POST /personas/extract": [() => new Promise((r) => (finish = r))] },
    );

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);

    await waitFor(() => expect(of(utils.calls, "POST", "/personas/extract")).toHaveLength(1));
    const call = of(utils.calls, "POST", "/personas/extract")[0];
    expect(bodyOf(call)).toEqual({ kind: "tutor", description: TUTOR_TEXT, base_preset_id: concise.id });
    expect(new Headers(call.init.headers).get("Authorization")).toBe("Bearer t-5");
    expect(utils.getByRole("button", { name: "กำลังแปลง…" })).toHaveProperty("disabled", true);

    finish(json(tutorDraft));
    const status = await utils.findByRole("status");
    expect(status.textContent).toContain("พี่ตาล จะพูดประมาณนี้");
    expect(status.textContent).toContain(tutorDraft.sample);
    expect(utils.queryByText(/ทำให้ไม่ได้/)).toBeNull();
  });

  it("UM05 refused parts show in a cannot-do box, not an alert (AC-13)", async () => {
    const utils = await open(
      { tutor: concise.id, buddy: curious.id },
      { "POST /personas/extract": [() => json({ ...tutorDraft, refused: ["ปรับความเร็วเสียง", "พูดหยาบ"] })] },
    );

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);

    expect(await utils.findByText("ทำให้ไม่ได้: ปรับความเร็วเสียง · พูดหยาบ")).toBeTruthy();
    expect(utils.queryByRole("alert")).toBeNull();
    expect(saveButton(utils).disabled).toBe(false);
  });

  it("UM07 editing the text after a preview drops the preview and turns save off (AC-14)", async () => {
    const utils = await open({ tutor: concise.id, buddy: curious.id }, { "POST /personas/extract": [() => json(tutorDraft)] });

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);
    await utils.findByRole("status");
    expect(saveButton(utils).disabled).toBe(false);

    fireEvent.change(utils.tutorBox, { target: { value: `${TUTOR_TEXT} ใจดีด้วย` } });

    expect(utils.queryByText("พี่ตาล จะพูดประมาณนี้")).toBeNull();
    expect(saveButton(utils).disabled).toBe(true);
    expect(utils.getByText('กด "ดูตัวอย่าง" ก่อนบันทึก')).toBeTruthy();
  });

  it("UM05 E5 a 503 shows the API's message, retry and use-presets; the text stays; retry sends it again (AC-17)", async () => {
    const message = "ตอนนี้แปลงคำบรรยายไม่ได้ ลองใหม่ หรือใช้แบบสำเร็จรูปที่เลือกไว้";
    const utils = await open(
      { tutor: concise.id, buddy: curious.id },
      { "POST /personas/extract": [() => fail(503, message), () => json(tutorDraft)] },
    );

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain(message);
    expect(utils.getByRole("button", { name: "ใช้แบบสำเร็จรูปที่เลือกไว้" })).toBeTruthy();
    expect(utils.tutorBox.value).toBe(TUTOR_TEXT);

    fireEvent.click(utils.getByRole("button", { name: "ลองใหม่" }));
    await utils.findByRole("status");
    const sent = of(utils.calls, "POST", "/personas/extract").map(bodyOf);
    expect(sent).toHaveLength(2);
    expect(sent[1]).toEqual(sent[0]);
  });

  it.each([
    ["a 503 with no message", () => fail(503)],
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch"))],
  ])("UM05 E5 %s shows the page's own cannot-convert text (AC-17)", async (_what, reply) => {
    const utils = await open({ tutor: concise.id, buddy: curious.id }, { "POST /personas/extract": [reply as Reply] });

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain("ตอนนี้แปลงไม่ได้ ลองใหม่ หรือใช้แบบสำเร็จรูปที่เลือกไว้ก่อนก็ได้");
  });

  it.each([
    ["a 422 with a message", () => fail(422, "text is over 2000 characters"), "text is over 2000 characters"],
    ["a 429 with a message", () => fail(429, "ส่งถี่เกินไป รอสักครู่"), "ส่งถี่เกินไป รอสักครู่"],
    ["a 422 with no message", () => fail(422), "แปลงไม่ได้ ลองแก้คำบรรยายแล้วลองใหม่"],
  ])("UM05 %s shows that text and no use-presets button (AC-19)", async (_what, reply, shown) => {
    const utils = await open({ tutor: concise.id, buddy: curious.id }, { "POST /personas/extract": [reply as Reply] });

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain(shown);
    expect(utils.queryByRole("button", { name: "ใช้แบบสำเร็จรูปที่เลือกไว้" })).toBeNull();
  });
});

describe("CrewDescribe · save", () => {
  it("UM05 UM07 saves the tutor's preview with its text and the buddy's base preset, then goes home (AC-15)", async () => {
    const utils = await open(
      { tutor: concise.id, buddy: curious.id },
      { "POST /personas/extract": [() => json(tutorDraft)], "PUT /me/tutor-profile": [ok], "PUT /me/buddy-profile": [ok] },
    );

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);
    await utils.findByRole("status");
    fireEvent.click(saveButton(utils));

    await waitFor(() => expect(utils.navigate).toHaveBeenCalledWith("/"));
    const tutorPut = of(utils.calls, "PUT", "/me/tutor-profile");
    const buddyPut = of(utils.calls, "PUT", "/me/buddy-profile");
    expect(bodyOf(tutorPut[0])).toEqual({ params: tutorDraft.params, description: TUTOR_TEXT });
    expect(bodyOf(buddyPut[0])).toEqual({ enabled: true, params: curious.params, description: null });
    expect(utils.calls.findIndex((c) => c.path === "/me/tutor-profile")).toBeLessThan(
      utils.calls.findIndex((c) => c.path === "/me/buddy-profile"),
    );
  });

  it("UM07 both written: save waits for both previews, then sends both texts (AC-16)", async () => {
    const utils = await open(
      { tutor: concise.id, buddy: curious.id },
      {
        "POST /personas/extract": [() => json(tutorDraft), () => json(buddyDraft)],
        "PUT /me/tutor-profile": [ok],
        "PUT /me/buddy-profile": [ok],
      },
    );

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.change(utils.getByLabelText(BUDDY_BOX), { target: { value: BUDDY_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);
    await utils.findByText("พี่ตาล จะพูดประมาณนี้", { exact: false });
    expect(saveButton(utils).disabled).toBe(true);

    fireEvent.click(previewButtons(utils)[1]);
    await utils.findByText("ทำให้ไม่ได้: พูดหยาบ");
    expect(bodyOf(of(utils.calls, "POST", "/personas/extract")[1])).toEqual({
      kind: "buddy",
      description: BUDDY_TEXT,
      base_preset_id: curious.id,
    });
    expect(saveButton(utils).disabled).toBe(false);
    fireEvent.click(saveButton(utils));

    await waitFor(() => expect(utils.navigate).toHaveBeenCalledWith("/"));
    expect(bodyOf(of(utils.calls, "PUT", "/me/tutor-profile")[0])).toEqual({
      params: tutorDraft.params,
      description: TUTOR_TEXT,
    });
    expect(bodyOf(of(utils.calls, "PUT", "/me/buddy-profile")[0])).toEqual({
      enabled: true,
      params: buddyDraft.params,
      description: BUDDY_TEXT,
    });
  });

  it.each([
    ["a buddy", { tutor: concise.id, buddy: curious.id }, { enabled: true, params: curious.params, description: null }],
    ["no buddy", { tutor: concise.id, buddy: "none" }, { enabled: false, params: null, description: null }],
  ])("UM05 E5 use-presets with %s saves the base presets and goes home (AC-18)", async (_what, props, buddyBody) => {
    const utils = await open(props, {
      "POST /personas/extract": [() => fail(503, "ล่ม")],
      "PUT /me/tutor-profile": [ok],
      "PUT /me/buddy-profile": [ok],
    });

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);
    fireEvent.click(await utils.findByRole("button", { name: "ใช้แบบสำเร็จรูปที่เลือกไว้" }));

    await waitFor(() => expect(utils.navigate).toHaveBeenCalledWith("/"));
    expect(bodyOf(of(utils.calls, "PUT", "/me/tutor-profile")[0])).toEqual({ params: concise.params, description: null });
    expect(bodyOf(of(utils.calls, "PUT", "/me/buddy-profile")[0])).toEqual(buddyBody);
  });

  it("UM05 a failed save shows an alert and keeps the text and the preview (AC-21)", async () => {
    const utils = await open(
      { tutor: concise.id, buddy: "none" },
      { "POST /personas/extract": [() => json(tutorDraft)], "PUT /me/tutor-profile": [() => json({}, 503)] },
    );

    fireEvent.change(utils.tutorBox, { target: { value: TUTOR_TEXT } });
    fireEvent.click(previewButtons(utils)[0]);
    await utils.findByRole("status");
    fireEvent.click(saveButton(utils));

    const alert = await utils.findByRole("alert");
    expect(alert.textContent).toContain("บันทึกไม่ได้ตอนนี้ ลองใหม่อีกครั้ง");
    expect(utils.tutorBox.value).toBe(TUTOR_TEXT);
    expect(utils.getByText("พี่ตาล จะพูดประมาณนี้", { exact: false })).toBeTruthy();
    expect(utils.navigate).not.toHaveBeenCalled();
  });
});
