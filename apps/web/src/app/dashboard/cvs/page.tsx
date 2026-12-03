import type { Metadata } from "next";
import CVDashboard from "./cv-dashboard";

export const metadata: Metadata = { title: "My CVs | SmartCV AI" };

export const instant = false;

export default function CVsPage() {
  return <CVDashboard />;
}

