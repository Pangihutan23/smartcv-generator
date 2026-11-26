import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { Catalog, CV, Section, Snapshot, Source, Template } from "@/app/dashboard/cvs/cv-api";
import CVDashboard from "@/app/dashboard/cvs/cv-dashboard";
import CVEditor from "@/app/dashboard/cvs/cv-editor";
import CVSession from "@/app/dashboard/cvs/cv-session";

const { push } = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), usePathname: () => "/dashboard/cvs" }));

const modern: Template = {
  key: "modern-professional", version: 1, name: "Modern Professional", description: "Teal accent",
  visual_style: "Contemporary", layout: { columns: 1, header_align: "left", page_width_mm: 210, page_height_mm: 297 },
  typography: { heading_font: "Arial", body_font: "Arial", body_size: 13, line_height: 1.5 },
  spacing: { section_gap: 20, item_gap: 9, page_padding: 30 },
  print: { margins_mm: { top: 15, right: 15, bottom: 15, left: 15 }, supports_header: true, supports_page_numbers: true },
  palette: { ink: "#182442", muted: "#536079", accent: "#087768", rule: "#aaaaaa", paper: "#ffffff" },
  section_layout: "rule", supported_section_types: ["personal", "summary", "repository", "custom", "manual"],
  preview: { header_align: "left", columns: 1, section_layout: "rule" },
};
const ats = { ...modern, key: "minimalist-ats", name: "Minimalist ATS", description: "One column", section_layout: "plain" };
const catalog: Catalog = {
  templates: [modern, ats], cv_types: { general: "General CV", creative: "Creative Resume" },
  languages: { en: "English", id: "Indonesian" }, section_presets: {
    personal: { type: "personal", titles: { en: "Personal Information", id: "Informasi Pribadi" } },
    projects: { type: "repository", titles: { en: "Projects", id: "Proyek" } },
  }, source_categories: { projects: "Projects", skills: "Skills" },
};
const projects = { id: "projects-section", title: "Projects", section_key: "projects", section_type: "repository", is_visible: true, display_order: 0, items: [], settings: { category: "projects" } } satisfies Section;
const personal = { ...projects, id: "personal-section", title: "Personal Information", section_key: "personal", section_type: "personal", display_order: 1, settings: {} } satisfies Section;
const sourceEntries = [
  { id: "source-1", category: "projects", title: "Database project", subtitle: "Coursework" },
  { id: "source-2", category: "projects", title: "Data analysis", subtitle: "Personal" },
  { id: "source-3", category: "projects", title: "Unselected project", subtitle: "Work" },
];
const snapshots: Record<string, Snapshot> = Object.fromEntries(sourceEntries.map((source) => [source.id, {
  title: source.title, subtitle: source.subtitle, text: "Description for " + source.title,
  fields: [{ key: "start_date", label: "Start date", kind: "date", value: "2025-07-21" }],
}]));
const saved: CV = {
  id: "cv-1", title: "Product CV", cv_type: "general", status: "draft", target_position: "Analyst", target_company: null,
  description: null, template_key: modern.key, template_version: 1, language: "en", template: modern,
  revision: 1, created_at: "2026-10-01T08:00:00Z", updated_at: "2026-10-01T08:00:00Z",
  last_saved_at: "2026-10-01T08:00:00Z", sections: [projects, personal], personal_details_snapshot: { full_name: "CV User" },
};

beforeAll(() => {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    HTMLDialogElement.prototype.close = function () { this.open = false; };
  }
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); push.mockReset(); });

function previewDocument(element: HTMLElement) {
  return new DOMParser().parseFromString(element.getAttribute("srcdoc") ?? "", "text/html");
}

