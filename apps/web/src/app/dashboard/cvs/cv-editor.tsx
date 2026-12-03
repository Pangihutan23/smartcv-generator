"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, Download, Eye, EyeOff, FileText, LayoutTemplate, ListPlus, Pencil, Plus, RefreshCw, Settings2, Trash2, UserRound,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError, message } from "../repository/repository-api";
import { EmptyState, ErrorState, LoadingState, Modal } from "../repository/repository-ui";
import type { Catalog, Comparison, CV, CVApi, Item, Mutation, RefreshResult, Section } from "./cv-api";
import { ContentPicker } from "./cv-content-picker";
import { ManualDialog, OverrideDialog, PersonalDialog, RenameDialog, SettingsDialog, TemplatesDialog } from "./cv-editor-forms";
import { ExportDialog } from "./cv-export-dialog";
import { DesignDialog } from "./cv-design-settings";
import { regionLabels } from "./cv-gallery";
import { CVPreview, SnapshotBlock } from "./cv-preview";
import { confirmNavigation, useCatalog, useCVSession } from "./cv-session";
import { SortableList } from "./cv-sortable";

type Dialog =
  | { kind: "settings" | "personal" | "templates" | "design" | "section" | "export" }
  | { kind: "rename" | "picker"; section: Section }
  | { kind: "manual"; section: Section; item?: Item }
  | { kind: "override" | "refresh"; item: Item }
  | { kind: "remove"; title: string; path: string };

export default function CVEditor({ id }: { id: string }) {
  const { api, setUnsaved } = useCVSession();
  const catalog = useCatalog(api);
  const document = useQuery({
    queryKey: ["cv", id], queryFn: ({ signal }) => api.get(id, signal),
    staleTime: Infinity, refetchOnWindowFocus: false,
  });
  if (document.isError && document.error instanceof ApiError && [404, 422].includes(document.error.status)) {
    return <main className="ws-page"><h1 className="ws-editor-missing">CV not found</h1>
      <EmptyState title="This CV is unavailable" description="Return to My CVs to open one of your saved documents." />
      <Link className="cv-btn" href="/dashboard/cvs">Return to My CVs</Link>
    </main>;
  }
  if (document.isError || catalog.isError) {
    return <main className="ws-page"><Link className="cv-btn" href="/dashboard/cvs"><ArrowLeft size={16} />Your CVs</Link>
      <ErrorState text={message(document.error ?? catalog.error)} retry={() => { void document.refetch(); void catalog.refetch(); }} />
    </main>;
  }
  if (!document.data || !catalog.data) return <LoadingState label="Opening CV…" />;
  return <Editor key={id} cv={document.data} catalog={catalog.data} api={api} setUnsaved={setUnsaved}
    reload={async () => { await document.refetch({ throwOnError: true }); }} />;
}

