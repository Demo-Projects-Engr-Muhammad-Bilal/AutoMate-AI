"use client";

import { useMemo, useState } from "react";
import { CarFront, ChevronLeft, ChevronRight, MoreHorizontal, Pencil, Plus, Search } from "lucide-react";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { VehicleImage } from "@/components/vehicle-image";
import { EmptyState, ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { useAuth } from "@/features/admin/auth-context";
import { STATUS_TONE, formatPrice, label } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { VehicleForm } from "@/features/admin/vehicle-form";
import { adminApi, type Availability, type Vehicle } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

type Filter = "all" | Availability | "inactive";
type Sort = "newest" | "price-asc" | "price-desc" | "year-desc";
const PAGE_SIZE = 12;

const AVAILABILITY_ITEMS = { available: "Available", reserved: "Reserved", sold: "Sold" };
const SORT_ITEMS: Record<Sort, string> = {
  newest: "Newest first",
  "price-asc": "Price: low to high",
  "price-desc": "Price: high to low",
  "year-desc": "Model year",
};

function matches(v: Vehicle, filter: Filter): boolean {
  if (filter === "all") return v.is_active;
  if (filter === "inactive") return !v.is_active;
  return v.is_active && v.availability === filter;
}

function VehicleRow({ v, canEdit, onEdit, onDeactivate, onChange }: {
  v: Vehicle; canEdit: boolean; onEdit: () => void; onDeactivate: () => void; onChange: (patch: { availability?: Availability; is_active?: boolean }) => void;
}) {
  const title = `${v.model_year} ${v.make} ${v.model}`;
  const detail = [v.variant, v.color, v.body_type].filter(Boolean).join(", ");
  return (
    <tr className={cn("border-b align-middle last:border-b-0", !v.is_active && "text-muted-foreground")}>
      <td className="w-24 py-3 pr-4 pl-3">
        <VehicleImage src={v.images[0]} alt="" className="aspect-[4/3] w-20 rounded-sm" />
      </td>
      <td className="min-w-0 py-3 pr-4">
        <p className="font-medium">{title}</p>
        <p className="t-small text-muted-foreground">{detail || "No details added"}{v.images.length > 1 ? `, ${v.images.length} photos` : ""}</p>
        <p className="t-small mt-0.5 text-muted-foreground tabular md:hidden">{formatPrice(v.price, v.currency)}</p>
      </td>
      <td className="hidden py-3 pr-4 font-medium whitespace-nowrap tabular md:table-cell">{formatPrice(v.price, v.currency)}</td>
      <td className="hidden py-3 pr-4 text-sm whitespace-nowrap text-muted-foreground tabular lg:table-cell">
        {v.mileage_km.toLocaleString()} km, {label(v.transmission)}, {label(v.fuel_type)}
      </td>
      <td className="py-3 pr-3 sm:pr-4">
        {!v.is_active ? (
          <Badge>Deactivated</Badge>
        ) : canEdit ? (
          <Select
            items={AVAILABILITY_ITEMS}
            value={v.availability}
            onValueChange={(next) => next && next !== v.availability && onChange({ availability: next as Availability })}
          >
            <SelectTrigger aria-label={`Availability of ${v.make} ${v.model}`} className="h-9 w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {Object.entries(AVAILABILITY_ITEMS).map(([value, text]) => <SelectItem key={value} value={value}>{text}</SelectItem>)}
            </SelectContent>
          </Select>
        ) : (
          <Badge tone={STATUS_TONE[v.availability]}>{label(v.availability)}</Badge>
        )}
      </td>
      {canEdit && (
        <td className="w-24 py-3 pr-3 text-right whitespace-nowrap">
          <Button variant="ghost" size="icon" aria-label={`Edit ${v.make} ${v.model}`} onClick={onEdit}><Pencil aria-hidden /></Button>
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button variant="ghost" size="icon" aria-label={`More actions for ${v.make} ${v.model}`} />}>
              <MoreHorizontal aria-hidden />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              {v.is_active ? (
                <DropdownMenuItem variant="destructive" onClick={onDeactivate}>Deactivate listing</DropdownMenuItem>
              ) : (
                <DropdownMenuItem onClick={() => onChange({ is_active: true })}>Reactivate listing</DropdownMenuItem>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </td>
      )}
    </tr>
  );
}

export default function VehiclesPage() {
  const { can } = useAuth();
  const canEdit = can("admin"); // agents can look; the backend refuses their edits
  const { data, error, loading, mutate } = useAdminData(() => adminApi.listVehicles(""));
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [sort, setSort] = useState<Sort>("newest");
  const [page, setPage] = useState(0);
  const [editing, setEditing] = useState<Vehicle | "new" | null>(null);
  const [deactivating, setDeactivating] = useState<Vehicle | null>(null);

  const counts = useMemo(() => {
    const c: Record<Filter, number> = { all: 0, available: 0, reserved: 0, sold: 0, inactive: 0 };
    for (const v of data ?? []) {
      if (!v.is_active) c.inactive++;
      else {
        c.all++;
        c[v.availability]++;
      }
    }
    return c;
  }, [data]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = (data ?? []).filter((v) => matches(v, filter) && (!q || `${v.make} ${v.model} ${v.variant ?? ""} ${v.color ?? ""} ${v.body_type ?? ""} ${v.model_year}`.toLowerCase().includes(q)));
    const by: Record<Sort, (a: Vehicle, b: Vehicle) => number> = {
      newest: (a, b) => b.created_at.localeCompare(a.created_at),
      "price-asc": (a, b) => Number(a.price) - Number(b.price),
      "price-desc": (a, b) => Number(b.price) - Number(a.price),
      "year-desc": (a, b) => b.model_year - a.model_year,
    };
    return list.sort(by[sort]);
  }, [data, query, filter, sort]);

  const pages = Math.max(1, Math.ceil(visible.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  const shown = visible.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);

  const FILTERS: { id: Filter; text: string }[] = [
    { id: "all", text: "All listings" },
    { id: "available", text: "Available" },
    { id: "reserved", text: "Reserved" },
    { id: "sold", text: "Sold" },
    { id: "inactive", text: "Deactivated" },
  ];

  return (
    <>
      <PageHeader
        title="Vehicles"
        description="The assistant only quotes prices and availability from this list."
        actions={canEdit && <Button onClick={() => setEditing("new")}><Plus aria-hidden /> Add vehicle</Button>}
      />
      <ErrorNote message={error} />

      <div className="mb-5 flex flex-col gap-3 border-b pb-4 lg:flex-row lg:items-center lg:pb-0">
        <div role="tablist" aria-label="Filter by status" className="scroll-x flex gap-5 overflow-x-auto">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              role="tab"
              aria-selected={filter === f.id}
              onClick={() => { setFilter(f.id); setPage(0); }}
              className={cn(
                "inline-flex shrink-0 items-center gap-1.5 border-b-2 border-transparent py-2 text-sm text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                filter === f.id && "border-foreground font-medium text-foreground",
              )}
            >
              {f.text}
              <span className="tabular t-small text-muted-foreground">{counts[f.id]}</span>
            </button>
          ))}
        </div>
        <div className="flex flex-1 items-center gap-2 lg:justify-end">
          <div className="relative min-w-0 flex-1 lg:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input value={query} onChange={(e) => { setQuery(e.target.value); setPage(0); }} placeholder="Search make, model or colour" aria-label="Search vehicles" className="pl-9" />
          </div>
          <Select items={SORT_ITEMS} value={sort} onValueChange={(v) => v && setSort(v as Sort)}>
            <SelectTrigger aria-label="Sort vehicles" className="h-10 w-48 shrink-0"><SelectValue /></SelectTrigger>
            <SelectContent>
              {Object.entries(SORT_ITEMS).map(([value, text]) => <SelectItem key={value} value={value}>{text}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>

      {loading && !data ? (
        <div className="space-y-2" role="status" aria-label="Loading vehicles">
          {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-16 rounded-md" />)}
        </div>
      ) : shown.length === 0 ? (
        <EmptyState
          icon={CarFront}
          title={data?.length ? "No vehicles match" : "No vehicles yet"}
          description={data?.length ? "Try another status or clear the search." : "Add the showroom's real inventory so the assistant and the website can show it."}
          action={canEdit && !data?.length ? <Button onClick={() => setEditing("new")}><Plus aria-hidden /> Add the first vehicle</Button> : undefined}
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Vehicles</caption>
            <thead className="border-b bg-muted/50 text-muted-foreground">
              <tr>
                <th scope="col" className="py-2.5 pl-3 font-medium"><span className="sr-only">Photo</span></th>
                <th scope="col" className="py-2.5 pr-4 font-medium">Vehicle</th>
                <th scope="col" className="hidden py-2.5 pr-4 font-medium md:table-cell">Price</th>
                <th scope="col" className="hidden py-2.5 pr-4 font-medium lg:table-cell">Details</th>
                <th scope="col" className="py-2.5 pr-4 font-medium">Status</th>
                {canEdit && <th scope="col" className="py-2.5 pr-3 text-right font-medium"><span className="sr-only">Actions</span></th>}
              </tr>
            </thead>
            <tbody>
              {shown.map((v) => (
                <VehicleRow
                  key={v.id}
                  v={v}
                  canEdit={canEdit}
                  onEdit={() => setEditing(v)}
                  onDeactivate={() => setDeactivating(v)}
                  onChange={(patch) => void mutate(() => adminApi.updateVehicle(v.id, patch))}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {visible.length > PAGE_SIZE && (
        <nav aria-label="Pagination" className="mt-6 flex items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground tabular">
            Showing {current * PAGE_SIZE + 1}–{Math.min((current + 1) * PAGE_SIZE, visible.length)} of {visible.length}
          </p>
          <div className="flex gap-2">
            <Button variant="outline" disabled={current === 0} onClick={() => setPage(current - 1)}><ChevronLeft aria-hidden /> Previous</Button>
            <Button variant="outline" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>Next <ChevronRight aria-hidden /></Button>
          </div>
        </nav>
      )}

      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="flex w-full flex-col gap-0 p-0 sm:max-w-xl">
          <SheetHeader className="px-5 pt-6 pb-4 sm:px-6">
            <SheetTitle className="t-h2 !font-display">{editing === "new" ? "Add a vehicle" : editing ? `Edit ${editing.make} ${editing.model}` : ""}</SheetTitle>
            <SheetDescription>Customers and the assistant see these details exactly as entered.</SheetDescription>
          </SheetHeader>
          {editing && (
            <VehicleForm
              key={editing === "new" ? "new" : editing.id}
              initial={editing === "new" ? undefined : editing}
              onCancel={() => setEditing(null)}
              onSubmit={(input) => mutate(() => (editing === "new" ? adminApi.createVehicle(input) : adminApi.updateVehicle(editing.id, input)))}
            />
          )}
        </SheetContent>
      </Sheet>

      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title={deactivating ? `Deactivate ${deactivating.make} ${deactivating.model}?` : ""}
        description="The assistant and the website will stop offering this vehicle. You can reactivate it later; nothing is deleted."
        confirmLabel="Deactivate"
        destructive
        onConfirm={async () => { if (deactivating) await mutate(() => adminApi.deactivateVehicle(deactivating.id)); }}
      />
    </>
  );
}
