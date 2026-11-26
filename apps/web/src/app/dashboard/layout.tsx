import { Suspense, type ReactNode } from "react";
import CVSession from "./cvs/cv-session";
import { Skeleton } from "./workspace-ui";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return <Suspense fallback={<main className="ws-auth-stage"><Skeleton label="Loading workspace…" /></main>}><CVSession>{children}</CVSession></Suspense>;
}
