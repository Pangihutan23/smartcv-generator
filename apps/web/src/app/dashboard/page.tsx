import type { Metadata } from "next";
import Overview from "./workspace-overview";

export const metadata: Metadata = { title: "Dashboard | SmartCV AI" };

// The session gate intentionally shows login or loading before mounting this page.
export const instant = false;

export default function Dashboard() {
  return <Overview />;
}
