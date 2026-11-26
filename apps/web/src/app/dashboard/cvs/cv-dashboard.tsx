"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { Archive, ArchiveRestore, Copy, Eye, FileText, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { useDeferredValue, useEffect, useState } from "react";
import { useForm, type UseFormReturn } from "react-hook-form";
import { z } from "zod";
import { message } from "../repository/repository-api";
import { EmptyState, ErrorState, Modal, Pagination } from "../repository/repository-ui";
import { type CVMeta, type CVRow, type Catalog, type Mutation, type Status, type Template } from "./cv-api";
import { CVPreview, TemplateSample } from "./cv-preview";
import { useCatalog, useCVList, useCVSession } from "./cv-session";
import { ActionButton, PageTitle, Skeleton } from "../workspace-ui";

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

export function CreateDialog({ catalog, onClose }: { catalog: Catalog; onClose: () => void }) {
  const { api, notify, setUnsaved } = useCVSession();
  const router = useRouter();
  const client = useQueryClient();
  const [template, setTemplate] = useState(catalog.templates[0]);
  const [account, setAccount] = useState(false);
  const form = useForm<MetadataForm>({ resolver: zodResolver(metadataSchema), defaultValues: metadataValues() });
  const create = useMutation({
    mutationFn: (data: MetadataForm) => api.create({ ...metadataPayload(data), template_key: template.key, template_version: template.version, use_account_details: account }),
    onSuccess: (cv) => {
      client.setQueryData(["cv", cv.id], cv);
      setUnsaved(false);
      notify("CV created.");
      void client.invalidateQueries({ queryKey: ["cvs"] });
      onClose();
      router.push("/dashboard/cvs/" + cv.id + "/edit");
    },
  });
  const dirty = form.formState.isDirty || account || template.key !== catalog.templates[0].key;
  useEffect(() => { setUnsaved(dirty || create.isPending); }, [dirty, create.isPending, setUnsaved]);
  useEffect(() => () => setUnsaved(false), [setUnsaved]);
  const close = () => { if (!create.isPending && (!dirty || window.confirm("Discard this CV draft?"))) onClose(); };
  return <Modal title="Create CV" onClose={close}>
    <form className="cv-form" noValidate onSubmit={form.handleSubmit((values) => create.mutate(values))}>
      <MetadataFields form={form} catalog={catalog} />
      <label className="cv-check"><input type="checkbox" checked={account} onChange={(event) => setAccount(event.target.checked)} />Copy my account name and email into this CV</label>
      <TemplateChoices templates={catalog.templates} selected={template} onSelect={setTemplate} />
      {create.isError && <p className="cv-error" role="alert">{message(create.error)}</p>}
      <div className="cv-actions"><button className="cv-btn" type="button" disabled={create.isPending} onClick={close}>Cancel</button>
        <button className="cv-btn cv-primary" type="submit" disabled={create.isPending}>{create.isPending ? "Creating…" : "Create CV"}</button></div>
    </form>
  </Modal>;
}

