"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import type { Vehicle, VehicleInput } from "@/lib/admin-api";
import { ImageUploader } from "@/features/admin/image-uploader";

const TRANSMISSIONS = ["automatic", "manual", "cvt", "dct", "other"];
const FUELS = ["petrol", "diesel", "hybrid", "plug_in_hybrid", "electric", "cng", "lpg", "other"];
const CONDITIONS = ["new", "used", "certified_pre_owned"];
const AVAILABILITY = ["available", "reserved", "sold"];

/** "Engine: 1.6L" lines -> {Engine: "1.6L"}. Numbers stay numbers. */
export function parseSpecifications(text: string): Record<string, string | number> {
  const specs: Record<string, string | number> = {};
  for (const line of text.split("\n")) {
    const at = line.indexOf(":");
    if (at <= 0) continue;
    const key = line.slice(0, at).trim();
    const value = line.slice(at + 1).trim();
    if (!key || !value) continue;
    specs[key] = /^-?\d+(\.\d+)?$/.test(value) ? Number(value) : value;
  }
  return specs;
}

export function formatSpecifications(specs: Record<string, unknown>): string {
  return Object.entries(specs)
    .map(([k, v]) => `${k}: ${v}`)
    .join("\n");
}

const pretty = (v: string) => v.replace(/_/g, " ");

export function VehicleForm({
  initial,
  onSubmit,
  onCancel,
}: {
  initial?: Vehicle;
  onSubmit: (data: VehicleInput) => Promise<boolean>;
  onCancel: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [specs, setSpecs] = useState(formatSpecifications(initial?.specifications ?? {}));
  const [images, setImages] = useState<string[]>(initial?.images ?? []);
  const [uploading, setUploading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const optional = (name: string) => text(name) || null;
    const data: VehicleInput = {
      make: text("make"),
      model: text("model"),
      variant: optional("variant"),
      model_year: Number(text("model_year")),
      price: text("price"),
      currency: text("currency").toUpperCase(),
      transmission: text("transmission"),
      fuel_type: text("fuel_type"),
      body_type: optional("body_type"),
      mileage_km: Number(text("mileage_km") || 0),
      condition: text("condition"),
      color: optional("color"),
      description: optional("description"),
      specifications: parseSpecifications(specs),
      availability: text("availability") as VehicleInput["availability"],
      images,
    };
    setBusy(true);
    const ok = await onSubmit(data);
    setBusy(false);
    if (ok) onCancel();
  }

  const v = initial;
  return (
    <form onSubmit={submit} className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 space-y-8 overflow-y-auto px-5 pb-6 sm:px-6">
        <fieldset className="grid gap-4 sm:grid-cols-2">
          <legend className="t-h3 mb-3">Vehicle</legend>
          <Field>Make *<Input name="make" required maxLength={60} defaultValue={v?.make} /></Field>
          <Field>Model *<Input name="model" required maxLength={60} defaultValue={v?.model} /></Field>
          <Field>Variant<Input name="variant" maxLength={80} defaultValue={v?.variant ?? ""} /></Field>
          <Field>Model year *<Input name="model_year" type="number" required min={1950} max={2100} defaultValue={v?.model_year} /></Field>
          <Field>Body type<Input name="body_type" maxLength={30} placeholder="SUV, Sedan…" defaultValue={v?.body_type ?? ""} /></Field>
          <Field>Colour<Input name="color" maxLength={40} defaultValue={v?.color ?? ""} /></Field>
        </fieldset>

        <fieldset className="grid gap-4 sm:grid-cols-2">
          <legend className="t-h3 mb-3">Price and status</legend>
          <Field>Price *<Input name="price" type="number" required min={0} step="0.01" defaultValue={v ? Number(v.price) : undefined} /></Field>
          <Field>Currency *<Input name="currency" required pattern="[A-Za-z]{3}" maxLength={3} defaultValue={v?.currency ?? "PKR"} /></Field>
          <Field>Availability *
            <NativeSelect name="availability" required defaultValue={v?.availability ?? "available"}>
              {AVAILABILITY.map((t) => <option key={t} value={t}>{pretty(t)}</option>)}
            </NativeSelect>
          </Field>
          <Field>Condition *
            <NativeSelect name="condition" required defaultValue={v?.condition ?? "used"}>
              {CONDITIONS.map((t) => <option key={t} value={t}>{pretty(t)}</option>)}
            </NativeSelect>
          </Field>
        </fieldset>

        <fieldset className="grid gap-4 sm:grid-cols-2">
          <legend className="t-h3 mb-3">Specifications</legend>
          <Field>Transmission *
            <NativeSelect name="transmission" required defaultValue={v?.transmission ?? "automatic"}>
              {TRANSMISSIONS.map((t) => <option key={t} value={t}>{pretty(t)}</option>)}
            </NativeSelect>
          </Field>
          <Field>Fuel *
            <NativeSelect name="fuel_type" required defaultValue={v?.fuel_type ?? "petrol"}>
              {FUELS.map((t) => <option key={t} value={t}>{pretty(t)}</option>)}
            </NativeSelect>
          </Field>
          <Field>Mileage (km)<Input name="mileage_km" type="number" min={0} defaultValue={v?.mileage_km ?? 0} /></Field>
          <span className="hidden sm:block" />
          <Field className="sm:col-span-2">Description
            <Textarea name="description" maxLength={5000} rows={3} defaultValue={v?.description ?? ""} />
          </Field>
          <Field className="sm:col-span-2">Other specifications (one &quot;Name: value&quot; per line)
            <Textarea value={specs} onChange={(e) => setSpecs(e.target.value)} rows={4} placeholder={"Engine: 1.6L\nSeats: 5"} />
          </Field>
        </fieldset>

        <fieldset className="grid gap-3">
          <legend className="t-h3 mb-3">Photos</legend>
          <p className="-mt-1 text-sm text-muted-foreground">The first photo is the cover shown on the website and in chat.</p>
          <ImageUploader images={images} onChange={setImages} onBusyChange={setUploading} />
        </fieldset>
      </div>
      <div className="flex items-center justify-end gap-2 border-t bg-card px-5 py-4 sm:px-6">
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
        <Button type="submit" disabled={busy || uploading}>{busy ? "Saving…" : uploading ? "Uploading photos…" : v ? "Save changes" : "Add vehicle"}</Button>
      </div>
    </form>
  );
}
