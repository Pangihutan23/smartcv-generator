import type { ReactNode } from "react";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "My CVs | SmartCV AI" };

export default function CVLayout({ children }: { children: ReactNode }) {
  return children;
}

