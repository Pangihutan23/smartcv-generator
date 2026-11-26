"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useWorkspace } from "../cvs/cv-session";
import { message } from "../repository/repository-api";
import { EmptyState, ErrorState, Modal } from "../repository/repository-ui";
import { ActionButton, PageTitle, PasswordInput, Skeleton } from "../workspace-ui";

const currentPassword = z.string().min(1, "Enter your current password.").max(128, "Use at most 128 characters.");
const passwordSchema = z.object({
  current_password: currentPassword,
  new_password: z.string().min(10, "Use at least 10 characters.").max(128, "Use at most 128 characters."),
  confirm_password: z.string(),
}).refine(({ new_password, confirm_password }) => new_password === confirm_password, {
  path: ["confirm_password"], message: "Passwords must match.",
});
type Passwords = z.infer<typeof passwordSchema>;
type SessionRow = { id: string; created_at: string; expires_at: string; last_used_at: string | null; user_agent: string | null; current: boolean };

function ChangePassword() {
  const { auth, endSession } = useWorkspace();
  const form = useForm<Passwords>({
    resolver: zodResolver(passwordSchema), defaultValues: { current_password: "", new_password: "", confirm_password: "" },
  });
  const { errors } = form.formState;
  const change = useMutation({
    mutationFn: ({ current_password, new_password }: Passwords) => auth.request<void>("/auth/change-password", {
      method: "POST", body: JSON.stringify({ current_password, new_password }),
    }),
    onSuccess: () => { form.reset(); endSession("Password changed. Sign in again with your new password."); },
  });
  return <section className="ws-card" aria-labelledby="change-password">
    <h2 id="change-password">Change password</h2><p>Use at least 10 characters. A password change signs you out of all active sessions.</p>
    <form className="cv-form ws-password-form" noValidate onSubmit={form.handleSubmit((data) => change.mutate(data))}>
      <PasswordInput id="settings-current" label="Current password" autoComplete="current-password" error={errors.current_password?.message} {...form.register("current_password")} />
      <div className="cv-field-grid">
        <PasswordInput id="settings-new" label="New password" autoComplete="new-password" error={errors.new_password?.message} {...form.register("new_password")} />
        <PasswordInput id="settings-confirm" label="Confirm new password" autoComplete="new-password" error={errors.confirm_password?.message} {...form.register("confirm_password")} />
      </div>
      {change.isError && <p className="cv-error" role="alert">{message(change.error)}</p>}
      <div className="cv-actions"><ActionButton type="submit" disabled={change.isPending}>{change.isPending ? "Changing…" : "Change password"}</ActionButton></div>
    </form>
  </section>;
}

function browserLabel(userAgent: string | null) {
  if (!userAgent) return "Other browser";
  if (userAgent.includes("Edg/")) return "Microsoft Edge";
  if (userAgent.includes("Firefox/")) return "Firefox";
  if (userAgent.includes("Chrome/")) return "Chromium browser";
  if (userAgent.includes("Safari/")) return "Safari";
  return "Other browser";
}

