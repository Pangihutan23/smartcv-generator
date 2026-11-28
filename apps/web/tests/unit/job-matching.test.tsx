
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import JobMatching from "@/app/dashboard/ai/job-matching/job-matching";
import type { MatchReport } from "@/app/dashboard/ai/job-matching/matching-api";

const request = vi.hoisted(() => vi.fn());
vi.mock("@/app/dashboard/cvs/cv-session", () => ({
  useWorkspace: () => ({ auth: { request }, api: {}, user: { id: "unit-user" } }),
  useCVList: () => ({ isSuccess: true, data: [{ id: "a", title: "Analyst CV" }, { id: "b", title: "Short CV" }] }),
}));

const fixture: MatchReport = {
  version: "fixture", semantic_model: "encoder", score_method: "Index 0–100.",
  requirements: {
    manual_required: ["SQL"], manual_optional: [], automatic_required: ["Python"],
    automatic_optional: [], uncertain_required: [], uncertain_optional: [], experience: null,
  },
  results: [{
    cv_id: "a", cv_name: "Analyst CV", index: 73.2, semantic_cosine: 0.7,
    components: { semantic: 0.85, skill: 0.5, lexical: 0.66, structured: null },
    effective_weights: { semantic: 0.5, skill: 0.3, lexical: 0.2 },
    semantic_fields: {}, lexical: { tfidf: 0.66, word: 0.62 }, structured_fields: {},
    experience: [{ section: "Selected projects", item_id: "p1", quote: "Built an analytics tool.", cosine: 0.6 }],
    skill_evidence: [{ section: "Skills", item_id: "s1", quote: "Python", skill: "Python" }],
    skills: {
      matched_required: ["Python"], missing_required: ["SQL"], matched_optional: [],
      missing_optional: [], required_coverage: 0.5, optional_coverage: null, jaccard: 0.5,
    },
    explanation: ["Required skills in the saved CV: Python."],
  }],
};

function mount(failed = false, delayed?: Promise<void>) {
  request.mockReset();
  request.mockImplementation(async (path: string, init?: RequestInit, decode?: (value: Response) => Promise<MatchReport>) => {
    if (path.endsWith("/models")) {
      return { available: true, semantic_model: { name: "encoder", dimension: 384, device: "CPU" } };
    }
    if (failed) throw new Error("Local model busy");
    await delayed;
    const data = JSON.parse(String(init?.body));
    const ids = data.selected_cv_ids || [data.cv_id];
    const results = ids.map((id: string) => id === "a" ? fixture.results[0] : {
      ...fixture.results[0], cv_id: "b", cv_name: "Short CV",
    });
    return decode?.(new Response(
      JSON.stringify({ stage: "comparing_skills" }) + "\n" + JSON.stringify({ result: { ...fixture, results } }) + "\n",
      { headers: { "Content-Type": "application/x-ndjson" } },
    ));
  });
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <JobMatching />
  </QueryClientProvider>);
}

function description() {
  fireEvent.change(screen.getByLabelText("Job description"), { target: { value: "Python reporting" } });
}

it("displays actual loading, evidence, and skill gap for one saved CV", async () => {
  let resume!: () => void;
  mount(false, new Promise((done) => { resume = done; }));
  fireEvent.change(screen.getByLabelText("Saved CV"), { target: { value: "a" } });
  description();
  fireEvent.change(screen.getByLabelText(/Required skills/), { target: { value: "SQL" } });
  const submit = screen.getByRole("button", { name: "Analyze CV" });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  expect(screen.getByRole("status")).toHaveTextContent("Loading selected CV");
  resume();
  expect(await screen.findByText("Built an analytics tool.")).toBeVisible();
  expect(screen.getByRole("heading", { name: "Skill gap" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "Detected required skills" })).toBeVisible();
  const call = request.mock.calls.find(([path]) => path.endsWith("/analyze"))!;
  expect(JSON.parse(String(call[1].body))).toMatchObject({
    cv_id: "a", job_description: "Python reporting", required_skills: ["SQL"],
  });
});

it("compares only the explicitly checked CVs in selection order", async () => {
  mount();
  fireEvent.click(screen.getByRole("radio", { name: "Compare CVs" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Short CV" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Analyst CV" }));
  description();
  const submit = screen.getByRole("button", { name: "Compare selected CVs" });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  const table = within(await screen.findByRole("region", { name: "CV comparison" }));
  expect(table.getAllByRole("rowheader").map((row) => row.textContent)).toEqual(["Short CV", "Analyst CV"]);
  const call = request.mock.calls.find(([path]) => path.endsWith("/compare-cvs"))!;
  expect(JSON.parse(String(call[1].body)).selected_cv_ids).toEqual(["b", "a"]);
});

it("surfaces API failures without a result", async () => {
  mount(true);
  fireEvent.change(screen.getByLabelText("Saved CV"), { target: { value: "a" } });
  description();
  const submit = screen.getByRole("button", { name: "Analyze CV" });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(submit);
  expect(await screen.findByRole("alert")).toHaveTextContent("Local model busy");
  expect(screen.queryByRole("heading", { name: "Matching results" })).not.toBeInTheDocument();
});
