export type FieldKind =
  | "text" | "long" | "date" | "boolean" | "number" | "url" | "list"
  | "choice" | "section" | "json" | "skills";

export type Field = {
  name: string;
  kind: FieldKind;
  label: string;
  required: boolean;
  choices: string[];
};

export type Category = {
  path: string;
  key: string;
  label: string;
  title: string;
  subtitle: string | null;
  active_field: string | null;
  fields: Field[];
};

export type Entry = { id: string; updated_at: string; created_at: string } & Record<string, unknown>;
export type IndexEntry = { id: string; category: string; title: string; subtitle: string | null; updated_at: string };
export type Page<T> = { items: T[]; offset: number; limit: number; total: number };
export type User = { id: string; email: string; full_name: string };
export type Credentials = { email: string; password: string; full_name?: string };

const apiBase = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) {
    super(message);
  }
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

export function createRepositoryApi(onExpired?: () => void) {
  let access = "";
  let authenticated = false;
  let epoch = 0;
  let loggingOut = false;
  let refreshing: Promise<void> | undefined;

  async function fetchApi<T>(path: string, init: RequestInit = {}, token?: string, decode?: (response: Response) => Promise<T>): Promise<T> {
    const headers = new Headers(init.headers);
    if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type"))
      headers.set("Content-Type", "application/json");
    if (token) headers.set("Authorization", "Bearer " + token);
    let response: Response;
    try {
      response = await fetch(apiBase + "/api/v1" + path, {
        ...init, headers, credentials: "include", cache: "no-store",
      });
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") throw error;
      throw new ApiError(0, "Could not reach SmartCV AI. Check that the local API is running.");
    }
    if (!response.ok) {
      const data = await response.json().catch(() => null);
      throw new ApiError(response.status, data?.error?.message || "The request could not be completed.", data?.error?.code);
    }
    if (decode) return decode(response);
    return response.status === 204 ? (undefined as T) : await response.json() as T;
  }

  function refresh() {
    if (loggingOut) return Promise.reject(new ApiError(401, "Signing out."));
    if (refreshing) return refreshing;
    const generation = epoch;
    refreshing = fetchApi<{access_token: string}>("/auth/refresh", { method: "POST" })
      .then((result) => {
        if (generation !== epoch) throw new ApiError(401, "The session changed.");
        access = result.access_token;
        authenticated = true;
      })
      .catch((error) => {
        if (generation === epoch) {
          access = "";
          if (authenticated && error instanceof ApiError && error.status === 401) {
            authenticated = false;
            onExpired?.();
          }
        }
        throw error;
      })
      .finally(() => { refreshing = undefined; });
    return refreshing;
  }

  async function request<T>(path: string, init: RequestInit = {}, decode?: (response: Response) => Promise<T>): Promise<T> {
    if (loggingOut) throw new ApiError(401, "Signing out.");
    const generation = epoch;
    if (!access) await refresh();
    const tried = access;
    try {
      return await fetchApi<T>(path, init, tried, decode);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401 || generation !== epoch
        || (error.code && error.code !== "invalid_token")) throw error;
      if (tried === access) await refresh();
      return fetchApi<T>(path, init, access, decode);
    }
  }

  function forget() {
    epoch++;
    access = "";
    authenticated = false;
  }

  return {
    request,
    forget,
    async restore() {
      try {
        return await request<User>("/auth/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    async login(values: Credentials, register: boolean) {
      if (register) await fetchApi("/auth/register", { method: "POST", body: JSON.stringify(values) });
      const result = await fetchApi<{access_token: string}>("/auth/login", {
        method: "POST", body: JSON.stringify({ email: values.email, password: values.password }),
      });
      epoch++;
      access = result.access_token;
      authenticated = true;
      return request<User>("/auth/me");
    },
    async logout() {
      loggingOut = true;
      try {
        await refreshing?.catch(() => undefined);
        await fetchApi("/auth/logout", { method: "POST" });
        forget();
      } finally {
        loggingOut = false;
      }
    },
  };
}

export type RepositoryApi = ReturnType<typeof createRepositoryApi>;

export function queryString(values: Record<string, string | number | undefined>) {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(values)) {
    if (value !== undefined && value !== "") params.set(name, String(value));
  }
  return "?" + params.toString();
}

export async function lookupAll(api: RepositoryApi, category: string, signal: AbortSignal) {
  const items: Entry[] = [];
  for (;;) {
    const page = await api.request<Page<Entry>>("/" + category + queryString({ limit: 100, offset: items.length, sort: "title_asc" }), { signal });
    items.push(...page.items);
    if (items.length >= page.total || !page.items.length) return items;
  }
}
