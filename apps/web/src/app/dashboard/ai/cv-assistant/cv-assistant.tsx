"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronRight, FilePenLine, MessageSquarePlus } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { CVPreview } from "../../cvs/cv-preview";
import "../../cvs/cv.css";
import { useCVList, useWorkspace } from "../../cvs/cv-session";
import { ApiError, message } from "../../repository/repository-api";
import { Modal } from "../../repository/repository-ui";
import { ActionButton, PageTitle, Skeleton } from "../../workspace-ui";
import { jobHandoffKey, type JobHandoff, type JobInput } from "../job-matching/matching-api";
import {
  ROOT, cvRoute, features, generate, stages, type Context, type ConversationMessage, type Feature,
  type History, type ProviderConfig, type Result, type Saved, type Stage, type Suggestion,
} from "./assistant-api";

const categories: Partial<Record<Feature, string[]>> = {
  experience: ["work-experiences"], project: ["projects"], organization: ["organizations", "committees"],
  internship: ["internships"], volunteer: ["volunteering"], skills: ["skills"],
};
const requiredTarget = ["experience", "project", "organization", "internship", "volunteer",
  "skills", "grammar", "translation", "tailor"];
const optionalTarget = ["chat", "review", "ats"];
const lengths = { short: "Short", standard: "Standard", detailed: "Detailed" };
const styles = { professional: "Professional", concise: "Concise", technical: "Technical",
  academic: "Academic", "entry-level": "Entry-level", experienced: "Experienced" };
const empty = "No existing description.";
const dateLabel = (value: string) => new Date(value).toLocaleString();
const templateLabel = (value: string) => value.split("-").map((part) => part[0].toUpperCase() + part.slice(1)).join(" ");

type Decision = { kind: "apply"; proposal: Suggestion; text: string } | { kind: "restore"; entry: History };

function marked(text: string, other: string) {
  const sentences = new Set(other.split(/(?<=[.!?])\s+|\n/).map((line) => line.trim()));
  return text.split(/(?<=[.!?])(\s+)|(\n)/).filter(Boolean).map((line, index) =>
    !line.trim() || sentences.has(line.trim()) ? line : <mark key={index}>{line}</mark>);
}

function Compare({ before, after }: { before: string; after: string }) {
  return <div className="ca-comparison">
    <section><h4>Original content</h4><p>{before || empty}</p></section>
    <section><h4>AI suggestion</h4><p>{marked(after, before)}</p></section>
  </div>;
}

