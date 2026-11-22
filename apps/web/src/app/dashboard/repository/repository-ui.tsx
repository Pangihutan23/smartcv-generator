"use client";

import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";
import {
  Award, BookOpen, BriefcaseBusiness, Code2, Database, FileText, FolderKanban,
  GraduationCap, HandHeart, Languages, Layers3, LayoutGrid, ListFilter, Menu,
  Plus, Search, SlidersHorizontal, Users, X, Building2, CalendarDays, ChevronLeft, ChevronRight,
} from "lucide-react";
import type { Category, Entry, IndexEntry } from "./repository-api";

const icons = {
  education: GraduationCap, "work-experiences": BriefcaseBusiness, internships: Building2,
  projects: FolderKanban, organizations: Users, committees: CalendarDays,
  certifications: Award, achievements: Award, publications: FileText, volunteering: HandHeart,
  courses: BookOpen, skills: Code2, languages: Languages, "custom-sections": Layers3,
  "custom-entries": FileText,
};
export function CategoryIcon({ path, size = 21 }: { path: string; size?: number }) {
  const Icon = icons[path as keyof typeof icons] || Layers3;
  return <Icon size={size} strokeWidth={1.75} aria-hidden="true" />;
}

export function RepositorySidebar({ categories, selected, onSelect, open, onClose, signedIn }: {
  categories: Category[]; selected: string | null; onSelect: (path: string | null) => void;
  open: boolean; onClose: () => void; signedIn: boolean;
}) {
  return <aside className={"repo-sidebar" + (open ? " repo-sidebar-open" : "")}>
    <div className="repo-brand"><span className="repo-brand-mark"><Layers3 size={22} /></span><strong>SmartCV <i>AI</i></strong>
      <button className="repo-icon-button repo-mobile-close" onClick={onClose} aria-label="Close navigation"><X size={19} /></button>
    </div>
    <div className="repo-sidebar-label">Workspace</div>
    {signedIn ? <nav aria-label="Repository categories">
      <button className={"repo-nav-item" + (selected === null ? " is-active" : "")}
        aria-current={selected === null ? "page" : undefined} onClick={() => onSelect(null)}>
        <LayoutGrid size={17} />Overview
      </button>
      {categories.map((category) => <button key={category.path}
        className={"repo-nav-item" + (selected === category.path ? " is-active" : "")}
        aria-current={selected === category.path ? "page" : undefined}
        onClick={() => onSelect(category.path)}>
        <CategoryIcon path={category.path} size={17} />{category.label}
      </button>)}
    </nav> : <div className="repo-nav-item is-active"><Database size={17}/>Personal repository</div>}
  </aside>;
}

export function RepositoryHeader({ user, onLogout, onMenu }: { user?: string; onLogout?: () => void; onMenu: () => void }) {
  return <header className="repo-topbar">
    <button className="repo-icon-button repo-mobile-menu" onClick={onMenu} aria-label="Open navigation"><Menu size={22}/></button>
    <div className="repo-breadcrumb"><span>Workspace</span><span aria-hidden="true">/</span><strong>Repository</strong></div>
    {user && <div className="repo-user"><span className="repo-avatar">{user.trim().split(/\s+/).slice(0, 2).map((s) => s[0]).join("").toUpperCase()}</span>
      <span className="repo-user-name">{user}</span><Link className="repo-button repo-subtle" href="/dashboard/cvs">Your CVs</Link><button className="repo-button repo-subtle" onClick={onLogout}>Sign out</button></div>}
  </header>;
}

export function SearchBar({ value, onChange, placeholder }: { value: string; onChange: (value: string) => void; placeholder: string }) {
  return <div className="repo-search"><Search size={19} aria-hidden="true" />
    <input type="search" aria-label="Search entries" placeholder={placeholder} value={value} onChange={(e) => onChange(e.target.value)} />
  </div>;
}

export function FilterBar({ category, sort, filter, onSort, onFilter, sections }: {
  category: Category; sort: string; filter: string; onSort: (value: string) => void;
  onFilter: (value: string) => void; sections: Entry[];
}) {
  const choice = category.fields.find((field) => field.kind === "choice");
  return <div className="repo-filters">
    {category.active_field && <label><ListFilter size={16} /><span className="sr-only">Status filter</span>
      <select value={filter} onChange={(e) => onFilter(e.target.value)}>
        <option value="">All statuses</option><option value="true">Current</option><option value="false">Past</option>
      </select></label>}
    {!category.active_field && choice && <label><ListFilter size={16} /><span className="sr-only">{choice.label} filter</span>
      <select value={filter} onChange={(e) => onFilter(e.target.value)}>
        <option value="">All {choice.label.toLowerCase()} values</option>
        {choice.choices.map((option) => <option key={option} value={option}>{displayOption(option)}</option>)}
      </select></label>}
    {category.path === "custom-entries" && <label><ListFilter size={16} /><span className="sr-only">Section filter</span>
      <select value={filter} onChange={(e) => onFilter(e.target.value)}>
        <option value="">All sections</option>
        {sections.map((section) => <option key={section.id} value={section.id}>{String(section.section_name)}</option>)}
      </select></label>}
    <label><SlidersHorizontal size={16}/><span className="sr-only">Sort entries</span>
      <select value={sort} onChange={(e) => onSort(e.target.value)}>
        <option value="updated_desc">Recently updated</option><option value="created_desc">Newest first</option><option value="title_asc">Name A–Z</option>
      </select></label>
  </div>;
}

