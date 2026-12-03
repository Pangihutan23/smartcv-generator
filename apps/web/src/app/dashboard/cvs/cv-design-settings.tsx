"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { message } from "../repository/repository-api";
import { ErrorState, LoadingState, Modal } from "../repository/repository-ui";
import type { CV, CVApi, ColorName, Colors, DesignSettings, Mutation, PaperSize, Photo } from "./cv-api";
import { PaperFrame, PreviewSettings } from "./cv-gallery";

const labels: Record<ColorName, string> = {
  paper: "Page background", header: "Header background", sidebar: "Sidebar background",
  accent: "Accent", ink: "Primary text", muted: "Secondary text",
  heading: "Section heading", rule: "Divider and border",
};

export function parseColor(input: string): string | undefined {
  const value = input.trim();
  if (/^#?[0-9a-f]{6}$/i.test(value)) return "#" + value.replace(/^#/, "").toLowerCase();
  const match = /^(?:rgb\(\s*)?(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)?$/i.exec(value);
  if (!match || value.includes("(") !== value.includes(")")) return;
  const rgb = match.slice(1).map(Number);
  if (rgb.some((channel) => channel > 255)) return;
  return "#" + rgb.map((channel) => channel.toString(16).padStart(2, "0")).join("");
}

function luminance(hex: string) {
  const channels = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16) / 255)
    .map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
  return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
}