function mount(options: {
  editor?: boolean; failList?: boolean; pending?: Promise<void>; conflict?: boolean;
  pendingExport?: Promise<void>; failingExport?: boolean; filled?: boolean;
} = {}) {
  let cv = structuredClone(saved);
  if (options.filled) cv.sections[0].items.push({
    id: "existing", section_id: projects.id, item_type: "manual", source_category: null, source_id: null,
    content_snapshot: { title: "Existing project", subtitle: "", text: "", fields: [] },
    display_override: {}, display_order: 0,
  });
  const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
  const fetch = vi.fn(async (input: string, init?: RequestInit) => {
    const url = new URL(input);
    const path = url.pathname.replace("/api/v1", "");
    const method = init?.method ?? "GET";
    const values = init?.body ? JSON.parse(String(init.body)) : {};
    if (path === "/auth/refresh") return json({ access_token: "unit-test" });
    if (path === "/auth/me") return json({ id: "test", full_name: "CV User", email: "cv@example.org" });
    if (path === "/users/me") return json({ display_name: "CV User" });
    if (path === "/cv-templates") return json(catalog);
    if (path === "/cvs" && method === "GET") {
      if (options.failList) return json({ error: { message: "CVs unavailable." } }, 500);
      const wanted = url.searchParams.get("status");
      const search = url.searchParams.get("search")?.toLowerCase();
      return json((!wanted || wanted === cv.status) && (!search || cv.title.toLowerCase().includes(search)) ? [cv] : []);
    }
    if (path === "/cvs" && method === "POST") return json({ ...cv, ...values, id: "new-cv", sections: [] }, 201);
    if (path.endsWith("/duplicate")) return json({ ...cv, id: "cv-copy", title: values.title }, 201);
    if (path === "/cvs/cv-1" && method === "GET") return json(cv);
    if (path.endsWith("/render/html")) {
      expect(Number(url.searchParams.get("expected_revision"))).toBe(cv.revision);
      const template = catalog.templates.find((item) => item.key === url.searchParams.get("template_key")) ?? cv.template;
      const kept = cv.sections.filter((section) => section.is_visible && (section.items.length || section.section_type === "personal"));
      const html = kept.map((section) => "<section><h2>" + section.title + "</h2>" +
        (section.section_type === "personal" ? cv.personal_details_snapshot.full_name : "") +
        section.items.map((item) => "<h3>" + item.content_snapshot.title + "</h3>").join("") +
        "</section>").join("");
      return new Response('<main data-style="' + template.section_layout + '">' + html + "</main>");
    }
    if (path.endsWith("/export/pdf")) {
      expect(values.expected_revision).toBe(cv.revision);
      await options.pendingExport;
      if (options.failingExport) return json({ error: { message: "The local Chromium renderer could not start." } }, 503);
      return new Response("%PDF-test", { headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": 'attachment; filename="Test.pdf"; filename*=UTF-8\'\'Riset_Caf%C3%A9.pdf',
      } });
    }
    if (path === "/cvs/cv-1" && method === "PATCH") {
      await options.pending;
      if (options.conflict) return json({ error: { code: "cv_conflict", message: "Review the latest CV." } }, 409);
      const { expected_revision, ...updates } = values;
      expect(expected_revision).toBe(cv.revision);
      cv = { ...cv, ...updates, revision: cv.revision + 1, template: catalog.templates.find((item) => item.key === (updates.template_key ?? cv.template_key))! };
      return json(cv);
    }
    if (path.endsWith("/available-content")) {
      const term = (url.searchParams.get("search") ?? "").toLowerCase();
      const rows = sourceEntries.filter((source) => source.title.toLowerCase().includes(term));
      return json({ items: rows, offset: 0, limit: 10, total: rows.length });
    }
    if (path.includes("/available-content/")) return json(snapshots[path.split("/").at(-1)!]);
    if (path.endsWith("/sections/projects-section/items") && method === "POST") {
      expect(values.expected_revision).toBe(cv.revision);
      cv.revision++;
      cv.sections[0].items = values.sources.map((source: Source, display_order: number) => ({
        id: "cv-item-" + source.id, section_id: projects.id, item_type: "repository",
        source_category: source.category, source_id: source.id, display_order,
        content_snapshot: snapshots[source.id], display_override: {},
      }));
      return json(cv, 201);
    }
    if (path.endsWith("/sections/reorder") && method === "PUT") {
      expect(values.expected_revision).toBe(cv.revision);
      cv.revision++;
      cv.sections = values.ids.map((id: string, display_order: number) => ({ ...cv.sections.find((section) => section.id === id)!, display_order }));
      return json(cv);
    }
    return json({ error: { message: "Unexpected route " + method + " " + path } }, 404);
  });
  vi.stubGlobal("fetch", fetch);
  render(<CVSession>{options.editor ? <CVEditor id="cv-1" /> : <CVDashboard />}</CVSession>);
  return fetch;
}

