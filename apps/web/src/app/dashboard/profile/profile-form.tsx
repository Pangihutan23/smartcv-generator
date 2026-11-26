"use client";

import { useEffect } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Mail } from "lucide-react";
import { z } from "zod";
import { profileKey, useProfile, useWorkspace, type UserProfile } from "../cvs/cv-session";
import { message } from "../repository/repository-api";
import { ErrorState } from "../repository/repository-ui";
import { ActionButton, PageTitle, Skeleton } from "../workspace-ui";

function validTimezone(value: string) {
  try { new Intl.DateTimeFormat("en", { timeZone: value }); return true; } catch { return false; }
}

const schema = z.object({
  display_name: z.string().trim().min(1, "Enter a display name.").max(120, "Use at most 120 characters."),
  headline: z.string().trim().max(200, "Use at most 200 characters."),
  avatar_url: z.string().trim().refine((value) => {
    if (!value) return true;
    try {
      const url = new URL(value);
      return ["https:", "http:"].includes(url.protocol) && !url.username && !url.password;
    } catch { return false; }
  }, "Enter an HTTP or HTTPS URL without credentials."),
  locale: z.string().trim().min(2).max(35).regex(/^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$/, "Enter a language tag such as id-ID."),
  timezone: z.string().trim().max(64).refine(validTimezone, "Enter a valid IANA timezone, such as Asia/Jakarta."),
});
type Fields = z.infer<typeof schema>;

const defaults = (profile: UserProfile): Fields => ({
  display_name: profile.display_name, headline: profile.headline ?? "", avatar_url: profile.avatar_url ?? "",
  locale: profile.locale, timezone: profile.timezone,
});
const fields = [
  { key: "display_name", label: "Display name", help: "Shown in your workspace.", type: "text", max: 120 },
  { key: "headline", label: "Headline", help: "A short description of your professional focus.", type: "text", max: 200 },
  { key: "locale", label: "Locale", help: "A language tag such as id-ID or en-US.", type: "text", max: 35 },
  { key: "timezone", label: "Timezone", help: "An IANA zone such as Asia/Jakarta or UTC.", type: "text", max: 64 },
  { key: "avatar_url", label: "Avatar URL", help: "Optional HTTP or HTTPS address.", type: "url", max: 2083 },
] as const;

function ProfileForm({ profile, email }: { profile: UserProfile; email: string }) {
  const { auth, user, notify, setUnsaved } = useWorkspace();
  const client = useQueryClient();
  const form = useForm<Fields>({ resolver: zodResolver(schema), defaultValues: defaults(profile) });
  const { errors, isDirty } = form.formState;
  const save = useMutation({
    mutationFn: (values: Fields) => auth.request<UserProfile>("/users/me", {
      method: "PATCH", body: JSON.stringify({ ...values, headline: values.headline || null, avatar_url: values.avatar_url || null }),
    }),
    onSuccess: (updated) => {
      client.setQueryData(profileKey(user.id), updated);
      form.reset(defaults(updated));
      notify("Profile updated.");
    },
  });
  useEffect(() => { setUnsaved(isDirty || save.isPending); }, [isDirty, save.isPending, setUnsaved]);
  useEffect(() => () => setUnsaved(false), [setUnsaved]);
  const initials = profile.display_name.trim().split(/\s+/).slice(0, 2).map((word) => Array.from(word)[0]).join("").toLocaleUpperCase();

  return <section className="ws-card ws-profile-card" aria-labelledby="profile-title">
    <div className="ws-profile-identity">
      <span className="ws-avatar" aria-hidden="true">{initials || "CV"}</span>
      <div><h2 id="profile-title">{profile.display_name}</h2><p><Mail size={15} aria-hidden="true" />{email}</p></div>
    </div>
    <form className="cv-form" noValidate onSubmit={form.handleSubmit((values) => save.mutate(values))}>
      <div className="cv-field-grid ws-profile-fields">{fields.map(({ key, label, help, type, max }) => {
        const error = errors[key]?.message;
        return <div className="cv-field" key={key}>
          <label htmlFor={"account-" + key}>{label}</label>
          <input id={"account-" + key} type={type} maxLength={max}
            aria-invalid={Boolean(error)} aria-describedby={"account-" + key + (error ? "-error" : "-help")}
            {...form.register(key)} />
          {error ? <span className="cv-error" role="alert" id={"account-" + key + "-error"}>{error}</span>
            : <small id={"account-" + key + "-help"}>{help}</small>}
        </div>;
      })}</div>
      {save.isError && <p className="cv-error" role="alert">{message(save.error)}</p>}
      <div className="cv-actions">
        <ActionButton type="button" variant="outline" disabled={!isDirty || save.isPending} onClick={() => { form.reset(defaults(profile)); save.reset(); }}>Cancel changes</ActionButton>
        <ActionButton type="submit" disabled={!isDirty || save.isPending}>{save.isPending ? "Saving…" : "Save profile"}</ActionButton>
      </div>
    </form>
  </section>;
}

export default function Profile() {
  const { auth, user } = useWorkspace();
  const profile = useProfile(auth, user.id);
  return <main className="ws-page ws-account-page">
    <PageTitle title="My Profile" description="Manage how your name and professional details appear in your workspace." />
    {profile.isPending ? <Skeleton label="Loading profile…" rows={5} /> : profile.isError
      ? <ErrorState text={message(profile.error)} retry={() => void profile.refetch()} />
      : <ProfileForm key={user.id} profile={profile.data} email={user.email} />}
  </main>;
}
