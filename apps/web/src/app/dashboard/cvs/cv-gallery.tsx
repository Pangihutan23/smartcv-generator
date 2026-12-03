"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { message } from "../repository/repository-api";
import { ErrorState, LoadingState, Modal } from "../repository/repository-ui";
import type { CVApi, PaperSize, Template } from "./cv-api";

export const regionLabels = {
  header: "Header", footer: "Footer", left: "Left column", right: "Right column",
  sidebar: "Sidebar", main: "Main content",
} as const;

const paperDimensions = { A4: [210, 297], Letter: [215.9, 279.4] } as const;

export function PaperFrame({ html, title, paper = "A4", zoom = 100, fullPage = false }: {
  html: string; title: string; paper?: PaperSize; zoom?: number; fullPage?: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [available, setAvailable] = useState(320);
  useEffect(() => {
    const node = container.current;
    if (!node) return;
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => setAvailable(entry.contentRect.width));
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  const [widthMm, heightMm] = paperDimensions[paper];
  const width = widthMm * 96 / 25.4;
  const height = heightMm * 96 / 25.4;
  const fit = Math.min(1, Math.max(1, available - 20) / width);
  const scale = fullPage ? Math.min(fit, 560 / height) : fit * zoom / 100;
  return <div className="cv-paper-frame" ref={container}>
    <iframe title={title} sandbox="" referrerPolicy="no-referrer" srcDoc={html}
      style={{ width, height, zoom: scale }} />
  </div>;
}

export function PreviewSettings({ paper, setPaper, zoom, setZoom, full, setFull }: {
  paper: PaperSize; setPaper: (value: PaperSize) => void;
  zoom: number; setZoom: (value: number) => void; full: boolean; setFull: (value: boolean) => void;
}) {
  return <div className="cv-gallery-toolbar">
    <label>Paper <select value={paper} onChange={(event) => setPaper(event.target.value as PaperSize)}>
      <option>A4</option><option>Letter</option>
    </select></label>
    <label>Zoom <select value={zoom} onChange={(event) => { setZoom(Number(event.target.value)); setFull(false); }}>
      {[50, 75, 100, 125, 150].map((level) => <option value={level} key={level}>{level}%</option>)}
    </select></label>
    <button className="cv-btn" type="button" aria-pressed={full} onClick={() => setFull(!full)}>Full page</button>
  </div>;
}

export function TemplateGallery({ api, templates, selected, onSelect }: {
  api: CVApi; templates: Template[]; selected: Template; onSelect: (template: Template) => void;
}) {
  const [preview, setPreview] = useState<number>();
  const [paper, setPaper] = useState<PaperSize>("A4");
  const [zoom, setZoom] = useState(100);
  const [full, setFull] = useState(true);
  const active = preview === undefined ? undefined : templates[preview];
  const sample = useQuery({
    queryKey: ["cv-template-sample", active?.key, active?.version, paper],
    queryFn: ({ signal }) => api.templateSample(active!, paper, signal),
    enabled: active !== undefined,
    staleTime: Infinity,
  });
  return <>
    <fieldset className="cv-gallery"><legend>Templates</legend>
      {templates.map((template, index) => {
        const chosen = selected.key === template.key && selected.version === template.version;
        const colors = template.design?.colors ?? template.palette;
        const scheme = [...new Set([colors.paper, colors.accent, template.design?.colors.header,
          template.design?.colors.sidebar].filter((value): value is string => Boolean(value)))];
        const layout = template.design?.regions.includes("sidebar") ? "Sidebar"
          : template.layout.columns === 2 ? "Two columns" : "One column";
        return <article className="cv-gallery-card" key={template.key + template.version} data-selected={chosen}>
          {/* The checked-in WebP files are produced by the shared Jinja renderer. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img className="cv-gallery-thumb" src={`/cv-templates/${template.key}-v${template.version}.webp`}
            alt={`${template.name} sample, ${layout.toLowerCase()}`} loading="lazy" decoding="async" width={360} height={509} />
          <div className="cv-gallery-card-body">
            <h3>{template.name}</h3>
            <p className="cv-gallery-meta">{template.visual_style} · {layout}</p>
            <p>{template.description}</p>
            <span className="cv-gallery-swatches" aria-label={`Colors ${scheme.join(", ")}`} role="img">
              {scheme.map((color) => <span key={color} style={{ backgroundColor: color }} />)}
            </span>
            <div className="cv-gallery-actions">
              <button className="cv-btn" type="button" aria-label={`Preview ${template.name}`}
                onClick={() => setPreview(index)}>Preview</button>
              <label className="cv-gallery-select">
                <input type="radio" name="cv-template" aria-label={`Select ${template.name}`}
                  checked={chosen} onChange={() => onSelect(template)} />
                {chosen ? "Selected" : "Select"}
              </label>
            </div>
          </div>
        </article>;
      })}
    </fieldset>
    {active && preview !== undefined && <Modal title={`Preview ${active.name}`} className="cv-gallery-preview-dialog"
      onClose={() => setPreview(undefined)}>
      <div className="cv-gallery-toolbar">
        <button type="button" className="cv-btn" onClick={() => setPreview((preview - 1 + templates.length) % templates.length)}>Previous template</button>
        <button type="button" className="cv-btn" onClick={() => setPreview((preview + 1) % templates.length)}>Next template</button>
        <span role="status">{preview + 1} / {templates.length}</span>
      </div>
      <PreviewSettings paper={paper} setPaper={setPaper} zoom={zoom} setZoom={setZoom} full={full} setFull={setFull} />
      {sample.isPending ? <LoadingState label="Rendering template…" /> : sample.isError
        ? <ErrorState text={message(sample.error)} retry={() => void sample.refetch()} />
        : <PaperFrame html={sample.data} title={`${active.name} sample document`} paper={paper} zoom={zoom} fullPage={full} />}
      <div className="cv-actions"><button type="button" className="cv-btn cv-primary"
        onClick={() => { onSelect(active); setPreview(undefined); }}>Select this template</button></div>
    </Modal>}
  </>;
}
