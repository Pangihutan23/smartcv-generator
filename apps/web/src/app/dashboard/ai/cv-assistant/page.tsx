import type { Metadata } from "next";
import Assistant from "./cv-assistant";
import "./cv-assistant.css";

export const metadata: Metadata = { title: "CV Assistant | SmartCV AI" };

export default function Page() {
  return <Assistant />;
}
