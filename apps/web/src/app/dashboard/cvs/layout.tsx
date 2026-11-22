import type { ReactNode } from "react";
import CVSession from "./cv-session";
import "../repository/repository.css";
import "./cv.css";

export default function CVLayout({ children }: { children: ReactNode }) {
  return <CVSession>{children}</CVSession>;
}

