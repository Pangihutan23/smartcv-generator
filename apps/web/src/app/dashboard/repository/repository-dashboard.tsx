"use client";

import { useState } from "react";
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, Plus, Pencil, Trash2 } from "lucide-react";
import { EntryForm } from "./entry-form";
import RepositoryLogin from "./repository-login";
import {
  createRepositoryApi, lookupAll, message, queryString,
  type Category, type Entry, type IndexEntry, type Page, type RepositoryApi, type User,
} from "./repository-api";
import {
  CategoryCard, CategoryIcon, DataList, DeleteConfirmation, EmptyState, ErrorState, FilterBar, LoadingState,
  Modal, Pagination, RepositoryHeader, RepositorySidebar, SearchBar, displayOption,
} from "./repository-ui";

const PAGE_SIZE = 8;
type Selection = { category: Category; id: string };
type EditSelection = { category: Category; entry?: Entry };

export default function RepositoryDashboard() {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } }));
  const [api] = useState(createRepositoryApi);
  return <QueryClientProvider client={client}><RepositoryShell api={api}/></QueryClientProvider>;
}

export function RepositoryShell({ api }: { api: RepositoryApi }) {
  const query = useQueryClient();
  const [signedOutMenu, setSignedOutMenu] = useState(false);
  const session = useQuery({ queryKey: ["session"], queryFn: () => api.restore(), staleTime: Infinity });
  const signOut = useMutation({
    mutationFn: () => api.logout(),
    onSuccess: async () => {
      await query.cancelQueries({ queryKey: ["repository"] });
      query.setQueryData(["session"], null);
      query.removeQueries({ queryKey: ["repository"] });
    },
  });
  if (session.data) return <Workspace key={session.data.id} user={session.data} api={api}
    onLogout={() => signOut.mutate()} authError={signOut.error ? message(signOut.error) : undefined}/>;
  return <div className="repo-shell">
    <RepositorySidebar categories={[]} selected={null} onSelect={() => undefined}
      open={signedOutMenu} onClose={() => setSignedOutMenu(false)} signedIn={false}/>
    {signedOutMenu && <button className="repo-mobile-shade" aria-label="Close navigation" onClick={() => setSignedOutMenu(false)}/>}
    <div className="repo-panel">
      <RepositoryHeader onMenu={() => setSignedOutMenu(true)}/>
      <main className="repo-main">
        {session.isPending ? <LoadingState label="Checking session…"/> : session.isError
          ? <ErrorState text={message(session.error)} retry={() => void session.refetch()}/>
          : <RepositoryLogin api={api} onLogin={(user) => query.setQueryData(["session"], user)}/>}
      </main>
    </div>
  </div>;
}

function entryIndex(entry: Entry, category: Category): IndexEntry {
  const subtitle = category.subtitle ? entry[category.subtitle] : undefined;
  return { id: entry.id, category: category.path, title: String(entry[category.title]),
    subtitle: subtitle == null ? null : String(subtitle), updated_at: entry.updated_at };
}

function EntryDetails({ entry, category, sections, skills, onEdit, onDelete }: {
  entry: Entry; category: Category; sections: Entry[]; skills: Entry[]; onEdit: () => void; onDelete: () => void;
}) {
  return <>
    <p className="repo-form-category">{category.label}</p>
    <dl className="repo-detail-list">
      {category.fields.map((field) => {
        const value = entry[field.name];
        if (value == null || value === "" || (Array.isArray(value) && value.length === 0)) return null;
        let display: string;
        if (field.kind === "skills" && Array.isArray(value)) {
          display = value.map((id) => String(skills.find((item) => item.id === id)?.name || id)).join(", ");
        } else if (field.kind === "section") {
          display = String(sections.find((item) => item.id === value)?.section_name || value);
        } else if (Array.isArray(value)) {
          display = value.join(", ");
        } else if (typeof value === "object") {
          display = JSON.stringify(value, null, 2);
        } else if (typeof value === "boolean") {
          display = value ? "Yes" : "No";
        } else {
          display = field.kind === "choice" ? displayOption(String(value)) : String(value);
        }
        return <div key={field.name}><dt>{field.label}</dt><dd>{field.kind === "url"
          ? <a href={display} target="_blank" rel="noopener noreferrer">{display}</a>
          : display}</dd></div>;
      })}
    </dl>
    <div className="repo-dialog-actions"><button className="repo-button repo-delete-link" onClick={onDelete}><Trash2 size={17}/>Delete</button>
      <button className="repo-button repo-primary" onClick={onEdit}><Pencil size={16}/>Edit entry</button></div>
  </>;
}

