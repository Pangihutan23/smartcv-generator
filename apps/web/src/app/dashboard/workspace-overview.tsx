"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Archive, BookOpen, FileCheck2, FileText, Files, LibraryBig, Plus, UserRound } from "lucide-react";
import { useState } from "react";
import { CreateDialog, CVRows } from "./cvs/cv-dashboard";
import { useCatalog, useCVList, useProfile, useWorkspace } from "./cvs/cv-session";
import { message } from "./repository/repository-api";
import { ErrorState } from "./repository/repository-ui";
import { ActionButton, Skeleton } from "./workspace-ui";

const onboarding = [
  { text: "Add professional information", href: "/dashboard/repository" },
  { text: "Create a CV", href: "/dashboard/cvs" },
  { text: "Choose a template", href: "/dashboard/help#templates" },
  { text: "Download a PDF", href: "/dashboard/help#pdf" },
];

export default function Overview() {
  const { api, auth, user } = useWorkspace();
  const [creating, setCreating] = useState(false);
  const profile = useProfile(auth, user.id);
  const catalog = useCatalog(api);
  const documents = useCVList(api);
  const repository = useQuery({
    queryKey: ["repository", user.id, "summary"],
    queryFn: ({ signal }) => auth.request<Record<string, number>>("/repository/summary", { signal }),
  });
  const list = documents.data;
  const totals = repository.data;
  const stats = [
    { label: "Total CVs", value: list?.length, icon: Files, error: documents.error, retry: documents.refetch },
    { label: "Active CVs", value: list?.filter((cv) => cv.status === "draft").length, icon: FileCheck2, error: documents.error, retry: documents.refetch },
    { label: "Archived CVs", value: list?.filter((cv) => cv.status === "archived").length, icon: Archive, error: documents.error, retry: documents.refetch },
    { label: "Repository entries", value: totals && Object.values(totals).reduce((sum, count) => sum + count, 0),
      icon: LibraryBig, error: repository.error, retry: repository.refetch },
  ];
  return <main className="ws-page ws-overview">
    <header className="ws-welcome">
      <div className="ws-welcome-copy">
        <h1>Welcome back, {profile.data?.display_name || user.full_name}.</h1>
        <p>Build a CV for your next opportunity, or pick up where you left off.</p>
        <ActionButton onClick={() => setCreating(true)} disabled={!catalog.data}><Plus aria-hidden="true" />Create CV</ActionButton>
      </div>
      <div className="ws-paper-art" aria-hidden="true"><span /><span><FileText /><i /><i /><i /></span></div>
    </header>
    {catalog.isError && <ErrorState text={message(catalog.error)} retry={() => void catalog.refetch()} />}
    <section aria-label="Your workspace statistics" className="ws-stats">
      {stats.map(({ label, value, icon: Icon, error, retry }) => <div className="ws-stat" key={label}>
        <span className="ws-stat-icon"><Icon size={20} aria-hidden="true" /></span>
        <dl><dt>{label}</dt><dd>{error
          ? <button type="button" className="ws-text-link" aria-label={"Retry " + label} onClick={() => void retry()}>Unavailable · Retry</button>
          : value === undefined ? <Skeleton label={"Loading " + label} rows={1} /> : value.toLocaleString()}</dd></dl>
      </div>)}
    </section>
    <div className="ws-overview-grid">
      <section className="ws-card ws-recent" aria-labelledby="recent-cvs">
        <div className="ws-section-head"><h2 id="recent-cvs">Recent CVs</h2><Link className="ws-text-link" href="/dashboard/cvs">View all CVs</Link></div>
        {documents.isPending ? <Skeleton label="Loading recent CVs…" /> : documents.isError
          ? <ErrorState text={message(documents.error)} retry={() => void documents.refetch()} />
          : list?.length ? <CVRows rows={list.slice(0, 4)} catalog={catalog.data} compact />
          : <div className="ws-onboarding">
            <span className="ws-stat-icon"><FileText size={22} aria-hidden="true" /></span>
            <h3>Get started with your first CV</h3>
            <p>You can start with a blank CV and add details whenever you’re ready.</p>
            <ol>{onboarding.map(({ text, href }, index) => <li key={text}><span aria-hidden="true">{index + 1}</span>
              {href === "/dashboard/cvs" ? <button type="button" className="ws-text-link" disabled={!catalog.data} onClick={() => setCreating(true)}>{text}</button>
                : <Link className="ws-text-link" href={href}>{text}</Link>}</li>)}</ol>
          </div>}
      </section>
      <section className="ws-card ws-quick" aria-labelledby="quick-actions">
        <div className="ws-section-head"><h2 id="quick-actions">Quick actions</h2></div>
        <button type="button" className="ws-quick-link" disabled={!catalog.data} onClick={() => setCreating(true)}><Plus aria-hidden="true" /><span><strong>Create new CV</strong><small>Start a document</small></span></button>
        <Link className="ws-quick-link" href="/dashboard/repository"><LibraryBig aria-hidden="true" /><span><strong>Open repository</strong><small>Manage your professional entries</small></span></Link>
        <Link className="ws-quick-link" href="/dashboard/profile"><UserRound aria-hidden="true" /><span><strong>Manage profile</strong><small>Edit your account details</small></span></Link>
        <Link className="ws-quick-link" href="/dashboard/help"><BookOpen aria-hidden="true" /><span><strong>Help & documentation</strong><small>Learn to build and export a CV</small></span></Link>
      </section>
    </div>
    {creating && catalog.data && <CreateDialog catalog={catalog.data} onClose={() => setCreating(false)} />}
  </main>;
}