export function contrastRatio(left: string, right: string) {
  const a = luminance(left);
  const b = luminance(right);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

async function preparePortrait(file: File) {
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 12 * 1024 * 1024) {
    throw new Error("Choose a JPEG, PNG, or WebP file up to 12 MB.");
  }
  const bitmap = await createImageBitmap(file);
  try {
    const scale = Math.min(1, 768 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext("2d", { alpha: false });
    if (!context) throw new Error("This browser could not prepare the photo.");
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const jpeg = canvas.toDataURL("image/jpeg", 0.85);
    if (jpeg.length > 450_000) throw new Error("This image is too detailed. Choose a smaller photo.");
    return jpeg;
  } finally {
    bitmap.close();
  }
}

export function DesignDialog({ api, cv, palettes, save, onClose, onDirty }: {
  api: CVApi; cv: CV; palettes: Record<string, Colors>;
  save: (action: Mutation) => Promise<CV>; onClose: () => void; onDirty: (dirty: boolean) => void;
}) {
  const registry = cv.template.design;
  const defaults: Colors = registry?.colors ?? { ...cv.template.palette, heading: cv.template.palette.accent };
  const names = (Object.keys(labels) as ColorName[]).filter((name) =>
    defaults[name] && (name !== "sidebar" || registry?.uses_sidebar_color));
  const original = cv.design_settings;
  const [colors, setColors] = useState<Colors>(original?.colors ?? {});
  const [raw, setRaw] = useState<Colors>({});
  const [photo, setPhoto] = useState<Photo | null>(original?.photo ?? null);
  const [paper, setPaper] = useState<PaperSize>("A4");
  const [zoom, setZoom] = useState(100);
  const [full, setFull] = useState(false);
  const [failure, setFailure] = useState("");
  const [loadingPhoto, setLoadingPhoto] = useState(false);
  const [saving, setSaving] = useState(false);
  const colorsChanged = JSON.stringify(colors) !== JSON.stringify(original?.colors ?? {});
  const photoChanged = JSON.stringify(photo) !== JSON.stringify(original?.photo ?? null);
  const dirty = colorsChanged || photoChanged;
  const invalid = Object.values(raw).some((value) => value !== undefined && !parseColor(value));
  const [previewInput, setPreviewInput] = useState<{ paper: PaperSize; design: DesignSettings }>({ paper, design: {} });

  useEffect(() => { onDirty(dirty || saving); }, [dirty, saving, onDirty]);
  useEffect(() => () => onDirty(false), [onDirty]);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const design: DesignSettings = {};
      if (colorsChanged) design.colors = colors;
      if (photoChanged) {
        const samePhoto = photo && photo.image === original?.photo?.image;
        design.photo = samePhoto ? { x: photo.x, y: photo.y, zoom: photo.zoom } : photo;
      }
      setPreviewInput({ paper, design });
    }, 225);
    return () => window.clearTimeout(timer);
  }, [colors, colorsChanged, original?.photo?.image, paper, photo, photoChanged]);

  const preview = useQuery({
    queryKey: ["cv-design-preview", cv.id, cv.revision, previewInput],
    queryFn: ({ signal }) => api.draftHtml(cv, previewInput.design, previewInput.paper, signal),
    placeholderData: (previous) => previous,
    staleTime: Infinity,
    gcTime: 0,
  });
  const effective = { ...defaults, ...colors };
  const textColors: ColorName[] = registry ? ["ink", "muted", "heading"] : ["ink", "muted", "heading", "accent"];
  const warnings = textColors.flatMap((name) => {
    const pairs = [effective.paper, ...(registry?.tinted_column && name !== "ink" ? [effective.sidebar] : [])];
    const ratio = Math.min(...pairs.map((surface) => contrastRatio(effective[name]!, surface!)));
    return ratio < 4.5 ? [`${labels[name]} (${ratio.toFixed(2)}:1)`] : [];
  });
  const selectedPalette = Object.entries(palettes).find(([, palette]) =>
    names.every((name) => colors[name] === palette[name]))?.[0] ?? "Custom";
  const close = () => {
    if (!saving && !loadingPhoto && (!dirty || window.confirm("Discard unsaved design changes?"))) onClose();
  };

  return <Modal title="CV design" className="cv-design-dialog" onClose={close}>
    <div className="cv-design-grid">
      <div className="cv-design-controls">
        <details open><summary>Colors</summary>
          <label className="cv-field">Color palette <select value={selectedPalette} onChange={(event) => {
            const palette = palettes[event.target.value];
            if (palette) setColors(Object.fromEntries(names.map((name) => [name, palette[name]])));
            setRaw({});
          }}>
            <option>Custom</option>
            {Object.keys(palettes).map((key) => <option key={key}>{key}</option>)}
          </select></label>
          <div className="cv-color-list">
            {names.map((name) => <div className="cv-color-row" key={name}>
              <input type="color" aria-label={labels[name] + " picker"} value={effective[name]}
                onChange={(event) => { setColors({ ...colors, [name]: event.target.value }); setRaw({ ...raw, [name]: undefined }); }} />
              <label className="cv-field">{labels[name]}
                <input type="text" spellCheck={false} value={raw[name] ?? effective[name]} maxLength={24}
                  aria-invalid={raw[name] !== undefined && !parseColor(raw[name])}
                  onChange={(event) => {
                    const value = event.target.value;
                    setRaw({ ...raw, [name]: value });
                    const parsed = parseColor(value);
                    if (parsed) setColors({ ...colors, [name]: parsed });
                  }} />
              </label>
            </div>)}
          </div>
          <p className="cv-design-note">Enter HEX or RGB, such as #263238 or 38, 50, 56.</p>
          {invalid && <p className="cv-error" role="status">Enter a valid HEX or RGB value before saving.</p>}
          {warnings.length > 0 && <p role="status" className="cv-contrast-warning">
            Text contrast below 4.5:1 for {warnings.join(", ")}. Review the preview before saving.
          </p>}
          <div className="cv-gallery-actions">
            <button className="cv-btn" type="button" onClick={() => { setColors({}); setRaw({}); }}>Reset colors</button>
            {original?.previous_colors && <button className="cv-btn" type="button" onClick={() => {
              setColors(original.previous_colors!); setRaw({});
            }}>Restore previous colors</button>}
          </div>
        </details>
        {registry && <details><summary>Profile photo</summary>
          <label className="cv-field">{photo?.image ? "Change photo" : "Upload photo"}
            <input type="file" accept="image/jpeg,image/png,image/webp" disabled={saving || loadingPhoto}
              onChange={async (event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (!file) return;
                setLoadingPhoto(true); setFailure("");
                try { setPhoto({ image: await preparePortrait(file), x: 50, y: 50, zoom: 100 }); }
                catch (error) { setFailure(message(error)); }
                finally { setLoadingPhoto(false); }
              }} />
          </label>
          {loadingPhoto && <p role="status">Preparing photo…</p>}
          {photo?.image && <>
            {([["x", "Horizontal crop", 0, 100, 50], ["y", "Vertical crop", 0, 100, 50],
              ["zoom", "Photo zoom", 100, 300, 100]] as const).map(([key, label, min, max, fallback]) =>
              <label key={key} className="cv-field">
                <span>{label} <span aria-hidden="true">{photo[key] ?? fallback}%</span></span>
                <input type="range" min={min} max={max} value={photo[key] ?? fallback}
                  aria-valuetext={`${photo[key] ?? fallback}%`}
                  onChange={(event) => setPhoto({ ...photo, [key]: Number(event.target.value) })} />
              </label>)}
            <div className="cv-gallery-actions">
              <button className="cv-btn" type="button" disabled={loadingPhoto}
                onClick={() => setPhoto({ ...photo, x: 50, y: 50, zoom: 100 })}>Reset crop</button>
              <button className="cv-btn" type="button" disabled={loadingPhoto} onClick={() => setPhoto(null)}>Remove photo</button>
            </div>
          </>}
          {!cv.sections.some((section) => section.section_type === "personal" && section.is_visible) &&
            <p className="cv-design-note">Add or show the Personal details section to include your photo.</p>}
        </details>}
      </div>
      <section className="cv-design-preview" aria-label="Design preview">
        <PreviewSettings paper={paper} setPaper={setPaper} zoom={zoom} setZoom={setZoom} full={full} setFull={setFull} />
        {preview.isPending ? <LoadingState label="Rendering design…" /> : preview.isError
          ? <ErrorState text={message(preview.error)} retry={() => void preview.refetch()} />
          : <PaperFrame html={preview.data} title="Design draft document" paper={previewInput.paper} zoom={zoom} fullPage={full} />}
      </section>
    </div>
    {failure && <p className="cv-error" role="alert">{failure}</p>}
    <div className="cv-actions"><button className="cv-btn" type="button" onClick={close} disabled={saving || loadingPhoto}>Cancel</button>
      <button className="cv-btn cv-primary" type="button" disabled={!dirty || invalid || saving || loadingPhoto}
        onClick={async () => {
          setSaving(true); setFailure("");
          const design: DesignSettings = {};
          if (colorsChanged) design.colors = colors;
          if (photoChanged) design.photo = photo;
          try { await save({ method: "PATCH", data: { design_settings: design } }); onClose(); }
          catch (error) { setFailure(message(error)); }
          finally { setSaving(false); }
        }}>{saving ? "Saving…" : "Save design"}</button>
    </div>
  </Modal>;
}
