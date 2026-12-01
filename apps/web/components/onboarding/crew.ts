// What the two onboarding pages share (spec: specs/features/platform/onboarding-crew.md §2.1, §2.2).

import { useEffect, useState } from "react";
import type { components } from "@/lib/api";
import { apiFetch } from "@/lib/auth";

export type Presets = components["schemas"]["PersonaPresets"];
export type TutorPreset = Presets["tutors"][number];
export type BuddyPreset = Presets["buddies"][number];
type TutorProfileRequest = components["schemas"]["TutorProfileRequest"];
type BuddyProfileRequest = components["schemas"]["BuddyProfileRequest"];

/** The "no buddy" choice of the web (UC-01 A2): not a preset of the API. */
export const NO_BUDDY = "none";

export type PresetsLoad = { kind: "loading" } | { kind: "ready"; presets: Presets } | { kind: "failed" };

/** GET /personas/presets, with a `retry` (§2.1 item 1). A 401 leaves it loading: apiFetch goes to login. */
export function usePresets(): [PresetsLoad, () => void] {
  const [load, setLoad] = useState<PresetsLoad>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      try {
        const res = await apiFetch("/personas/presets", { signal: controller.signal });
        if (res.status === 401) return;
        if (!res.ok) throw new Error(`API ${res.status}`);
        const presets: Presets = await res.json();
        // No tutor to choose: the page cannot work, so it is a failed load (self-review).
        if (!presets.tutors?.length) throw new Error("no tutor presets");
        setLoad({ kind: "ready", presets: { ...presets, buddies: presets.buddies ?? [] } });
      } catch {
        if (!controller.signal.aborted) setLoad({ kind: "failed" });
      }
    })();
    return () => controller.abort();
  }, [attempt]);

  const retry = () => {
    setLoad({ kind: "loading" });
    setAttempt((n) => n + 1);
  };
  return [load, retry];
}

/** The tutor of this id, else the first (§2.1 item 3, §2.2 item 1). */
export function tutorOf(presets: Presets, id: string | undefined): TutorPreset {
  return presets.tutors.find((p) => p.id === id) ?? presets.tutors[0];
}

/** The buddy of this id, `null` for no buddy, else the first. */
export function buddyOf(presets: Presets, id: string | undefined): BuddyPreset | null {
  if (id === NO_BUDDY) return null;
  return presets.buddies.find((p) => p.id === id) ?? presets.buddies[0] ?? null;
}

export function crewQuery(tutor: TutorPreset, buddy: BuddyPreset | null): string {
  return `tutor=${encodeURIComponent(tutor.id)}&buddy=${encodeURIComponent(buddy?.id ?? NO_BUDDY)}`;
}

/** Off buddy body of PUT /me/buddy-profile (UC-01 A2). */
export const NO_BUDDY_BODY: BuddyProfileRequest = { enabled: false, params: null, description: null };

/**
 * PUT /me/tutor-profile, then PUT /me/buddy-profile (§2.1 item 4). "ok", "login" (a 401: apiFetch
 * is on its way to the login page) or "failed".
 */
export async function saveCrew(
  tutor: TutorProfileRequest,
  buddy: BuddyProfileRequest,
): Promise<"ok" | "login" | "failed"> {
  try {
    for (const [path, body] of [
      ["/me/tutor-profile", tutor],
      ["/me/buddy-profile", buddy],
    ] as const) {
      const res = await apiFetch(path, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.status === 401) return "login";
      if (!res.ok) return "failed";
    }
    return "ok";
  } catch {
    return "failed";
  }
}
