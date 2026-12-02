import type { Metadata } from "next";
import CVDashboard from "./cv-dashboard";

export const metadata: Metadata = { title: "My CVs | SmartCV AI" };

export default function CVsPage() {
  return <CVDashboard />;
}

