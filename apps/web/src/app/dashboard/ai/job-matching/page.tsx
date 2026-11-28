
import type { Metadata } from "next";
import JobMatching from "./job-matching";
import "./job-matching.css";

export const metadata: Metadata = { title: "Job Matching | SmartCV AI" };

export default function Page() {
  return <JobMatching />;
}
