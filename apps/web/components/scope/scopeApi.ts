import { apiFetch } from "@/lib/auth";

// Requests shared by the scope page (S12/S13) and the change summary (S14).

/** A refused request: its status and the API's error code (api.md Conventions). */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string | null,
  ) {
    super(`API ${status}${code ? ` ${code}` : ""}`);
  }
}

export async function errorOf(res: Response): Promise<ApiError> {
  const body = await res.json().catch(() => null);
  return new ApiError(res.status, body?.error?.code ?? null);
}

export async function getJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await apiFetch(path, { signal });
  if (!res.ok) throw await errorOf(res);
  return res.json();
}

/** 401: `apiFetch` is already on its way to the login page, so the page shows no error. */
export const isAuthRedirect = (e: unknown) => e instanceof ApiError && e.status === 401;

/** Result of POST …/scope/confirm, as the page acts on it (scope-review.md AC-22). */
export type ConfirmResult = "room" | "empty" | "failed" | "login";

export async function confirmScope(prepId: string): Promise<ConfirmResult> {
  try {
    const res = await apiFetch(`/exam-preps/${prepId}/scope/confirm`, { method: "POST" });
    if (res.status === 401) return "login";
    if (res.ok) return "room";
    const code = (await errorOf(res)).code;
    // Confirmed already (another tab, a second click): that is what the user wanted.
    if (code === "scope_already_confirmed") return "room";
    return code === "scope_empty" ? "empty" : "failed";
  } catch {
    return "failed";
  }
}
