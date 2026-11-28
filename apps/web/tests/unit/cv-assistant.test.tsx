import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import Assistant from "@/app/dashboard/ai/cv-assistant/cv-assistant";
import { readResult } from "@/app/dashboard/ai/cv-assistant/assistant-api";

const request = vi.hoisted(() => vi.fn());
vi.mock("@/app/dashboard/cvs/cv-session", () => ({
  useWorkspace: () => ({ auth: { request }, api: {} }),
  useCVList: () => ({ data: [{ id: "cv1", title: "Fixture CV" }, { id: "cv2", title: "Other CV" }] }),
}));
vi.mock("@/app/dashboard/cvs/cv-preview", () => ({ CVPreview: () => <p>Preview fixture</p> }));

const ctx = {
  id: "cv1", title: "Fixture CV", language: "en", template_key: "minimalist-ats",
  updated_at: "2026-11-28", revision: 1, targets: [
    { id: "project-1", title: "Reporting", section: "Projects", category: "projects", original: "Built reports." },
  ],
};
const result = {
  revision: 1, matching: null, questions: [], recommendations: [], reply: "", blocked: 0,
  suggestions: [{
    id: "proposal-1", original: "Built reports.", text: "Developed reports.",
    item_id: "project-1", section: "Projects", changes: ["Updated the verb."],
    evidence: [{ source: "Projects", quote: "Built reports." }], explanation: "Clear wording.",
  }],
};

beforeEach(() => {
  request.mockReset();
  Object.defineProperty(HTMLDialogElement.prototype, "showModal",
    { configurable: true, value(this: HTMLDialogElement) { this.open = true; } });
  Object.defineProperty(HTMLDialogElement.prototype, "close",
    { configurable: true, value(this: HTMLDialogElement) { this.open = false; } });
});

function mount() {
  let revision = 1;
  request.mockImplementation(async (path: string, init?: RequestInit, decode?: (response: Response) => Promise<unknown>) => {
    if (path.endsWith("/config")) return { available: true, provider: "Fixture", model: "fixture", processing: "external", streaming: true };
    if (path.endsWith("/generate")) {
      const input = JSON.parse(String(init?.body));
      const replies = input.feature === "chat" ? [
        { role: "user", content: input.message }, { role: "assistant", content: "Use a clearer verb." },
      ] : undefined;
      return decode?.(new Response(JSON.stringify({ result: { ...result, conversation: replies } }) + "\n",
        { headers: { "Content-Type": "application/x-ndjson" } }));
    }
    if (path.endsWith("/apply-suggestion")) return { cv: { id: "cv1", revision: ++revision } };
    if (path.includes("/suggestions/") || path.endsWith("/conversation")) return undefined;
    return { ...ctx, revision };
  });
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <Assistant />
  </QueryClientProvider>);
  fireEvent.change(screen.getByLabelText("Saved CV"), { target: { value: "cv1" } });
}

async function agree() {
  fireEvent.click(await screen.findByRole("checkbox", { name: /I agree/ }));
}

it("requires consent and confirmation and sends only the selected suggestion", async () => {
  mount();
  expect(await screen.findByRole("heading", { name: "Fixture CV" })).toBeVisible();
  const submit = screen.getByRole("button", { name: "Generate suggestions" });
  expect(submit).toBeDisabled();
  await agree();
  fireEvent.click(submit);
  const accept = await screen.findByRole("button", { name: "Accept suggestion" });
  expect(screen.getByText("Built reports.", { selector: "p" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Edit manually" }));
  fireEvent.change(screen.getByLabelText("Edit suggestion"), { target: { value: "Developed reporting." } });
  fireEvent.click(accept);
  const dialog = screen.getByRole("dialog");
  expect(request.mock.calls.some(([path]) => path.endsWith("/apply-suggestion"))).toBe(false);
  fireEvent.click(within(dialog).getByRole("button", { name: "Confirm and save" }));
  expect(await screen.findByText("Suggestion saved. Revision 2.")).toBeVisible();
  const [, init] = request.mock.calls.find(([path]) => path.endsWith("/apply-suggestion"))!;
  expect(JSON.parse(String(init.body))).toEqual({
    expected_revision: 1, confirm: true, suggestion_id: "proposal-1", edited_text: "Developed reporting.",
  });
  expect(submit).toBeDisabled();
});

it("supports chat, regenerating with new consent, and clearing", async () => {
  mount();
  fireEvent.change(await screen.findByLabelText("Feature"), { target: { value: "chat" } });
  fireEvent.change(screen.getByLabelText("Message"), { target: { value: "How should I phrase this?" } });
  await agree();
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  expect(await screen.findByText("Use a clearer verb.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Regenerate" })).toBeDisabled();
  await agree();
  fireEvent.click(screen.getByRole("button", { name: "Regenerate" }));
  await waitFor(() => {
    const requests = request.mock.calls.filter(([path]) => path.endsWith("/generate"));
    expect(requests).toHaveLength(2);
    expect(JSON.parse(String(requests[1][1].body)).regenerate).toBe(true);
  });
  fireEvent.click(screen.getByRole("button", { name: "Clear conversation" }));
  expect(await screen.findByText("Conversation cleared.")).toBeVisible();
  expect(screen.queryByText("Use a clearer verb.")).toBeNull();
});

it("reports provider stages without exposing incomplete or failed results", async () => {
  const stage = vi.fn();
  await expect(readResult(new Response(
    '{"stage":"provider_streaming"}\n{"error":{"code":"assistant_timeout","message":"Timed out."}}\n',
    { headers: { "Content-Type": "application/x-ndjson" } },
  ), stage)).rejects.toThrow("Timed out.");
  expect(stage).toHaveBeenCalledWith("provider_streaming");
});
