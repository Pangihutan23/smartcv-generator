
import type { RepositoryApi } from "../../repository/repository-api";

export type Config = {
  max_upload_bytes: number;
  max_pdf_pages: number;
  assisted: { host: string; external: boolean } | null;
};
export type Evidence = {
  section: string; quote: string; page: number | null; paragraph: string | null;
  block: number; start: number; end: number; method: string;
};
export type Suggestion = {
  id: string; category: string; group: string; values: Record<string, unknown>;
  approval_token: string; can_remap: boolean; method: string; status: string; notes: string[];
  raw_dates: string[]; evidence: Evidence[];
  skill: null | {
    original_name: string; normalized_name: string; type: string; canonical_id: string | null;
    recognition: "recognized" | "contextual" | "unresolved"; possible_aliases: string[];
  };
};
export type Preview = {
  format: string; pages: number | null; detected_language: string;
  sections: string[]; items: Suggestion[]; warnings: string[]; llm_status: string;
};
export type ImportResult = {
  imported: number; categories: Record<string, number>; skipped_duplicates: string[];
};
export const processingStages = {
  uploading: "Uploading document",
  extracting_text: "Extracting text",
  detecting_sections: "Detecting sections",
  extracting_information: "Extracting information",
  identifying_skills: "Identifying skills",
  assisted_extraction: "Checking assisted suggestions",
  validating_results: "Validating results",
};
export type Stage = keyof typeof processingStages;

type Update = { stage?: Stage; result?: Preview; error?: { message: string } };

async function readPreview(response: Response, progress: (stage: Stage) => void): Promise<Preview> {
  if (!response.body) throw new Error("The parser returned no response.");
  const stream = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let result: Preview | undefined;
  try {
    while (true) {
      const chunk = await stream.read();
      pending += chunk.done ? decoder.decode() + "\n" : decoder.decode(chunk.value, { stream: true });
      const lines = pending.split("\n");
      pending = lines.pop() || "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const update = JSON.parse(line) as Update;
        if (update.error) throw new Error(update.error.message);
        if (update.stage && update.stage in processingStages) progress(update.stage);
        if (update.result) result = update.result;
      }
      if (chunk.done) break;
    }
  } finally {
    await stream.cancel().catch(() => undefined);
    stream.releaseLock();
  }
  if (!result) throw new Error("Parsing ended before a preview was returned. Try again.");
  return result;
}

export function parseDocument(
  api: RepositoryApi, file: File, consent: boolean, signal: AbortSignal, onStage: (stage: Stage) => void,
) {
  const body = new FormData();
  body.set("file", file);
  body.set("llm_consent", String(consent));
  return api.request<Preview>("/ai/resume/parse", {
    method: "POST", body, signal, headers: { Accept: "application/x-ndjson" },
  }, (response) => readPreview(response, onStage));
}

export function importSuggestions(api: RepositoryApi, items: Suggestion[]) {
  return api.request<ImportResult>("/ai/resume/import", {
    method: "POST",
    body: JSON.stringify({ items: items.map(({ id, category, values, approval_token }) => ({
      id, category, values, approval_token, selected: true, review_status: "confirmed",
    })) }),
  });
}
