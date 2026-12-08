import { Activity } from "react";
import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DeleteAccount } from "@/components/settings/DeleteAccount";
import { loginRedirect } from "@/lib/auth";

// Spec: specs/features/platform/delete-account.md §2.2, §2.3 · AC-2 to AC-11 (UM-10).
// Interfaces expected (built by /implement-feature):
// - components/settings/DeleteAccount.tsx: DeleteAccount({ navigate }) · DELETE /me through apiFetch
// - texts in components/settings/deleteStrings.ts

const API = "http://api.test";
const ME = `${API}/me`;

const supabase = vi.hoisted(() => ({
  auth: {
    getSession: vi.fn(),
    signOut: vi.fn(),
  },
}));
vi.mock("@/lib/supabase", () => ({ createClient: () => supabase }));

const W = {
  title: "ลบบัญชี",
  lost: "การเตรียมสอบทุกรายการ",
  noUndo: "ลบแล้วกู้คืนไม่ได้",
  input: "พิมพ์ “ลบบัญชี” เพื่อยืนยัน",
  phrase: "ลบบัญชี",
  button: "ลบบัญชีถาวร",
  busy: "กำลังลบ…",
  cancel: "ยกเลิก",
  stub: "ระบบยังลบบัญชีไม่ได้จริงตอนนี้ ข้อมูลของคุณยังอยู่ครบ",
  failed: "ลบบัญชีไม่สำเร็จ ข้อมูลยังอยู่ครบ ลองอีกครั้งนะ",
} as const;

const noContent = (headers: Record<string, string> = {}) => () => new Response(null, { status: 204, headers });
const stubbed = noContent({ "X-Stub": "true" });
const error = (status: number, code: string) => () =>
  new Response(JSON.stringify({ error: { code, message: "x" } }), {
    status,
    headers: { "Content-Type": "application/json" },
  });

type Handler = () => Response | Promise<Response>;

function mockMe(...handlers: Handler[]) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    expect(String(input)).toBe(ME);
    expect((init.method ?? "GET").toUpperCase()).toBe("DELETE");
    const next = handlers.shift();
    if (!next) throw new Error("no more responses for DELETE /me");
    return next();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function open(...handlers: Handler[]) {
  const fetchMock = mockMe(...handlers);
  const navigate = vi.fn();
  const page = (mode: "visible" | "hidden") => (
    <Activity mode={mode}>
      <DeleteAccount navigate={navigate} />
    </Activity>
  );
  const utils = render(page("visible"));
  const hideAndShow = () => {
    utils.rerender(page("hidden"));
    utils.rerender(page("visible"));
  };
  return { ...utils, fetchMock, navigate, hideAndShow };
}

type Utils = ReturnType<typeof open>;
const box = (u: Utils) => u.getByLabelText(W.input) as HTMLInputElement;
const button = (u: Utils) => u.getByRole("button", { name: W.button }) as HTMLButtonElement;
const type = (u: Utils, text: string) => act(async () => void fireEvent.change(box(u), { target: { value: text } }));
/** Let the promises of a finished request settle (the token is read before the request goes out). */
const settle = () => act(async () => new Promise((r) => setTimeout(r, 0)));

let toLogin: ReturnType<typeof vi.fn<(href: string) => void>>;

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  supabase.auth.getSession.mockResolvedValue({ data: { session: { access_token: "t-1" } }, error: null });
  supabase.auth.signOut.mockResolvedValue({ error: null });
  toLogin = vi.fn<(href: string) => void>();
  vi.spyOn(loginRedirect, "go").mockImplementation(toLogin);
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

describe("delete account page", () => {
  it("UM10 shows what is lost, the typed confirmation and a disabled button (AC-2)", () => {
    const u = open();

    expect(u.getByRole("heading", { name: W.title })).toBeTruthy();
    expect(u.getByText(W.lost, { exact: false })).toBeTruthy();
    expect(u.getByText(W.noUndo, { exact: false })).toBeTruthy();
    expect(box(u).value).toBe("");
    expect(button(u).disabled).toBe(true);
    expect(u.getByRole("link", { name: W.cancel }).getAttribute("href")).toBe("/");
  });

  it.each([
    ["ลบ", true],
    ["ลบบัญชีนะ", true],
    ["delete", true],
    ["ลบบัญชี", false],
    ["  ลบบัญชี  ", false],
  ])("UM10 typing %j leaves the button disabled = %s (AC-3)", async (text, disabled) => {
    const u = open();

    await type(u, text);

    expect(button(u).disabled).toBe(disabled);
  });

  it("UM10 Enter with the button disabled sends nothing (AC-4)", async () => {
    const u = open();
    await type(u, "ลบ");

    await act(async () => void fireEvent.submit(box(u).form!));
    await settle();

    expect(u.fetchMock).not.toHaveBeenCalled();
  });
});

