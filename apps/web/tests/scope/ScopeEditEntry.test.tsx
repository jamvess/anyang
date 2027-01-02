import { Activity } from "react";
import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScopeChanges } from "@/components/scope/ScopeChanges";
import { ScopeReview } from "@/components/scope/ScopeReview";
import scopeFixture from "../fixtures/scope/scope-s12.json";
import {
  API,
  CHANGES,
  CHAT,
  PREP,
  ROOM,
  SCOPE,
  W,
  apiError,
  done,
  json,
  mockApi,
  patch,
  rowIds,
  settle,
  sseResponse,
  token,
  type Handler,
} from "./scopeChatHelpers";

// Spec: specs/features/scope/scope-edit-entry.md §2.2, §2.3 · AC-5 to AC-13, AC-17 to AC-19, AC-tenant.
// Editing a scope that is already confirmed. The API sets the scope back to `draft` at the first edit.

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-8" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const EDIT_CONFIRMED = "แก้ขอบเขต";
const TITLE_CONFIRMED = "ขอบเขตที่เตรียมสอบ";
const TITLE_DRAFT = "ตรวจขอบเขตก่อนเริ่ม";
const CONFIRMED = "ยืนยันขอบเขตแล้ว";
const TO_ROOM = "ไปห้องติว";

const draft = () => json(scopeFixture);
const confirmed = () => json({ ...scopeFixture, status: "confirmed" });

/** A scope_patch with every field of a topic: a new topic (api.md "`scope_patch.changes`"). */
const MATRIX = {
  id: "t10",
  order: 10,
  name: "matrix",
  stars: 2,
  reason: "คุณขอเพิ่ม",
  source_label: "นอกเอกสาร",
  origin: "user",
};
const { id: MATRIX_ID, ...MATRIX_CHANGES } = MATRIX;
const addMatrix = () => sseResponse([patch(MATRIX_ID, MATRIX_CHANGES), token("เพิ่มให้แล้ว"), done].join(""));

/** The page inside <Activity>, as Next keeps it: `show("hidden")` leaves it, `show("visible")` comes back. */
async function open(routes: Record<string, Handler | Handler[]> = {}, startEditing = false) {
  const api = mockApi({ [SCOPE]: confirmed, ...routes });
  const navigate = vi.fn();
  const page = (mode: "visible" | "hidden") => (
    <Activity mode={mode}>
      <ScopeReview prepId={PREP} navigate={navigate} startEditing={startEditing} />
    </Activity>
  );
  const utils = render(page("visible"));
  await waitFor(() => expect(utils.queryByText("กำลังโหลดขอบเขต…")).toBeNull());
  const show = (mode: "visible" | "hidden") => utils.rerender(page(mode));
  return { ...utils, api, navigate, show };
}

type Utils = Awaited<ReturnType<typeof open>>;

async function press(u: Utils, name: string) {
  await act(async () => void fireEvent.click(u.getByRole("button", { name })));
  await settle();
}

async function send(u: Utils, text: string) {
  await act(async () => void fireEvent.change(u.getByRole("textbox", { name: W.input }), { target: { value: text } }));
  await press(u, W.send);
}

function expectReadOnly(u: Utils) {
  expect(u.getByRole("heading", { name: TITLE_CONFIRMED })).toBeTruthy();
  expect(u.getByText(CONFIRMED)).toBeTruthy();
  expect(u.getByRole("link", { name: TO_ROOM }).getAttribute("href")).toBe(ROOM);
  expect(u.getByRole("button", { name: EDIT_CONFIRMED })).toHaveProperty("disabled", false);
  expect(u.queryByRole("button", { name: W.edit })).toBeNull();
  expect(u.queryByRole("button", { name: W.confirm })).toBeNull();
  expect(u.queryByRole("textbox", { name: W.input })).toBeNull();
}