const PER_PAGE = 9;
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function CVRows({ rows, catalog, compact = false }: {
  rows: CVRow[]; catalog?: Catalog; compact?: boolean;
}) {
  const { api, notify } = useCVSession();
  const client = useQueryClient();
  const [preview, setPreview] = useState<CVRow>();
  const [deleting, setDeleting] = useState<CVRow>();
  const action = useMutation({
    mutationFn: ({ cv, change }: { cv: CVRow; change: Mutation; feedback: string }) => api.mutate(cv.id, cv.revision, change),
    onSuccess: (_data, { cv, feedback }) => {
      setDeleting(undefined);
      notify(feedback);
      void client.invalidateQueries({ queryKey: ["cvs"] });
      void client.invalidateQueries({ queryKey: ["cv", cv.id] });
    },
    onError: (error, { change }) => { if (change.method !== "DELETE") notify(message(error), "error"); },
  });
  function apply(cv: CVRow, change: Mutation, feedback: string) {
    action.mutate({ cv, change, feedback });
  }
  return <>
    <ul className="cv-documents" data-compact={compact || undefined}>{rows.map((cv) => {
      const editor = "/dashboard/cvs/" + cv.id + "/edit";
      const template = catalog?.templates.find((item) => item.key === cv.template_key && item.version === cv.template_version);
      const Heading = compact ? "h3" : "h2";
      return <li key={cv.id} className="cv-document">
        <div className="cv-document-top"><span className="cv-document-icon"><FileText size={22} aria-hidden="true" /></span>
          <span className="cv-status" data-status={cv.status}>{cv.status}</span></div>
        <div className="cv-document-text">
          <Heading><Link href={editor}>{cv.title}</Link></Heading>
          <p>{[catalog?.cv_types[cv.cv_type] ?? cv.cv_type, template?.name ?? cv.template_key, catalog?.languages[cv.language] ?? cv.language].join(" · ")}</p>
          {cv.target_position && <p className="cv-role">{cv.target_position}</p>}
          <small>Updated <time dateTime={cv.updated_at}>{dateFormat.format(new Date(cv.updated_at))}</time></small>
        </div>
        <div className="cv-card-actions">
          <Link className="cv-btn" aria-label={"Edit " + cv.title} href={editor}><Pencil size={16} />Edit</Link>
          <button className="cv-btn cv-icon" aria-label={"Preview " + cv.title} title="Preview" onClick={() => setPreview(cv)}><Eye size={17} /></button>
          <button className="cv-btn cv-icon" aria-label={"Duplicate " + cv.title} title="Duplicate" disabled={action.isPending}
            onClick={() => apply(cv, { method: "POST", path: "/duplicate", data: { title: cv.title.slice(0, 153).trimEnd() + " (copy)" } }, "CV duplicated.")}><Copy size={17} /></button>
          <button className="cv-btn cv-icon" title={cv.status === "draft" ? "Archive" : "Restore"}
            aria-label={(cv.status === "draft" ? "Archive " : "Restore ") + cv.title} disabled={action.isPending}
            onClick={() => apply(cv, { method: "PATCH", data: { status: cv.status === "draft" ? "archived" : "draft" } }, cv.status === "draft" ? "CV archived." : "CV restored.")}>
            {cv.status === "draft" ? <Archive size={17} /> : <ArchiveRestore size={17} />}
          </button>
          {!compact && <button className="cv-btn cv-icon cv-delete-icon" aria-label={"Delete " + cv.title} title="Delete" disabled={action.isPending}
            onClick={() => { action.reset(); setDeleting(cv); }}><Trash2 size={17} /></button>}
        </div>
      </li>;
    })}</ul>
    {action.isError && !deleting && <ErrorState text="Reload the list before retrying this action." retry={() => { action.reset(); void client.invalidateQueries({ queryKey: ["cvs"] }); }} />}
    {preview && <Modal title={preview.title} onClose={() => setPreview(undefined)}>
      <CVPreview api={api} cv={preview} zoom={85} onConflict={() => { setPreview(undefined); void client.invalidateQueries({ queryKey: ["cvs"] }); }} />
      <div className="cv-actions"><Link className="cv-btn cv-primary" href={"/dashboard/cvs/" + preview.id + "/edit"}>Open editor</Link></div>
    </Modal>}
    {deleting && <Modal title="Delete CV?" onClose={() => { if (!action.isPending) setDeleting(undefined); }}>
      <p>Permanently delete <strong>{deleting.title}</strong> and its CV sections and snapshots?</p>
      {action.isError && <p className="cv-error" role="alert">{message(action.error)}</p>}
      <div className="cv-actions"><button className="cv-btn" disabled={action.isPending} onClick={() => setDeleting(undefined)}>Cancel</button>
        <button className="cv-btn cv-danger" disabled={action.isPending} onClick={() => apply(deleting, { method: "DELETE" }, "CV deleted.")}>Delete CV</button></div>
    </Modal>}
  </>;
}

export default function CVDashboard() {
  const { api } = useCVSession();
  const catalog = useCatalog(api);
  const [status, setStatus] = useState<Status>();
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const deferredSearch = useDeferredValue(search.trim());
  const documents = useCVList(api, status, deferredSearch);
  const rows = documents.data ?? [];
  const pageOffset = Math.min(offset, Math.max(0, Math.floor((rows.length - 1) / PER_PAGE) * PER_PAGE));
  return <main className="ws-page ws-library">
    <PageTitle title="Your CVs" description="Create and manage the CVs you tailor for each opportunity."
      action={<ActionButton disabled={!catalog.data} onClick={() => setCreating(true)}><Plus size={17} />Create CV</ActionButton>} />
    <div className="cv-toolbar">
      <div className="cv-filter" role="group" aria-label="Filter CVs">
        {([["All", undefined], ["Draft", "draft"], ["Archived", "archived"]] as const).map(([label, value]) =>
          <button key={label} className="cv-btn" aria-pressed={status === value} onClick={() => { setStatus(value); setOffset(0); }}>{label}</button>)}
      </div>
      <label className="cv-search"><Search size={18} aria-hidden="true" /><input type="search" aria-label="Search CVs" value={search} maxLength={160} placeholder="Search CVs" onChange={(event) => { setSearch(event.target.value); setOffset(0); }} /></label>
    </div>
    {catalog.isError && <ErrorState text={message(catalog.error)} retry={() => void catalog.refetch()} />}
    {documents.isPending ? <Skeleton label="Loading your CVs…" /> : documents.isError
      ? <ErrorState text={message(documents.error)} retry={() => void documents.refetch()} />
      : rows.length === 0 ? <EmptyState title="No CVs found" description={status || search ? "Try a different filter or search." : "Create a CV to start selecting its content."}
        onAdd={!status && !search && catalog.data ? () => setCreating(true) : undefined} actionLabel="Create your first CV" />
      : <><CVRows rows={rows.slice(pageOffset, pageOffset + PER_PAGE)} catalog={catalog.data} />
        {rows.length > PER_PAGE && <Pagination limit={PER_PAGE} offset={pageOffset} total={rows.length} onChange={setOffset} />}</>}
    {creating && catalog.data && <CreateDialog catalog={catalog.data} onClose={() => setCreating(false)} />}
  </main>;
}

