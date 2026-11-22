import type { CSSProperties } from "react";
import { personalFields, type CV, type Language, type PersonalKey, type Snapshot, type SnapshotField, type Template } from "./cv-api";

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

const waysToContact: PersonalKey[] = ["email", "phone", "location", "linkedin_url", "github_url", "portfolio_url", "website"];

export function CVPreview({ cv, zoom = 100 }: { cv: CV; zoom?: number }) {
  const personal = cv.personal_details_snapshot;
  const sections = cv.sections.filter((section) => section.is_visible);
  return <div className="cv-preview-scroll" aria-label="CV page preview">
    <div className="cv-preview-scale" style={{ zoom: zoom / 100 }}>
      <article className="cv-paper" aria-label="CV document" lang={cv.language} style={templateStyle(cv.template)}
        data-style={cv.template.section_layout}>
        {sections.length === 0 && <p className="cv-blank-preview">{cv.language === "id" ? "Tambahkan bagian untuk melihat isi CV." : "Add a section to preview your CV."}</p>}
        <div className="cv-paper-sections">
          {sections.map((section) => <section className="cv-paper-section" key={section.id} data-type={section.section_type}>
            <h3>{section.title}</h3>
            {section.section_type === "personal" && <div className="cv-personal-preview">
              {personal.full_name && <p className="cv-paper-name">{personal.full_name}</p>}
              {personal.professional_title && <p className="cv-paper-role">{personal.professional_title}</p>}
              <ul>{waysToContact.filter((key) => personal[key]).map((key) => <li key={key}
                aria-label={personalFields[key]}>{personal[key]}</li>)}</ul>
            </div>}
            {section.items.map(({ id, content_snapshot, display_override }) => <SnapshotBlock key={id} language={cv.language} snapshot={{
              title: display_override.title ?? content_snapshot.title, subtitle: display_override.subtitle ?? content_snapshot.subtitle,
              text: display_override.text ?? content_snapshot.text,
              fields: content_snapshot.fields.filter((field) => !display_override.hidden_fields?.includes(field.key)),
            }} />)}
          </section>)}
        </div>
      </article>
    </div>
  </div>;
}

