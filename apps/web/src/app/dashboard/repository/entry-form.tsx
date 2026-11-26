"use client";

import { useEffect, useId, useMemo, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import type { Category, Entry, Field } from "./repository-api";
import { message } from "./repository-api";
import { displayOption, Modal } from "./repository-ui";

type FormValue = string | string[] | boolean;
type Fields = Record<string, FormValue>;
const lineItems = (value: string) => value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);

function validField(field: Field, value: string) {
  const text = value.trim();
  if (!text) return !field.required;
  switch (field.kind) {
    case "date": return z.iso.date().safeParse(text).success;
    case "number": return Number.isFinite(Number(text)) && Number(text) >= (field.name === "gpa_scale" ? 1 : 0) && Number(text) <= 100;
    case "choice": return field.choices.includes(text);
    case "section": return z.uuid().safeParse(text).success;
    case "list": return lineItems(value).length <= 100 && lineItems(value).every((line) => line.length <= 500);
    case "long": return value.length <= 12000;
    case "url": {
      try {
        const url = new URL(text);
        return text.length <= 2083 && ["http:", "https:"].includes(url.protocol) && !url.username && !url.password;
      } catch { return false; }
    }
    case "json": {
      try {
        const parsed: unknown = JSON.parse(text);
        return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed) &&
          new TextEncoder().encode(JSON.stringify(parsed)).length <= 16384;
      } catch { return false; }
    }
    default: return text.length <= 255;
  }
}

export function entrySchema(category: Category) {
  const shape = Object.fromEntries(category.fields.map((field) => [
    field.name,
    field.kind === "boolean" ? z.boolean()
      : field.kind === "skills" ? z.array(z.uuid()).max(100, "Link up to 100 skills.")
      : z.string().refine((value) => validField(field, value), {
          message: field.required ? "Enter a valid value." : "Check the format or length.",
        }),
  ]));
  return z.object(shape).superRefine((values, ctx) => {
    for (const [startKey, endKey] of [["start_date", "end_date"], ["issue_date", "expiration_date"]]) {
      const start = values[startKey];
      const end = values[endKey];
      if (typeof start === "string" && typeof end === "string" && end && start && end < start)
        ctx.addIssue({ code: "custom", path: [endKey], message: "Use a date on or after the start." });
    }
    if (category.active_field && values[category.active_field] === true && values.end_date)
      ctx.addIssue({ code: "custom", path: ["end_date"], message: "Clear the end date for a current entry." });
    if (values.gpa && Number(values.gpa) > Number(values.gpa_scale || 4))
      ctx.addIssue({ code: "custom", path: ["gpa"], message: "GPA must fit the selected scale." });
  });
}

function defaults(category: Category, entry?: Entry): Fields {
  return Object.fromEntries(category.fields.map((field) => {
    const value = entry?.[field.name];
    if (field.kind === "boolean") return [field.name, value === true];
    if (field.kind === "skills") return [field.name, Array.isArray(value) ? value : []];
    if (field.kind === "list") return [field.name, Array.isArray(value) ? value.join("\n") : ""];
    if (field.kind === "json") return [field.name, value ? JSON.stringify(value, null, 2) : ""];
    return [field.name, value == null ? (field.name === "gpa_scale" ? "4" : "") : String(value)];
  }));
}

function payloadValue(field: Field, value: FormValue) {
  if (typeof value !== "string") return value;
  if (field.kind === "list") return lineItems(value);
  if (field.kind === "json") return value.trim() ? JSON.parse(value) : {};
  if (field.name === "gpa_scale" && !value.trim()) return 4;
  if (!value.trim()) return null;
  return field.kind === "number" ? Number(value) : value;
}

