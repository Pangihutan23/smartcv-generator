
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeAll, expect, it, vi } from "vitest";
import ResumeParser from "@/app/dashboard/ai/resume-parser/resume-parser";
import type { Category } from "@/app/dashboard/repository/repository-api";
import type { Preview } from "@/app/dashboard/ai/resume-parser/parser-api";

beforeAll(() => {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    HTMLDialogElement.prototype.close = function () { this.open = false; };
  }
});

const request = vi.hoisted(() => vi.fn());
const setUnsaved = vi.hoisted(() => vi.fn());
vi.mock("@/app/dashboard/cvs/cv-session", () => ({
  useWorkspace: () => ({ auth: { request }, user: { id: "test" }, setUnsaved }),
}));

const category: Category = {
  path: "skills", key: "skills", title: "name", label: "Skills", subtitle: null, active_field: null,
  fields: [
    { name: "name", label: "Name", kind: "text", required: true, choices: [] },
    { name: "category", label: "Category", kind: "choice", required: true, choices: ["technical", "soft"] },
  ],
};
const preview: Preview = {
  format: "pdf", pages: 1, detected_language: "en", sections: ["Skills"], warnings: [],
  llm_status: "disabled",
  items: ["Python", "SQL"].map((name) => ({
    id: name, category: "skills", group: "skills", values: { name, category: "technical" },
    method: "dictionary", status: "pending_review", approval_token: name + "-token", can_remap: false,
    notes: [], raw_dates: [],
    evidence: [{ section: "Skills", quote: "Skills include " + name, page: 1, paragraph: null,
      block: 1, start: 0, end: 16, method: "dictionary" }],
    skill: { original_name: name, normalized_name: name.toLowerCase(), type: "tool",
      canonical_id: name, recognition: "recognized", possible_aliases: [] },
  })),
};

function mount(resultError = false, delay?: Promise<void>) {
  request.mockReset();
  request.mockImplementation(async (path: string, init?: RequestInit, decode?: (response: Response) => Promise<unknown>) => {
    if (path.endsWith("/config")) return { max_upload_bytes: 10485760, max_pdf_pages: 20, assisted: null };
    if (path === "/repository/categories") return [category];
    if (path.endsWith("/parse")) {
      expect(init?.body).toBeInstanceOf(FormData);
      expect((init?.body as FormData).get("llm_consent")).toBe("false");
      await delay;
      return decode?.(new Response(JSON.stringify({ stage: "extracting_text" }) + "\n" + JSON.stringify({ result: preview }) + "\n"));
    }
    if (path.endsWith("/import")) {
      if (resultError) throw new Error("Repository unavailable");
      return { imported: 1, categories: { skills: 1 }, skipped_duplicates: [] };
    }
    throw new Error("Unknown test route");
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><ResumeParser /></QueryClientProvider>);
}

function pick(name: string) {
  fireEvent.change(screen.getByLabelText("CV document"), {
    target: { files: [new File(["synthetic"], name, { type: "application/pdf" })] },
  });
}

it("validates uploads and reports the upload waiting stage", async () => {
  let ready!: () => void;
  mount(false, new Promise((resolve) => { ready = resolve; }));
  pick("unsupported.txt");
  expect(screen.getByRole("alert")).toHaveTextContent("Choose a PDF or DOCX");
  expect(screen.getByRole("button", { name: "Extract information" })).toBeDisabled();
  pick("sample.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Extract information" }));
  expect(screen.getByRole("status")).toHaveTextContent("Uploading document");
  ready();
  expect(await screen.findByRole("heading", { name: "Review extracted information" })).toBeVisible();
});

it("edits a suggestion, deselects and rejects others, and imports only the approved item", async () => {
  mount();
  pick("sample.docx");
  fireEvent.click(screen.getByRole("button", { name: "Extract information" }));
  expect(await screen.findByText("Skills include Python")).toBeVisible();
  const article = screen.getByRole("heading", { name: "Python" }).closest("article")!;
  fireEvent.click(within(article).getByRole("button", { name: "Edit" }));
  fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: "Python edited" } });
  fireEvent.click(screen.getByRole("button", { name: "Save entry" }));
  await screen.findByRole("heading", { name: /python edited/i });
  const sql = screen.getByRole("checkbox", { name: "Select SQL" });
  fireEvent.click(sql);
  fireEvent.click(sql);
  expect(sql).not.toBeChecked();
  fireEvent.click(within(screen.getByRole("heading", { name: "SQL" }).closest("article")!).getByRole("button", { name: "Reject" }));
  expect(sql).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox", { name: /select python edited/i }));
  fireEvent.click(screen.getByRole("button", { name: "Review import (1)" }));
  expect(screen.getByRole("dialog", { name: "Confirm selected entries" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Confirm import" }));
  expect(await screen.findByText("1 entries imported · 0 duplicates skipped")).toBeVisible();
  const upload = request.mock.calls.find(([path]) => path.endsWith("/import"))!;
  const submitted = JSON.parse(String(upload[1].body));
  expect(submitted.items).toEqual([expect.objectContaining({
    id: "Python", values: { name: "Python edited", category: "technical" },
    selected: true, review_status: "confirmed",
  })]);
});

it("preserves the selection and shows a failed import", async () => {
  mount(true);
  pick("sample.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Extract information" }));
  fireEvent.click(await screen.findByRole("checkbox", { name: "Select Python" }));
  fireEvent.click(screen.getByRole("button", { name: "Review import (1)" }));
  fireEvent.click(screen.getByRole("button", { name: "Confirm import" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Repository unavailable");
  expect(screen.getByRole("checkbox", { name: "Select Python" })).toBeChecked();
  expect(screen.queryByText("Import complete")).not.toBeInTheDocument();
});
