
import type { Metadata } from "next";
import ResumeParser from "./resume-parser";
import "./resume-parser.css";

export const metadata: Metadata = { title: "Resume Parser | SmartCV AI" };

export default function Page() {
  return <ResumeParser />;
}