function Workspace({ api, user, onLogout, authError }: {
  api: RepositoryApi; user: User; onLogout: () => void; authError?: string;
}) {
  const client = useQueryClient();
  const key = ["repository", user.id];
  const [categoryPath, setCategoryPath] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("updated_desc");
  const [filter, setFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [editing, setEditing] = useState<EditSelection | null>(null);
  const [detail, setDetail] = useState<Selection | null>(null);
  const [deleting, setDeleting] = useState<(Selection & { title: string }) | null>(null);
  const [notice, setNotice] = useState("");

  const catalog = useQuery({ queryKey: [...key, "categories"], queryFn: ({ signal }) =>
    api.request<Category[]>("/repository/categories", { signal }), staleTime: Infinity });
  const categories = catalog.data ?? [];
  const category = categories.find((item) => item.path === categoryPath);
  const totals = useQuery({ queryKey: [...key, "summary"], queryFn: ({ signal }) =>
    api.request<Record<string, number>>("/repository/summary", { signal }) });
  const query = q.trim();
  const mode = category ? "category" : query ? "search" : "recent";
  const shown = useQuery({
    queryKey: [...key, "list", mode, category?.path, query, offset, sort, filter],
    queryFn: async ({ signal }): Promise<Page<IndexEntry>> => {
      if (!category) return api.request("/repository/" + mode + queryString({ q: query, offset, limit: PAGE_SIZE }), { signal });
      const filtering = category.active_field ? { active: filter }
        : category.path === "custom-entries" ? { section_id: filter } : { kind: filter };
      const result = await api.request<Page<Entry>>("/" + category.path + queryString({
        q: query, offset, sort, limit: PAGE_SIZE, ...filtering,
      }), { signal });
      return { ...result, items: result.items.map((entry) => entryIndex(entry, category)) };
    },
    enabled: catalog.isSuccess,
  });
  const selectedEntry = useQuery({
    queryKey: [...key, "entry", detail?.category.path, detail?.id],
    queryFn: ({ signal }) => api.request<Entry>("/" + detail!.category.path + "/" + detail!.id, { signal }),
    enabled: detail !== null,
  });
  const fields = (editing?.category ?? detail?.category)?.fields ?? [];
  const sectionOptions = useQuery({
    queryKey: [...key, "options", "custom-sections"],
    queryFn: ({ signal }) => lookupAll(api, "custom-sections", signal),
    enabled: fields.some((field) => field.kind === "section") || category?.path === "custom-entries",
  });
  const skillOptions = useQuery({
    queryKey: [...key, "options", "skills"],
    queryFn: ({ signal }) => lookupAll(api, "skills", signal),
    enabled: fields.some((field) => field.kind === "skills"),
  });
  const sections = sectionOptions.data ?? [];
  const skills = skillOptions.data ?? [];

  const save = useMutation({
    mutationFn: ({ edit, values }: { edit: EditSelection; values: Record<string, unknown> }) =>
      api.request<Entry>("/" + edit.category.path + (edit.entry ? "/" + edit.entry.id : ""), {
        method: edit.entry ? "PATCH" : "POST", body: JSON.stringify(values),
      }),
    onSuccess: (_, { edit }) => {
      void client.invalidateQueries({ queryKey: key });
      setNotice(edit.entry ? "Entry updated." : "Entry added.");
      setEditing(null);
    },
  });
  const remove = useMutation({
    mutationFn: (entry: Selection) => api.request("/" + entry.category.path + "/" + entry.id + "?confirm=true", { method: "DELETE" }),
    onSuccess: () => {
      if (offset && shown.data?.items.length === 1) setOffset(Math.max(0, offset - PAGE_SIZE));
      void client.invalidateQueries({ queryKey: key });
      setDeleting(null);
      setNotice("Entry deleted.");
    },
  });

  const changeCategory = (path: string | null) => {
    setCategoryPath(path); setOffset(0); setQ(""); setFilter(""); setSort("updated_desc"); setMobileMenu(false);
  };
  const openEntry = (item: IndexEntry) => {
    const selected = categories.find(({ path }) => path === item.category);
    if (selected) setDetail({ category: selected, id: item.id });
  };
  const beginCreation = (selected?: Category) => {
    setNotice("");
    if (selected) setEditing({ category: selected });
    else setChoosing(true);
  };

  return <div className="repo-shell">
    <RepositorySidebar categories={categories} selected={categoryPath} onSelect={changeCategory}
      open={mobileMenu} onClose={() => setMobileMenu(false)} signedIn/>
    {mobileMenu && <button className="repo-mobile-shade" aria-label="Close navigation" onClick={() => setMobileMenu(false)}/>}
    <div className="repo-panel">
      <RepositoryHeader user={user.full_name} onLogout={onLogout} onMenu={() => setMobileMenu(true)}/>
      <main className="repo-main">
        <div className="repo-hero">
          <div className="repo-hero-copy">
            <span className="repo-hero-icon">{category ? <CategoryIcon path={category.path} size={25}/> : <Database size={26}/>}</span>
            <div><h1>{category ? category.label : "Personal Data Repository"}</h1>
              <p>{category ? "Manage your saved entries in this category." : "Keep your professional information organized and ready to reuse."}</p></div>
          </div>
          <button className="repo-button repo-primary" disabled={!categories.length} onClick={() => beginCreation(category)}><Plus size={20}/>Add entry</button>
        </div>
        {authError && <ErrorState text={authError}/>}
        {notice && <div role="status" className="repo-notice">{notice}</div>}
        {catalog.isError ? <ErrorState text={message(catalog.error)} retry={() => void catalog.refetch()}/>
          : catalog.isPending ? <LoadingState/> : <>
          <section className="repo-content-block" aria-label="Repository search and filters">
            <SearchBar value={q} onChange={(text) => { setQ(text); setOffset(0); }}
              placeholder={category ? "Search " + category.label.toLowerCase() : "Search across your repository"}/>
            {category && <FilterBar category={category} sort={sort} filter={filter} sections={sections}
               onSort={(value) => { setSort(value); setOffset(0); }}
               onFilter={(value) => { setFilter(value); setOffset(0); }}/>}
          </section>
          {!category && !query && <section className="repo-content-block" aria-label="Categories">
            <div className="repo-section-heading"><h2>Categories</h2>{totals.data && <span>{Object.values(totals.data).reduce((a, b) => a + b, 0)} total entries</span>}</div>
            {totals.isError && <ErrorState text={message(totals.error)} retry={() => void totals.refetch()}/>}
            <div className="repo-category-grid">{categories.map((item) => <CategoryCard key={item.path} category={item}
              count={totals.data?.[item.key]} onOpen={() => changeCategory(item.path)}/>)}</div>
          </section>}
          <section className="repo-content-block" aria-label="Entries">
            <div className="repo-section-heading"><h2>{category ? "Entries" : query ? "Search results" : "Recent activity"}</h2>
              {shown.data && <span>{shown.data.total} {shown.data.total === 1 ? "entry" : "entries"}</span>}</div>
            {shown.isPending ? <LoadingState label="Loading entries…"/> : shown.isError
              ? <ErrorState text={message(shown.error)} retry={() => void shown.refetch()}/>
              : shown.data.items.length ? <>
                <DataList items={shown.data.items} onOpen={openEntry}/>
                <Pagination offset={offset} limit={PAGE_SIZE} total={shown.data.total} onChange={setOffset}/>
              </> : <EmptyState title={query || filter ? "No matching entries" : "No entries yet"}
                description={query || filter ? "Try a different search or filter." : "Add information you want to keep in your repository."}
                onAdd={query || filter ? undefined : () => beginCreation(category)}/>}
          </section>
        </>}
      </main>
    </div>

    {choosing && <Modal title="Choose a category" onClose={() => setChoosing(false)}>
      <div className="repo-picker">{categories.map((item) => <button key={item.path} className="repo-button"
        onClick={() => { setChoosing(false); beginCreation(item); }}><CategoryIcon path={item.path} size={17}/>{item.label}</button>)}</div>
    </Modal>}
    {detail && <Modal title={selectedEntry.data ? String(selectedEntry.data[detail.category.title]) : "Entry details"} onClose={() => setDetail(null)}>
      {selectedEntry.isPending ? <LoadingState label="Loading entry…"/> : selectedEntry.isError
        ? <ErrorState text={message(selectedEntry.error)} retry={() => void selectedEntry.refetch()}/>
        : <EntryDetails category={detail.category} entry={selectedEntry.data} sections={sections} skills={skills}
          onEdit={() => { setEditing({ category: detail.category, entry: selectedEntry.data }); setDetail(null); }}
          onDelete={() => { remove.reset(); setDeleting({ ...detail, title: String(selectedEntry.data[detail.category.title]) }); setDetail(null); }}/>}
    </Modal>}
    {editing && <EntryForm key={editing.category.path + (editing.entry?.id || "new")}
      category={editing.category} entry={editing.entry} sections={sections} skills={skills}
      optionsPending={sectionOptions.isFetching || skillOptions.isFetching}
      optionsError={sectionOptions.error ? message(sectionOptions.error) : skillOptions.error ? message(skillOptions.error) : undefined}
      onClose={() => setEditing(null)} onSave={async (values) => { await save.mutateAsync({ edit: editing, values }); }}/>}
    {deleting && <DeleteConfirmation title={deleting.title} busy={remove.isPending}
      error={remove.error ? message(remove.error) : undefined}
      onCancel={() => setDeleting(null)} onDelete={() => remove.mutate(deleting)}/>}
  </div>;
}