function Editor({ cv, catalog, api, setUnsaved, reload }: {
  cv: CV; catalog: Catalog; api: CVApi; setUnsaved: (value: boolean) => void; reload: () => Promise<void>;
}) {
  const client = useQueryClient();
  const { notify } = useCVSession();
  const [selected, setSelected] = useState<string>();
  const [tab, setTab] = useState<"sections" | "content" | "preview">("sections");
  const [zoom, setZoom] = useState(90);
  const [dialog, setDialog] = useState<Dialog>();
  const [dirty, setDirty] = useState(false);
  const [notice, setNotice] = useState("");
  const [failure, setFailure] = useState<{ text: string; conflict: boolean }>();
  const [reloading, setReloading] = useState(false);
  const lock = useRef(false);
  const currentRevision = useRef(cv.revision);
  const mutation = useMutation({
    mutationFn: async ({ revision, action }: { revision: number; action: Mutation }) => {
      if (action.path?.endsWith("/refresh")) {
        const result = await api.mutate<RefreshResult>(cv.id, revision, action);
        if (result.status === "refreshed") return result.cv;
        throw new Error(result.status === "missing" ? "The source was removed. Your CV snapshot is still available." : "The snapshot no longer needs refreshing.");
      }
      return api.mutate(cv.id, revision, action);
    },
  });
  const busy = mutation.isPending || reloading;
  const unsaved = dirty || busy;

  useEffect(() => { setUnsaved(unsaved); }, [unsaved, setUnsaved]);
  useEffect(() => () => setUnsaved(false), [setUnsaved]);
  useEffect(() => {
    currentRevision.current = cv.revision;
  }, [cv.revision]);


  async function save(action: Mutation, success = "Saved") {
    if (lock.current) throw new Error("Wait for the current save to finish.");
    lock.current = true;
    setFailure(undefined);
    setNotice("");
    try {
      const updated = await mutation.mutateAsync({ revision: currentRevision.current, action });
      currentRevision.current = updated.revision;
      client.setQueryData(["cv", cv.id], updated);
      void client.invalidateQueries({ queryKey: ["cvs"] });
      setNotice(success);
      if (!["Saved", "Sections reordered.", "Items reordered."].includes(success)) notify("CV updated.");
      return updated;
    } catch (error) {
      setFailure({ text: message(error), conflict: error instanceof ApiError && error.code === "cv_conflict" });
      throw error;
    } finally {
      lock.current = false;
    }
  }

  function change(action: Mutation, success: string) {
    void save(action, success).catch(() => undefined);
  }

  async function reloadEditor() {
    if (dirty && !window.confirm("Discard the unsaved draft and reload the latest CV?")) return;
    setDialog(undefined);
    setReloading(true);
    try { await reload(); setFailure(undefined); setNotice("Latest version loaded."); }
    catch (error) { setFailure({ text: message(error), conflict: false }); }
    finally { setReloading(false); }
  }

  const section = cv.sections.find((entry) => entry.id === selected) ?? cv.sections[0];
  const close = () => setDialog(undefined);
  const draftProps = { save, onClose: close, onDirty: setDirty };
  const itemName = (item: Item) => item.display_override.title || item.content_snapshot.title || (section?.section_type === "summary" ? "Summary" : "Manual content");
  const showSection = (entry: Section) => { setSelected(entry.id); setTab("content"); };

  return <main className="cv-editor">
    <div className="cv-editor-header">
      <div className="cv-editor-identity"><Link className="cv-btn cv-icon" aria-label="Back to your CVs" href="/dashboard/cvs"
        onNavigate={(event) => { if (unsaved && !confirmNavigation()) event.preventDefault(); }}><ArrowLeft size={19} /></Link>
        <div><h1>{cv.title}</h1><p>{catalog.cv_types[cv.cv_type]} · {cv.template.name}</p></div>
      </div>
      <div className="cv-editor-actions">
        <span className="cv-save-status" data-tone={failure ? "error" : notice ? "success" : undefined} role="status">
          {mutation.isPending ? "Saving…" : failure?.conflict ? "Conflict detected" : failure ? "Save failed" : dirty ? "Unsaved changes" : notice}
        </span>
        <button className="cv-btn cv-primary" disabled={unsaved} onClick={() => setDialog({ kind: "export" })}>
          <Download size={17} />Download PDF
        </button>
      </div>
    </div>
    {failure && <div className="cv-editor-error" role="alert">
      <span>{failure.text}</span>{failure.conflict && <button className="cv-btn" disabled={busy} onClick={() => void reloadEditor()}>Reload latest CV</button>}
    </div>}
    <div className="cv-editor-tabs" role="group" aria-label="Editor panels">
      {(["sections", "content", "preview"] as const).map((name) =>
        <button className="cv-btn" type="button" key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>{name}</button>)}
    </div>
    <div className="cv-editor-grid" data-tab={tab}>
      <aside className="cv-panel cv-sections-panel" aria-label="CV settings and sections">
        <div className="cv-panel-head"><h2>Structure</h2><button className="cv-btn cv-icon" type="button" title="CV settings" aria-label="CV settings"
          disabled={busy} onClick={() => setDialog({ kind: "settings" })}><Settings2 size={18} /></button></div>
        <div className="cv-shortcuts">
          <button className="cv-btn" disabled={busy} onClick={() => setDialog({ kind: "personal" })}><UserRound size={16} />Personal details</button>
          <button className="cv-btn" disabled={busy} onClick={() => setDialog({ kind: "templates" })}><LayoutTemplate size={16} />Change template</button>
          <button className="cv-btn" disabled={busy} onClick={() => setDialog({ kind: "design" })}><Settings2 size={16} />Design settings</button>
          {section && ["repository", "custom", "manual"].includes(section.section_type) && <button className="cv-btn" disabled={busy}
            onClick={() => setDialog({ kind: "picker", section })}><ListPlus size={16} />Add content from repository</button>}
        </div>
        {Object.keys(cv.personal_details_snapshot).length > 0 && !cv.sections.some((entry) => entry.section_type === "personal") &&
          <p className="cv-panel-note">Add the Personal details section to display your saved details in the CV.</p>}
        <div className="cv-panel-head cv-section-head"><h3>Sections</h3>
          <button className="cv-btn cv-icon" aria-label="Add section" title="Add section" disabled={busy} onClick={() => setDialog({ kind: "section" })}><Plus size={19} /></button></div>
        {cv.sections.length === 0 ? <p className="cv-panel-note">Add the sections you want to include.</p>
          : <SortableList label="CV sections" disabled={busy} onReorder={(ids) => change({ method: "PUT", path: "/sections/reorder", data: { ids } }, "Sections reordered.")}
            rows={cv.sections.map((entry) => ({ id: entry.id, title: entry.title, content:
              <button className="cv-section-link" type="button" aria-current={entry.id === section?.id ? "true" : undefined} onClick={() => showSection(entry)}>
                <span>{entry.title}</span>{!entry.is_visible && <EyeOff size={14} aria-label="Hidden" />}
              </button> }))} />}
      </aside>
      <section className="cv-panel cv-content-panel" aria-label="Section editor">
        {section ? <>
          <div className="cv-panel-head">
            <div><h2>{section.title}</h2>{!section.is_visible && <small>Hidden in preview</small>}</div>
            <div className="cv-inline-actions">
              <button className="cv-btn cv-icon" title="Rename section" aria-label="Rename section" disabled={busy} onClick={() => setDialog({ kind: "rename", section })}><Pencil size={17} /></button>
              <button className="cv-btn cv-icon" disabled={busy} aria-label={section.is_visible ? "Hide section" : "Show section"} title={section.is_visible ? "Hide section" : "Show section"}
                onClick={() => change({ method: "PATCH", path: "/sections/" + section.id, data: { is_visible: !section.is_visible } }, section.is_visible ? "Section hidden." : "Section shown.")}>
                {section.is_visible ? <EyeOff size={18} /> : <Eye size={18} />}</button>
              <button className="cv-btn cv-icon cv-delete-icon" title="Remove section" aria-label="Remove section" disabled={busy}
                onClick={() => setDialog({ kind: "remove", title: section.title, path: "/sections/" + section.id })}><Trash2 size={17} /></button>
            </div>
          </div>
          {cv.template.design && <div className="cv-section-placement">
            <label className="cv-field">Section placement<select disabled={busy}
              value={section.settings.placement && cv.template.design.regions.includes(section.settings.placement)
                ? section.settings.placement : "default"}
              onChange={(event) => change({ method: "PATCH", path: "/sections/" + section.id,
                data: { placement: event.target.value } }, "Section placement saved.")}>
              <option value="default">Template default</option>
              {cv.template.design.regions.map((region) => <option key={region} value={region}>{regionLabels[region]}</option>)}
            </select></label>
          </div>}
          {section.section_type === "personal" ? <div className="cv-panel-body"><p>The information below belongs to this CV.</p>
            <button className="cv-btn" disabled={busy} onClick={() => setDialog({ kind: "personal" })}>Edit personal details</button>
            <dl className="cv-personal-list">{Object.entries(cv.personal_details_snapshot).map(([key, value]) =>
              <div key={key}><dt>{key.replaceAll("_", " ")}</dt><dd>{value}</dd></div>)}</dl>
          </div> : <div className="cv-panel-body">
            <div className="cv-content-actions">
              {section.section_type !== "summary" && <button className="cv-btn cv-primary" disabled={busy}
                onClick={() => setDialog({ kind: "picker", section })}><ListPlus size={17} />Add content</button>}
              {(section.section_type !== "summary" || !section.items.length) && <button className="cv-btn" disabled={busy}
                onClick={() => setDialog({ kind: "manual", section })}><Plus size={17} />{section.section_type === "summary" ? "Write summary" : "Add manual item"}</button>}
            </div>
            {section.items.length === 0 ? <EmptyState title="This section is empty" description={section.section_type === "summary" ? "Write a summary for this CV." : "Choose repository entries or write an item for this CV."} />
              : <SortableList label="Section items" disabled={busy} onReorder={(ids) => change({ method: "PUT", path: "/sections/" + section.id + "/items/reorder", data: { ids } }, "Items reordered.")}
                rows={section.items.map((item) => ({ id: item.id, title: itemName(item), content:
                  <div className="cv-item">
                    <strong>{itemName(item)}</strong>
                    {item.display_override.is_hidden && <small>Hidden in preview and AI analysis</small>}
                    <small>{item.item_type === "manual" ? "Manual" : catalog.source_categories[item.source_category ?? ""]}</small>
                    {item.content_snapshot.text && <p>{item.display_override.text ?? item.content_snapshot.text}</p>}
                    <div className="cv-inline-actions">
                      {section.section_type !== "summary" && <button className="cv-btn" disabled={busy}
                        onClick={() => change({ method: "PATCH", path: "/items/" + item.id + "/visibility",
                          data: { is_visible: Boolean(item.display_override.is_hidden) } },
                        item.display_override.is_hidden ? "Item shown." : "Item hidden.")}>
                        {item.display_override.is_hidden ? <Eye size={14} /> : <EyeOff size={14} />}
                        {item.display_override.is_hidden ? "Show item" : "Hide item"}</button>}
                      <button className="cv-btn" disabled={busy} onClick={() => setDialog(item.item_type === "manual" ? { kind: "manual", section, item } : { kind: "override", item })}><Pencil size={14} />{item.item_type === "manual" ? "Edit" : "Edit display"}</button>
                      {item.item_type === "repository" && <button className="cv-btn" disabled={busy} onClick={() => setDialog({ kind: "refresh", item })}><RefreshCw size={14} />Refresh from Repository</button>}
                      <button className="cv-btn cv-icon cv-delete-icon" aria-label={"Remove " + itemName(item)} title="Remove item" disabled={busy}
                        onClick={() => setDialog({ kind: "remove", title: itemName(item), path: "/items/" + item.id })}><Trash2 size={16} /></button>
                    </div>
                  </div> }))} />}
          </div>}
        </> : <EmptyState title="Choose a section to edit" description="Add a section to start building your CV." />}
      </section>
      <aside className="cv-panel cv-preview-panel" aria-label="Live preview">
        <div className="cv-panel-head"><h2><FileText size={17} />Live preview</h2>
          <label className="cv-zoom">Zoom<select value={zoom} onChange={(event) => setZoom(Number(event.target.value))}>
            {[50, 75, 90, 100, 125, 150].map((size) => <option key={size} value={size}>{size}%</option>)}
          </select></label>
        </div>
        <p className="ws-paper-size">A4 · {cv.template.layout.page_width_mm} × {cv.template.layout.page_height_mm} mm</p>
        <CVPreview api={api} cv={cv} zoom={zoom} onConflict={() => void reloadEditor()} />
      </aside>
    </div>
    {dialog?.kind === "settings" && <SettingsDialog cv={cv} catalog={catalog} {...draftProps} />}
    {dialog?.kind === "personal" && <PersonalDialog details={cv.personal_details_snapshot} {...draftProps} />}
    {dialog?.kind === "templates" && <TemplatesDialog api={api} cv={cv} catalog={catalog} save={save} close={close} />}
    {dialog?.kind === "design" && <DesignDialog api={api} cv={cv} palettes={catalog.palettes ?? {}} {...draftProps} />}
    {dialog?.kind === "export" && <ExportDialog api={api} cvId={cv.id} template={cv.template} onClose={close} notify={notify}
      confirmedRevision={() => unsaved || lock.current ? undefined : currentRevision.current} />}
    {dialog?.kind === "section" && <AddSectionDialog cv={cv} catalog={catalog} close={close} onAdd={async (data) => {
      const updated = await save({ method: "POST", path: "/sections", data }, "Section added.");
      const added = updated.sections.find((entry) => !cv.sections.some((prior) => prior.id === entry.id));
      if (added) showSection(added);
    }} />}
    {dialog?.kind === "rename" && <RenameDialog section={dialog.section} {...draftProps} />}
    {dialog?.kind === "picker" && <ContentPicker api={api} cv={cv} catalog={catalog} section={dialog.section} onClose={close}
      onAdd={async (sources) => { await save({ method: "POST", path: "/sections/" + dialog.section.id + "/items", data: { sources } }, sources.length === 1 ? "Entry added." : "Entries added."); }} />}
    {dialog?.kind === "manual" && <ManualDialog item={dialog.item} section={dialog.section} {...draftProps} />}
    {dialog?.kind === "override" && <OverrideDialog item={dialog.item} {...draftProps} />}
    {dialog?.kind === "refresh" && <RefreshDialog api={api} cv={cv} item={dialog.item} catalog={catalog} close={close}
      onRefresh={async (comparison) => {
        if (comparison.expected_revision !== currentRevision.current) {
          setFailure({ text: "The CV changed since you opened the editor.", conflict: true });
          throw new Error("Close this dialog and reload the latest CV before continuing.");
        }
        await save({ method: "POST", path: "/items/" + dialog.item.id + "/refresh",
          data: { confirm: true, source_digest: comparison.source_digest } }, "Snapshot refreshed.");
      }} />}
    {dialog?.kind === "remove" && <Modal title="Remove from CV?" onClose={() => { if (!busy) close(); }}>
      <p>Remove <strong>{dialog.title}</strong> from this CV?</p>
      {failure && <p role="alert" className="cv-error">{failure.text}</p>}
      <div className="cv-actions"><button className="cv-btn" disabled={busy} onClick={close}>Cancel</button>
        <button className="cv-btn cv-danger" disabled={busy} onClick={() => {
          void save({ method: "DELETE", path: dialog.path }, "Removed from CV.").then(close).catch(() => undefined);
        }}>Remove from CV</button></div>
    </Modal>}
  </main>;
}

