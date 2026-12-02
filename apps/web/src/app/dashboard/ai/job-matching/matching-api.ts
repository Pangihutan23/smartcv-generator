
import type { RepositoryApi } from "../../repository/repository-api";

export type ModelStatus = {
  available: boolean;
  version?: string;
  semantic_model?: { name: string; dimension: number; device: string; languages: string };
};
export type Evidence = { section: string; item_id: string; quote: string; skill?: string; cosine?: number };
export type Match = {
  cv_id: string;
  cv_name: string;
  index: number | null;
  components: Record<Component, number | null>;
  effective_weights: Partial<Record<Component, number>>;
  semantic_cosine: number | null;
  semantic_fields: Record<string, number | null>;
  lexical: { tfidf: number | null; word: number | null };
  structured_fields: Record<string, number | null>;
  skills: {
    matched_required: string[]; missing_required: string[];
    matched_optional: string[]; missing_optional: string[];
    required_coverage: number | null; optional_coverage: number | null; jaccard: number | null;
  };
  experience: Evidence[];
  skill_evidence: Evidence[];
  explanation: string[];
};
export type MatchReport = {
  version: string;
  semantic_model: string;
  score_method: string;
  requirements: {
    manual_required: string[]; manual_optional: string[];
    automatic_required: string[]; automatic_optional: string[];
    uncertain_required: string[]; uncertain_optional: string[];
    experience: { minimum: number; maximum: number | null; evidence: string } | null;
  };
  results: Match[];
};

export const stages = {
  loading_cv: "Loading selected CV",
  preparing_text: "Preparing text representation",
  semantic_similarity: "Calculating semantic similarity",
  comparing_skills: "Comparing skills",
  lexical_similarity: "Calculating lexical similarity",
  generating_results: "Generating hybrid results",
};
export type Stage = keyof typeof stages;
export type Component = "semantic" | "skill" | "lexical" | "structured";
export const jobHandoffKey = ["matching-to-assistant"] as const;
export type JobInput = {
  job_title: string; job_description: string; required_skills: string[]; optional_skills: string[];
};
export type JobHandoff = { cvId: string; job: JobInput };
type Update = { stage?: Stage; result?: MatchReport; error?: { message: string } };

async function readReport(response: Response, progress: (value: Stage) => void): Promise<MatchReport> {
  if (!response.headers.get("Content-Type")?.includes("application/x-ndjson")) {
    return response.json() as Promise<MatchReport>;
  }
  if (!response.body) throw new Error("The server returned no matching result.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let report: MatchReport | undefined;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      pending += done ? decoder.decode() + "\n" : decoder.decode(value, { stream: true });
      const lines = pending.split("\n");
      pending = lines.pop() ?? "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line) as Update;
        if (event.error) throw new Error(event.error.message);
        if (event.stage && event.stage in stages) progress(event.stage);
        if (event.result) report = event.result;
      }
      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
  if (!report) throw new Error("Matching ended before the server returned a result.");
  return report;
}

export function analyzeJob(
  api: RepositoryApi, ids: string[], values: JobInput, signal: AbortSignal, onStage: (value: Stage) => void,
) {
  const comparison = ids.length > 1;
  const route = comparison ? "compare-cvs" : "analyze";
  const selected = comparison ? { selected_cv_ids: ids } : { cv_id: ids[0] };
  return api.request<MatchReport>("/ai/matching/" + route, {
    method: "POST", signal, body: JSON.stringify({ ...values, ...selected }),
    headers: { Accept: "application/x-ndjson" },
  }, (response) => readReport(response, onStage));
}
