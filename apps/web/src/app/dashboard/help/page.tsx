import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Help & Documentation | SmartCV AI" };

export default function Help() {
  return <main className="ws-page ws-account-page">
    <header className="ws-page-title"><div><h1>Help &amp; Documentation</h1><p>Find out how to build, organize, and export CVs.</p></div></header>
    <div className="ws-settings-list">
      <section className="ws-card"><h2>Organize your information</h2><p>Use My Repository to save work, education, projects, and other professional details. Select the entries you want to use in each CV.</p><Link className="ws-text-link" href="/dashboard/repository">Open repository</Link></section>
      <section className="ws-card" id="templates"><h2>Set up your CV</h2><p>Create a CV, choose a visual template and language, and add sections in the order you want. A saved CV keeps its selected snapshots. Use Refresh from Repository to review changes before replacing a snapshot.</p><Link className="ws-text-link" href="/dashboard/cvs">Open My CVs</Link></section>
      <section className="ws-card" id="pdf"><h2>Export a PDF</h2><p>Open the editor and wait for it to save. Select Download PDF, choose A4 or Letter, and set margins, numbering, and background colors.</p><Link className="ws-text-link" href="/dashboard/cvs">Choose a CV</Link></section>
      <section className="ws-card"><h2>Manage account security</h2><p>Open Settings to change your password, review sessions, or deactivate your account.</p><Link className="ws-text-link" href="/dashboard/settings">Open settings</Link></section>
    </div>
  </main>;
}
