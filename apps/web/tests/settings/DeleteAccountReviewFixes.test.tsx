import { Activity } from "react";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LoginForm } from "@/components/auth/LoginForm";
import { DeleteAccount } from "@/components/settings/DeleteAccount";
import { loginRedirect } from "@/lib/auth";

// Self-review of PR #196 (delete-account.md · UM-10): fixes not covered by the reviewed tests.

const API = "http://api.test";
const INPUT = "พิมพ์ “ลบบัญชี” เพื่อยืนยัน";
const BUTTON = "ลบบัญชีถาวร";
const FAILED = "ลบบัญชีไม่สำเร็จ ข้อมูลยังอยู่ครบ ลองอีกครั้งนะ";
const DELETED = "ลบบัญชีและข้อมูลทั้งหมดแล้ว";

const supabase = vi.hoisted(() => ({
  auth: { getSession: vi.fn(), signOut: vi.fn(), signInWithPassword: vi.fn() },
}));
vi.mock("@/lib/supabase", () => ({ createClient: () => supabase }));

const settle = () => act(async () => new Promise((r) => setTimeout(r, 0)));

function open(status: number) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(status === 204 ? null : "{}", { status })),
  );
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
  const box = () => utils.getByLabelText(INPUT) as HTMLInputElement;
  const confirm = async () => {
    await act(async () => void fireEvent.change(box(), { target: { value: "ลบบัญชี" } }));
    await act(async () => void fireEvent.click(utils.getByRole("button", { name: BUTTON })));
    await settle();
  };
  return { ...utils, navigate, hideAndShow, box, confirm };
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  supabase.auth.getSession.mockResolvedValue({ data: { session: { access_token: "t-1" } }, error: null });
  supabase.auth.signOut.mockResolvedValue({ error: null });
  vi.spyOn(loginRedirect, "go").mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

describe("delete account · self-review fixes", () => {
  it("UM10 after a real delete the page shown again is clean, not stuck on กำลังลบ… (AC-11)", async () => {
    const u = open(204);
    await u.confirm();
    expect(u.navigate).toHaveBeenCalledWith("/login?deleted=1");

    u.hideAndShow();

    expect(u.box().disabled).toBe(false);
    expect(u.box().value).toBe("");
    expect(u.queryByRole("button", { name: "กำลังลบ…" })).toBeNull();
  });

  it.each([200, 202])("UM10 a %i is not a finished delete: no sign-out, failure shown", async (status) => {
    const u = open(status);
    await u.confirm();

    expect(supabase.auth.signOut).not.toHaveBeenCalled();
    expect(u.navigate).not.toHaveBeenCalled();
    expect(u.getByRole("alert").textContent).toContain(FAILED);
  });

  it("UM10 ?deleted=1 stays on the login page with the notice even if a session is left (AC-6, AC-12)", async () => {
    const navigate = vi.fn();
    const utils = render(<LoginForm deleted={true} next="/preps" navigate={navigate} />);
    await settle();

    expect(navigate).not.toHaveBeenCalled();
    expect(utils.getByRole("status").textContent).toContain(DELETED);
  });

  it("UM10 without ?deleted=1 a signed-in user still goes on to next (web-login §2.1 item 6)", async () => {
    const navigate = vi.fn();
    render(<LoginForm next="/preps" navigate={navigate} />);
    await settle();

    expect(navigate).toHaveBeenCalledWith("/preps");
  });
});
