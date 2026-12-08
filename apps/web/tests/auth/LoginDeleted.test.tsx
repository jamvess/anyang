import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Spec: specs/features/platform/delete-account.md §2.4 · AC-12 (UM-10).
// Interface expected: LoginForm({ next, deleted, navigate }) · deleted is true when the URL has ?deleted=1.

const supabase = vi.hoisted(() => ({
  auth: { signInWithPassword: vi.fn(), getSession: vi.fn(), signOut: vi.fn() },
}));
vi.mock("@/lib/supabase", () => ({ createClient: () => supabase }));

beforeEach(() => {
  supabase.auth.getSession.mockResolvedValue({ data: { session: null }, error: null });
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

async function openForm(deleted?: boolean) {
  const { LoginForm } = await import("@/components/auth/LoginForm");
  const utils = render(<LoginForm deleted={deleted} navigate={vi.fn()} />);
  await act(async () => {}); // the session check on mount
  return utils;
}

describe("login after deleting the account", () => {
  it("UM10 ?deleted=1 shows that the account and its data are gone (AC-12)", async () => {
    const utils = await openForm(true);

    expect(utils.getByRole("status").textContent).toContain("ลบบัญชีและข้อมูลทั้งหมดแล้ว");
    expect(utils.getByRole("button", { name: "เข้าสู่ระบบ" })).toBeTruthy();
  });

  it("UM10 without ?deleted=1 there is no such notice (AC-12)", async () => {
    const utils = await openForm();

    expect(utils.queryByText("ลบบัญชีและข้อมูลทั้งหมดแล้ว")).toBeNull();
  });
});
