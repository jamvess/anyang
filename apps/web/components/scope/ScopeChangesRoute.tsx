"use client";

import { useRouter } from "next/navigation";
import { ScopeChanges } from "./ScopeChanges";

/** ScopeChanges with the app router; tests render ScopeChanges with their own `navigate`. */
export function ScopeChangesRoute({ prepId }: { prepId: string }) {
  const router = useRouter();
  return <ScopeChanges prepId={prepId} navigate={(href) => router.push(href)} />;
}