export function displayOption(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
}

export function CategoryCard({ category, count, onOpen }: { category: Category; count?: number; onOpen: () => void }) {
  return <button className="repo-category-card" onClick={onOpen}>
    <span className="repo-category-icon" data-category={category.path}><CategoryIcon path={category.path}/></span>
    <span><strong>{category.label}</strong><small>{count === undefined ? "—" : count === 1 ? "1 entry" : count + " entries"}</small></span>
    {count !== undefined && <span className="repo-count">{count}</span>}
  </button>;
}

export function DataCard({ title, subtitle, onOpen, updatedAt, category }: {
  title: string; subtitle?: string | null; onOpen: () => void; updatedAt: string; category: string;
}) {
  return <button className="repo-entry-card" onClick={onOpen}>
    <span className="repo-category-icon" data-category={category}><CategoryIcon path={category} size={19} /></span>
    <span className="repo-entry-text"><strong>{title}</strong>{subtitle && <small>{subtitle}</small>}</span>
    <time dateTime={updatedAt}>{new Date(updatedAt).toLocaleDateString("en", { month: "short", day: "numeric", year: "numeric" })}</time>
  </button>;
}

export function DataList({ items, onOpen }: { items: IndexEntry[]; onOpen: (item: IndexEntry) => void }) {
  return <div className="repo-entry-list">{items.map((item) => <DataCard key={item.category + item.id}
    title={item.title} subtitle={item.subtitle} category={item.category} updatedAt={item.updated_at} onOpen={() => onOpen(item)} />)}</div>;
}

export function Pagination({ offset, limit, total, onChange }: { offset: number; limit: number; total: number; onChange: (next: number) => void }) {
  if (!total) return null;
  return <nav className="repo-pagination" aria-label="Pagination">
    <span>{offset + 1}–{Math.min(offset + limit, total)} of {total}</span>
    <div><button className="repo-button" aria-label="Previous page" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}><ChevronLeft size={17}/></button>
    <button className="repo-button" aria-label="Next page" disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}><ChevronRight size={17}/></button></div>
  </nav>;
}

export function LoadingState({ label = "Loading repository…" }: { label?: string }) {
  return <div className="repo-state" role="status"><span className="repo-spinner" aria-hidden="true"/>{label}</div>;
}

export function EmptyState({ title, description, onAdd }: { title: string; description: string; onAdd?: () => void }) {
  return <div className="repo-state repo-empty"><span className="repo-empty-mark"><FolderKanban size={25}/></span>
    <strong>{title}</strong><p>{description}</p>
    {onAdd && <button className="repo-button repo-primary" onClick={onAdd}><Plus size={17}/>Add entry</button>}
  </div>;
}

export function ErrorState({ text, retry }: { text: string; retry?: () => void }) {
  return <div className="repo-state repo-error" role="alert"><strong>{text}</strong>
    {retry && <button className="repo-button" onClick={retry}>Try again</button>}</div>;
}

export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = dialog.current;
    if (node && !node.open) node.showModal();
    return () => { if (node?.open) node.close(); };
  }, []);
  return <dialog ref={dialog} className="repo-dialog" aria-label={title}
    onCancel={(event) => { event.preventDefault(); onClose(); }}>
    <div className="repo-dialog-heading"><h2>{title}</h2><button className="repo-icon-button" aria-label="Close dialog" onClick={onClose}><X size={21}/></button></div>
    {children}
  </dialog>;
}

export function DeleteConfirmation({ title, busy, error, onCancel, onDelete }: {
  title: string; busy: boolean; error?: string; onCancel: () => void; onDelete: () => void;
}) {
  return <Modal title="Delete entry?" onClose={() => { if (!busy) onCancel(); }}>
    <p>You’re about to delete <strong>{title}</strong> from your repository.</p>
    {error && <p className="repo-inline-error" role="alert">{error}</p>}
    <div className="repo-dialog-actions"><button className="repo-button" disabled={busy} onClick={onCancel}>Cancel</button>
    <button className="repo-button repo-danger" disabled={busy} onClick={onDelete}>{busy ? "Deleting…" : "Delete entry"}</button></div>
  </Modal>;
}
