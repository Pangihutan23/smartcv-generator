import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { EntryForm } from "@/app/dashboard/repository/entry-form";
import { RepositoryWorkspace } from "@/app/dashboard/repository/repository-dashboard";
import type { Category, Entry, RepositoryApi } from "@/app/dashboard/repository/repository-api";

const category: Category = {
  path: "projects", key: "projects", label: "Projects", title: "project_name",
  subtitle: null, active_field: "is_ongoing",
  fields: [
    { name: "project_name", label: "Project name", kind: "text", required: true, choices: [] },
    { name: "start_date", label: "Start date", kind: "date", required: false, choices: [] },
    { name: "end_date", label: "End date", kind: "date", required: false, choices: [] },
    { name: "is_ongoing", label: "Is ongoing", kind: "boolean", required: false, choices: [] },
  ],
};

beforeAll(() => {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    HTMLDialogElement.prototype.close = function () { this.open = false; };
  }
});

function mount(initial: Entry[] = [], options?: { pending?: Promise<void>; fail?: boolean }) {
  let entries = [...initial];
  const request = vi.fn(async (path: string, init?: RequestInit): Promise<unknown> => {
    const url = new URL(path, "http://test");
    const route = url.pathname;
    const offset = Number(url.searchParams.get("offset") || 0);
    const limit = Number(url.searchParams.get("limit") || 8);
    const q = url.searchParams.get("q") || "";
    const matched = entries.filter((entry) => String(entry.project_name).toLowerCase().includes(q.toLowerCase()));
    const items = matched.slice(offset, offset + limit);
    if (route === "/repository/categories") return [category];
    if (route === "/repository/summary") return { projects: entries.length };
    if (route === "/repository/recent" || route === "/repository/search") return {
      items: items.map((entry) => ({ id: entry.id, title: entry.project_name, category: "projects", updated_at: entry.updated_at })),
      total: matched.length, offset, limit,
    };
    if (route === "/projects") {
      if (init?.method === "POST") {
        const entry = { ...makeEntry(entries.length + 1), ...JSON.parse(String(init.body)) };
        entries = [entry, ...entries];
        return entry;
      }
      await options?.pending;
      if (options?.fail) throw new Error("API unavailable");
      return { items, total: matched.length, offset, limit };
    }
    const id = route.split("/").at(-1);
    const entry = entries.find((item) => item.id === id);
    if (init?.method === "PATCH" && entry) {
      Object.assign(entry, JSON.parse(String(init.body)));
      return entry;
    }
    if (init?.method === "DELETE") {
      expect(url.searchParams.get("confirm")).toBe("true");
      entries = entries.filter((item) => item.id !== id);
      return undefined;
    }
    return entry;
  });
  const api: RepositoryApi = {
    request: request as RepositoryApi["request"],
    restore: async () => ({id: "test-user", email: "repository@example.org", full_name: "Test User"}),
    login: vi.fn(), logout: vi.fn(), forget: vi.fn(),
  };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const notify = vi.fn();
  render(<QueryClientProvider client={client}><RepositoryWorkspace api={api}
    user={{ id: "test-user", email: "repository@example.org", full_name: "Test User" }} notify={notify} /></QueryClientProvider>);
  return { request, notify };
}

function makeEntry(n: number, title = "Project " + n): Entry {
  return { id: String(n), project_name: title, updated_at: "2025-01-01T00:00:00Z",
    created_at: "2025-01-01T00:00:00Z", is_ongoing: false };
}

async function openProjects() {
  const nav = await screen.findByRole("navigation", { name: "Repository categories" });
  fireEvent.click(await within(nav).findByRole("button", { name: "Projects" }));
  await screen.findByRole("heading", { name: "Projects" });
}

describe("Personal Data Repository", () => {
  it("renders category fields, prevents invalid submission, and warns before discarding", async () => {
    const onSave = vi.fn();
    const onClose = vi.fn();
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    try {
      render(<EntryForm category={category} sections={[]} skills={[]} onSave={onSave} onClose={onClose}/>);
      expect(screen.getByLabelText(/Project name/)).toBeVisible();
      expect(screen.getByLabelText("Start date")).toBeVisible();
      fireEvent.click(screen.getByRole("button", { name: "Save entry" }));
      expect(await screen.findByText("Enter a valid value.")).toBeVisible();
      expect(onSave).not.toHaveBeenCalled();
      await waitFor(() => expect(screen.getByRole("button", { name: "Save entry" })).toBeEnabled());
      fireEvent.change(screen.getByLabelText(/Project name/), { target: { value: "Draft" } });
      fireEvent.click(screen.getByRole("button", {name: "Cancel"}));
      expect(confirm).toHaveBeenCalledOnce();
      expect(onClose).not.toHaveBeenCalled();
    } finally { confirm.mockRestore(); }
  });

  it("creates, edits and deletes only after confirmation", async () => {
    const { request, notify } = mount();
    await openProjects();
    expect(await screen.findByText("No entries yet")).toBeVisible();
    fireEvent.click(within(screen.getByRole("main")).getAllByRole("button", {name: "Add entry"})[0]);
    fireEvent.change(screen.getByLabelText(/Project name/), { target: {value: "Portfolio site"} });
    fireEvent.click(screen.getByRole("button", { name: "Save entry" }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith("Entry added."));
    fireEvent.click(await screen.findByRole("button", { name: /Portfolio site/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Edit entry" }));
    fireEvent.change(screen.getByLabelText(/Project name/), { target: {value: "Updated site"} });
    fireEvent.click(screen.getByRole("button", { name: "Save entry" }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith("Entry updated."));
    fireEvent.click(await screen.findByRole("button", { name: /Updated site/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Delete" }));
    const confirmation = screen.getByRole("dialog", { name: "Delete entry?" });
    expect(request.mock.calls.some(([, args]) => args?.method === "DELETE")).toBe(false);
    fireEvent.click(within(confirmation).getByRole("button", { name: "Delete entry" }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith("Entry deleted."));
    expect(await screen.findByText("No entries yet")).toBeVisible();
  });

  it("sends pagination and search to the API and shows an empty search state", async () => {
    const { request } = mount(Array.from({ length: 9 }, (_, i) => makeEntry(i + 1)));
    await openProjects();
    expect(await screen.findByRole("button", { name: /Project 1/ })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(await screen.findByRole("button", { name: /Project 9/ })).toBeVisible();
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "No match" } });
    expect(await screen.findByText("No matching entries")).toBeVisible();
    expect(request.mock.calls.some(([path]) => path.includes("q=No+match") && path.includes("offset=0"))).toBe(true);
  });

  it("renders loading and retryable error states", async () => {
    let end!: () => void;
    const pending = new Promise<void>((resolve) => { end = resolve; });
    mount([], { pending, fail: true });
    await openProjects();
    expect(await screen.findByText("Loading entries…")).toBeVisible();
    end();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("API unavailable"));
    expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
  });
});
