"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useState } from "react";
import { message, type IndexEntry } from "../repository/repository-api";
import { EmptyState, ErrorState, LoadingState, Modal, Pagination } from "../repository/repository-ui";
import { type Catalog, type CV, type CVApi, type Section, type Source } from "./cv-api";
import { SnapshotBlock } from "./cv-preview";

const contentKey = (item: Source) => item.category + "/" + item.id;

export function ContentPicker({ api, cv, catalog, section, onAdd, onClose }: {
  api: CVApi; cv: CV; catalog: Catalog; section: Section; onAdd: (sources: Source[]) => Promise<void>; onClose: () => void;
}) {
  const fixedCategory = section.settings.category;
  const [category, setCategory] = useState(fixedCategory ?? "");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<Record<string, IndexEntry>>({});
  const [detail, setDetail] = useState<IndexEntry>();
  const sources = Object.values(selected);
  const page = useQuery({
    queryKey: ["cv-content", cv.id, category, search.trim(), offset],
    queryFn: ({ signal }) => api.content(cv.id, category, search.trim(), offset, 10, signal),
    staleTime: 0,
  });
  const entry = useQuery({
    queryKey: ["cv-source", cv.id, detail?.category, detail?.id], enabled: Boolean(detail),
    queryFn: ({ signal }) => api.source(cv.id, detail!, signal),
  });
  const add = useMutation({ mutationFn: onAdd, onSuccess: onClose });
  const existing = new Set(section.items.map((item) => item.source_category + "/" + item.source_id));
  return <Modal title="Add content from repository" onClose={() => { if (!add.isPending) onClose(); }}>
    <div className="cv-picker-filter">
      <label className="cv-field">Category
        <select value={category} disabled={Boolean(fixedCategory)} onChange={(event) => {
          setCategory(event.target.value); setOffset(0); setDetail(undefined);
        }}>
          <option value="">All categories</option>
          {Object.entries(catalog.source_categories).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="cv-search"><Search size={17} /><input type="search" aria-label="Search repository content"
        placeholder="Search entries" value={search} maxLength={160} onChange={(event) => { setSearch(event.target.value); setOffset(0); }} /></label>
    </div>
    {page.isPending ? <LoadingState label="Loading repository content…" />
      : page.isError ? <ErrorState text={message(page.error)} retry={() => void page.refetch()} />
      : !page.data.items.length ? <EmptyState title="No entries found" description="Change the search or add entries in your repository." />
      : <><ul className="cv-picker-list">
        {page.data.items.map((item) => {
          const key = contentKey(item);
          const alreadyAdded = existing.has(key);
          return <li key={key}>
            <label className="cv-check"><input type="checkbox" checked={alreadyAdded || Boolean(selected[key])}
              disabled={alreadyAdded || add.isPending || (sources.length >= 50 && !selected[key])}
              onChange={(event) => {
                const checked = event.target.checked;
                setSelected((current) => {
                  if (checked) return { ...current, [key]: item };
                  const next = { ...current }; delete next[key]; return next;
                });
              }} />
              <span><strong>{item.title}</strong><small>{alreadyAdded ? "In this section" : item.subtitle || catalog.source_categories[item.category]}</small></span>
            </label>
            <button className="cv-btn" type="button" aria-label={"Preview " + item.title} aria-expanded={detail ? contentKey(detail) === key : false}
              onClick={() => setDetail(detail && contentKey(detail) === key ? undefined : item)}>Preview</button>
          </li>;
        })}
      </ul><Pagination offset={offset} limit={page.data.limit} total={page.data.total} onChange={setOffset} /></>}
    {detail && <section className="cv-source-detail" aria-label="Selected repository preview">
      <h3>{catalog.source_categories[detail.category]}</h3>
      {entry.isPending ? <LoadingState label="Loading entry…" /> : entry.isError
        ? <ErrorState text={message(entry.error)} retry={() => void entry.refetch()} />
        : <SnapshotBlock snapshot={entry.data} language={cv.language} />}
    </section>}
    {sources.length > 0 && <ul className="cv-picker-tags" aria-label="Selected entries">{sources.map((source) =>
      <li key={contentKey(source)}><button type="button" className="cv-btn" disabled={add.isPending} aria-label={"Unselect " + source.title}
        onClick={() => setSelected((current) => {
          const next = { ...current }; delete next[contentKey(source)]; return next;
        })}>{source.title} ×</button></li>)}</ul>}
    {add.isError && <p className="cv-error" role="alert">{message(add.error)}</p>}
    <div className="cv-actions cv-picker-footer"><span role="status">{sources.length} selected</span>
      <button className="cv-btn cv-primary" type="button" disabled={!sources.length || add.isPending}
        onClick={() => add.mutate(sources.map(({ id, category }) => ({ id, category })))}>{add.isPending ? "Adding…" : "Add selected content"}</button>
    </div>
  </Modal>;
}

