"use client";

import { QueryClient, QueryClientProvider, useMutation, useQuery } from "@tanstack/react-query";
import { createContext, memo, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { createRepositoryApi, message, type RepositoryApi, type User } from "../repository/repository-api";
import RepositoryLogin from "../repository/repository-login";
import { ErrorState } from "../repository/repository-ui";
import WorkspaceFrame from "../workspace-frame";
import { Skeleton, ToastStack, type ToastNotice } from "../workspace-ui";
import { cvApi, type CVApi, type Status } from "./cv-api";

export const sessionKey = ["workspace-session"];
export const profileKey = (id: string) => ["profile", id];
export type UserProfile = {
  id: string; display_name: string; headline: string | null; avatar_url: string | null;
  locale: string; timezone: string; updated_at: string;
};
type Notify = (text: string, tone?: ToastNotice["tone"]) => void;
type Session = {
  user: User; auth: RepositoryApi; api: CVApi; setUnsaved: (value: boolean) => void;
  notify: Notify; endSession: (text: string) => void;
};
const Context = createContext<Session | null>(null);

export function useWorkspace() {
  const session = useContext(Context);
  if (!session) throw new Error("Workspace session is unavailable.");
  return session;
}

export const useCVSession = useWorkspace;

export function confirmNavigation() {
  return window.confirm("There are unsaved changes. Leave and discard them?");
}

export function useCatalog(api: CVApi) {
  return useQuery({ queryKey: ["cv-catalog"], queryFn: ({ signal }) => api.catalog(signal), staleTime: Infinity });
}

export function useCVList(api: CVApi, status?: Status, search = "") {
  return useQuery({ queryKey: ["cvs", status, search], queryFn: ({ signal }) => api.list(status, search, signal) });
}

export function useProfile(api: RepositoryApi, userId?: string) {
  return useQuery({ queryKey: profileKey(userId ?? ""), enabled: Boolean(userId),
    queryFn: ({ signal }) => api.request<UserProfile>("/users/me", { signal }), staleTime: 60_000 });
}

export default function CVSession({ children }: { children: ReactNode }) {
  const [notices, setNotices] = useState<ToastNotice[]>([]);
  const notify = useCallback<Notify>((text, tone = "success") => {
    const newNotice = { id: globalThis.crypto.randomUUID(), message: text, tone };
    setNotices((current) => [...current.filter((item) => item.message !== text).slice(-2), newNotice]);
  }, []);
  const dismiss = useCallback((id: string) => setNotices((current) => current.filter((item) => item.id !== id)), []);
  const [client] = useState(() => new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false, staleTime: 20_000 } },
  }));
  const reset = useCallback(() => {
    void client.cancelQueries();
    client.setQueryData(sessionKey, null);
    client.removeQueries({ predicate: (query) => query.queryKey[0] !== sessionKey[0] });
  }, [client]);
  const [auth] = useState(() => createRepositoryApi(() => {
    reset(); notify("Your session expired. Sign in to continue.", "info");
  }));
  const [api] = useState(() => cvApi(auth));

  return <QueryClientProvider client={client}>
    <Workspace auth={auth} api={api} client={client} notify={notify} reset={reset}>{children}</Workspace>
    <ToastStack notices={notices} onDismiss={dismiss} />
  </QueryClientProvider>;
}

const Workspace = memo(function Workspace({ api, auth, client, children, reset, notify }: {
  api: CVApi; auth: RepositoryApi; client: QueryClient; children: ReactNode; reset: () => void; notify: Notify;
}) {
  const [unsaved, setUnsaved] = useState(false);
  const session = useQuery({ queryKey: sessionKey, queryFn: () => auth.restore(), staleTime: Infinity });
  const user = session.data;
  const profile = useProfile(auth, user?.id);
  const logout = useMutation({ mutationFn: () => auth.logout(), onSuccess: reset,
    onError: (error) => notify(message(error), "error") });
  useEffect(() => {
    if (!unsaved) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    const traverse = (event: Event) => {
      const navigation = event as Event & { navigationType?: string; destination?: { sameDocument: boolean } };
      if (navigation.navigationType === "traverse" && navigation.destination?.sameDocument && !confirmNavigation()) event.preventDefault();
    };
    const navigation = (window as Window & { navigation?: EventTarget }).navigation;
    window.addEventListener("beforeunload", warn);
    navigation?.addEventListener("navigate", traverse);
    return () => {
      window.removeEventListener("beforeunload", warn);
      navigation?.removeEventListener("navigate", traverse);
    };
  }, [unsaved]);
  const endSession = useCallback((text: string) => {
    auth.forget();
    reset();
    notify(text);
  }, [auth, reset, notify]);
  const scope = useMemo(() => user ? { user, auth, api, setUnsaved, notify, endSession } : null,
    [user, auth, api, notify, endSession]);
  if (session.isPending) return <main className="ws-auth-stage"><Skeleton label="Checking your session…" /></main>;
  if (session.isError) return <main className="ws-auth-stage"><ErrorState text={message(session.error)} retry={() => void session.refetch()} /></main>;
  if (!user) return <main className="ws-auth-stage">
    <RepositoryLogin api={auth} onLogin={(account) => client.setQueryData(sessionKey, account)} />
  </main>;
  return <Context.Provider value={scope}>
    <WorkspaceFrame name={profile.data?.display_name || user.full_name} onLogout={() => logout.mutate()}
      signingOut={logout.isPending} canLeave={() => !unsaved || confirmNavigation()}>
      {children}
    </WorkspaceFrame>
  </Context.Provider>;
});

