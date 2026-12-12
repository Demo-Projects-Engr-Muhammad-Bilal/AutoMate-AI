"use client";

import { useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Fuel, Gauge, MessageCircle, RotateCcw, Search, Settings2 } from "lucide-react";

import { VehicleImage } from "@/components/vehicle-image";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { STATUS_TONE, formatPrice, label } from "@/features/admin/format";
import { errorMessage } from "@/lib/admin-api";
import { listPublicVehicles, type PublicVehicle } from "@/lib/api";
import { cn } from "cn";

type Sort = "price-asc" | "price-desc" | "year-desc";
const SORTS: Record<Sort, string> = { "price-asc": "Price: low to high", "price-desc": "Price: high to low", "year-desc": "Newest model" };
const ALL = "all";

const titleOf = (v: PublicVehicle) => `${v.model_year} ${v.make} ${v.model}`;

function CarCard({ v, onOpen }: { v: PublicVehicle; onOpen: () => void }) {
  return (
    <li>
      <button
        type="button"
        onClick={onOpen}
        className="surface surface-raised group block w-full overflow-hidden text-left transition-transform focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none motion-safe:hover:-translate-y-0.5"
        aria-label={`View details for ${titleOf(v)}`}
      >
        <div className="relative overflow-hidden">
          <VehicleImage src={v.images[0]} alt={titleOf(v)} className="aspect-[4/3] w-full transition-transform duration-500 motion-safe:group-hover:scale-[1.03]" />
          <Badge tone={STATUS_TONE[v.availability]} dot className="absolute top-3 left-3 bg-card/90 backdrop-blur">{label(v.availability)}</Badge>
        </div>
        <div className="space-y-3 p-4">
          <div>
            <h3 className="t-h3">{titleOf(v)}</h3>
            <p className="t-small text-muted-foreground">{[v.variant, v.color, v.body_type].filter(Boolean).join(" · ")}</p>
          </div>
          <p className="font-display text-2xl font-bold tabular">{formatPrice(v.price, v.currency)}</p>
          <ul className="t-small flex flex-wrap gap-x-4 gap-y-1 text-muted-foreground">
            <li className="inline-flex items-center gap-1.5"><Gauge className="size-3.5" aria-hidden />{v.mileage_km.toLocaleString()} km</li>
            <li className="inline-flex items-center gap-1.5"><Settings2 className="size-3.5" aria-hidden />{label(v.transmission)}</li>
            <li className="inline-flex items-center gap-1.5"><Fuel className="size-3.5" aria-hidden />{label(v.fuel_type)}</li>
          </ul>
        </div>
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
      <div className="relative overflow-hidden rounded-2xl bg-muted">
        <VehicleImage src={v.images[i]} alt={`${titleOf(v)}, photo ${i + 1} of ${Math.max(count, 1)}`} className="aspect-[4/3] w-full sm:aspect-[16/10]" />
        {count > 1 && (
          <>
            <Button variant="secondary" size="icon" className="absolute top-1/2 left-3 -translate-y-1/2 rounded-full shadow-raised" aria-label="Previous photo" onClick={() => go(-1)}><ChevronLeft aria-hidden /></Button>
            <Button variant="secondary" size="icon" className="absolute top-1/2 right-3 -translate-y-1/2 rounded-full shadow-raised" aria-label="Next photo" onClick={() => go(1)}><ChevronRight aria-hidden /></Button>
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
                className={cn("block overflow-hidden rounded-xl ring-2 ring-transparent transition focus-visible:ring-ring focus-visible:outline-none", n === i ? "ring-primary" : "opacity-70 hover:opacity-100")}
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

function Details({ v, onAsk }: { v: PublicVehicle; onAsk: () => void }) {
  const facts: [string, string][] = [
    ["Mileage", `${v.mileage_km.toLocaleString()} km`],
    ["Transmission", label(v.transmission)],
    ["Fuel", label(v.fuel_type)],
    ["Condition", label(v.condition)],
    ...(v.body_type ? ([["Body", v.body_type]] as [string, string][]) : []),
    ...(v.color ? ([["Colour", v.color]] as [string, string][]) : []),
    ...Object.entries(v.specifications).map(([k, val]) => [k, String(val)] as [string, string]),
  ];
  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
      <Gallery v={v} />
      <div className="flex flex-col gap-5">
        <div className="flex items-center gap-3">
          <p className="font-display text-3xl font-bold tabular">{formatPrice(v.price, v.currency)}</p>
          <Badge tone={STATUS_TONE[v.availability]} dot>{label(v.availability)}</Badge>
        </div>
        {v.description && <p className="text-[0.9375rem] text-muted-foreground">{v.description}</p>}
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 border-t pt-4">
          {facts.map(([k, val]) => (
            <div key={k} className={val.length > 28 ? "col-span-2" : undefined}>
              <dt className="t-small text-muted-foreground">{k}</dt>
              <dd className="text-sm font-medium">{val}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-auto flex flex-col gap-2 sm:flex-row">
          <Button size="lg" className="flex-1" onClick={onAsk}><MessageCircle aria-hidden /> Ask about this car</Button>
        </div>
        <p className="t-small text-muted-foreground">Prices and availability are live from the showroom. Test drives are confirmed by our team.</p>
      </div>
    </div>
  );
}

export function VehicleCatalogue({ onAsk }: { onAsk: (question: string) => void }) {
  const [cars, setCars] = useState<PublicVehicle[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tries, setTries] = useState(0);
  const [query, setQuery] = useState("");
  const [body, setBody] = useState(ALL);
  const [gearbox, setGearbox] = useState(ALL);
  const [sort, setSort] = useState<Sort>("price-asc");
  const [open, setOpen] = useState<PublicVehicle | null>(null);

  useEffect(() => {
    let alive = true;
    listPublicVehicles()
      .then((list) => alive && setCars(list))
      .catch((e) => alive && setError(errorMessage(e)));
    return () => { alive = false; };
  }, [tries]);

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
    <section id="cars" aria-labelledby="cars-title" className="mx-auto max-w-7xl scroll-mt-20 px-5 py-16 sm:px-8 lg:py-24">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="t-micro font-semibold tracking-[0.18em] text-primary uppercase">In the showroom</p>
          <h2 id="cars-title" className="t-h1 mt-2">Cars on the floor today</h2>
          <p className="mt-2 max-w-xl text-muted-foreground">Real stock with real prices. Tap a car for photos and details, then ask the assistant anything about it.</p>
        </div>
        {cars && <p className="text-sm text-muted-foreground tabular" aria-live="polite">{shown.length} of {cars.length} cars</p>}
      </div>

      <div className="mb-6 flex flex-col gap-3 md:flex-row md:items-center">
        <div className="relative md:max-w-xs md:flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search Toyota, Civic, white…" aria-label="Search cars" className="pl-9" />
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:flex md:flex-1 md:justify-end">
          <Select items={{ [ALL]: "Any body", ...Object.fromEntries(bodies.map((b) => [b, b])) }} value={body} onValueChange={(v) => v && setBody(v)}>
            <SelectTrigger aria-label="Body type" className="h-10 md:w-36"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Any body</SelectItem>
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
        <div role="alert" className="surface flex flex-col items-center gap-3 p-10 text-center">
          <p className="t-h3">We couldn&apos;t load the cars</p>
          <p className="max-w-sm text-sm text-muted-foreground">{error} The showroom may be waking up, so this can take a moment.</p>
          <Button variant="outline" onClick={() => { setError(null); setTries((n) => n + 1); }}><RotateCcw aria-hidden /> Try again</Button>
        </div>
      ) : !cars ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" role="status" aria-label="Loading cars">
          {Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-80 rounded-2xl" />)}
        </div>
      ) : shown.length === 0 ? (
        <div className="surface flex flex-col items-center gap-3 p-10 text-center">
          <p className="t-h3">{cars.length ? "No cars match those filters" : "No cars listed right now"}</p>
          <p className="max-w-sm text-sm text-muted-foreground">{cars.length ? "Loosen a filter, or tell the assistant what you need and it will look." : "Ask the assistant to let you know when stock arrives."}</p>
          {filtered && <Button variant="outline" onClick={reset}>Clear filters</Button>}
        </div>
      ) : (
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-label="Cars in stock">
          {shown.map((v) => <CarCard key={v.id} v={v} onOpen={() => setOpen(v)} />)}
        </ul>
      )}

      <Dialog open={open !== null} onOpenChange={(o) => !o && setOpen(null)}>
        <DialogContent className="max-h-[92dvh] overflow-y-auto sm:max-w-4xl">
          {open && (
            <>
              <DialogHeader>
                <DialogTitle className="t-h2 !font-display">{titleOf(open)}</DialogTitle>
                <DialogDescription>{[open.variant, open.color].filter(Boolean).join(" · ") || "Showroom vehicle"}</DialogDescription>
              </DialogHeader>
              <Details
                v={open}
                onAsk={() => {
                  onAsk(`Tell me more about the ${titleOf(open)}`);
                  setOpen(null);
                }}
              />
            </>
          )}
        </DialogContent>
      </Dialog>
    </section>
  );
}
