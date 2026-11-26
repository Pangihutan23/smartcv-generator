import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import CVSession from "@/app/dashboard/cvs/cv-session";
import Profile from "@/app/dashboard/profile/profile-form";
import AccountSettings from "@/app/dashboard/settings/settings-panel";
import { createRepositoryApi } from "@/app/dashboard/repository/repository-api";
import Overview from "@/app/dashboard/workspace-overview";

const route = vi.hoisted(() => ({ pathname: "/dashboard" }));
vi.mock("next/navigation", () => ({ usePathname: () => route.pathname, useRouter: () => ({ push: vi.fn() }) }));

beforeAll(() => {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    HTMLDialogElement.prototype.close = function () { this.open = false; };
  }
});
afterEach(() => { vi.unstubAllGlobals(); route.pathname = "/dashboard"; });

const user = { id: "workspace-user", full_name: "QA Reviewer", email: "workspace@example.org" };
const profile = {
  id: user.id, display_name: "QA Reviewer", headline: "", avatar_url: null, locale: "en-US", timezone: "UTC",
  updated_at: "2026-10-01T08:00:00Z",
};
const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { "Content-Type": "application/json" },
});
function fakeWorkspace({ noSession = false, cvError = false }: { noSession?: boolean; cvError?: boolean } = {}) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = new URL(url).pathname.replace("/api/v1", "");
    if (path === "/auth/refresh") return noSession
      ? json({ error: { code: "invalid_token" } }, 401) : json({ access_token: "test-credential" });
    if (path === "/auth/me") return json(user);
    if (path === "/users/me" && init?.method === "PATCH") return json({ ...profile, ...JSON.parse(String(init.body)) });
    if (path === "/users/me") return json(profile);
    if (path === "/cv-templates") return json({ templates: [], cv_types: {}, languages: {}, section_presets: {}, source_categories: {} });
    if (path === "/cvs") return cvError ? json({ error: { message: "Could not load CVs." } }, 500) : json([]);
    if (path === "/repository/summary") return json({ projects: 4, education: 2 });
    if (path === "/auth/sessions") return json([{ id: "current", current: true, user_agent: "Edg/140", created_at: profile.updated_at, last_used_at: null }]);
    if (path === "/auth/sessions/current" && init?.method === "DELETE") return new Response(null, { status: 204 });
    return json({}, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Shared workspace", () => {
  it("renders real stats and onboarding, and labels active and collapsed navigation", async () => {
    fakeWorkspace();
    render(<CVSession><Overview /></CVSession>);
    expect(await screen.findByRole("heading", { name: "Welcome back, QA Reviewer." })).toBeVisible();
    const nav = within(screen.getByRole("navigation", { name: "Workspace navigation" }));
    expect(nav.getByRole("link", { name: "Dashboard" })).toHaveAttribute("aria-current", "page");
    expect(nav.getByRole("link", { name: "My Repository" })).toHaveAttribute("href", "/dashboard/repository");
    const stats = within(screen.getByRole("region", { name: "Your workspace statistics" }));
    expect(await stats.findByText("6")).toBeVisible();
    expect(stats.getAllByText("0")).toHaveLength(3);
    expect(await screen.findByRole("heading", { name: "Get started with your first CV" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toHaveAttribute("aria-expanded", "false");
    expect(nav.getByRole("link", { name: "My Profile" })).toHaveAttribute("href", "/dashboard/profile");
  });

  it("shows a retriable dashboard failure instead of fabricated CV totals", async () => {
    fakeWorkspace({ cvError: true });
    render(<CVSession><Overview /></CVSession>);
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load CVs.");
    expect(screen.getByRole("button", { name: "Retry Total CVs" })).toBeVisible();
    expect(screen.queryByText("0")).toBeNull();
  });

  it("updates the profile, header and success toast from the API response", async () => {
    route.pathname = "/dashboard/profile";
    const fetch = fakeWorkspace();
    render(<CVSession><Profile /></CVSession>);
    const name = await screen.findByLabelText("Display name");
    expect(name).toHaveValue("QA Reviewer");
    fireEvent.change(name, { target: { value: "Updated Reviewer" } });
    fireEvent.change(screen.getByLabelText("Timezone"), { target: { value: "Asia/Jakarta" } });
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByText("Profile updated.")).toBeVisible();
    expect(within(screen.getByRole("button", { name: "Account menu" })).getByText("Updated Reviewer")).toBeVisible();
    expect(fetch.mock.calls.some(([url, init]) => url.endsWith("/users/me") && init?.method === "PATCH")).toBe(true);
    expect(screen.getByRole("button", { name: "Save profile" })).toBeDisabled();
  });

  it("confirms ending the current session, shows sign-in, and controls password visibility", async () => {
    route.pathname = "/dashboard/settings";
    const fetch = fakeWorkspace();
    render(<CVSession><AccountSettings /></CVSession>);
    fireEvent.click(await screen.findByRole("button", { name: "End current session" }));
    const dialog = within(screen.getByRole("dialog", { name: "End this session?" }));
    expect(fetch.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(false);
    fireEvent.click(dialog.getByRole("button", { name: "Confirm" }));
    expect(await screen.findByText("This session ended.")).toBeVisible();
    const password = screen.getByLabelText("Password");
    expect(password).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(password).toHaveAttribute("type", "text");
  });

  it("keeps a wrong current password separate from an expired session", async () => {
    let refreshes = 0;
    const expired = vi.fn();
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url.endsWith("/auth/refresh")) return ++refreshes === 1
        ? json({ access_token: "test-credential" }) : json({ error: { code: "invalid_token" } }, 401);
      if (url.endsWith("/auth/me")) return json(user);
      if (url.endsWith("/auth/change-password")) return json({ error: { code: "invalid_credentials" } }, 401);
      return json({ error: { code: "invalid_token" } }, 401);
    }));
    const api = createRepositoryApi(expired);
    await expect(api.restore()).resolves.toEqual(user);
    await expect(api.request("/auth/change-password")).rejects.toMatchObject({ code: "invalid_credentials" });
    expect(expired).not.toHaveBeenCalled();
    await expect(api.request("/cvs")).rejects.toMatchObject({ status: 401 });
    await waitFor(() => expect(expired).toHaveBeenCalledOnce());
  });
});
