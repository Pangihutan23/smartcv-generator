"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { FileText } from "lucide-react";
import { message, type RepositoryApi, type User } from "./repository-api";
import { ActionButton, PasswordInput } from "../workspace-ui";

const formSchema = z.object({
  email: z.email("Enter a valid email."),
  password: z.string().min(1, "Enter your password.").max(128, "Use at most 128 characters."),
  full_name: z.string().trim().max(120, "Use at most 120 characters."),
});
type LoginValues = z.infer<typeof formSchema>;

export default function RepositoryLogin({ api, onLogin }: { api: RepositoryApi; onLogin: (user: User) => void }) {
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState("");
  const form = useForm<LoginValues>({
    resolver: zodResolver(formSchema), defaultValues: { email: "", password: "", full_name: "" },
  });
  const { errors, isSubmitting } = form.formState;
  return <div className="ws-auth-card">
    <div className="ws-auth-story">
      <span className="ws-brand"><span className="ws-brand-icon"><FileText size={19} aria-hidden="true" /></span><span>SmartCV <b>AI</b></span></span>
      <div><h1>Your experience, ready for the next role</h1><p>Keep your professional information together, tailor individual CVs, and export the layout you choose.</p></div>
      <div className="ws-paper-art" aria-hidden="true"><span /><span><FileText /><i /><i /><i /></span></div>
    </div>
    <div className="ws-auth-form">
      <h2>{registering ? "Create your account" : "Sign in"}</h2>
      <p>{registering ? "Set up your private SmartCV AI workspace." : "Open your private SmartCV AI workspace."}</p>
      <form className="cv-form" noValidate onSubmit={form.handleSubmit(async (values) => {
        setError("");
        if (registering && !values.full_name) {
          form.setError("full_name", { message: "Enter your name." });
          return;
        }
        if (registering && values.password.length < 10) {
          form.setError("password", { message: "Use at least 10 characters." });
          return;
        }
        try { onLogin(await api.login(values, registering)); } catch (err) { setError(message(err)); }
      })}>
        {registering && <div className="cv-field"><label htmlFor="repo-name">Full name</label>
          <input id="repo-name" autoComplete="name" aria-invalid={Boolean(errors.full_name)} aria-describedby={errors.full_name ? "repo-name-error" : undefined} {...form.register("full_name")}/>
          {errors.full_name && <span id="repo-name-error" role="alert" className="cv-error">{errors.full_name.message}</span>}</div>}
        <div className="cv-field"><label htmlFor="repo-email">Email</label>
          <input id="repo-email" type="email" autoComplete="email" aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "repo-email-error" : undefined} {...form.register("email")}/>
          {errors.email && <span id="repo-email-error" role="alert" className="cv-error">{errors.email.message}</span>}</div>
        <PasswordInput id="repo-password" label="Password" autoComplete={registering ? "new-password" : "current-password"} error={errors.password?.message} {...form.register("password")} />
        {error && <p role="alert" className="cv-error">{error}</p>}
        <ActionButton type="submit" disabled={isSubmitting}>{isSubmitting ? "Please wait…" : registering ? "Create account" : "Sign in"}</ActionButton>
      </form>
      <div className="ws-auth-switch">{registering ? "Already have an account?" : "New to SmartCV AI?"}
        <button type="button" disabled={isSubmitting} onClick={() => {
          setError(""); form.clearErrors(); form.resetField("password"); setRegistering(!registering);
        }}>{registering ? "Sign in" : "Create account"}</button>
      </div>
    </div>
  </div>;
}
