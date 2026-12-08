"use client";

import { useRouter } from "next/navigation";
import { useCallback } from "react";
import { LoginForm } from "./LoginForm";
import { Logout } from "./Logout";
import { SignupForm } from "./SignupForm";

/** LoginForm and Logout with the app router; tests render them with their own `navigate`. */
export function LoginRoute({ next, deleted }: { next?: string; deleted?: boolean }) {
  const router = useRouter();
  // Stable, so the session check on mount does not run again at every keystroke (self-review).
  const navigate = useCallback((href: string) => router.replace(href), [router]);
  return <LoginForm next={next} deleted={deleted} navigate={navigate} />;
}

export function SignupRoute({ next }: { next?: string }) {
  const router = useRouter();
  const navigate = useCallback((href: string) => router.replace(href), [router]);
  return <SignupForm next={next} navigate={navigate} />;
}

export function LogoutRoute() {
  const router = useRouter();
  const navigate = useCallback((href: string) => router.replace(href), [router]);
  return <Logout navigate={navigate} />;
}
