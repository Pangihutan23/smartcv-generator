import type { Metadata } from "next";
import CVEditor from "../../cv-editor";

export const metadata: Metadata = { title: "CV Editor | SmartCV AI" };

export default async function CVEditPage({ params }: PageProps<"/dashboard/cvs/[cvId]/edit">) {
  const { cvId } = await params;
  return <CVEditor id={cvId} />;
}

