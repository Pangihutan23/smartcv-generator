import type { Metadata } from "next";
import "./globals.css";
import "./dashboard/repository/repository.css";
import "./dashboard/cvs/cv.css";
import "./dashboard/workspace.css";

export const metadata: Metadata = {
  title: "SmartCV AI",
  description: "Build and manage CVs with content you select from your private repository.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
