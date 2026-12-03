import type { ReactNode } from "react";

// Entering this layout waits for the dashboard's client-side session gate.
export const instant = false;

export default function CVLayout({ children }: { children: ReactNode }) {
  return <div className="contents">{children}</div>;
}
