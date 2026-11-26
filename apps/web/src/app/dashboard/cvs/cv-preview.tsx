import { useQuery } from "@tanstack/react-query";
import type { CSSProperties } from "react";
import { ApiError, message } from "../repository/repository-api";
import { ErrorState, LoadingState } from "../repository/repository-ui";
import type { CV, CVApi, Language, Snapshot, SnapshotField, Template } from "./cv-api";

const fieldLabelsID: Record<string, string> = {
  description: "Deskripsi", start_date: "Mulai", end_date: "Selesai", issue_date: "Diterbitkan",
  expiration_date: "Kedaluwarsa", date: "Tanggal", publication_date: "Terbit",
  completion_date: "Selesai", location: "Lokasi", responsibilities: "Tanggung Jawab",
  achievements: "Pencapaian", skills: "Keahlian", role: "Peran", authors: "Penulis",
  proficiency: "Kemahiran", activities: "Kegiatan", employment_type: "Jenis Pekerjaan",
  field_of_study: "Bidang Studi", category: "Kategori", certification: "Sertifikasi",
  is_currently_working: "Masih Bekerja", is_currently_studying: "Masih Belajar",
  is_active: "Aktif", is_ongoing: "Sedang Berlangsung", project_type: "Jenis Proyek",
  technologies_used: "Teknologi", years_of_experience: "Tahun Pengalaman",
};
const choiceLabelsID: Record<string, string> = {
  beginner: "Pemula", intermediate: "Menengah", advanced: "Mahir", expert: "Ahli",
  native: "Penutur asli", fluent: "Fasih", professional: "Profesional", basic: "Dasar",
  technical: "Teknis", soft: "Nonteknis", individual: "Individu", team: "Tim",
  academic: "Akademik", personal: "Pribadi", research: "Riset", open_source: "Sumber terbuka",
};

export function templateStyle(template: Template): CSSProperties {
  const { spacing, palette, typography, layout } = template;
  return {
    "--cv-paper": palette.paper, "--cv-ink": palette.ink, "--cv-muted": palette.muted,
    "--cv-accent": palette.accent, "--cv-rule": palette.rule, "--cv-gap": spacing.section_gap + "px",
    "--cv-padding": spacing.page_padding + "px", "--cv-heading-font": typography.heading_font,
    "--cv-body-font": typography.body_font, "--cv-font-size": typography.body_size + "px",
    "--cv-leading": typography.line_height, "--cv-columns": layout.columns,
    "--cv-align": layout.header_align, "--cv-page-ratio": layout.page_width_mm + " / " + layout.page_height_mm,
  } as CSSProperties;
}

export function TemplateSample({ template }: { template: Template }) {
  return <span className="cv-template-sample" style={templateStyle(template)} data-style={template.preview.section_layout}
    data-columns={template.preview.columns} data-align={template.preview.header_align} aria-hidden="true">
    <span className="cv-sample-header"><i /><i /></span>
    <span className="cv-sample-content"><span><i /><i /><i /></span><span><i /><i /><i /></span></span>
  </span>;
}

function FieldValue({ field, language }: { field: SnapshotField; language: Language }) {
  const { value, kind } = field;
  if (Array.isArray(value)) return <ul>{value.map((entry, index) => <li key={index}>{String(entry)}</li>)}</ul>;
  if (value && typeof value === "object") return <dl>{Object.entries(value).map(([key, entry]) =>
    <div key={key}><dt>{key}</dt><dd>{typeof entry === "object" ? JSON.stringify(entry) : String(entry ?? "")}</dd></div>)}</dl>;
  if (kind === "date" && typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return <time dateTime={value}>{new Intl.DateTimeFormat(language, { month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(value))}</time>;
  }
  if (typeof value === "boolean") {
    return language === "id" ? (value ? "Ya" : "Tidak") : (value ? "Yes" : "No");
  }
  if (typeof value === "number") return new Intl.NumberFormat(language).format(value);
  if (kind === "choice" && typeof value === "string") {
    return language === "id" ? choiceLabelsID[value] ?? value.replaceAll("_", " ") : value.replaceAll("_", " ");
  }
  return String(value ?? "");
}

export function SnapshotBlock({ snapshot, language }: { snapshot: Snapshot; language: Language }) {
  return <div className="cv-snapshot">
    {snapshot.title && <h4>{snapshot.title}</h4>}
    {snapshot.subtitle && <p className="cv-snapshot-subtitle">{snapshot.subtitle}</p>}
    {snapshot.text && <p className="cv-prose">{snapshot.text}</p>}
    {snapshot.fields.length > 0 && <dl className="cv-snapshot-fields">
      {snapshot.fields.map((field) => <div key={field.key}><dt>{language === "id" ? fieldLabelsID[field.key] ?? field.label : field.label}</dt>
        <dd><FieldValue field={field} language={language} /></dd></div>)}
    </dl>}
  </div>;
}

export function CVPreview({ api, cv, template, zoom = 100, onConflict }: {
  api: CVApi; cv: Pick<CV, "id" | "revision">; template?: Template; zoom?: number; onConflict?: () => void;
}) {
  const preview = useQuery({
    queryKey: ["cv-html", cv.id, cv.revision, template?.key, template?.version],
    queryFn: ({ signal }) => api.html(cv.id, cv.revision, template, signal),
    staleTime: Infinity,
    gcTime: 0,
  });
  if (preview.isPending) return <LoadingState label="Rendering preview…" />;
  if (preview.isError) {
    const conflict = preview.error instanceof ApiError && preview.error.code === "cv_conflict";
    return <ErrorState text={message(preview.error)}
      retry={conflict && onConflict ? onConflict : () => void preview.refetch()} />;
  }
  return <div className="cv-preview-scroll">
    <iframe className="cv-preview-document" title="CV document" sandbox="" referrerPolicy="no-referrer"
      style={{ zoom: zoom / 100 }} srcDoc={preview.data} />
  </div>;
}

