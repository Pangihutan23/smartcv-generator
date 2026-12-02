"use client";

import { useMutation } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useRef, useState } from "react";
import { message } from "../repository/repository-api";
import { Modal } from "../repository/repository-ui";
import type { CVApi, ExportOptions, Margins, Template } from "./cv-api";

function filename(disposition: string | null) {
  const encoded = disposition?.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
  const fallback = disposition?.match(/filename="([^"]+)"/i)?.[1];
  let name = fallback ?? "CV.pdf";
  if (encoded) {
    try { name = decodeURIComponent(encoded); } catch { /* Use the ASCII fallback. */ }
  }
  return /^[\p{L}\p{N}\p{M}_-]{1,110}\.pdf$/u.test(name) ? name : "CV.pdf";
}

function download(blob: Blob, disposition: string | null) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename(disposition);
  try {
    document.body.append(link);
    link.click();
  } finally {
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }
}

const equalMargins = (size: number): Margins => ({ top: size, right: size, bottom: size, left: size });
const margins: Record<string, Margins | undefined> = { template: undefined, compact: equalMargins(12), wide: equalMargins(22) };

export function ExportDialog({ cvId, template, api, confirmedRevision, onClose, notify }: {
  cvId: string; template: Template; api: CVApi; confirmedRevision: () => number | undefined; onClose: () => void;
  notify: (text: string) => void;
}) {
  const [paper, setPaper] = useState<ExportOptions["page_size"]>("A4");
  const [numbers, setNumbers] = useState(template.print.supports_page_numbers);
  const [heading, setHeading] = useState(false);
  const [background, setBackground] = useState(true);
  const [margin, setMargin] = useState("template");
  const [phase, setPhase] = useState("Preparing document…");
  const exportLock = useRef(false);
  const [validation, setValidation] = useState("");
  const exportFile = useMutation({
    mutationFn: async (revision: number) => {
      await new Promise<void>((resolve) => window.setTimeout(resolve, 0));
      setPhase("Generating PDF…");
      const { blob, disposition } = await api.exportPDF(cvId, revision, {
        page_size: paper, include_page_numbers: numbers, print_background: background,
        include_header: heading, margins: margins[margin],
      });
      setPhase("Downloading…");
      await new Promise<void>((resolve) => window.setTimeout(resolve, 0));
      download(blob, disposition);
    },
    onSuccess: () => notify("PDF export completed."),
    onSettled: () => { exportLock.current = false; },
  });
  const pending = exportFile.isPending;
  const status = pending ? phase
    : exportFile.isSuccess ? "Download ready" : exportFile.isError ? "Export failed" : "";
  const close = () => { if (!exportLock.current) onClose(); };
  return <Modal title="Download PDF" onClose={close} describedBy="pdf-export-description">
    <p id="pdf-export-description" className="ws-export-help">Export the saved version with the current template. These print settings apply to this download.</p>
    <form className="cv-form" onSubmit={(event) => {
      event.preventDefault();
      if (exportLock.current) return;
      const revision = confirmedRevision();
      if (revision === undefined) { setValidation("Wait for your changes to be saved before exporting."); return; }
      exportLock.current = true;
      setPhase("Preparing document…");
      setValidation("");
      exportFile.mutate(revision);
    }}>
      <fieldset className="cv-export-settings" disabled={pending}>
        <div className="cv-field-grid">
          <div className="cv-field"><label htmlFor="pdf-paper">Paper size</label>
            <select id="pdf-paper" aria-describedby="pdf-paper-help" value={paper} onChange={(event) => setPaper(event.target.value as ExportOptions["page_size"])}>
              <option value="A4">A4 (210 × 297 mm)</option>
              <option value="Letter">Letter (8.5 × 11 in)</option>
            </select><small id="pdf-paper-help">Choose the paper format for your PDF.</small>
          </div>
          <div className="cv-field"><label htmlFor="pdf-margins">Page margins</label>
            <select id="pdf-margins" aria-describedby="pdf-margins-help" value={margin} onChange={(event) => setMargin(event.target.value)}>
              <option value="template">Template default</option>
              <option value="compact">Compact (12 mm)</option>
              <option value="wide">Wide (22 mm)</option>
            </select><small id="pdf-margins-help">Use the template spacing or adjust the page edges.</small>
          </div>
        </div>
        {template.print.supports_page_numbers && <label className="cv-check"><input type="checkbox" checked={numbers} onChange={(event) => setNumbers(event.target.checked)} />Include page numbers</label>}
        {template.print.supports_header && <label className="cv-check"><input type="checkbox" checked={heading} onChange={(event) => setHeading(event.target.checked)} />Repeat CV title in the header</label>}
        <label className="cv-check"><input type="checkbox" checked={background} onChange={(event) => setBackground(event.target.checked)} />Print background colors</label>
      </fieldset>
      {(exportFile.isError || validation) && <p role="alert" className="cv-error">{validation || message(exportFile.error)}</p>}
      <div className="cv-actions"><span role="status" aria-live="polite">{status}</span>
        <button className="cv-btn" type="button" disabled={pending} onClick={close}>Close</button>
        <button className="cv-btn cv-primary" type="submit" disabled={pending}><Download size={16} />Download PDF</button>
      </div>
    </form>
  </Modal>;
}
