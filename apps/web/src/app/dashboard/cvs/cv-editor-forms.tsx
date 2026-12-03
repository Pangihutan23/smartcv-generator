"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useCallback, useEffect, useRef, useState, type BaseSyntheticEvent } from "react";
import { useForm, useWatch, type FieldValues, type UseFormReturn } from "react-hook-form";
import { z } from "zod";
import { message } from "../repository/repository-api";
import { Modal } from "../repository/repository-ui";
import { personalFields, type CV, type CVApi, type Catalog, type Item, type Mutation, type Personal, type PersonalKey, type Section, type TextContent } from "./cv-api";
import { MetadataFields, metadataPayload, metadataSchema, metadataValues, type MetadataForm } from "./cv-dashboard";
import { TemplateGallery } from "./cv-gallery";
import { CVPreview } from "./cv-preview";

type Save = (action: Mutation) => Promise<CV>;

type DraftProps = { save: Save; onClose: () => void; onDirty: (value: boolean) => void };

function useDraft<T extends FieldValues>({ form, save, onDirty, autosave }: {
  form: UseFormReturn<T>; save: (values: T) => Promise<unknown>; onDirty: (value: boolean) => void; autosave: boolean;
}) {
  const values = useWatch({ control: form.control });
  const fingerprint = JSON.stringify(values);
  const [lastSaved, setLastSaved] = useState(fingerprint);
  const [phase, setPhase] = useState<"initial" | "saving" | "saved" | "failed">("initial");
  const [failure, setFailure] = useState<{ key: string; message: string }>();
  const inFlight = useRef(false);
  const dirty = fingerprint !== lastSaved;
  const pending = phase === "saving";
  const { handleSubmit } = form;
  const run = useCallback((event?: BaseSyntheticEvent) => handleSubmit(async (validated) => {
    if (inFlight.current || (!dirty && autosave)) return;
    inFlight.current = true;
    setPhase("saving");
    setFailure(undefined);
    try {
      await save(validated);
      setLastSaved(fingerprint);
      setPhase("saved");
    } catch (error) {
      setFailure({ key: fingerprint, message: message(error) });
      setPhase("failed");
    } finally {
      inFlight.current = false;
    }
  }, () => {
    setFailure({ key: fingerprint, message: "Review the highlighted fields before saving." });
    setPhase("failed");
  })(event), [autosave, dirty, fingerprint, handleSubmit, save]);
  useEffect(() => { onDirty(dirty || pending); }, [dirty, pending, onDirty]);
  useEffect(() => () => onDirty(false), [onDirty]);
  useEffect(() => {
    if (!autosave || !dirty || pending || failure?.key === fingerprint) return;
    const timer = window.setTimeout(() => { void run(); }, 650);
    return () => window.clearTimeout(timer);
  }, [autosave, dirty, pending, fingerprint, failure, run]);
  const status = pending ? "Saving…" : failure?.key === fingerprint ? "Save failed" : dirty ? "Unsaved changes" : phase === "saved" ? "Saved" : "";
  return { dirty, pending, run, status, error: failure?.key === fingerprint ? failure.message : undefined };
}

function DraftActions({ state, onClose, autosave, submitLabel }: {
  state: ReturnType<typeof useDraft>; onClose: () => void; autosave: boolean; submitLabel?: string;
}) {
  return <>
    {state.error && <p className="cv-error" role="alert">{state.error}</p>}
    <div className="cv-actions cv-draft-actions"><span role="status" aria-live="polite">{state.status}</span>
      <button className="cv-btn" type="button" disabled={state.pending} onClick={onClose}>{autosave ? "Done" : "Cancel"}</button>
      {(!autosave || state.dirty) && <button className="cv-btn cv-primary" type="submit" disabled={state.pending}>
        {submitLabel ?? (state.error ? "Retry save" : "Save now")}
      </button>}
    </div>
  </>;
}

function canClose(draft: { pending: boolean; dirty: boolean }) {
  return !draft.pending && (!draft.dirty || window.confirm("Discard these unsaved changes?"));
}

export function SettingsDialog({ cv, catalog, save, onClose, onDirty }: DraftProps & { cv: CV; catalog: Catalog }) {
  const form = useForm<MetadataForm>({ resolver: zodResolver(metadataSchema), defaultValues: metadataValues(cv) });
  const draft = useDraft({ form, save: (values) => save({ method: "PATCH", data: metadataPayload(values) }), onDirty, autosave: true });
  const close = () => { if (canClose(draft)) onClose(); };
  return <Modal title="CV settings" onClose={close}><form className="cv-form" noValidate onSubmit={draft.run}>
    <MetadataFields form={form} catalog={catalog} />
    <DraftActions state={draft} onClose={close} autosave />
  </form></Modal>;
}

