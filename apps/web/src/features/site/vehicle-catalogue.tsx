"use client";

import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, MessageCircle, RotateCcw, Search } from "lucide-react";

import { VehicleImage } from "@/components/vehicle-image";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { STATUS_TONE, formatPrice, label } from "@/features/admin/format";
import type { PublicVehicle } from "@/lib/api";
import { cn } from "@/lib/utils";

type Sort = "price-asc" | "price-desc" | "year-desc";
const SORTS: Record<Sort, string> = { "price-asc": "Price, low to high", "price-desc": "Price, high to low", "year-desc": "Newest model" };
const ALL = "all";

export const titleOf = (v: PublicVehicle) => `${v.model_year} ${v.make} ${v.model}`;

function CarCard({ v, onOpen }: { v: PublicVehicle; onOpen: () => void }) {
  const detail = [v.body_type, v.color].filter(Boolean).join(", ");
  return (
    <li>
      <button
        type="button"
        onClick={onOpen}
        className="group block w-full text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
        aria-label={`View details for ${titleOf(v)}`}
      >
        <VehicleImage src={v.images[0]} alt={titleOf(v)} className="aspect-[4/3] w-full rounded-md transition-opacity group-hover:opacity-90" />
        <div className="mt-3 flex items-baseline justify-between gap-3">
          <h3 className="t-h3">{titleOf(v)}</h3>
          <p className="shrink-0 font-semibold tabular">{formatPrice(v.price, v.currency)}</p>
        </div>
        <p className="t-small mt-0.5 flex items-center justify-between gap-3 text-muted-foreground">
          <span className="truncate">{[detail, `${v.mileage_km.toLocaleString()} km`, label(v.transmission)].filter(Boolean).join(", ")}</span>
          {v.availability !== "available" && <Badge tone={STATUS_TONE[v.availability]}>{label(v.availability)}</Badge>}
        </p>
      </button>
    </li>
  );
}

