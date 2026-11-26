import type { Metadata } from "next";
import Overview from "./workspace-overview";

export const metadata: Metadata = { title: "Dashboard | SmartCV AI" };

export default function Dashboard() {
  return <Overview />;
}
