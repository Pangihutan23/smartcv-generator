"use client";

import Link from "next/link";
import { QueryClient, QueryClientProvider, useMutation, useQuery } from "@tanstack/react-query";
import { FileText, Library, LogOut } from "lucide-react";
import { createContext, useContext, useState, type ReactNode } from "react";
import { createRepositoryApi, message, type User } from "../repository/repository-api";
import RepositoryLogin from "../repository/repository-login";
import { ErrorState, LoadingState } from "../repository/repository-ui";
import { cvApi, type CVApi } from "./cv-api";

type Session = { user: User; api: CVApi; setUnsaved: (value: boolean) => void };
const Context = createContext<Session | null>(null);

export function useCVSession() {
  const session = useContext(Context);
  if (!session) throw new Error("CV session is unavailable.");
  return session;
}

export function confirmNavigation() {
  return window.confirm("This CV has unsaved changes. Leave and discard them?");
}

export function useCatalog(api: CVApi) {
  return useQuery({ queryKey: ["cv-catalog"], queryFn: ({ signal }) => api.catalog(signal), staleTime: Infinity });
}

export default function CVSession({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false } } }));
  const [auth] = useState(createRepositoryApi);
  const [api] = useState(() => cvApi(auth));
  return <QueryClientProvider client={client}><Workspace api={api} auth={auth} client={client}>{children}</Workspace></QueryClientProvider>;
}

function Workspace({ api, auth, client, children }: {
  api: CVApi; auth: ReturnType<typeof createRepositoryApi>; client: QueryClient; children: ReactNode;
}) {
  const [unsaved, setUnsaved] = useState(false);
  const session = useQuery({
    queryKey: ["cv-session"], queryFn: () => auth.restore(), staleTime: Infinity, refetchOnWindowFocus: false,
  });
  const logout = useMutation({
    mutationFn: () => auth.logout(),
    onSuccess: () => {
      client.clear();
      client.setQueryData(["cv-session"], null);
    },
  });
  const user = session.data;
  return <div className="cv-app">
    <header className="cv-nav">
      <Link className="cv-brand" href="/dashboard/cvs" onNavigate={(event) => { if (unsaved && !confirmNavigation()) event.preventDefault(); }}><FileText size={21} />SmartCV AI</Link>
      {user && <nav aria-label="Workspace navigation">
        <Link className="cv-btn cv-link" href="/dashboard/repository" onNavigate={(event) => { if (unsaved && !confirmNavigation()) event.preventDefault(); }}><Library size={16} />Repository</Link>
        <button className="cv-btn cv-link" type="button" disabled={logout.isPending} onClick={() => {
          if (!unsaved || confirmNavigation()) logout.mutate();
        }}><LogOut size={16} />Sign out</button>
      </nav>}
    </header>
    {logout.isError && <ErrorState text={message(logout.error)} retry={() => logout.mutate()} />}
    {session.isPending ? <LoadingState label="Checking your session…" />
      : session.isError ? <ErrorState text={message(session.error)} retry={() => void session.refetch()} />
      : user ? <Context.Provider value={{ user, api, setUnsaved }}>{children}</Context.Provider>
      : <RepositoryLogin api={auth} workspace="CV Builder" description="Create multiple CVs and choose the sections and repository entries each one contains."
          onLogin={(account) => client.setQueryData(["cv-session"], account)} />}
  </div>;
}

