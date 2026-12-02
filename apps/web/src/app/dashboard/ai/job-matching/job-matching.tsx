
"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { GitCompareArrows, SearchCheck } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { useCVList, useWorkspace } from "../../cvs/cv-session";
import { message } from "../../repository/repository-api";
import { ActionButton, PageTitle, Skeleton } from "../../workspace-ui";
import { analyzeJob, jobHandoffKey, stages, type Component, type JobHandoff, type JobInput,
  type Match, type MatchReport, type ModelStatus, type Stage } from "./matching-api";

const labels: Record<Component, string> = {
  semantic: "Semantic similarity", skill: "Skill compatibility", lexical: "Lexical similarity",
  structured: "Structured compatibility",
};
const percent = (value: number | null) => value === null ? "Unavailable" : Math.round(value * 100) + "%";
const decimal = (value: number | null) => value === null ? "Unavailable" : value.toFixed(3);
const lines = (text: string) => text.split(/[,\n;]/).map((value) => value.trim()).filter(Boolean);
const label = (key: string) => key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());

function SkillList({ title, values }: { title: string; values: string[] }) {
  return <div className="jm-group"><h4>{title}</h4>
    {values.length ? <ul>{values.map((skill, i) => <li key={skill + i}>{skill}</li>)}</ul>
      : <p className="jm-muted">None listed</p>}
  </div>;
}

function MatchCard({ match, report, onAssistant }: { match: Match; report: MatchReport; onAssistant: () => void }) {
  const uncertain = new Set([
    ...report.requirements.uncertain_required, ...report.requirements.uncertain_optional,
  ].map((skill) => skill.toLowerCase()));
  const confirmedMissing = (skills: string[]) => skills.filter((skill) => !uncertain.has(skill.toLowerCase()));
  const id = useId();
  return <article className="jm-card" aria-labelledby={id}>
    <header className="jm-card-title"><div><h3 id={id}>{match.cv_name}</h3>
      <span>Overall matching index</span></div>
      <strong className="jm-index">{match.index === null ? "—" : match.index.toFixed(1)}<small> / 100</small></strong>
    </header>
    <div className="jm-components">
      {(Object.keys(labels) as Component[]).map((key) => <div className="jm-component" key={key}>
        <span>{labels[key]}</span><strong>{percent(match.components[key])}</strong>
        {match.components[key] !== null &&
          <progress max={1} value={match.components[key]} aria-label={labels[key]} />}
      </div>)}
    </div>
    <details className="jm-detail"><summary>Score methodology</summary>
      <p>{report.score_method} The index describes compatibility of the submitted text and saved CV.</p>
      <dl>
        <div><dt>Raw semantic cosine</dt><dd>{decimal(match.semantic_cosine)}</dd></div>
        {Object.entries(match.semantic_fields).map(([key, value]) =>
          <div key={key}><dt>{label(key)}</dt><dd>{decimal(value)}</dd></div>)}
        <div><dt>Field-weighted TF-IDF</dt><dd>{decimal(match.lexical.tfidf)}</dd></div>
        <div><dt>Word unigram cosine</dt><dd>{decimal(match.lexical.word)}</dd></div>
        <div><dt>Required coverage</dt><dd>{percent(match.skills.required_coverage)}</dd></div>
        <div><dt>Optional coverage</dt><dd>{percent(match.skills.optional_coverage)}</dd></div>
        <div><dt>Skill Jaccard</dt><dd>{decimal(match.skills.jaccard)}</dd></div>
        {Object.entries(match.structured_fields).map(([key, score]) =>
          <div key={key}><dt>{label(key)}</dt><dd>{score === null ? "Unavailable" : score ? "Match" : "Different"}</dd></div>)}
        {Object.entries(match.effective_weights).map(([key, weight]) =>
          <div key={key}><dt>{labels[key as Component]} weight</dt><dd>{percent(weight)}</dd></div>)}
      </dl>
    </details>
    <section className="jm-explain"><h4>Why does this CV match?</h4>
      {match.explanation.map((text) => <p key={text}>{text}</p>)}
    </section>
    <section><h4>Skill gap</h4>
      <div className="jm-skill-grid">
        <SkillList title="Matched required" values={match.skills.matched_required} />
        <SkillList title="Missing required" values={confirmedMissing(match.skills.missing_required)} />
        <SkillList title="Matched optional" values={match.skills.matched_optional} />
        <SkillList title="Missing optional" values={confirmedMissing(match.skills.missing_optional)} />
      </div>
    </section>
    <section><h4>Supporting evidence</h4>
      {!match.experience.length && !match.skill_evidence.length && <p className="jm-muted">No comparable excerpts in this saved CV.</p>}
      {match.experience.length > 0 && <div className="jm-evidence">
        <h5>Relevant experience</h5>{match.experience.map((item, i) =>
          <figure key={item.item_id + i}><figcaption>{item.section} · Cosine {decimal(item.cosine ?? null)}</figcaption>
            <blockquote>{item.quote}</blockquote></figure>)}
      </div>}
      {match.skill_evidence.length > 0 && <div className="jm-evidence">
        <h5>Skill evidence</h5>{match.skill_evidence.map((item, i) =>
          <figure key={item.item_id + i}><figcaption>{item.section}</figcaption><blockquote>{item.quote}</blockquote></figure>)}
      </div>}
    </section>
    <div className="jm-links"><Link href={"/dashboard/cvs/" + match.cv_id + "/edit"} className="repo-button">Open CV editor</Link>
      <Link href="/dashboard/ai/cv-assistant" className="repo-button" onNavigate={onAssistant}>Tailor this CV</Link>
      <Link href="/dashboard/repository" className="repo-button">My Repository</Link></div>
  </article>;
}

