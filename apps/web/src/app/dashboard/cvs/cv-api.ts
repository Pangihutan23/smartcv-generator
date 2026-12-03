import type { IndexEntry, Page, RepositoryApi } from "../repository/repository-api";
import { ApiError, queryString } from "../repository/repository-api";

export type Status = "draft" | "archived";
export type Language = "id" | "en";
export type SectionType = "personal" | "summary" | "repository" | "custom" | "manual";
export type Region = "header" | "footer" | "left" | "right" | "sidebar" | "main";
export type ColorName = "paper" | "header" | "sidebar" | "accent" | "ink" | "muted" | "heading" | "rule";
export type Colors = Partial<Record<ColorName, string>>;
export type Photo = { image?: string | null; x?: number; y?: number; zoom?: number };
export type DesignSettings = { colors?: Colors; photo?: Photo | null };
export type PaperSize = "A4" | "Letter";
export type Template = {
  key: string; version: number; name: string; description: string; visual_style: string;
  layout: { columns: number; header_align: "left" | "center"; page_width_mm: number; page_height_mm: number };
  typography: { heading_font: string; body_font: string; body_size: number; line_height: number };
  spacing: { section_gap: number; item_gap: number; page_padding: number };
  print: { margins_mm: Margins; supports_header: boolean; supports_page_numbers: boolean };
  palette: { ink: string; muted: string; accent: string; rule: string; paper: string };
  section_layout: string; supported_section_types: SectionType[];
  preview: { header_align: string; columns: number; section_layout: string };
  design?: {
    regions: Region[]; primary: Region; placements: Partial<Record<string, Region>>;
    portrait_shape: "circle" | "rounded" | "d"; meters: boolean;
    uses_sidebar_color: boolean; tinted_column: boolean;
    colors: Record<ColorName, string>;
  };
};
export type Margins = { top: number; right: number; bottom: number; left: number };
export type ExportOptions = {
  page_size: PaperSize; include_page_numbers: boolean; print_background: boolean;
  include_header: boolean; margins?: Margins;
};
export type Catalog = {
  templates: Template[];
  cv_types: Record<string, string>;
  languages: Record<Language, string>;
  section_presets: Record<string, { type: SectionType; titles: Record<Language, string> }>;
  source_categories: Record<string, string>;
  palettes?: Record<string, Colors>;
};
export const personalFields = {
  full_name: "Full name", professional_title: "Professional title", email: "Email",
  phone: "Phone", location: "Location", linkedin_url: "LinkedIn URL", github_url: "GitHub URL",
  portfolio_url: "Portfolio URL", website: "Personal website",
} as const;
export type PersonalKey = keyof typeof personalFields;
export type Personal = Partial<Record<PersonalKey, string>>;
export type TextContent = { title: string; subtitle: string; text: string };
export type SnapshotField = { key: string; label: string; kind: string; value: unknown };
export type Snapshot = TextContent & { fields: SnapshotField[] };
export type Override = Partial<TextContent> & { hidden_fields?: string[]; is_hidden?: boolean };
export type Source = { id: string; category: string };
export type Item = {
  id: string; section_id: string; item_type: "repository" | "manual"; source_category: string | null;
  source_id: string | null; content_snapshot: Snapshot; display_override: Override; display_order: number;
};
export type Section = {
  id: string; section_key: string; title: string; section_type: SectionType;
  is_visible: boolean; display_order: number;
  settings: { category?: string; placement?: Region }; items: Item[];
};
export type CVMeta = {
  title: string; cv_type: string; target_position: string | null; target_company: string | null;
  description: string | null; language: Language; template_key: string; template_version: number;
};
export type CVRow = CVMeta & {
  id: string; status: Status; revision: number; created_at: string; updated_at: string; last_saved_at: string;
};
export type CV = CVRow & {
  template: Template; sections: Section[]; personal_details_snapshot: Personal;
  design_settings?: DesignSettings & { previous_colors?: Colors };
};
export type Comparison =
  | { status: "missing"; previous: Snapshot }
  | { status: "changed" | "unchanged"; previous: Snapshot; latest: Snapshot; expected_revision: number; source_digest: string };
export type RefreshResult = Comparison | { status: "refreshed"; cv: CV };
export type Mutation = { method: "POST" | "PATCH" | "PUT" | "DELETE"; path?: string; data?: Record<string, unknown> };

export function cvApi(api: RepositoryApi) {
  const json = (method: string, values: unknown): RequestInit => ({ method, body: JSON.stringify(values) });
  return {
    catalog: (signal?: AbortSignal) => api.request<Catalog>("/cv-templates", { signal }),
    list: (status: Status | undefined, search: string, signal?: AbortSignal) =>
      api.request<CVRow[]>("/cvs" + queryString({ status, search }), { signal }),
    get: (id: string, signal?: AbortSignal) => api.request<CV>("/cvs/" + id, { signal }),
    html: (id: string, expected_revision: number, template?: Template, signal?: AbortSignal) =>
      api.request("/cvs/" + id + "/render/html" + queryString({
        expected_revision, template_key: template?.key, template_version: template?.version,
      }), { signal, headers: { Accept: "text/html" } }, (response) => response.text()),
    templateSample: (template: Template, paper: PaperSize, signal?: AbortSignal) =>
      api.request(`/cv-templates/${template.key}/${template.version}/sample` + queryString({ paper }),
        { signal, headers: { Accept: "text/html" } }, (response) => response.text()),
    draftHtml: (cv: CV, design: DesignSettings, page_size: PaperSize, signal?: AbortSignal) =>
      api.request("/cvs/" + cv.id + "/render/html", {
        ...json("POST", { expected_revision: cv.revision, design, page_size }),
        signal, headers: { Accept: "text/html" },
      }, (response) => response.text()),
    exportPDF: (id: string, expected_revision: number, options: ExportOptions) =>
      api.request("/cvs/" + id + "/export/pdf", {
        ...json("POST", { ...options, expected_revision }), headers: { Accept: "application/pdf" },
      }, async (response) => {
        if (!response.headers.get("Content-Type")?.startsWith("application/pdf")) {
          throw new ApiError(502, "The server returned an invalid PDF response.");
        }
        return { blob: await response.blob(), disposition: response.headers.get("Content-Disposition") };
      }),
    create: (data: CVMeta & { use_account_details: boolean }) => api.request<CV>("/cvs", json("POST", data)),
    mutate: <T = CV>(id: string, expected_revision: number, action: Mutation) => {
      const path = "/cvs/" + id + (action.path ?? "");
      return action.method === "DELETE"
        ? api.request<T>(path + queryString({ confirm: "true", expected_revision }), { method: "DELETE" })
        : api.request<T>(path, json(action.method, { ...action.data, expected_revision }));
    },
    content: (id: string, category: string, search: string, offset: number, limit: number, signal?: AbortSignal) =>
      api.request<Page<IndexEntry>>("/cvs/" + id + "/available-content" + queryString({ category, search, offset, limit }), { signal }),
    source: (id: string, source: Source, signal?: AbortSignal) =>
      api.request<Snapshot>("/cvs/" + id + "/available-content/" + source.category + "/" + source.id, { signal }),
    compare: async (cv: CV, item: Item) => {
      const result = await api.request<RefreshResult>("/cvs/" + cv.id + "/items/" + item.id + "/refresh", json("POST", { confirm: false }));
      if (result.status === "refreshed") throw new ApiError(500, "Unexpected response from the comparison.");
      return result;
    },
  };
}

export type CVApi = ReturnType<typeof cvApi>;

