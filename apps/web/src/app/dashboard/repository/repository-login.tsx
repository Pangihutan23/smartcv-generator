"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Database, LockKeyhole } from "lucide-react";
import { message, type RepositoryApi, type User } from "./repository-api";

const formSchema = z.object({
  email: z.email("Enter a valid email."),
  password: z.string().min(1, "Enter your password.").max(128, "Use at most 128 characters."),
  full_name: z.string().trim().max(120, "Use at most 120 characters."),
});
type LoginValues = z.infer<typeof formSchema>;

export default function RepositoryLogin({ api, onLogin, workspace, description }: {
  api: RepositoryApi; onLogin: (user: User) => void; workspace?: string; description?: string;
}) {
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState("");
  const form = useForm<LoginValues>({
    resolver: zodResolver(formSchema), defaultValues: { email: "", password: "", full_name: "" },
  });
  const { errors, isSubmitting } = form.formState;

  return <div className="repo-login-layout">
    <div className="repo-login-story">
      <span className="repo-hero-icon"><Database size={29} /></span>
      <h1>{workspace ?? <>Personal Data<br className="repo-title-break"/> Repository</>}</h1>
      <p>{description ?? "Store your experience, projects, and skills in one place. Use the entries you choose when you build a CV."}</p>
    </div>
    <div className="repo-login-card">
      <span className="repo-login-icon"><LockKeyhole size={24}/></span>
      <h2>{registering ? "Create your account" : "Sign in"}</h2>
      <p>{workspace
        ? registering ? "Create your SmartCV AI account." : "Sign in to access your saved CVs."
        : registering ? "Set up access to your private repository." : "Sign in to access your private repository."}</p>
      <form noValidate onSubmit={form.handleSubmit(async (values) => {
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
        {registering && <div className="repo-field"><label htmlFor="repo-name">Full name</label>
          <input id="repo-name" autoComplete="name" {...form.register("full_name")}/>
          {errors.full_name && <span role="alert" className="repo-inline-error">{errors.full_name.message}</span>}</div>}
        <div className="repo-field"><label htmlFor="repo-email">Email</label>
          <input id="repo-email" type="email" autoComplete="email" {...form.register("email")}/>
          {errors.email && <span role="alert" className="repo-inline-error">{errors.email.message}</span>}</div>
        <div className="repo-field"><label htmlFor="repo-password">Password</label>
          <input id="repo-password" type="password" autoComplete={registering ? "new-password" : "current-password"} {...form.register("password")}/>
          {errors.password && <span role="alert" className="repo-inline-error">{errors.password.message}</span>}</div>
        {error && <p role="alert" className="repo-inline-error">{error}</p>}
        <button type="submit" className="repo-button repo-primary repo-full" disabled={isSubmitting}>
          {isSubmitting ? "Please wait…" : registering ? "Create account" : "Sign in"}
        </button>
      </form>
      <div className="repo-login-switch">{registering ? "Already have an account?" : "New to SmartCV AI?"}
        <button type="button" disabled={isSubmitting} onClick={() => {
          setError(""); form.clearErrors(); form.resetField("password"); setRegistering(!registering);
        }}>{registering ? "Sign in" : "Create account"}</button>
      </div>
    </div>
  </div>;
}