const personalKeys = Object.keys(personalFields) as PersonalKey[];
const optionalLink = z.union([z.literal(""), z.url({ protocol: /^https?$/ })]);
const personalSchema = z.object({
  full_name: z.string().trim().max(160), professional_title: z.string().trim().max(160),
  email: z.union([z.literal(""), z.email()]), phone: z.string().trim().max(160),
  location: z.string().trim().max(160), linkedin_url: optionalLink, github_url: optionalLink,
  portfolio_url: optionalLink, website: optionalLink,
});
type PersonalForm = z.infer<typeof personalSchema>;

export function PersonalDialog({ details, save, onClose, onDirty }: DraftProps & { details: Personal }) {
  const form = useForm<PersonalForm>({
    resolver: zodResolver(personalSchema),
    defaultValues: Object.fromEntries(personalKeys.map((key) => [key, details[key] ?? ""])) as PersonalForm,
  });
  const draft = useDraft({ form, save: (values) => save({
    method: "PATCH", path: "/personal-details",
    data: Object.fromEntries(Object.entries(values).map(([key, value]) => [key, value || null])),
  }), onDirty, autosave: true });
  const close = () => { if (canClose(draft)) onClose(); };
  return <Modal title="Personal details" onClose={close}><form className="cv-form" noValidate onSubmit={draft.run}>
    <div className="cv-field-grid">{personalKeys.map((key) => <label className="cv-field" key={key}>{personalFields[key]}
      <input type={key === "email" ? "email" : key === "phone" ? "tel" : key.endsWith("_url") || key === "website" ? "url" : "text"}
        {...form.register(key)} />{form.formState.errors[key] && <span className="cv-error" role="alert">{form.formState.errors[key]?.message}</span>}
    </label>)}</div>
    <DraftActions state={draft} onClose={close} autosave />
  </form></Modal>;
}

const sectionSchema = z.object({ title: z.string().trim().min(1, "Enter a section name.").max(160) });

export function RenameDialog({ section, save, onClose, onDirty }: DraftProps & { section: Section }) {
  const form = useForm({ resolver: zodResolver(sectionSchema), defaultValues: { title: section.title } });
  const draft = useDraft({ form, save: (values) => save({ method: "PATCH", path: "/sections/" + section.id, data: values }), onDirty, autosave: true });
  const close = () => { if (canClose(draft)) onClose(); };
  return <Modal title="Rename section" onClose={close}><form className="cv-form" noValidate onSubmit={draft.run}>
    <label className="cv-field">Section name<input maxLength={160} {...form.register("title")} />
      {form.formState.errors.title && <span className="cv-error" role="alert">{form.formState.errors.title.message}</span>}</label>
    <DraftActions state={draft} onClose={close} autosave />
  </form></Modal>;
}

const textFields = { title: "Item title", subtitle: "Subtitle", text: "Content" } as const;
const textKeys = Object.keys(textFields) as (keyof TextContent)[];
const textSchema = z.object({ title: z.string().trim().max(160), subtitle: z.string().trim().max(160), text: z.string().trim().max(12000) });
const manualSchema = textSchema.refine(
  (values) => Boolean(values.title || values.subtitle || values.text),
  { path: ["text"], message: "Enter some content." },
);

export function ManualDialog({ item, section, save, onClose, onDirty }: DraftProps & { item?: Item; section: Section }) {
  const form = useForm({ resolver: zodResolver(manualSchema), defaultValues: {
    title: item?.content_snapshot.title ?? "", subtitle: item?.content_snapshot.subtitle ?? "", text: item?.content_snapshot.text ?? "",
  } });
  const draft = useDraft({ form, save: async (manual) => {
    await save({ method: item ? "PATCH" : "POST", path: item ? "/items/" + item.id : "/sections/" + section.id + "/items", data: { manual } });
    if (!item) onClose();
  }, onDirty, autosave: Boolean(item) });
  const close = () => { if (canClose(draft)) onClose(); };
  return <Modal title={section.section_type === "summary" ? "Professional summary" : item ? "Edit manual item" : "Add manual item"} onClose={close}>
    <form className="cv-form" noValidate onSubmit={draft.run}>
      {textKeys.filter((key) => section.section_type !== "summary" || key === "text").map((key) => <label className="cv-field" key={key}>
        {section.section_type === "summary" ? "Summary" : textFields[key]}
        {key === "text" ? <textarea rows={6} maxLength={12000} {...form.register(key)} /> : <input maxLength={160} {...form.register(key)} />}
        {form.formState.errors[key] && <span role="alert" className="cv-error">{form.formState.errors[key]?.message}</span>}
      </label>)}
      <DraftActions state={draft} onClose={close} autosave={Boolean(item)} submitLabel={item ? undefined : "Add to CV"} />
    </form>
  </Modal>;
}

