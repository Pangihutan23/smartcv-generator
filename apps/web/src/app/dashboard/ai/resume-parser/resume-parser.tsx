
"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, UploadCloud } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type DragEvent, type KeyboardEvent } from "react";
import { useWorkspace } from "../../cvs/cv-session";
import { EntryForm } from "../../repository/entry-form";
import { message, type Category } from "../../repository/repository-api";
import { displayOption, Modal } from "../../repository/repository-ui";
import {
  importSuggestions, parseDocument, processingStages,
  type Config, type ImportResult, type Preview, type Stage, type Suggestion,
} from "./parser-api";

const tabs = [
  ["personal", "Personal information"], ["education", "Education"], ["experience", "Experience"],
  ["projects", "Projects"], ["organizations", "Organizations"], ["skills", "Skills"],
  ["certifications", "Certifications"], ["languages", "Languages"], ["other", "Other information"],
] as const;
const skillGroups = [
  ["recognized", "Recognized skills"], ["contextual", "Contextually identified skills"],
  ["unresolved", "Unresolved skills"],
] as const;

function pretty(value: unknown) {
  if (Array.isArray(value)) return value.map(String).join(", ");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function editCategory(category: Category): Category {
  const fields = category.fields.filter((field) => field.kind !== "skills" && field.kind !== "section");
  if (category.path === "custom-entries") {
    fields.unshift({ name: "section_name", label: "Repository section", kind: "text", required: true, choices: [] });
  }
  return { ...category, fields };
}

function cardTitle(item: Suggestion, catalog: Category[]) {
  const category = catalog.find((entry) => entry.path === item.category);
  const value = item.values[category?.title || ""] || item.values.entry_title || item.values.name;
  return typeof value === "string" ? displayOption(value) : category?.label || "Extracted entry";
}

function SuggestionCard({ item, catalog, selected, onSelect, onReject, onEdit, onRemap }: {
  item: Suggestion; catalog: Category[]; selected: boolean;
  onSelect: () => void; onReject: () => void; onEdit: () => void; onRemap: (category: string) => void;
}) {
  const category = catalog.find((entry) => entry.path === item.category);
  const title = cardTitle(item, catalog);
  const status = item.status === "rejected" ? "Rejected" : selected ? "Selected for import"
    : item.status === "needs_clarification" ? "Needs clarification" : "Pending review";
  return <article className="rp-card">
    <div className="rp-card-head">
      <div><h3>{title}</h3><small>{category?.label} · {displayOption(item.method)}</small></div>
      <label className="rp-choice">
        <input type="checkbox" checked={selected} disabled={item.status === "rejected"} onChange={onSelect}
          aria-label={"Select " + title} />
        {status}
      </label>
    </div>
    <dl className="rp-fields">
      {Object.entries(item.values).filter(([key, value]) =>
        key !== category?.title && value != null && value !== "" && (!Array.isArray(value) || value.length > 0)
      ).map(([key, value]) => <div key={key}>
        <dt>{category?.fields.find((field) => field.name === key)?.label || displayOption(key)}</dt>
        <dd>{pretty(value)}</dd>
      </div>)}
    </dl>
    {item.skill && <p className="rp-meta">
      {displayOption(item.skill.type)} · Source spelling {item.skill.original_name}
      {item.skill.possible_aliases.length > 0 && " · Possible aliases " + item.skill.possible_aliases.join(", ")}
    </p>}
    {item.raw_dates.length > 0 && <p className="rp-meta">Source dates {item.raw_dates.join(" – ")}</p>}
    {item.notes.map((note) => <p className="rp-meta" key={note}>{note}</p>)}
    <details className="rp-evidence" open>
      <summary>Source evidence</summary>
      {item.evidence.map((ref, index) => <figure key={ref.block + ":" + ref.start + ":" + index}>
        <figcaption>{ref.section} · {ref.page ? "Page " + ref.page : "Block " + (ref.paragraph || ref.block)} · {displayOption(ref.method)}</figcaption>
        <blockquote>{ref.quote}</blockquote>
      </figure>)}
    </details>
    <div className="rp-actions">
      {item.can_remap && item.status !== "rejected" && <label className="rp-remap">
        Repository category
        <select value={item.category} onChange={(event) => onRemap(event.target.value)}>
          {catalog.filter((entry) => entry.path !== "custom-sections").map((entry) =>
            <option key={entry.path} value={entry.path}>{entry.label}</option>)}
        </select>
      </label>}
      <button type="button" className="repo-button" onClick={onEdit} disabled={item.status === "rejected" || !category}>Edit</button>
      <button type="button" className="repo-button" onClick={onReject}>
        {item.status === "rejected" ? "Restore" : "Reject"}
      </button>
    </div>
  </article>;
}

export default function ResumeParser() {
  const { auth, user, setUnsaved } = useWorkspace();
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File>();
  const [dragging, setDragging] = useState(false);
  const [consent, setConsent] = useState(false);
  const [stage, setStage] = useState<Stage>();
  const [failure, setFailure] = useState("");
  const [preview, setPreview] = useState<Preview>();
  const [tab, setTab] = useState<string>("personal");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState<Suggestion>();
  const [confirm, setConfirm] = useState(false);
  const [importing, setImporting] = useState(false);
  const [outcome, setOutcome] = useState<ImportResult>();
  const input = useRef<HTMLInputElement>(null);
  const abort = useRef<AbortController>(null);
  const config = useQuery({
    queryKey: ["resume-parser-config", user.id], queryFn: () => auth.request<Config>("/ai/resume/config"),
  });
  const categories = useQuery({
    queryKey: ["repository", user.id, "categories"],
    queryFn: () => auth.request<Category[]>("/repository/categories"),
  });
  const catalog = categories.data || [];
  const limit = config.data?.max_upload_bytes || 10 * 1024 * 1024;
  const approved = preview?.items.filter((item) => selected.has(item.id) && item.status !== "rejected") || [];
  const reviewed = Boolean(preview && !outcome);
  useEffect(() => { setUnsaved(reviewed); return () => setUnsaved(false); }, [reviewed, setUnsaved]);
  useEffect(() => () => abort.current?.abort(), []);

  function clearReview() {
    setPreview(undefined);
    setOutcome(undefined);
    setSelected(new Set());
    setFailure("");
  }

  function choose(next?: File) {
    clearReview();
    setFile(undefined);
    setConsent(false);
    if (!next) return;
    if (!/\.(pdf|docx)$/i.test(next.name)) setFailure("Choose a PDF or DOCX document.");
    else if (!next.size) setFailure("The selected document is empty.");
    else if (next.size > limit) setFailure("The selected document exceeds the upload limit.");
    else setFile(next);
  }

  function drop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (stage || importing) return;
    if (event.dataTransfer.files.length > 1) {
      choose();
      setFailure("Choose one document at a time.");
    } else choose(event.dataTransfer.files[0]);
  }

  async function parse() {
    if (!file || stage) return;
    clearReview();
    setStage("uploading");
    const controller = new AbortController();
    abort.current = controller;
    setConsent(false);
    try {
      const result = await parseDocument(auth, file, consent && Boolean(config.data?.assisted), controller.signal, setStage);
      setPreview(result);
      setTab(tabs.find(([key]) => result.items.some((item) => item.group === key))?.[0] || "personal");
    } catch (error) {
      if (!controller.signal.aborted) setFailure(message(error));
    } finally {
      abort.current = null;
      setStage(undefined);
    }
  }

  function update(id: string, patch: Partial<Suggestion>) {
    setPreview((current) => current && ({ ...current, items: current.items.map((item) => item.id === id ? { ...item, ...patch } : item) }));
  }

  function toggle(id: string, remove = false) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id) || remove) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function remap(item: Suggestion, path: string) {
    const target = catalog.find((category) => category.path === path);
    if (!target) return;
    const values = path === "custom-entries"
      ? { section_name: "Informasi CV", entry_title: item.evidence[0]?.section, description: item.values.description }
      : Object.fromEntries(target.fields.filter((field) =>
          field.name === "description" && typeof item.values.description === "string"
        ).map((field) => [field.name, item.values.description]));
    const mapped = { ...item, category: path, values, status: "needs_clarification" };
    setEditing(mapped);
  }

  async function apply() {
    setFailure("");
    setImporting(true);
    try {
      const summary = await importSuggestions(auth, approved);
      setConfirm(false);
      setOutcome(summary);
      setPreview(undefined);
      setSelected(new Set());
      setFile(undefined);
      if (input.current) input.current.value = "";
      void queryClient.invalidateQueries({ queryKey: ["repository", user.id] });
    } catch (error) {
      setConfirm(false);
      setFailure(message(error));
    } finally {
      setImporting(false);
    }
  }

  const editingCategory = catalog.find((category) => category.path === editing?.category);
  const visible = preview?.items.filter((item) => item.group === tab) || [];

  function navigateTabs(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const last = tabs.length - 1;
    const navigation: Record<string, number> = {
      ArrowLeft: index === 0 ? last : index - 1,
      ArrowRight: index === last ? 0 : index + 1,
      Home: 0,
      End: last,
    };
    const next = navigation[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const [key] = tabs[next];
    setTab(key);
    document.getElementById("rp-tab-" + key)?.focus();
  }
  const render = (item: Suggestion) => <SuggestionCard key={item.id} item={item} catalog={catalog}
    selected={selected.has(item.id)} onSelect={() => toggle(item.id)}
    onEdit={() => setEditing(item)} onRemap={(path) => remap(item, path)}
    onReject={() => { update(item.id, { status: item.status === "rejected" ? "pending_review" : "rejected" }); toggle(item.id, true); }} />;

  return <main className="rp-page">
    <header className="rp-header">
      <h1>Resume Parser</h1>
      <p>Upload an existing CV, review the extracted details, and choose what to save in My Repository.</p>
    </header>
    <div className="rp-upload">
      <div className={"rp-drop" + (dragging ? " rp-dragging" : "")} onDrop={drop}
        onDragOver={(event) => { event.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)}>
        <UploadCloud size={28} aria-hidden="true" />
        <div><strong>{file ? file.name : "Drop your CV here"}</strong>
          <p>PDF or DOCX · Up to {limit / 1024 / 1024} MB · {config.data?.max_pdf_pages || 20} PDF pages</p>
        </div>
        <input hidden ref={input} type="file" aria-label="CV document" accept=".pdf,.docx" disabled={Boolean(stage) || importing}
          onChange={(event) => { choose(event.target.files?.[0]); event.target.value = ""; }} />
        <button type="button" className="repo-button" disabled={Boolean(stage) || importing} onClick={() => input.current?.click()}>Browse files</button>
      </div>
      {config.data?.assisted && <label className="rp-consent">
        <input type="checkbox" checked={consent} disabled={Boolean(stage) || importing}
          onChange={(event) => setConsent(event.target.checked)} />
        {config.data.assisted.external
          ? "Allow extracted document text to be sent to the external provider " + config.data.assisted.host + "."
          : "Use the configured local model at " + config.data.assisted.host + "."}
      </label>}
      <div className="rp-actions">
        <button type="button" className="repo-button repo-primary" disabled={!file || Boolean(stage) || importing}
          onClick={() => void parse()}>{preview ? "Parse again" : "Extract information"}</button>
        {stage && <button type="button" className="repo-button" onClick={() => abort.current?.abort()}>Cancel</button>}
      </div>
      {stage && <div className="rp-progress" role="status">
        <progress aria-label={processingStages[stage]} /><span>{processingStages[stage]}…</span>
      </div>}
    </div>
    {failure && <p className="rp-alert" role="alert">{failure}</p>}
    {categories.isError && <p className="rp-alert" role="alert">
      {message(categories.error)} <button className="repo-button" onClick={() => void categories.refetch()}>Retry categories</button>
    </p>}
    {outcome && <section className="rp-result" role="status">
      <h2>Import complete</h2>
      <p>{outcome.imported} entries imported · {outcome.skipped_duplicates.length} duplicates skipped</p>
      {Object.keys(outcome.categories).length > 0 && <ul>{Object.entries(outcome.categories).map(([key, count]) =>
        <li key={key}>{catalog.find((entry) => entry.path === key)?.label || key} · {count}</li>)}</ul>}
      <Link className="repo-button repo-primary" href="/dashboard/repository">Open My Repository</Link>
    </section>}
    {preview && <section className="rp-review">
      <div className="rp-review-head"><div><h2>Review extracted information</h2>
        <p><FileText size={16} aria-hidden="true" />{preview.format.toUpperCase()}{preview.pages ? " · " + preview.pages + " pages" : ""}
          {" · " + preview.items.length + " suggestions"}{preview.sections.length > 0 && " · " + preview.sections.length + " sections"}</p></div>
        <button type="button" className="repo-button repo-primary" disabled={!approved.length || importing || !categories.isSuccess}
          onClick={() => setConfirm(true)}>Review import ({approved.length})</button>
      </div>
      {preview.warnings.map((warning) => <p className="rp-alert" key={warning}>{warning}</p>)}
      <div className="rp-tabs" role="tablist" aria-label="Extraction categories">
        {tabs.map(([key, label], index) => <button type="button" role="tab" aria-selected={tab === key}
          tabIndex={tab === key ? 0 : -1} id={"rp-tab-" + key} aria-controls="rp-results" key={key}
          onClick={() => setTab(key)} onKeyDown={(event) => navigateTabs(event, index)}>
          {label} <span>{preview.items.filter((item) => item.group === key).length}</span>
        </button>)}
      </div>
      <div className="rp-grid" id="rp-results" role="tabpanel" aria-labelledby={"rp-tab-" + tab}>
        {!visible.length && <p className="rp-meta">No suggestions in this category.</p>}
        {tab !== "skills" ? visible.map(render) : skillGroups.map(([key, label]) => {
          const filtered = visible.filter((item) => item.skill?.recognition === key);
          return filtered.length > 0 && <section className="rp-skill-group" key={key}><h3>{label}</h3>{filtered.map(render)}</section>;
        })}
      </div>
    </section>}
    {editing && editingCategory && <EntryForm category={editCategory(editingCategory)}
      entry={{ id: editing.id, created_at: "", updated_at: "", ...editing.values }}
      sections={[]} skills={[]} onClose={() => setEditing(undefined)}
      onSave={async (changes) => {
        update(editing.id, { category: editing.category, status: editing.status, values: { ...editing.values, ...changes } });
        toggle(editing.id, true);
        setEditing(undefined);
      }} />}
    {confirm && <Modal title="Confirm selected entries" onClose={() => { if (!importing) setConfirm(false); }}>
      <p>{approved.length} entries will be saved in My Repository. Your CV content stays under your control.</p>
      <ul>{catalog.map((category) => {
        const count = approved.filter((item) => item.category === category.path).length;
        return count > 0 && <li key={category.path}>{category.label} · {count}</li>;
      })}</ul>
      {approved.some((item) => item.status === "needs_clarification") &&
        <p className="rp-meta">Some items have source details to clarify. Check their fields before confirming.</p>}
      <div className="repo-dialog-actions">
        <button type="button" className="repo-button" disabled={importing} onClick={() => setConfirm(false)}>Back to review</button>
        <button type="button" className="repo-button repo-primary" disabled={importing}
          onClick={() => void apply()}>{importing ? "Importing…" : "Confirm import"}</button>
      </div>
    </Modal>}
  </main>;
}