function SuggestionCard({ proposal, stale, busy, onAccept, onReject, onCopy, onFollow }: {
  proposal: Suggestion; stale: boolean; busy: boolean;
  onAccept: (text: string) => void; onReject: () => void; onCopy: (text: string) => void; onFollow: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(proposal.text);
  return <article className="ca-proposal">
    {proposal.section && <h3>{proposal.section}</h3>}
    <Compare before={proposal.original} after={text} />
    {editing && <label className="ca-field">Edit suggestion
      <textarea rows={4} value={text} maxLength={4000} onChange={(event) => setText(event.target.value)} />
    </label>}
    <p>{proposal.explanation}</p>
    {proposal.changes.length > 0 && <ul>{proposal.changes.map((line, index) => <li key={index}>{line}</li>)}</ul>}
    <details><summary>Review evidence</summary>
      {proposal.evidence.map(({ source, quote }, index) => <figure key={index}>
        <figcaption>{source}</figcaption><blockquote>{quote}</blockquote>
      </figure>)}
    </details>
    {!proposal.id && <p className="ca-muted">Choose a visible target or add a Summary section to save an alternative.</p>}
    <div className="ca-actions">
      {proposal.id && <ActionButton type="button" onClick={() => onAccept(text.trim())}
        disabled={stale || busy || !text.trim()}>Accept suggestion <ChevronRight size={16} /></ActionButton>}
      <button className="repo-button" type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>Edit manually</button>
      <button className="repo-button" type="button" onClick={() => onCopy(text)}>Copy text</button>
      <button className="repo-button" type="button" onClick={onFollow}>Ask follow-up</button>
      <button className="repo-button" type="button" disabled={busy} onClick={onReject}>Reject suggestion</button>
    </div>
  </article>;
}

function Workbench({ id, provider, jobInput }: { id: string; provider: ProviderConfig | undefined; jobInput?: JobInput }) {
  const { api, auth } = useWorkspace();
  const client = useQueryClient();
  const contextKey = ["assistant-context", id];
  const [historyOffset, setHistoryOffset] = useState(0);
  const historyKey = ["assistant-history", id, historyOffset];
  const route = cvRoute(id);
  const context = useQuery({ queryKey: contextKey, gcTime: 0, staleTime: 0,
    queryFn: ({ signal }) => auth.request<Context>(route, { signal }) });
  const [showHistory, setShowHistory] = useState(false);
  const history = useQuery({ queryKey: historyKey, enabled: showHistory, gcTime: 0,
    queryFn: ({ signal }) => auth.request<History[]>(route + "/history?limit=20&offset=" + historyOffset, { signal }) });
  const [feature, setFeature] = useState<Feature>(jobInput ? "tailor" : "summary");
  const [language, setLanguage] = useState<"id" | "en">();
  const [length, setLength] = useState("standard");
  const [style, setStyle] = useState("professional");
  const [targetId, setTarget] = useState("");
  const [input, setInput] = useState("");
  const [lastMessage, setLastMessage] = useState("");
  const [facts, setFacts] = useState("");
  const [jobTitle, setJobTitle] = useState(jobInput?.job_title ?? "");
  const [job, setJob] = useState(jobInput?.job_description ?? "");
  const [jobSkills, setJobSkills] = useState(jobInput);
  const [consent, setConsent] = useState(false);
  const [report, setReport] = useState<Result>();
  const [conversation, setConversation] = useState<ConversationMessage[]>([]);
  const [rejected, setRejected] = useState<Set<number>>(new Set());
  const [stage, setStage] = useState<Stage>();
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [decision, setDecision] = useState<Decision>();
  const [saved, setSaved] = useState<Saved>();
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const controller = useRef<AbortController>(null);
  const messageField = useRef<HTMLTextAreaElement>(null);
  useEffect(() => () => controller.current?.abort(), []);

  const cv = context.data;
  const external = provider?.processing === "external";
  const jobFeature = feature === "ats" || feature === "tailor";
  const mustTarget = requiredTarget.includes(feature);
  const canTarget = mustTarget || optionalTarget.includes(feature);
  const options = cv?.targets.filter((item) =>
    (!categories[feature] || categories[feature].includes(item.category ?? "")) &&
    (!["grammar", "translation"].includes(feature) || item.original.trim())
  ) ?? [];
  const target = options.some((item) => item.id === targetId) && canTarget ? targetId : "";
  const allowed = Boolean(provider?.available && cv && (!external || consent) &&
    (!mustTarget || target) && (feature !== "tailor" || job.trim()));
  const stale = report?.revision !== cv?.revision || Boolean(saved && report && saved.cv.revision !== report.revision);

  function handleError(err: unknown) {
    setError(message(err));
    if (err instanceof ApiError && (err.status === 409 || err.code === "cv_conflict")) {
      setDecision(undefined);
      void context.refetch();
    }
  }

  async function run(retry = false) {
    if (!allowed || !cv || controller.current) return;
    const content = retry && feature === "chat" ? lastMessage : input.trim();
    if (feature === "chat" && !content) return;
    const abort = new AbortController();
    controller.current = abort;
    setRunning(true); setStage(undefined); setError(""); setNotice(""); setConsent(false);
    try {
      const result = await generate(auth, {
        cv_id: id, expected_revision: cv.revision, feature, language: language ?? cv.language,
        item_id: target || undefined, message: content, facts, job_title: jobFeature ? jobTitle : "",
        job_description: jobFeature ? job : "", consent, length, style, regenerate: retry,
        required_skills: jobFeature ? jobSkills?.required_skills : undefined,
        optional_skills: jobFeature ? jobSkills?.optional_skills : undefined,
      }, Boolean(provider?.streaming), abort.signal, setStage);
      if (abort.signal.aborted) return;
      setReport(result);
      setRejected(new Set());
      if (result.conversation) {
        setConversation(result.conversation);
        setLastMessage(content);
        setInput("");
      }
    } catch (err) {
      if (!abort.signal.aborted) handleError(err);
    } finally {
      controller.current = null;
      setRunning(false);
    }
  }

  async function clear() {
    controller.current?.abort();
    setSaving(true); setError("");
    try {
      await auth.request(route + "/conversation", { method: "DELETE" });
      setConversation([]); setLastMessage(""); setReport(undefined); setInput("");
      setFacts(""); setConsent(false); setNotice("Conversation cleared.");
    } catch (err) { handleError(err); }
    finally { setSaving(false); }
  }

  async function reject(proposal: Suggestion, index: number) {
    setSaving(true); setError("");
    try {
      if (proposal.id) await auth.request(route + "/suggestions/" + proposal.id, { method: "DELETE" });
      setRejected((current) => new Set([...current, index]));
      setNotice("Suggestion rejected.");
    } catch (err) { handleError(err); }
    finally { setSaving(false); }
  }

  async function commit() {
    if (!cv || !decision || saving) return;
    const selection = decision;
    if (selection.kind === "apply" && stale) return;
    setSaving(true); setError(""); setNotice("");
    try {
      const applying = selection.kind === "apply";
      const result = await auth.request<Saved>(route + (applying ? "/apply-suggestion" :
        "/history/" + selection.entry.id + "/restore"), {
        method: "POST", body: JSON.stringify({
          expected_revision: cv.revision, confirm: true,
          ...(applying ? { suggestion_id: selection.proposal.id,
            edited_text: selection.text === selection.proposal.text ? undefined : selection.text } : {}),
        }),
      });
      setSaved(result); setDecision(undefined);
      setConversation([]); setLastMessage("");
      client.setQueryData(["cv", id], result.cv);
      void client.invalidateQueries({ queryKey: ["cvs"] });
      void client.invalidateQueries({ queryKey: ["assistant-history", id] });
      await context.refetch();
      setNotice((applying ? "Suggestion saved. " : "Original content restored. ") + "Revision " + result.cv.revision + ".");
    } catch (err) { handleError(err); }
    finally { setSaving(false); }
  }

  async function copy(text: string) {
    try { await navigator.clipboard.writeText(text); setNotice("Text copied."); }
    catch { setError("Clipboard access failed. Select and copy the text manually."); }
  }

  function follow(proposal: Suggestion) {
    setFeature("chat");
    setTarget(proposal.item_id ?? "");
    setInput("How can I clarify this suggestion using the CV evidence?\n\n" + proposal.text.slice(0, 1680));
    setConsent(false);
    requestAnimationFrame(() => messageField.current?.focus());
  }

  if (context.isPending) return <Skeleton label="Loading selected CV" />;
  if (!cv) return <p role="alert">{message(context.error)}</p>;
  return <>
    <div className="ca-layout">
      <section className="ca-panel ca-settings" aria-labelledby="ca-write">
        <div className="ca-document"><FilePenLine size={20} aria-hidden="true" />
          <div><h2>{cv.title}</h2><p>{cv.language === "id" ? "Indonesian" : "English"} · {templateLabel(cv.template_key)}</p>
            <p>Updated {dateLabel(cv.updated_at)} · Revision {cv.revision}</p></div>
        </div>
        <form className="ca-form" onSubmit={(event: FormEvent) => { event.preventDefault(); void run(); }}>
          <h2 id="ca-write">Writing task</h2>
          <label className="ca-field">Feature
            <select disabled={running || saving} value={feature} onChange={(event) => {
              const next = event.target.value as Feature;
              setFeature(next); setTarget(""); setConsent(false); setReport(undefined); setInput(""); setError("");
              setLanguage(next === "translation" ? (cv.language === "id" ? "en" : "id") : undefined);
            }}>
              {Object.entries(features).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
            </select>
          </label>
          {canTarget && <label className="ca-field">CV item
            <select disabled={running || saving} required={mustTarget} value={target} onChange={(event) => {
              setTarget(event.target.value); setConsent(false); setReport(undefined);
            }}>
              <option value="">{mustTarget ? "Select a visible item" : "Whole selected CV"}</option>
              {options.map((item) => <option value={item.id} key={item.id}>{item.section} · {item.title || item.original.slice(0, 65) || "Description"}</option>)}
            </select>
            {mustTarget && options.length === 0 && <small>Add an eligible visible item in the CV editor.</small>}
          </label>}
          <label className="ca-field">Output language
            <select value={language ?? cv.language} disabled={running || saving} onChange={(event) => {
              setLanguage(event.target.value as "id" | "en"); setConsent(false);
            }}>
              <option value="id">Indonesian</option><option value="en">English</option>
            </select>
          </label>
          {(feature === "summary" || feature === "project") && <>
            <label className="ca-field">Length
              <select value={length} onChange={(event) => { setLength(event.target.value); setConsent(false); }}>
                {Object.entries(lengths).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
              </select>
            </label>
            <label className="ca-field">Writing style
              <select value={style} onChange={(event) => { setStyle(event.target.value); setConsent(false); }}>
                {Object.entries(styles).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
              </select>
            </label>
          </>}
          {jobFeature && <>
            <label className="ca-field">Job title <input value={jobTitle} maxLength={255} onChange={(event) => { setJobTitle(event.target.value); setConsent(false); }} /></label>
            <label className="ca-field">Job description
              <textarea value={job} rows={4} required={feature === "tailor"} maxLength={12000}
                onChange={(event) => { setJob(event.target.value); setConsent(false); }} />
              <small>Keep the posting’s required skills on a separate line for local matching.</small>
            </label>
            {jobSkills && <div className="ca-disclosure">
              <p>From Job Matching. Required skills {jobSkills.required_skills.join(", ") || "—"}. Optional skills {jobSkills.optional_skills.join(", ") || "—"}.</p>
              <button className="repo-button" type="button" onClick={() => { setJobSkills(undefined); setConsent(false); }}>Clear carried skills</button>
            </div>}
          </>}
          <label className="ca-field">{feature === "chat" ? "Message" : "Writing instructions (optional)"}
            <textarea rows={3} ref={messageField} value={input} maxLength={1800} required={feature === "chat"}
              onChange={(event) => { setInput(event.target.value); setConsent(false); }} />
          </label>
          <details className="ca-facts"><summary>Add facts you can confirm</summary>
            <label className="ca-field">Confirmed facts
              <textarea value={facts} rows={3} maxLength={1800}
                onChange={(event) => { setFacts(event.target.value); setConsent(false); }} />
            </label>
          </details>
          {external && <div className="ca-disclosure">
            <p>Google Gemini receives relevant visible text from this CV and any instructions or facts you type. For job tasks it also receives the job description and local matching findings. The CV’s contact section is excluded and known contact patterns are redacted.</p>
            <p>Use synthetic or anonymized material with unpaid Gemini access and review free text for private details. <a className="underline" href="https://aistudio.google.com/docs/terms#data-use-unpaid" target="_blank" rel="noreferrer">Google’s data terms</a></p>
            <label><input type="checkbox" checked={consent} disabled={running || saving}
              onChange={(event) => setConsent(event.target.checked)} /> I agree to send this information for this request.</label>
          </div>}
          {provider?.processing === "local" && <p className="ca-muted">This request is processed locally.</p>}
          {provider && !provider.available && <p role="status">The writing provider is currently unavailable.</p>}
          <div className="ca-actions">
            <ActionButton type="submit" disabled={!allowed || running || saving || (feature === "chat" && !input.trim())}>
              {feature === "chat" ? "Send message" : "Generate suggestions"}
            </ActionButton>
            {(report || (feature === "chat" && lastMessage)) && <button className="repo-button" type="button"
              disabled={!allowed || running || saving} onClick={() => void run(true)}>Regenerate</button>}
            {running && <button className="repo-button" type="button" onClick={() => controller.current?.abort()}>Cancel request</button>}
          </div>
        </form>
      </section>
      <section className="ca-panel ca-review" aria-labelledby="ca-review">
        <div className="ca-review-heading"><h2 id="ca-review">{feature === "chat" ? "Writing conversation" : "Review suggestions"}</h2>
          {feature === "chat" && <button className="repo-button" type="button" disabled={saving} onClick={() => void clear()}>Clear conversation</button>}</div>
        {running && <p role="status">{stage ? stages[stage] : "Requesting your draft."}</p>}
        {notice && <p className="ca-success" role="status"><Check size={17} aria-hidden="true" />{notice}</p>}
        {error && <p className="ca-error" role="alert">{error}</p>}
        {feature === "chat" && conversation.length > 0 && <ol aria-label="Conversation messages" className="ca-conversation">
          {conversation.map((entry, index) => <li key={index} data-role={entry.role}><strong>{entry.role === "user" ? "You" : "Assistant"}</strong>
            <p>{entry.content}</p><button className="repo-button" type="button" onClick={() => void copy(entry.content)}>Copy message</button></li>)}
        </ol>}
        {!report && !running && <div className="ca-empty"><MessageSquarePlus size={26} aria-hidden="true" />
          <p>{feature === "chat" ? "Ask about wording or request a targeted rewrite." : "Select a writing task to see alternatives and supporting excerpts here."}</p></div>}
        {report && <>
          {stale && report.suggestions.length > 0 && <p role="status">The CV revision changed. Generate fresh suggestions before saving another edit.</p>}
          {feature !== "chat" && report.reply && <p className="ca-text">{report.reply}</p>}
          {report.blocked > 0 && <p className="ca-error" role="status">{report.blocked} alternative(s) withheld for insufficient evidence.</p>}
          {report.suggestions.map((proposal, index) => !rejected.has(index) && <SuggestionCard
            key={proposal.id ?? proposal.text} proposal={proposal} stale={stale} busy={saving || running}
            onAccept={(text) => setDecision({ kind: "apply", proposal, text })}
            onReject={() => void reject(proposal, index)} onCopy={(text) => void copy(text)}
            onFollow={() => follow(proposal)} />)}
          {report.questions.length > 0 && <section><h3>Clarify before adding</h3><ul>{report.questions.map((value, i) => <li key={i}>{value}</li>)}</ul></section>}
          {report.recommendations.length > 0 && <section><h3>Writing recommendations</h3><ul>{report.recommendations.map((value, i) => <li key={i}>{value}</li>)}</ul></section>}
          {report.matching && <section><h3>Local matching findings</h3>
            {report.matching.available ? <dl className="ca-gaps">
              <div><dt>Matched</dt><dd>{report.matching.matched?.join(", ") || "None found"}</dd></div>
              <div><dt>Required skills without a verified match</dt><dd>{report.matching.missing?.join(", ") || "None found"}</dd></div>
              <div><dt>Uncertain</dt><dd>{report.matching.uncertain?.join(", ") || "None found"}</dd></div>
            </dl> : <p>The local matching engine was unavailable for this request.</p>}
          </section>}
        </>}
      </section>
    </div>
    <section className="ca-panel ca-history">
      <button className="repo-button" type="button" aria-expanded={showHistory} onClick={() => setShowHistory(!showHistory)}>Approved edit history</button>
      {showHistory && <>
        {history.isPending && <Skeleton label="Loading edit history" rows={1} />}
        {history.isError && <p role="alert">{message(history.error)}</p>}
        {history.data?.length === 0 && <p>No approved edits yet.</p>}
        {history.data?.map((entry) => <details key={entry.id}>
          <summary>Revision {entry.revision} · {dateLabel(entry.created_at)}{entry.restored_at ? " · Restored" : ""}</summary>
          <Compare before={entry.before?.text ?? ""} after={entry.after.text} />
          {!entry.restored_at && <button className="repo-button" type="button" disabled={running || saving}
            onClick={() => setDecision({ kind: "restore", entry })}>Restore original</button>}
        </details>)}
        <div className="ca-actions">
          {historyOffset > 0 && <button className="repo-button" type="button"
            onClick={() => setHistoryOffset(historyOffset - 20)}>Newer edits</button>}
          {history.data?.length === 20 && <button className="repo-button" type="button"
            onClick={() => setHistoryOffset(historyOffset + 20)}>Older edits</button>}
        </div>
      </>}
      {saved && <details><summary>Updated CV preview · Revision {saved.cv.revision}</summary>
        <div className="ca-preview"><CVPreview api={api} cv={saved.cv} onConflict={() => void context.refetch()} /></div>
      </details>}
      <Link className="repo-button" href={"/dashboard/cvs/" + id + "/edit"}>Open CV editor</Link>
      <p className="ca-muted">Drafts and chat expire after {provider?.draft_minutes ?? 20} minutes. Approved edits have a recovery record.</p>
    </section>
    {decision && <Modal title={decision.kind === "apply" ? "Confirm this suggestion" : "Restore original content"}
      onClose={() => { if (!saving) setDecision(undefined); }}>
      {decision.kind === "apply" ? <Compare before={decision.proposal.original} after={decision.text} />
        : <Compare before={decision.entry.before?.text ?? ""} after={decision.entry.after.text} />}
      <p className="ca-muted">{decision.kind === "apply" ? "Save this one text change to the selected CV." :
        decision.entry.before ? "Restore the original description from this approved edit." : "Remove the summary item created by this approved edit."}</p>
      {error && <p className="ca-error" role="alert">{error}</p>}
      <div className="ca-actions">
        <ActionButton type="button" disabled={saving} onClick={() => void commit()}>
          {saving ? "Saving…" : decision.kind === "apply" ? "Confirm and save" : "Confirm restore"}
        </ActionButton>
        <button className="repo-button" type="button" disabled={saving} onClick={() => setDecision(undefined)}>Cancel</button>
      </div>
    </Modal>}
  </>;
}

export default function Assistant() {
  const { api, auth } = useWorkspace();
  const cache = useQueryClient();
  const [handoff, setHandoff] = useState(() => cache.getQueryData<JobHandoff>(jobHandoffKey));
  const [id, setId] = useState(handoff?.cvId ?? "");
  useEffect(() => { cache.removeQueries({ queryKey: jobHandoffKey, exact: true }); }, [cache]);
  const list = useCVList(api);
  const provider = useQuery({ queryKey: ["assistant-config"],
    queryFn: ({ signal }) => auth.request<ProviderConfig>(ROOT + "/config", { signal }) });
  return <main className="ca-page">
    <PageTitle title="CV Assistant" description="Improve the wording of a saved CV and approve individual edits." />
    <section className="ca-panel ca-selector">
      <label className="ca-field">Saved CV
        <select value={id} onChange={(event) => { setId(event.target.value); setHandoff(undefined); }}>
          <option value="">Select a saved CV</option>
          {list.data?.map((cv) => <option key={cv.id} value={cv.id}>{cv.title}</option>)}
        </select>
      </label>
      {provider.data?.available && <p className="ca-muted">{provider.data.provider} · {provider.data.model} · {provider.data.processing === "external" ? "External processing" : "Local processing"}</p>}
      {provider.isError && <p role="alert">{message(provider.error)}</p>}
      {list.isError && <p role="alert">{message(list.error)}</p>}
      {list.data?.length === 0 && <Link className="repo-button" href="/dashboard/cvs">Create a CV</Link>}
    </section>
    {id && <Workbench key={id} id={id} provider={provider.data} jobInput={handoff?.job} />}
  </main>;
}
