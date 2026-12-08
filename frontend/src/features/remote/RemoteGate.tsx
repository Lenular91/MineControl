import type { ReactNode } from "react";

import { useRemoteSession } from "@/api/queries";
import { LoginPage } from "@/features/remote/LoginPage";

/**
 * On this PC: the interface as always. Through remote access, signed out:
 * the login page instead (ADR 0031). If the session check itself fails
 * (backend unreachable), the interface shows its usual error states.
 */
export function RemoteGate({ children }: { children: ReactNode }) {
  const session = useRemoteSession();
  if (session.data?.remote && !session.data.authenticated) return <LoginPage />;
  return children;
}
