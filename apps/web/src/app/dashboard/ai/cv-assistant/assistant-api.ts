import type { CV } from "../../cvs/cv-api";
import { ApiError, type RepositoryApi } from "../../repository/repository-api";

export const ROOT = "/ai/assistant";
export const cvRoute = (id: string) => ROOT + "/cvs/" + id;

export type ProviderConfig = {
  available: boolean; provider: string | null; model: string | null;
  processing: "external" | "local" | null; streaming: boolean; draft_minutes: number;
};
export type Target = { id: string; section: string; category: string | null; title: string; original: string };
export type Context = {
  id: string; title: string; language: "id" | "en"; template_key: string;
  updated_at: string; revision: number; targets: Target[];
};
export type Suggestion = {
  id: string | null; section: string | null; item_id: string | null; original: string; text: string;
  changes: string[]; explanation: string; evidence: { quote: string; source: string }[];
};
export type ConversationMessage = { role: "user" | "assistant"; content: string };
export type Matching = { available: boolean; version?: string; matched?: string[]; missing?: string[]; uncertain?: string[] };
export type Result = {
  revision: number; suggestions: Suggestion[]; questions: string[]; blocked: number;
  recommendations: string[]; reply: string; conversation?: ConversationMessage[]; matching: Matching | null;
};
export type History = {
  id: string; revision: number; before: { text: string } | null; after: { text: string };
  created_at: string; restored_at: string | null;
};
export type Saved = { cv: CV; history_id?: string };
export const features = {
  summary: "Professional summary", experience: "Work experience", project: "Project descriptions",
  organization: "Organizations and committees", internship: "Internships", volunteer: "Volunteer experience",
  skills: "Skill descriptions", grammar: "Grammar correction", translation: "Indonesian ↔ English translation",
  ats: "ATS writing review", tailor: "Job-specific writing", chat: "Writing chat", review: "CV review",
};
export type Feature = keyof typeof features;
export type Generate = {
  cv_id: string; expected_revision: number; feature: Feature; language: "id" | "en";
  item_id?: string; consent: boolean; length: string; style: string; message: string;
  facts: string; job_title: string; job_description: string; regenerate: boolean;
  required_skills?: string[]; optional_skills?: string[];
};
export const stages = {
  preparing: "Preparing the selected CV.",
  matching: "Running local job matching.",
  provider_streaming: "Receiving the provider response. Drafts appear after validation.",
  repairing_response: "Retrying structured output.",
};
export type Stage = keyof typeof stages;
type Event = { stage?: Stage; result?: Result; error?: { message: string; code: string } };

export async function readResult(response: Response, onStage: (stage: Stage) => void): Promise<Result> {
  if (!response.headers.get("Content-Type")?.includes("application/x-ndjson")) return response.json();
  if (!response.body) throw new Error("The assistant returned no result.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let report: Result | undefined;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      pending += done ? decoder.decode() + "\n" : decoder.decode(value, { stream: true });
      const lines = pending.split("\n");
      pending = lines.pop() ?? "";
      for (const line of lines.filter((line) => line.trim())) {
        const event = JSON.parse(line) as Event;
        if (event.error) throw new ApiError(0, event.error.message, event.error.code);
        if (event.stage && event.stage in stages) onStage(event.stage);
        if (event.result) report = event.result;
      }
      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
  if (!report) throw new Error("The assistant ended before returning a result.");
  return report;
}

export function generate(
  api: RepositoryApi, values: Generate, stream: boolean, signal: AbortSignal, progress: (stage: Stage) => void,
) {
  return api.request<Result>(ROOT + "/generate", {
    method: "POST", signal, body: JSON.stringify(values),
    headers: { Accept: stream ? "application/x-ndjson" : "application/json" },
  }, (response) => readResult(response, progress));
}