function Gallery({ v }: { v: PublicVehicle }) {
  const [i, setI] = useState(0);
  const count = v.images.length;
  const go = (d: number) => setI((n) => (n + d + count) % count);
  return (
    <div>
      <div className="relative overflow-hidden rounded-md bg-muted">
        <VehicleImage src={v.images[i]} alt={`${titleOf(v)}, photo ${i + 1} of ${Math.max(count, 1)}`} className="aspect-[4/3] w-full" />
        {count > 1 && (
          <>
            <Button variant="secondary" size="icon" className="absolute top-1/2 left-3 -translate-y-1/2" aria-label="Previous photo" onClick={() => go(-1)}><ChevronLeft aria-hidden /></Button>
            <Button variant="secondary" size="icon" className="absolute top-1/2 right-3 -translate-y-1/2" aria-label="Next photo" onClick={() => go(1)}><ChevronRight aria-hidden /></Button>
          </>
        )}
      </div>
      {count > 1 && (
        <ul className="scroll-x mt-2 flex gap-2 overflow-x-auto pb-1" aria-label="Photos">
          {v.images.map((src, n) => (
            <li key={src} className="shrink-0">
              <button
                type="button"
                onClick={() => setI(n)}
                aria-label={`Show photo ${n + 1}`}
                aria-current={n === i}
                className={cn("block overflow-hidden rounded-sm outline-offset-2 transition-opacity focus-visible:outline-2 focus-visible:outline-ring", n === i ? "opacity-100 outline-2 outline-foreground" : "opacity-60 hover:opacity-100")}
              >
                <VehicleImage src={src} alt="" className="h-14 w-20" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function VehicleDialog({ v, onClose, onAsk }: { v: PublicVehicle | null; onClose: () => void; onAsk: (v: PublicVehicle) => void }) {
  const facts: [string, string][] = v
    ? [
        ["Mileage", `${v.mileage_km.toLocaleString()} km`],
        ["Transmission", label(v.transmission)],
        ["Fuel", label(v.fuel_type)],
        ["Condition", label(v.condition)],
        ...(v.body_type ? ([["Body", v.body_type]] as [string, string][]) : []),
        ...(v.color ? ([["Colour", v.color]] as [string, string][]) : []),
        ...Object.entries(v.specifications).map(([k, val]) => [k, String(val)] as [string, string]),
      ]
    : [];
  return (
    <Dialog open={v !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[92dvh] overflow-y-auto sm:max-w-4xl">
        {v && (
          <>
            <DialogHeader>
              <DialogTitle className="t-h2 !font-display">{titleOf(v)}</DialogTitle>
              <DialogDescription>{[v.variant, v.color].filter(Boolean).join(", ") || "Showroom vehicle"}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-6 md:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
              <Gallery v={v} />
              <div className="flex flex-col gap-5">
                <div className="flex items-baseline gap-3">
                  <p className="text-2xl font-semibold tabular">{formatPrice(v.price, v.currency)}</p>
                  <Badge tone={STATUS_TONE[v.availability]}>{label(v.availability)}</Badge>
                </div>
                {v.description && <p className="text-muted-foreground">{v.description}</p>}
                <dl className="grid grid-cols-2 gap-x-6 gap-y-3 border-t pt-4">
                  {facts.map(([k, val]) => (
                    <div key={k} className={val.length > 28 ? "col-span-2" : undefined}>
                      <dt className="t-small text-muted-foreground">{k}</dt>
                      <dd className="text-sm font-medium">{val}</dd>
                    </div>
                  ))}
                </dl>
                <Button size="lg" className="mt-auto" onClick={() => onAsk(v)}><MessageCircle aria-hidden /> Ask about this car</Button>
                <p className="t-small text-muted-foreground">Prices and availability are live from the showroom. Test drives are confirmed by our team.</p>
              </div>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function VehicleCatalogue({ cars, error, onRetry, onOpen }: { cars: PublicVehicle[] | null; error: string | null; onRetry: () => void; onOpen: (v: PublicVehicle) => void }) {
  const [query, setQuery] = useState("");
  const [body, setBody] = useState(ALL);
  const [gearbox, setGearbox] = useState(ALL);
  const [sort, setSort] = useState<Sort>("price-asc");

  const bodies = useMemo(() => [...new Set((cars ?? []).map((c) => c.body_type).filter(Boolean))] as string[], [cars]);
  const gearboxes = useMemo(() => [...new Set((cars ?? []).map((c) => c.transmission))], [cars]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const by: Record<Sort, (a: PublicVehicle, b: PublicVehicle) => number> = {
      "price-asc": (a, b) => Number(a.price) - Number(b.price),
      "price-desc": (a, b) => Number(b.price) - Number(a.price),
      "year-desc": (a, b) => b.model_year - a.model_year,
    };
    return (cars ?? [])
      .filter((c) => (body === ALL || c.body_type === body) && (gearbox === ALL || c.transmission === gearbox))
      .filter((c) => !q || `${c.make} ${c.model} ${c.variant ?? ""} ${c.color ?? ""} ${c.model_year}`.toLowerCase().includes(q))
      .sort(by[sort]);
  }, [cars, query, body, gearbox, sort]);

  const filtered = query !== "" || body !== ALL || gearbox !== ALL;
  const reset = () => { setQuery(""); setBody(ALL); setGearbox(ALL); };

  return (
    <section id="cars" aria-labelledby="cars-title" className="mx-auto max-w-6xl scroll-mt-16 px-5 py-16 sm:px-8 lg:py-24">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="cars-title" className="t-h1">Cars on the floor</h2>
          <p className="mt-2 max-w-xl text-muted-foreground">Real stock at real prices. Open a car for photos and details, then ask the assistant about it.</p>
        </div>
        {cars && <p className="text-sm text-muted-foreground tabular" aria-live="polite">{shown.length} of {cars.length} cars</p>}
      </div>

      <div className="mb-8 flex flex-col gap-3 border-y py-4 md:flex-row md:items-center">
        <div className="relative md:max-w-xs md:flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by make, model or colour" aria-label="Search cars" className="pl-9" />
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:flex md:flex-1 md:justify-end">
          <Select items={{ [ALL]: "Any body type", ...Object.fromEntries(bodies.map((b) => [b, b])) }} value={body} onValueChange={(v) => v && setBody(v)}>
            <SelectTrigger aria-label="Body type" className="h-10 md:w-40"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Any body type</SelectItem>
              {bodies.map((b) => <SelectItem key={b} value={b}>{b}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select items={{ [ALL]: "Any gearbox", ...Object.fromEntries(gearboxes.map((g) => [g, label(g)])) }} value={gearbox} onValueChange={(v) => v && setGearbox(v)}>
            <SelectTrigger aria-label="Transmission" className="h-10 md:w-40"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Any gearbox</SelectItem>
              {gearboxes.map((g) => <SelectItem key={g} value={g}>{label(g)}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select items={SORTS} value={sort} onValueChange={(v) => v && setSort(v as Sort)}>
            <SelectTrigger aria-label="Sort cars" className="col-span-2 h-10 sm:col-span-1 md:w-48"><SelectValue /></SelectTrigger>
            <SelectContent>
              {Object.entries(SORTS).map(([k, t]) => <SelectItem key={k} value={k}>{t}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>

      {error ? (
        <div role="alert" className="py-12 text-center">
          <p className="t-h3">We couldn&apos;t load the cars</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-muted-foreground">{error} The showroom may be waking up, so this can take a moment.</p>
          <Button variant="outline" className="mt-4" onClick={onRetry}><RotateCcw aria-hidden /> Try again</Button>
        </div>
      ) : !cars ? (
        <div className="grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3" role="status" aria-label="Loading cars">
          {Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="aspect-[4/3] rounded-md" />)}
        </div>
      ) : shown.length === 0 ? (
        <div className="py-12 text-center">
          <p className="t-h3">{cars.length ? "No cars match those filters" : "No cars listed right now"}</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-muted-foreground">{cars.length ? "Loosen a filter, or tell the assistant what you need and it will look." : "Ask the assistant to let you know when stock arrives."}</p>
          {filtered && <Button variant="outline" className="mt-4" onClick={reset}>Clear filters</Button>}
        </div>
      ) : (
        <ul className="grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3" aria-label="Cars in stock">
          {shown.map((v) => <CarCard key={v.id} v={v} onOpen={() => onOpen(v)} />)}
        </ul>
      )}
    </section>
  );
}