function expectEditing(u: Utils) {
  expect(u.getByRole("heading", { name: W.liveTitle })).toBeTruthy();
  expect(u.getByRole("textbox", { name: W.input })).toBeTruthy();
  expect(u.getByRole("button", { name: W.finish })).toBeTruthy();
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("Scope page · editing a confirmed scope", () => {
  it("SM06 a confirmed scope is read-only with a button to edit it (AC-5)", async () => {
    const u = await open();

    expectReadOnly(u);
  });

  it("SM06 a draft scope keeps its own title and buttons (AC-6)", async () => {
    const u = await open({ [SCOPE]: draft });

    expect(u.getByRole("heading", { name: TITLE_DRAFT })).toBeTruthy();
    expect(u.queryByRole("button", { name: EDIT_CONFIRMED })).toBeNull();
    expect(u.getByRole("button", { name: W.edit })).toBeTruthy();
    expect(u.getByRole("button", { name: W.confirm })).toBeTruthy();
  });

  it("SM06 the button opens the chat edit without a request (AC-7)", async () => {
    const u = await open();
    const before = u.api.calls.length;

    await press(u, EDIT_CONFIRMED);

    expectEditing(u);
    expect(u.api.calls.length).toBe(before);
  });

  it("SM06 SM07 a topic added in the chat shows in the list and the chat stays open (AC-8)", async () => {
    const u = await open({ [CHAT]: addMatrix });
    await press(u, EDIT_CONFIRMED);

    await send(u, "เพิ่มเรื่อง matrix");

    expect(u.api.count(CHAT)).toBe(1);
    expect(rowIds(u.container)).toContain(MATRIX_ID);
    expect(u.getByText(`${MATRIX.order} · ${MATRIX.name}`)).toBeTruthy();
    expectEditing(u);
  });

  it("SM06 the chat stays open when the list is read again as a draft (AC-8)", async () => {
    // A patch for a topic the page does not know makes it read the scope again (scope-chat-web.md §2.3 item 3).
    const edited = () => json({ ...scopeFixture, topics: [...scopeFixture.topics, MATRIX] });
    const u = await open({
      [SCOPE]: [confirmed, edited],
      [CHAT]: () => sseResponse([patch(MATRIX_ID, { stars: 3 }), token("โอเค"), done].join("")),
    });
    await press(u, EDIT_CONFIRMED);

    await send(u, "เพิ่มเรื่อง matrix");

    await waitFor(() => expect(rowIds(u.container)).toContain(MATRIX_ID));
    expect(u.api.count(SCOPE)).toBe(2);
    expectEditing(u);
  });

  it("SM08 finishing goes to the page of changes (AC-9)", async () => {
    const u = await open({ [CHAT]: addMatrix });
    await press(u, EDIT_CONFIRMED);
    await send(u, "เพิ่มเรื่อง matrix");

    await press(u, W.finish);

    expect(u.navigate).toHaveBeenCalledExactlyOnceWith(`/preps/${PREP}/scope/changes`);
  });

  it("SM09 shown again after finishing and confirming, the page is read-only (AC-10)", async () => {
    const u = await open({ [CHAT]: addMatrix });
    await press(u, EDIT_CONFIRMED);
    await send(u, "เพิ่มเรื่อง matrix");
    await press(u, W.finish);

    u.show("hidden");
    u.show("visible");

    await waitFor(() => expect(u.api.count(SCOPE)).toBe(2));
    await settle();
    expectReadOnly(u);
  });

  it("SM09 ?edit=1 on a confirmed scope is read-only until the button is pressed (AC-11)", async () => {
    const u = await open({}, true);
    expectReadOnly(u);

    await press(u, EDIT_CONFIRMED);

    expectEditing(u);
  });

  it("SM06 the hint under the unmatched questions names the button that is on the page (AC-13)", async () => {
    const hint = (button: string) => `ถ้าข้อนี้ควรอยู่ในขอบเขต กด “${button}” แล้วบอก AI`;
    const u = await open();
    expect(u.getByText(hint(EDIT_CONFIRMED))).toBeTruthy();
    expect(u.queryByText(hint(W.edit))).toBeNull();
    cleanup();

    const d = await open({ [SCOPE]: draft });
    expect(d.getByText(hint(W.edit))).toBeTruthy();
    expect(d.queryByText(hint(EDIT_CONFIRMED))).toBeNull();
  });

  it("SM09 finishing with nothing changed leads back to the room, with nothing to confirm (AC-12)", async () => {
    mockApi({ [SCOPE]: confirmed, [CHANGES]: () => json([]) });
    const u = render(<ScopeChanges prepId={PREP} navigate={vi.fn()} />);

    expect(await u.findByText("ยังไม่ได้แก้อะไร")).toBeTruthy();
    expect(u.getByRole("link", { name: TO_ROOM }).getAttribute("href")).toBe(ROOM);
    expect(u.queryByRole("button", { name: "ยืนยัน แล้วเริ่มติว" })).toBeNull();
  });

  it("SM09 leaving the chat without finishing: the page shown again is read-only (AC-17)", async () => {
    const u = await open();
    await press(u, EDIT_CONFIRMED);
    expectEditing(u);

    await act(async () => u.show("hidden"));
    await act(async () => u.show("visible"));

    await waitFor(() => expect(u.api.count(SCOPE)).toBe(2));
    await settle();
    expectReadOnly(u);
  });

  it("SM09 after an edit the page no longer says confirmed, even when reading it again fails (AC-18)", async () => {
    const u = await open({ [SCOPE]: [confirmed, apiError(503, "unavailable")], [CHAT]: addMatrix });
    await press(u, EDIT_CONFIRMED);
    await send(u, "เพิ่มเรื่อง matrix");
    await press(u, W.finish);

    await act(async () => u.show("hidden"));
    await act(async () => u.show("visible"));

    await waitFor(() => expect(u.api.count(SCOPE)).toBe(2));
    await settle();
    expect(rowIds(u.container)).toContain(MATRIX_ID);
    expect(u.queryByText(CONFIRMED)).toBeNull();
    expect(u.getByRole("button", { name: W.confirm })).toBeTruthy();
  });

  it("PM08 a confirmed scope asks for no self-rating, also while editing it (AC-19)", async () => {
    // GET /scope does not send the learner's stars: after practice, one star on every topic would be wrong.
    const hint = "ให้ดาวตัวเอง · 1 = ยังไม่แม่น 5 = แม่นมาก";
    const u = await open({ [CHAT]: addMatrix });
    const expectNoStars = () => {
      expect(rowIds(u.container).length).toBeGreaterThan(0);
      expect(u.queryAllByRole("radio")).toHaveLength(0);
      expect(u.queryByText(hint)).toBeNull();
    };
    expectNoStars();

    await press(u, EDIT_CONFIRMED);
    expectNoStars();
    // The edit makes the scope a draft; the learner has practised all the same.
    await send(u, "เพิ่มเรื่อง matrix");
    expectNoStars();
    cleanup();

    const d = await open({ [SCOPE]: draft });
    expect(d.getAllByRole("radio").length).toBeGreaterThan(0);
    expect(d.getByText(hint)).toBeTruthy();
  });

  it("SA06 a prep of another tenant shows not found and no way to edit (AC-tenant)", async () => {
    const u = await open({ [SCOPE]: apiError(404, "not_found") });

    expect(u.getByText("ไม่พบการเตรียมสอบนี้")).toBeTruthy();
    expect(u.queryByRole("button", { name: EDIT_CONFIRMED })).toBeNull();
  });
});