export function EntryForm({ category, entry, sections, skills, optionsPending, optionsError, onClose, onSave, onDirty }: {
  category: Category;
  entry?: Entry;
  sections: Entry[];
  skills: Entry[];
  optionsPending?: boolean;
  optionsError?: string;
  onClose: () => void;
  onDirty?: (dirty: boolean) => void;
  onSave: (values: Record<string, unknown>) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const prefix = useId();
  const schema = useMemo(() => entrySchema(category), [category]);
  const initial = useMemo(() => defaults(category, entry), [category, entry]);
  const { register, handleSubmit, control, getValues, setValue, formState } = useForm<Fields>({
    resolver: zodResolver(schema), defaultValues: initial,
  });
  const { dirtyFields, isDirty, isSubmitting, errors } = formState;
  useEffect(() => { onDirty?.(isDirty || isSubmitting); }, [isDirty, isSubmitting, onDirty]);
  useEffect(() => () => onDirty?.(false), [onDirty]);
  const skillSelection = useWatch({ control, name: "skill_ids" });

  useEffect(() => {
    if (onDirty) return;
    const changed = () => Object.entries(initial).some(([name, value]) =>
      JSON.stringify(value) !== JSON.stringify(getValues(name)));
    const warn = (event: BeforeUnloadEvent) => {
      if (!changed()) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [getValues, initial, onDirty]);

  const cancel = () => {
    const changed = Object.entries(initial).some(([name, value]) =>
      JSON.stringify(value) !== JSON.stringify(getValues(name)));
    if (!isSubmitting && (!changed || window.confirm("Discard your unsaved changes?"))) onClose();
  };

  return <Modal title={entry ? "Edit entry" : "Add entry"} onClose={cancel}>
    <p className="repo-form-category">{category.label}</p>
    <form noValidate onSubmit={handleSubmit(async (values) => {
      setError("");
      try {
        await onSave(Object.fromEntries(category.fields
          .filter((field) => !entry || dirtyFields[field.name])
          .map((field) => [field.name, payloadValue(field, values[field.name])])));
      } catch (err) { setError(message(err)); }
    })}>
      <div className="repo-form-fields">
        {category.fields.map((field) => {
          const id = prefix + field.name;
          const validation = errors[field.name]?.message;
          const props = { id, "aria-invalid": validation ? true : undefined, "aria-describedby": validation ? id + "-error" : undefined, ...register(field.name) };
          if (field.kind === "skills") {
            const values = skillSelection;
            const linked = Array.isArray(values) ? values : [];
            return <fieldset key={field.name} className="repo-skill-field">
              <legend>{field.label}</legend>
              {optionsPending ? <p role="status">Loading skills…</p> : optionsError ? <p role="alert">{optionsError}</p> :
                !skills.length ? <p>Add skills in the Skills category before linking them.</p> :
                <div className="repo-checklist">{skills.map((skill) => <label key={skill.id}>
                  <input type="checkbox" checked={linked.includes(skill.id)} onChange={(event) =>
                    setValue(field.name, event.target.checked ? [...linked, skill.id] : linked.filter((item) => item !== skill.id), { shouldDirty: true, shouldValidate: true })}/>
                  {String(skill.name)}
                </label>)}</div>}
              {validation && <p role="alert" className="repo-inline-error">{String(validation)}</p>}
            </fieldset>;
          }
          const multiline = ["long", "list", "json"].includes(field.kind);
          return <div key={field.name} className={"repo-field" + (multiline ? " repo-field-wide" : "")}>
            {field.kind === "boolean" ? <label className="repo-checkbox"><input type="checkbox" {...props}/>{field.label}</label> :
            <>
              <label htmlFor={id}>{field.label}{field.required && <span className="repo-required"> *</span>}</label>
              {field.kind === "choice" ? <select {...props}>
                <option value="">Select an option</option>
                {field.choices.map((value) => <option key={value} value={value}>{displayOption(value)}</option>)}
              </select> : field.kind === "section" ? <select {...props} disabled={optionsPending}>
                <option value="">{optionsPending ? "Loading sections…" : "Select a section"}</option>
                {sections.map((section) => <option key={section.id} value={section.id}>{String(section.section_name)}</option>)}
              </select> : multiline ? <textarea {...props} rows={field.kind === "long" ? 4 : 3}
                placeholder={field.kind === "list" ? "One item per line" : field.kind === "json" ? '{"key": "value"}' : undefined}/> :
              <input {...props} type={field.kind === "date" ? "date" : field.kind === "number" ? "number" : field.kind === "url" ? "url" : "text"}
                step={field.kind === "number" ? "any" : undefined}/>}
              {field.kind === "section" && !sections.length && !optionsPending && <small>{optionsError || "Create a custom section before adding entries."}</small>}
            </>}
            {validation && <p className="repo-inline-error" role="alert" id={id + "-error"}>{String(validation)}</p>}
          </div>;
        })}
      </div>
      {error && <p role="alert" className="repo-inline-error">{error}</p>}
      <div className="repo-dialog-actions"><button type="button" className="repo-button" disabled={isSubmitting} onClick={cancel}>Cancel</button>
      <button className="repo-button repo-primary" type="submit" disabled={isSubmitting}>{isSubmitting ? "Saving…" : "Save entry"}</button></div>
    </form>
  </Modal>;
}