describe("Flexible CV Builder", () => {
  it("lists, filters, searches, duplicates and creates a CV with an independent template", async () => {
    const request = mount();
    expect(await screen.findByRole("heading", { name: "Product CV" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Archived" }));
    expect(await screen.findByText("No CVs found")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    const search = screen.getByRole("searchbox", { name: "Search CVs" });
    fireEvent.change(search, { target: { value: "other" } });
    expect(await screen.findByText("No CVs found")).toBeInTheDocument();
    fireEvent.change(search, { target: { value: "Prod" } });
    fireEvent.click(await screen.findByRole("button", { name: "Duplicate Product CV" }));
    expect(await screen.findByText("CV duplicated.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create CV" }));
    const dialog = within(screen.getByRole("dialog", { name: "Create CV" }));
    fireEvent.change(dialog.getByLabelText("CV title"), { target: { value: "Engineering CV" } });
    fireEvent.change(dialog.getByLabelText("CV type"), { target: { value: "creative" } });
    fireEvent.click(dialog.getByRole("radio", { name: /Minimalist ATS/ }));
    fireEvent.click(dialog.getByRole("button", { name: "Create CV" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard/cvs/new-cv/edit"));
    const createRequest = request.mock.calls.find(([url, init]) => url.endsWith("/cvs") && init?.method === "POST");
    expect(JSON.parse(String(createRequest?.[1]?.body))).toMatchObject({
      title: "Engineering CV", cv_type: "creative", template_key: "minimalist-ats", use_account_details: false,
    });
  });

  it("displays a dashboard error with a retry action", async () => {
    mount({ failList: true });
    expect(await screen.findByRole("alert")).toHaveTextContent("CVs unavailable.");
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
  });

  it("searches and previews repository entries, persists multi-selection and renders only selected items", async () => {
    mount({ editor: true });
    fireEvent.click(await screen.findByRole("button", { name: "Add content" }));
    const dialog = within(screen.getByRole("dialog", { name: "Add content from repository" }));
    const search = dialog.getByRole("searchbox", { name: "Search repository content" });
    fireEvent.change(search, { target: { value: "unavailable" } });
    expect(await dialog.findByText("No entries found")).toBeInTheDocument();
    fireEvent.change(search, { target: { value: "Data" } });
    fireEvent.click(await dialog.findByRole("button", { name: "Preview Database project" }));
    expect(await dialog.findByText("Description for Database project")).toBeInTheDocument();
    fireEvent.click(dialog.getByRole("checkbox", { name: /Database project/ }));
    fireEvent.click(dialog.getByRole("checkbox", { name: /Data analysis/ }));
    expect(dialog.getByRole("status")).toHaveTextContent("2 selected");
    fireEvent.click(dialog.getByRole("button", { name: "Add selected content" }));
    await waitFor(() => {
      const preview = previewDocument(screen.getByTitle("CV document"));
      expect(preview.body.textContent).toContain("Database project");
      expect(preview.body.textContent).toContain("Data analysis");
      expect(preview.body.textContent).not.toContain("Unselected project");
    });
  });

  it("offers drag handles and persists fallback reorder, then changes only the visual template", async () => {
    const request = mount({ editor: true, filled: true });
    expect(await screen.findByRole("button", { name: "Drag Projects" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Move Personal Information up" }));
    expect(await screen.findByText("Sections reordered.")).toBeInTheDocument();
    const reorder = request.mock.calls.find(([url, init]) => url.endsWith("/sections/reorder") && init?.method === "PUT");
    expect(JSON.parse(String(reorder?.[1]?.body))).toEqual({ ids: [personal.id, projects.id], expected_revision: 1 });
    await waitFor(() => {
      const preview = previewDocument(screen.getByTitle("CV document"));
      expect([...preview.querySelectorAll("h2")].map((heading) => heading.textContent)).toEqual(["Personal Information", "Projects"]);
    });
    fireEvent.click(screen.getByRole("button", { name: "Change template" }));
    const dialog = within(screen.getByRole("dialog", { name: "Choose a template" }));
    fireEvent.click(dialog.getByRole("radio", { name: /Minimalist ATS/ }));
    await waitFor(() => expect(previewDocument(dialog.getByTitle("CV document")).querySelector("main")?.getAttribute("data-style")).toBe("plain"));
    fireEvent.click(dialog.getByRole("button", { name: "Apply template" }));
    await waitFor(() => {
      const preview = previewDocument(screen.getByTitle("CV document"));
      expect(preview.querySelector("main")?.getAttribute("data-style")).toBe("plain");
      expect(preview.body.textContent).toContain("CV User");
    });
  });

  it("debounces text changes, warns about unsaved edits and reports Saved only after confirmation", async () => {
    let release!: () => void;
    const pending = new Promise<void>((resolve) => { release = resolve; });
    const request = mount({ editor: true, pending });
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    fireEvent.click(await screen.findByRole("button", { name: "CV settings" }));
    const dialog = within(screen.getByRole("dialog", { name: "CV settings" }));
    const input = dialog.getByRole("textbox", { name: "CV title" });
    fireEvent.change(input, { target: { value: "First edit" } });
    fireEvent.change(input, { target: { value: "Final title" } });
    expect(dialog.getByRole("status")).toHaveTextContent("Unsaved changes");
    expect(screen.getByRole("button", { name: "Download PDF" })).toBeDisabled();
    const unload = new Event("beforeunload", { cancelable: true });
    expect(window.dispatchEvent(unload)).toBe(false);
    fireEvent.click(dialog.getByRole("button", { name: "Close dialog" }));
    expect(confirm).toHaveBeenCalledOnce();
    expect(dialog.getByRole("textbox", { name: "CV title" })).toHaveValue("Final title");
    expect(request.mock.calls.filter(([, init]) => init?.method === "PATCH")).toHaveLength(0);
    await waitFor(() => expect(dialog.getByRole("status")).toHaveTextContent("Saving…"), { timeout: 2000 });
    expect(screen.getByRole("heading", { name: "Product CV" })).toBeInTheDocument();
    release();
    await waitFor(() => expect(dialog.getByRole("status")).toHaveTextContent("Saved"));
    expect(screen.getByRole("heading", { name: "Final title" })).toBeInTheDocument();
    expect(request.mock.calls.filter(([, init]) => init?.method === "PATCH")).toHaveLength(1);
    fireEvent.click(dialog.getByRole("button", { name: "Done" }));
    expect(screen.getByRole("button", { name: "Download PDF" })).toBeEnabled();
  });

  it("exports a saved revision with the settings and releases the Blob URL", async () => {
    let release!: () => void;
    const pendingExport = new Promise<void>((resolve) => { release = resolve; });
    const request = mount({ editor: true, pendingExport });
    const objectURL = vi.fn(() => "blob:cv-pdf");
    const revoke = vi.fn();
    vi.stubGlobal("URL", class extends URL {
      static createObjectURL = objectURL;
      static revokeObjectURL = revoke;
    });
    const links: { href: string; name: string }[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      links.push({ href: this.href, name: this.download });
    });
    fireEvent.click(await screen.findByRole("button", { name: "Download PDF" }));
    const dialog = within(screen.getByRole("dialog", { name: "Download PDF" }));
    expect(dialog.getByLabelText("Paper size")).toHaveValue("A4");
    fireEvent.change(dialog.getByLabelText("Paper size"), { target: { value: "Letter" } });
    fireEvent.change(dialog.getByLabelText("Page margins"), { target: { value: "wide" } });
    fireEvent.click(dialog.getByLabelText("Include page numbers"));
    fireEvent.click(dialog.getByLabelText("Print background colors"));
    fireEvent.click(dialog.getByRole("button", { name: "Download PDF" }));
    await waitFor(() => expect(dialog.getByRole("status")).toHaveTextContent("Generating PDF"));
    expect(dialog.getByRole("button", { name: /^Close$/ })).toBeDisabled();
    expect(links).toEqual([]);
    release();
    await waitFor(() => expect(dialog.getByRole("status")).toHaveTextContent("Download ready"));
    const sent = request.mock.calls.find(([url]) => url.endsWith("/export/pdf"));
    expect(JSON.parse(String(sent?.[1]?.body))).toEqual({
      page_size: "Letter", include_page_numbers: false, print_background: false, include_header: false,
      expected_revision: 1, margins: { top: 22, right: 22, bottom: 22, left: 22 },
    });
    expect(links).toEqual([{ href: "blob:cv-pdf", name: "Riset_Café.pdf" }]);
    expect(objectURL).toHaveBeenCalledOnce();
    await waitFor(() => expect(revoke).toHaveBeenCalledWith("blob:cv-pdf"));
  });

  it("reports an export error and permits retry", async () => {
    mount({ editor: true, failingExport: true });
    fireEvent.click(await screen.findByRole("button", { name: "Download PDF" }));
    const dialog = within(screen.getByRole("dialog", { name: "Download PDF" }));
    fireEvent.click(dialog.getByRole("button", { name: "Download PDF" }));
    expect(await dialog.findByRole("alert")).toHaveTextContent("The local Chromium renderer could not start.");
    expect(dialog.getByRole("status")).toHaveTextContent("Export failed");
    expect(dialog.getByRole("button", { name: "Download PDF" })).toBeEnabled();
  });

  it("retains an unsaved draft on a version conflict and offers a guarded reload", async () => {
    mount({ editor: true, conflict: true });
    fireEvent.click(await screen.findByRole("button", { name: "CV settings" }));
    const dialog = within(screen.getByRole("dialog", { name: "CV settings" }));
    fireEvent.change(dialog.getByRole("textbox", { name: "CV title" }), { target: { value: "Unsaved title" } });
    fireEvent.click(dialog.getByRole("button", { name: "Save now" }));
    expect(await dialog.findByRole("alert")).toHaveTextContent("Review the latest CV.");
    expect(dialog.getByRole("status")).toHaveTextContent("Save failed");
    expect(dialog.getByRole("textbox", { name: "CV title" })).toHaveValue("Unsaved title");
    expect(screen.getByRole("heading", { name: "Product CV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reload latest CV" })).toBeInTheDocument();
  });
});

