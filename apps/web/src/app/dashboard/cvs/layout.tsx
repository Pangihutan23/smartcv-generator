import type { ReactNode } from "react";

export default function CVLayout({ children }: { children: ReactNode }) {
  return <div className="contents">{children}</div>;
}