const overrideSchema = textSchema.extend({
  override_title: z.boolean(), override_subtitle: z.boolean(), override_text: z.boolean(), hidden_fields: z.array(z.string()),
});

export function OverrideDialog({ item, save, onClose, onDirty }: DraftProps & { item: Item }) {
  const { display_override: override, content_snapshot: snapshot } = item;
  const form = useForm({ resolver: zodResolver(overrideSchema), defaultValues: {
    title: override.title ?? snapshot.title, subtitle: override.subtitle ?? snapshot.subtitle, text: override.text ?? snapshot.text,
    override_title: override.title !== undefined, override_subtitle: override.subtitle !== undefined,
    override_text: override.text !== undefined, hidden_fields: override.hidden_fields ?? [],
  } });
  const values = useWatch({ control: form.control });
  const draft = useDraft({ form, onDirty, autosave: true, save: (values) => save({
    method: "PATCH", path: "/items/" + item.id, data: {
      display_override: { hidden_fields: values.hidden_fields, ...Object.fromEntries(
        textKeys.filter((key) => values[`override_${key}`]).map((key) => [key, values[key]])
      ) },
    },
  }) });
  const close = () => { if (canClose(draft)) onClose(); };
  return <Modal title="Edit item display" onClose={close}><form className="cv-form" noValidate onSubmit={draft.run}>
    {textKeys.map((key) => <div className="cv-override" key={key}>
      <label className="cv-check"><input type="checkbox" {...form.register(`override_${key}`)} />Override {textFields[key].toLowerCase()}</label>
      {values[`override_${key}`] && <label className="cv-field">{textFields[key]}
        {key === "text" ? <textarea rows={5} maxLength={12000} {...form.register(key)} /> : <input maxLength={160} {...form.register(key)} />}
      </label>}
    </div>)}
    {snapshot.fields.length > 0 && <fieldset className="cv-hidden-fields"><legend>Hide fields in this CV</legend>{snapshot.fields.map((field) =>
      <label className="cv-check" key={field.key}><input type="checkbox" checked={values.hidden_fields?.includes(field.key) ?? false}
        onChange={(event) => {
          const hidden = form.getValues("hidden_fields");
          form.setValue("hidden_fields", event.target.checked ? [...hidden, field.key] : hidden.filter((key) => key !== field.key));
        }} />{field.label}</label>)}</fieldset>}
    <DraftActions state={draft} onClose={close} autosave />
  </form></Modal>;
}

export function TemplatesDialog({ api, cv, catalog, save, close }: { api: CVApi; cv: CV; catalog: Catalog; save: Save; close: () => void }) {
  const [template, setTemplate] = useState(cv.template);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const different = cv.template.key !== template.key || cv.template.version !== template.version;
  return <Modal title="Choose a template" className="cv-gallery-dialog" onClose={() => { if (!busy) close(); }}>
    <TemplateGallery api={api} templates={catalog.templates} selected={template} onSelect={setTemplate} />
    <details className="cv-gallery-own" open={different || undefined}>
      <summary>Your CV in {template.name}</summary>
      <CVPreview api={api} cv={cv} template={template} zoom={85} />
    </details>
    {failure && <p role="alert" className="cv-error">{failure}</p>}
    <div className="cv-actions"><button className="cv-btn" disabled={busy} onClick={close}>Cancel</button>
      <button className="cv-btn cv-primary" disabled={!different || busy} onClick={async () => {
        setBusy(true); setFailure("");
        try { await save({ method: "PATCH", data: { template_key: template.key, template_version: template.version } }); close(); }
        catch (error) { setFailure(message(error)); }
        finally { setBusy(false); }
      }}>{busy ? "Applying…" : "Apply template"}</button>
    </div>
  </Modal>;
}

