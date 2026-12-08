"use client";

import { useRouter } from "next/navigation";
import { useCallback } from "react";
import { CrewDescribe } from "./CrewDescribe";
import { CrewPicker } from "./CrewPicker";

type Query = { tutor?: string; buddy?: string };

/** The crew pages with the app router; tests render the components with their own `navigate`. */
function useNavigate() {
  const router = useRouter();
  return useCallback((href: string) => router.push(href), [router]);
}

export function CrewPickerRoute(query: Query) {
  return <CrewPicker navigate={useNavigate()} {...query} />;
}

export function CrewDescribeRoute(query: Query) {
  return <CrewDescribe navigate={useNavigate()} {...query} />;
}
