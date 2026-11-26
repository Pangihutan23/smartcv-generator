"use client";

import { ErrorState } from "./repository/repository-ui";

export default function DashboardError({ reset }: { reset: () => void }) {
  return <main className="ws-page"><h1>Something went wrong</h1><ErrorState text="The workspace could not open this page." retry={reset} /></main>;
}