describe("deleting", () => {
  it("UM10 a real 204 deletes once, signs out this browser and opens the login page (AC-5)", async () => {
    const u = open(noContent());
    await type(u, W.phrase);

    await act(async () => void fireEvent.click(button(u)));
    await settle();

    expect(u.fetchMock).toHaveBeenCalledTimes(1);
    expect(supabase.auth.signOut).toHaveBeenCalledWith({ scope: "local" });
    expect(u.navigate).toHaveBeenCalledWith("/login?deleted=1");
  });

  it("UM10 a failed sign-out after a 204 still opens the login page (AC-6)", async () => {
    supabase.auth.signOut.mockRejectedValue(new Error("network"));
    const u = open(noContent());
    await type(u, W.phrase);

    await act(async () => void fireEvent.click(button(u)));
    await settle();

    expect(u.navigate).toHaveBeenCalledWith("/login?deleted=1");
  });

  it("UM10 a stub 204 says nothing was deleted and keeps the user signed in (AC-7)", async () => {
    const u = open(stubbed);
    await type(u, W.phrase);

    await act(async () => void fireEvent.click(button(u)));
    await settle();

    expect(supabase.auth.signOut).not.toHaveBeenCalled();
    expect(u.navigate).not.toHaveBeenCalled();
    expect(u.getByRole("status").textContent).toContain(W.stub);
    expect(box(u).value).toBe("");
    expect(button(u).disabled).toBe(true);
  });

  it("UM10 while deleting, nothing can be pressed twice and cancel is gone (AC-8)", async () => {
    let release!: (r: Response) => void;
    const u = open(() => new Promise<Response>((r) => (release = r)));
    await type(u, W.phrase);

    await act(async () => void fireEvent.click(button(u)));
    await settle();
    const busy = u.getByRole("button", { name: W.busy }) as HTMLButtonElement;
    expect(busy.disabled).toBe(true);
    expect(box(u).disabled).toBe(true);
    expect(u.queryByRole("link", { name: W.cancel })).toBeNull();

    await act(async () => void fireEvent.click(busy));
    await act(async () => void fireEvent.submit(box(u).form!));
    await act(async () => release(new Response(null, { status: 204 })));
    await settle();

    expect(u.fetchMock).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["503", error(503, "db_unavailable")],
    ["network", () => Promise.reject(new TypeError("Failed to fetch"))],
  ])("UM10 a %s failure keeps the data, the typed word and lets the user try again (AC-9)", async (_, failure) => {
    const u = open(failure as Handler);
    await type(u, W.phrase);

    await act(async () => void fireEvent.click(button(u)));
    await settle();

    expect(u.getByRole("alert").textContent).toContain(W.failed);
    expect(box(u).value).toBe(W.phrase);
    expect(button(u).disabled).toBe(false);
    expect(u.navigate).not.toHaveBeenCalled();
    expect(supabase.auth.signOut).not.toHaveBeenCalled();
  });

  it("UM10 on 401 the page leaves for login with no error and the button stays locked (AC-10)", async () => {
    const u = open(error(401, "unauthorized"));
    await type(u, W.phrase);

    await act(async () => void fireEvent.click(button(u)));
    await settle();

    await waitFor(() => expect(toLogin).toHaveBeenCalled());
    expect(u.queryByRole("alert")).toBeNull();
    expect((u.getByRole("button", { name: W.busy }) as HTMLButtonElement).disabled).toBe(true);
  });

  it.each([
    ["stub", stubbed],
    ["failure", error(503, "db_unavailable")],
  ])("UM10 after a %s the page shown again starts clean (AC-11)", async (_, handler) => {
    const u = open(handler);
    await type(u, W.phrase);
    await act(async () => void fireEvent.click(button(u)));
    await settle();

    u.hideAndShow();
    await settle();

    expect(u.queryByRole("alert")).toBeNull();
    expect(u.queryByText(W.stub)).toBeNull();
    expect(box(u).value).toBe("");
    expect(button(u).disabled).toBe(true);
  });
});
