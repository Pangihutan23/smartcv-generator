import type { Metadata } from "next";
import RepositoryDashboard from "./repository-dashboard";
import "./repository.css";

export const metadata: Metadata = {
  title: "Personal Data Repository | SmartCV AI",
  description: "Manage your professional experience, projects, and credentials.",
};

export default function RepositoryPage() {
  return <RepositoryDashboard />;
}