function AddSectionDialog({ cv, catalog, onAdd, close }: {
  cv: CV; catalog: Catalog; onAdd: (data: { preset: string; title?: string }) => Promise<void>; close: () => void;
}) {
  const available = Object.entries(catalog.section_presets).filter(([key]) => !cv.sections.some((section) => section.section_key === key));
  const [preset, setPreset] = useState(available[0]?.[0] ?? "custom");
  const [title, setTitle] = useState("");
  const add = useMutation({ mutationFn: onAdd, onSuccess: close });
  return <Modal title="Add section" onClose={() => { if (!add.isPending) close(); }}>
    <form className="cv-form" onSubmit={(event) => { event.preventDefault(); add.mutate({ preset, ...(title.trim() ? { title: title.trim() } : {}) }); }}>
      <label className="cv-field">Section type<select value={preset} onChange={(event) => setPreset(event.target.value)}>
        {available.map(([key, value]) => <option key={key} value={key}>{value.titles[cv.language]}</option>)}
      </select></label>
      <label className="cv-field">Section name<input value={title} maxLength={160} placeholder={catalog.section_presets[preset]?.titles[cv.language]} onChange={(event) => setTitle(event.target.value)} /></label>
      {add.isError && <p role="alert" className="cv-error">{message(add.error)}</p>}
      <div className="cv-actions"><button className="cv-btn" type="button" disabled={add.isPending} onClick={close}>Cancel</button>
        <button className="cv-btn cv-primary" type="submit" disabled={add.isPending}>{add.isPending ? "Adding…" : "Add section"}</button></div>
    </form>
  </Modal>;
}

