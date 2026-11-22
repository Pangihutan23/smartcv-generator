import CVEditor from "../../cv-editor";

export default async function CVEditPage({ params }: PageProps<"/dashboard/cvs/[cvId]/edit">) {
  const { cvId } = await params;
  return <CVEditor id={cvId} />;
}