export default function JobMatching() {
  const cache = useQueryClient();
  const { auth, api, user } = useWorkspace();
  const [mode, setMode] = useState<"single" | "compare">("single");
  const [selected, setSelected] = useState<string[]>([]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [required, setRequired] = useState("");
  const [optional, setOptional] = useState("");
  const [completed, setCompleted] = useState<{ report: MatchReport; job: JobInput }>();
  const report = completed?.report;
  const [error, setError] = useState("");
  const [stage, setStage] = useState<Stage>();
  const controller = useRef<AbortController>(null);
  const cvs = useCVList(api);
  const model = useQuery({
    queryKey: ["matching-models", user.id],
    queryFn: ({ signal }) => auth.request<ModelStatus>("/ai/matching/models", { signal }),
  });
  const saved = cvs.data ?? [];
  const busy = Boolean(stage);
  useEffect(() => () => controller.current?.abort(), []);

  function select(id: string, checked: boolean) {
    setSelected((current) => checked ? [...current, id] : current.filter((entry) => entry !== id));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setError("");
    const selection = selected.filter((id) => saved.some((cv) => cv.id === id));
    if (selection.length < (mode === "compare" ? 2 : 1) || !description.trim()) {
      setError("Select the CVs and enter a job description.");
      return;
    }
    const requiredSkills = lines(required), optionalSkills = lines(optional);
    if ([requiredSkills, optionalSkills].some((items) => items.length > 40 || items.some((item) => item.length > 100))) {
      setError("Use up to 40 skills per list and 100 characters per skill.");
      return;
    }
    const active = new AbortController();
    controller.current = active;
    setCompleted(undefined);
    setStage("loading_cv");
    try {
      const job = {
        job_title: title.trim(), job_description: description.trim(),
        required_skills: requiredSkills, optional_skills: optionalSkills,
      };
      const result = await analyzeJob(auth, selection, job, active.signal, setStage);
      setCompleted({ report: result, job });
    } catch (failure) {
      if (!active.signal.aborted) setError(message(failure));
    } finally {
      controller.current = null;
      setStage(undefined);
    }
  }

  return <main className="jm-page">
    <PageTitle title="Job Matching" description="Compare the content saved in your selected CVs with a job description."
      action={<Link className="repo-button" href="/dashboard/cvs">My CVs</Link>} />
    <form onSubmit={(event) => void submit(event)} className="jm-form">
      <fieldset disabled={busy} className="jm-form-fields">
        <legend className="sr-only">Job matching inputs</legend>
        <div className="jm-modes" aria-label="Matching mode">
          <label><input type="radio" name="match-mode" checked={mode === "single"} onChange={() => { setMode("single"); setSelected([]); }} />
            <SearchCheck size={18} aria-hidden="true" /> Analyze one CV</label>
          <label><input type="radio" name="match-mode" checked={mode === "compare"} onChange={() => { setMode("compare"); setSelected([]); }} />
            <GitCompareArrows size={18} aria-hidden="true" /> Compare CVs</label>
        </div>
        {cvs.isPending && <Skeleton label="Loading your CVs" rows={1} />}
        {cvs.isError && <p role="alert">{message(cvs.error)} <button type="button" className="repo-button" onClick={() => void cvs.refetch()}>Retry CV list</button></p>}
        {cvs.isSuccess && (!saved.length ? <p className="jm-muted">Create and save a CV before starting a match.</p> :
          mode === "single" ? <label className="jm-field">Saved CV
            <select aria-label="Saved CV" value={selected[0] ?? ""} onChange={(event) => setSelected(event.target.value ? [event.target.value] : [])}>
              <option value="">Select a CV</option>
              {saved.map((cv) => <option key={cv.id} value={cv.id}>{cv.title}</option>)}
            </select>
          </label> : <fieldset className="jm-picker"><legend>Saved CVs (select 2–5)</legend>
            {saved.map((cv) => <label key={cv.id}>
              <input type="checkbox" checked={selected.includes(cv.id)}
                disabled={selected.length >= 5 && !selected.includes(cv.id)}
                onChange={(event) => select(cv.id, event.target.checked)} />
              {cv.title}
            </label>)}
          </fieldset>)}
        <label className="jm-field">Job title <small>Optional</small>
          <input value={title} maxLength={255} onChange={(event) => setTitle(event.target.value)} /></label>
        <label className="jm-field">Job description
          <textarea value={description} maxLength={12000} rows={6} required onChange={(event) => setDescription(event.target.value)} />
        </label>
        <div className="jm-skill-grid">
          <label className="jm-field">Required skills <small>Optional · one per line</small>
            <textarea value={required} rows={3} maxLength={4200} onChange={(event) => setRequired(event.target.value)} />
          </label>
          <label className="jm-field">Optional skills <small>Optional · one per line</small>
            <textarea value={optional} rows={3} maxLength={4200} onChange={(event) => setOptional(event.target.value)} />
          </label>
        </div>
      </fieldset>
      <div className="jm-actions">
        <ActionButton type="submit" disabled={busy || !model.data?.available || !saved.length}>
          {mode === "single" ? "Analyze CV" : "Compare selected CVs"}
        </ActionButton>
        {busy && <button className="repo-button" type="button" onClick={() => controller.current?.abort()}>Cancel</button>}
        {model.data?.semantic_model && <small className="jm-muted">{model.data.semantic_model.name} · Local CPU</small>}
      </div>
      {stage && <div role="status" className="jm-progress"><progress aria-label={stages[stage]} /><span>{stages[stage]}…</span></div>}
      {model.isError && <p role="alert" className="jm-alert">{message(model.error)} <button type="button" className="repo-button" onClick={() => void model.refetch()}>Retry model status</button></p>}
      {model.data?.available === false && <p role="alert" className="jm-alert">The local hybrid model is unavailable.</p>}
      {error && <p role="alert" className="jm-alert">{error}</p>}
    </form>
    {report && <section className="jm-results" aria-label="Matching results">
      <header><h2>Matching results</h2><p className="jm-muted">{report.semantic_model}</p></header>
      <div className="jm-card jm-requirements">
        <h3>Job requirements</h3>
        <div className="jm-skill-grid">
          <SkillList title="Entered required skills" values={report.requirements.manual_required} />
          <SkillList title="Detected required skills" values={report.requirements.automatic_required} />
          <SkillList title="Entered optional skills" values={report.requirements.manual_optional} />
          <SkillList title="Detected optional skills" values={report.requirements.automatic_optional} />
          <SkillList title="Required skills to verify" values={report.requirements.uncertain_required} />
          <SkillList title="Optional skills to verify" values={report.requirements.uncertain_optional} />
        </div>
        {report.requirements.experience && <p>Explicit experience requirement · {report.requirements.experience.evidence}</p>}
      </div>
      {report.results.length > 1 && <div className="jm-scroll" role="region" aria-label="CV comparison" tabIndex={0}>
        <table><caption className="sr-only">Selected CV comparison</caption>
          <thead><tr><th>CV</th><th>Matching index</th><th>Semantic cosine</th><th>Required skill coverage</th><th>Missing required skills</th><th>Relevant experience</th></tr></thead>
          <tbody>{report.results.map((match) => <tr key={match.cv_id}><th scope="row">{match.cv_name}</th>
            <td>{match.index ?? "Unavailable"}</td><td>{decimal(match.semantic_cosine)}</td>
            <td>{percent(match.skills.required_coverage)}</td><td>{match.skills.missing_required.join(", ") || "—"}</td>
            <td>{match.experience[0]?.quote || "—"}</td></tr>)}</tbody>
        </table>
      </div>}
      {report.results.map((match) => <MatchCard key={match.cv_id} match={match} report={report}
        onAssistant={() => cache.setQueryData<JobHandoff>(jobHandoffKey, { cvId: match.cv_id, job: completed.job })} />)}
    </section>}
  </main>;
}
