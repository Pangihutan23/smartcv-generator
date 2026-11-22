"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { Archive, ArchiveRestore, Copy, FileText, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { useState } from "react";
import { useForm, type UseFormReturn } from "react-hook-form";
import { z } from "zod";
import { message } from "../repository/repository-api";
import { EmptyState, ErrorState, LoadingState, Modal } from "../repository/repository-ui";
import { type CVMeta, type CVRow, type Catalog, type Mutation, type Status, type Template } from "./cv-api";
import { TemplateSample } from "./cv-preview";
import { useCatalog, useCVSession } from "./cv-session";

export const metadataSchema = z.object({
  title: z.string().trim().min(1, "Enter a CV title.").max(160), cv_type: z.string().min(1),
  language: z.enum(["en", "id"]), target_position: z.string().trim().max(160),
  target_company: z.string().trim().max(160), description: z.string().trim().max(12000),
});
export type MetadataForm = z.infer<typeof metadataSchema>;

export function MetadataFields({ form, catalog }: { form: UseFormReturn<MetadataForm>; catalog: Catalog }) {
  const { register, formState: { errors } } = form;
  return <>
    <label className="cv-field">CV title<input autoComplete="off" maxLength={160} {...register("title")} /></label>
    {errors.title && <p role="alert" className="cv-error">{errors.title.message}</p>}
    <div className="cv-field-grid">
      <label className="cv-field">CV type<select {...register("cv_type")}>{Object.entries(catalog.cv_types).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="cv-field">CV language<select {...register("language")}>{Object.entries(catalog.languages).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="cv-field">Target position<input maxLength={160} {...register("target_position")} /></label>
      <label className="cv-field">Target company<input maxLength={160} {...register("target_company")} /></label>
    </div>
    <label className="cv-field">Description<textarea rows={3} maxLength={12000} {...register("description")} /></label>
  </>;
}

export function metadataValues(cv?: CVMeta): MetadataForm {
  return {
    title: cv?.title ?? "", cv_type: cv?.cv_type ?? "general", language: cv?.language ?? "en",
    target_position: cv?.target_position ?? "", target_company: cv?.target_company ?? "", description: cv?.description ?? "",
  };
}

export function metadataPayload(values: MetadataForm) {
  return { ...values, target_position: values.target_position || null,
    target_company: values.target_company || null, description: values.description || null };
}

export function TemplateChoices({ templates, selected, onSelect }: {
  templates: Template[]; selected: Template; onSelect: (template: Template) => void;
}) {
  return <fieldset className="cv-templates"><legend>Templates</legend>
    {templates.map((template) => <label key={template.key + template.version} className="cv-template">
      <input type="radio" name="cv-template" checked={selected.key === template.key && selected.version === template.version}
        onChange={() => onSelect(template)} />
      <TemplateSample template={template} />
      <span><strong>{template.name}</strong><small>{template.description}</small></span>
    </label>)}
  </fieldset>;
}

function CreateDialog({ catalog, onClose }: { catalog: Catalog; onClose: () => void }) {
  const { api } = useCVSession();
  const router = useRouter();
  const client = useQueryClient();
  const [template, setTemplate] = useState(catalog.templates[0]);
  const [account, setAccount] = useState(false);
  const form = useForm<MetadataForm>({ resolver: zodResolver(metadataSchema), defaultValues: metadataValues() });
  const create = useMutation({
    mutationFn: (data: MetadataForm) => api.create({ ...metadataPayload(data), template_key: template.key, template_version: template.version, use_account_details: account }),
    onSuccess: (cv) => {
      client.setQueryData(["cv", cv.id], cv);
      void client.invalidateQueries({ queryKey: ["cvs"] });
      onClose();
      router.push("/dashboard/cvs/" + cv.id + "/edit");
    },
  });
  return <Modal title="Create CV" onClose={() => { if (!create.isPending) onClose(); }}>
    <form className="cv-form" noValidate onSubmit={form.handleSubmit((values) => create.mutate(values))}>
      <MetadataFields form={form} catalog={catalog} />
      <label className="cv-check"><input type="checkbox" checked={account} onChange={(event) => setAccount(event.target.checked)} />Copy my account name and email into this CV</label>
      <TemplateChoices templates={catalog.templates} selected={template} onSelect={setTemplate} />
      {create.isError && <p className="cv-error" role="alert">{message(create.error)}</p>}
      <div className="cv-actions"><button className="cv-btn" type="button" disabled={create.isPending} onClick={onClose}>Cancel</button>
        <button className="cv-btn cv-primary" type="submit" disabled={create.isPending}>{create.isPending ? "Creating…" : "Create CV"}</button></div>
    </form>
  </Modal>;
}

export default function CVDashboard() {
  const { api } = useCVSession();
  const catalog = useCatalog(api);
  const client = useQueryClient();
  const [status, setStatus] = useState<Status>();
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);
  const [deleting, setDeleting] = useState<CVRow>();
  const [feedback, setFeedback] = useState("");
  const documents = useQuery({
    queryKey: ["cvs", status, search.trim()], queryFn: ({ signal }) => api.list(status, search.trim(), signal),
  });
  const action = useMutation({
    mutationFn: ({ cv, change }: { cv: CVRow; change: Mutation; feedback: string }) => api.mutate(cv.id, cv.revision, change),
    onSuccess: (_data, variables) => {
      setDeleting(undefined);
      setFeedback(variables.feedback);
      void client.invalidateQueries({ queryKey: ["cvs"] });
      void client.invalidateQueries({ queryKey: ["cv", variables.cv.id] });
    },
  });
  function apply(cv: CVRow, change: Mutation, feedback: string) {
    setFeedback("");
    action.mutate({ cv, change, feedback });
  }
  return <main className="cv-dashboard">
    <div className="cv-dashboard-title"><div><h1>Your CVs</h1><p>Organize your documents and tailor each one to its purpose.</p></div>
      <button className="cv-btn cv-primary" disabled={!catalog.data} onClick={() => setCreating(true)}><Plus size={19} />Create CV</button></div>
    <div className="cv-toolbar">
      <div className="cv-filter" role="group" aria-label="Filter CVs">
        {([["All", undefined], ["Draft", "draft"], ["Archived", "archived"]] as const).map(([label, value]) =>
          <button key={label} className="cv-btn" aria-pressed={status === value} onClick={() => setStatus(value)}>{label}</button>)}
      </div>
      <label className="cv-search"><Search size={18} aria-hidden="true" /><input type="search" aria-label="Search CVs" value={search} maxLength={160} placeholder="Search by title" onChange={(event) => setSearch(event.target.value)} /></label>
    </div>
    {feedback && <p className="cv-feedback" role="status">{feedback}</p>}
    {action.isError && !deleting && <ErrorState text={message(action.error)} retry={() => { action.reset(); void documents.refetch(); }} />}
    {catalog.isError && <ErrorState text={message(catalog.error)} retry={() => void catalog.refetch()} />}
    {documents.isPending ? <LoadingState label="Loading your CVs…" /> : documents.isError
      ? <ErrorState text={message(documents.error)} retry={() => void documents.refetch()} />
      : documents.data.length === 0 ? <EmptyState title="No CVs found" description={status || search ? "Try a different filter or search." : "Create a CV to start selecting its content."} />
      : <ul className="cv-documents">{documents.data.map((cv) => <li key={cv.id} className="cv-document">
        <span className="cv-document-icon"><FileText size={23} /></span>
        <div className="cv-document-text"><h2><Link href={"/dashboard/cvs/" + cv.id + "/edit"}>{cv.title}</Link></h2>
          <p>{[catalog.data?.cv_types[cv.cv_type] ?? cv.cv_type, catalog.data?.templates.find((template) => template.key === cv.template_key && template.version === cv.template_version)?.name ?? cv.template_key, cv.target_position].filter(Boolean).join(" · ")}</p>
          <small>Updated <time dateTime={cv.updated_at}>{new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(cv.updated_at))}</time></small></div>
        <span className="cv-status" data-status={cv.status}>{cv.status}</span>
        <div className="cv-card-actions">
          <Link className="cv-btn" aria-label={"Edit " + cv.title} href={"/dashboard/cvs/" + cv.id + "/edit"}><Pencil size={16} />Edit</Link>
          <button className="cv-btn cv-icon" aria-label={"Duplicate " + cv.title} title="Duplicate" disabled={action.isPending}
            onClick={() => apply(cv, { method: "POST", path: "/duplicate", data: { title: cv.title.slice(0, 153).trimEnd() + " (copy)" } }, "CV duplicated.")}><Copy size={17} /></button>
          <button className="cv-btn cv-icon" title={cv.status === "draft" ? "Archive" : "Restore"}
            aria-label={(cv.status === "draft" ? "Archive " : "Restore ") + cv.title} disabled={action.isPending}
            onClick={() => apply(cv, { method: "PATCH", data: { status: cv.status === "draft" ? "archived" : "draft" } }, cv.status === "draft" ? "CV archived." : "CV restored.")}>
            {cv.status === "draft" ? <Archive size={17} /> : <ArchiveRestore size={17} />}
          </button>
          <button className="cv-btn cv-icon cv-delete-icon" aria-label={"Delete " + cv.title} title="Delete" disabled={action.isPending}
            onClick={() => { action.reset(); setDeleting(cv); }}><Trash2 size={17} /></button>
        </div>
      </li>)}</ul>}
    {creating && catalog.data && <CreateDialog catalog={catalog.data} onClose={() => setCreating(false)} />}
    {deleting && <Modal title="Delete CV?" onClose={() => { if (!action.isPending) setDeleting(undefined); }}>
      <p>Permanently delete <strong>{deleting.title}</strong> and its CV sections and snapshots?</p>
      {action.isError && <p className="cv-error" role="alert">{message(action.error)}</p>}
      <div className="cv-actions"><button className="cv-btn" disabled={action.isPending} onClick={() => setDeleting(undefined)}>Cancel</button>
        <button className="cv-btn cv-danger" disabled={action.isPending} onClick={() => apply(deleting, { method: "DELETE" }, "CV deleted.")}>Delete CV</button></div>
    </Modal>}
  </main>;
}

