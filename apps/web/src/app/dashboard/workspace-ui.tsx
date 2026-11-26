"use client";

import { AlertCircle, CheckCircle2, Eye, EyeOff, X } from "lucide-react";
import { useEffect, useState, type ComponentProps, type ReactNode } from "react";
import { Button } from "@/components/ui/button";

export type ToastNotice = { id: string; message: string; tone: "success" | "error" | "info" };

export function ToastStack({ notices, onDismiss }: { notices: ToastNotice[]; onDismiss: (id: string) => void }) {
  return <div className="ws-toasts" aria-label="Notifications">
    {notices.map((notice) => <Toast key={notice.id} notice={notice} onDismiss={onDismiss} />)}
  </div>;
}

function Toast({ notice, onDismiss }: { notice: ToastNotice; onDismiss: (id: string) => void }) {
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    if (paused || notice.tone === "error") return;
    const timer = setTimeout(() => onDismiss(notice.id), 5000);
    return () => clearTimeout(timer);
  }, [notice, onDismiss, paused]);
  const Icon = notice.tone === "success" ? CheckCircle2 : AlertCircle;
  return <div className="ws-toast" data-tone={notice.tone} onMouseEnter={() => setPaused(true)}
    onMouseLeave={() => setPaused(false)} onFocus={() => setPaused(true)}
    onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setPaused(false); }}>
    <span className="ws-toast-message" role={notice.tone === "error" ? "alert" : "status"}><Icon size={18} aria-hidden="true" />{notice.message}</span>
    <button type="button" aria-label="Dismiss notification" title="Dismiss notification" onClick={() => onDismiss(notice.id)}><X size={16} /></button>
  </div>;
}

export function PageTitle({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <header className="ws-page-title"><div><h1>{title}</h1><p>{description}</p></div>{action}</header>;
}

export function Skeleton({ label, rows = 3 }: { label: string; rows?: number }) {
  return <div className="ws-skeleton" role="status" aria-label={label}>
    <span className="sr-only">{label}</span>
    {Array.from({ length: rows }, (_, index) => <span key={index} aria-hidden="true" />)}
  </div>;
}

export function PasswordInput({ label, id, error, ...props }: ComponentProps<"input"> & { label: string; id: string; error?: string }) {
  const [visible, setVisible] = useState(false);
  return <div className="ws-password-field">
    <label htmlFor={id}>{label}</label>
    <div className="ws-password-control">
      <input {...props} id={id} type={visible ? "text" : "password"} aria-invalid={error ? true : undefined}
        aria-describedby={error ? id + "-error" : props["aria-describedby"]} />
      <button type="button" aria-controls={id} aria-pressed={visible} aria-label={(visible ? "Hide " : "Show ") + label.toLowerCase()}
        title={(visible ? "Hide " : "Show ") + label.toLowerCase()} onClick={() => setVisible(!visible)}>
        {visible ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
      </button>
    </div>
    {error && <span className="cv-error" id={id + "-error"} role="alert">{error}</span>}
  </div>;
}

export function ActionButton({ className, ...props }: ComponentProps<typeof Button>) {
  return <Button size="lg" className={"ws-button" + (className ? " " + className : "")} {...props} />;
}