function ActiveSessions() {
  const { auth, user, notify, endSession } = useWorkspace();
  const cache = useQueryClient();
  const key = ["sessions", user.id];
  const [confirm, setConfirm] = useState<SessionRow | "all">();
  const sessions = useQuery({ queryKey: key, queryFn: ({ signal }) => auth.request<SessionRow[]>("/auth/sessions", { signal }) });
  const revoke = useMutation({
    mutationFn: (target: SessionRow | "all") => auth.request<void>(target === "all" ? "/auth/sessions" : "/auth/sessions/" + target.id, { method: "DELETE" }),
    onSuccess: (_, target) => {
      if (target === "all" || target.current) endSession(target === "all" ? "All sessions ended." : "This session ended.");
      else { notify("Session ended."); void cache.invalidateQueries({ queryKey: key }); }
      setConfirm(undefined);
    },
  });
  const close = () => { if (!revoke.isPending) setConfirm(undefined); };
  return <section className="ws-card" aria-labelledby="active-sessions">
    <div className="ws-section-head"><div><h2 id="active-sessions">Active sessions</h2><p>Review where your account is signed in.</p></div>
      <ActionButton variant="outline" disabled={!sessions.data?.length} onClick={() => { revoke.reset(); setConfirm("all"); }}>End all sessions</ActionButton></div>
    {sessions.isPending ? <Skeleton label="Loading sessions…" /> : sessions.isError
      ? <ErrorState text={message(sessions.error)} retry={() => void sessions.refetch()} />
      : sessions.data.length === 0 ? <EmptyState title="No active sessions" description="There are no active sessions to manage." />
      : <table className="ws-table"><thead><tr><th scope="col">Browser</th><th scope="col">Last active</th><th scope="col">Action</th></tr></thead>
        <tbody>{sessions.data.map((session) => {
          const date = session.last_used_at ?? session.created_at;
          return <tr key={session.id}><th scope="row"><span>{browserLabel(session.user_agent)}</span>
            {session.current && <span className="ws-badge">Current session</span>}</th>
            <td><time dateTime={date}>{new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(date))}</time></td>
            <td><ActionButton size="sm" variant="outline" aria-label={session.current ? "End current session" : "End " + browserLabel(session.user_agent) + " session"}
              onClick={() => { revoke.reset(); setConfirm(session); }}>End session</ActionButton></td></tr>;
        })}</tbody></table>}
    {confirm && <Modal title={confirm === "all" ? "End all sessions?" : "End this session?"} onClose={close}>
      <p>{confirm === "all" ? "You will be signed out on every device." : confirm.current ? "You will be signed out of this workspace." : "This browser will need to sign in again."}</p>
      {revoke.isError && <p className="cv-error" role="alert">{message(revoke.error)}</p>}
      <div className="cv-actions"><ActionButton variant="outline" onClick={close} disabled={revoke.isPending}>Cancel</ActionButton>
        <ActionButton onClick={() => revoke.mutate(confirm)} disabled={revoke.isPending}>{revoke.isPending ? "Ending…" : "Confirm"}</ActionButton></div>
    </Modal>}
  </section>;
}

function DeactivateDialog({ onClose }: { onClose: () => void }) {
  const { auth, endSession } = useWorkspace();
  const form = useForm({ resolver: zodResolver(z.object({ current_password: currentPassword })), defaultValues: { current_password: "" } });
  const action = useMutation({
    mutationFn: (data: { current_password: string }) => auth.request<void>("/users/me/deactivate", { method: "POST", body: JSON.stringify(data) }),
    onSuccess: () => { form.reset(); endSession("Your account has been deactivated."); },
  });
  const close = () => { if (!action.isPending) onClose(); };
  return <Modal title="Deactivate account?" onClose={close}>
    <p>Your account will be disabled and you will be signed out. Confirm with your current password.</p>
    <form className="cv-form ws-password-form" noValidate onSubmit={form.handleSubmit((data) => action.mutate(data))}>
      <PasswordInput id="deactivate-password" label="Current password" autoComplete="current-password"
        error={form.formState.errors.current_password?.message} {...form.register("current_password")} />
      {action.isError && <p className="cv-error" role="alert">{message(action.error)}</p>}
      <div className="cv-actions"><ActionButton type="button" variant="outline" disabled={action.isPending} onClick={close}>Cancel</ActionButton>
        <ActionButton type="submit" variant="destructive" disabled={action.isPending}>{action.isPending ? "Deactivating…" : "Deactivate account"}</ActionButton></div>
    </form>
  </Modal>;
}

export default function AccountSettings() {
  const [deactivating, setDeactivating] = useState(false);
  return <main className="ws-page ws-account-page">
    <PageTitle title="Settings" description="Manage your password, sessions, and account access." />
    <div className="ws-settings-list">
      <section className="ws-card"><div className="ws-section-head"><div><h2>Profile preferences</h2><p>Edit your professional details, locale, and timezone.</p></div>
        <ActionButton asChild variant="outline"><Link href="/dashboard/profile">Open profile</Link></ActionButton></div></section>
      <ChangePassword />
      <ActiveSessions />
      <section className="ws-card ws-danger-card"><div className="ws-section-head"><div><h2>Deactivate account</h2><p>Disable sign-in for this account and end its sessions.</p></div>
        <ActionButton variant="destructive" onClick={() => setDeactivating(true)}>Deactivate account</ActionButton></div></section>
    </div>
    {deactivating && <DeactivateDialog onClose={() => setDeactivating(false)} />}
  </main>;
}