function RefreshDialog({ api, cv, item, catalog, close, onRefresh }: {
  api: CVApi; cv: CV; item: Item; catalog: Catalog; close: () => void;
  onRefresh: (comparison: Extract<Comparison, { status: "changed" | "unchanged" }>) => Promise<void>;
}) {
  const compare = useQuery({
    queryKey: ["cv-compare", cv.id, cv.revision, item.id], queryFn: () => api.compare(cv, item), gcTime: 0, staleTime: Infinity,
  });
  const refresh = useMutation({ mutationFn: onRefresh, onSuccess: close });
  const data = compare.data;
  return <Modal title="Refresh from Repository" onClose={() => { if (!refresh.isPending) close(); }}>
    <p>Source: {catalog.source_categories[item.source_category ?? ""]} · {item.content_snapshot.title}</p>
    {compare.isPending ? <LoadingState label="Comparing snapshots…" /> : compare.isError
      ? <ErrorState text={message(compare.error)} retry={() => void compare.refetch()} />
      : data?.status === "missing" ? <p role="status">The source entry is unavailable. The saved CV snapshot is still available.</p>
      : data && <>
        {data.status === "unchanged" && <p role="status">The repository entry matches the saved snapshot.</p>}
        <div className="cv-compare">
          <section><h3>Saved snapshot</h3><SnapshotBlock snapshot={data.previous} language={cv.language} /></section>
          <section><h3>Repository now</h3><SnapshotBlock snapshot={data.latest} language={cv.language} /></section>
        </div>
      </>}
    {refresh.isError && <p className="cv-error" role="alert">{message(refresh.error)}</p>}
    <div className="cv-actions"><button className="cv-btn" disabled={refresh.isPending} onClick={close}>Close</button>
      {refresh.isError && <button className="cv-btn" onClick={() => { refresh.reset(); void compare.refetch(); }}>Compare again</button>}
      {data?.status === "changed" && <button className="cv-btn cv-primary" disabled={refresh.isPending || compare.isFetching || refresh.isError}
        onClick={() => refresh.mutate(data)}>{refresh.isPending ? "Refreshing…" : "Confirm refresh"}</button>}
    </div>
  </Modal>;
}

