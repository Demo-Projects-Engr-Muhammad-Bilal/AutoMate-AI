"use client";

import { useState, type FormEvent } from "react";
import { Plus, Search } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { EmptyState, ErrorNote, LoadingRows, PageHeader } from "@/features/admin/admin-shell";
import { useAuth } from "@/features/admin/auth-context";
import { STATUS_TONE, formatPrice, label } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { VehicleForm } from "@/features/admin/vehicle-form";
import { adminApi, type Availability, type Vehicle } from "@/lib/admin-api";

export default function VehiclesPage() {
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<Vehicle | "new" | null>(null);
  const { can } = useAuth();
  const canEdit = can("admin"); // agents can look, the backend refuses their edits
  const { data, error, loading, mutate } = useAdminData(() => adminApi.listVehicles(search), search);

  function onSearch(event: FormEvent) {
    event.preventDefault();
    setSearch(query.trim());
  }

  return (
    <>
      <PageHeader
        title="Vehicles"
        description="The assistant only quotes prices and availability from this list."
        actions={
          canEdit && (
            <Button onClick={() => setEditing("new")}>
              <Plus aria-hidden /> Add vehicle
            </Button>
          )
        }
      />
      <ErrorNote message={error} />
      {editing && (
        <div className="mb-5">
          <VehicleForm
            key={editing === "new" ? "new" : editing.id}
            initial={editing === "new" ? undefined : editing}
            onCancel={() => setEditing(null)}
            onSubmit={(input) =>
              mutate(() => (editing === "new" ? adminApi.createVehicle(input) : adminApi.updateVehicle(editing.id, input)))
            }
          />
        </div>
      )}
      <form onSubmit={onSearch} className="mb-3 flex max-w-md gap-2">
        <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search make, model, colour…" aria-label="Search vehicles" />
        <Button type="submit" variant="outline" className="h-9">
          <Search aria-hidden /> Search
        </Button>
      </form>
      <div className="overflow-x-auto rounded-xl bg-card ring-1 ring-border">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="border-b border-border text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Vehicle</th>
              <th className="px-3 py-2 font-medium">Price</th>
              <th className="px-3 py-2 font-medium">Details</th>
              <th className="px-3 py-2 font-medium">Availability</th>
              <th className="px-3 py-2 font-medium">Listing</th>
              <th className="px-3 py-2 font-medium"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {loading && !data && (
              <tr><td colSpan={6}><LoadingRows /></td></tr>
            )}
            {data?.length === 0 && (
              <tr><td colSpan={6}><EmptyState title="No vehicles found" description="Add the showroom's real inventory so the assistant can answer about it." /></td></tr>
            )}
            {data?.map((v) => (
              <tr key={v.id} className={`border-b border-border last:border-0 ${v.is_active ? "" : "opacity-60"}`}>
                <td className="px-3 py-2">
                  <p className="font-medium">{v.model_year} {v.make} {v.model}</p>
                  <p className="text-xs text-muted-foreground">{[v.variant, v.color, v.body_type].filter(Boolean).join(" · ")}</p>
                </td>
                <td className="px-3 py-2 whitespace-nowrap">{formatPrice(v.price, v.currency)}</td>
                <td className="px-3 py-2 text-xs text-muted-foreground">
                  {label(v.condition)} · {label(v.transmission)} · {label(v.fuel_type)} · {v.mileage_km.toLocaleString()} km
                </td>
                <td className="px-3 py-2">
                  <NativeSelect
                    disabled={!canEdit}
                    aria-label={`Availability of ${v.make} ${v.model}`}
                    value={v.availability}
                    className="h-8 w-32"
                    onChange={(e) => mutate(() => adminApi.updateVehicle(v.id, { availability: e.target.value as Availability }))}
                  >
                    <option value="available">Available</option>
                    <option value="reserved">Reserved</option>
                    <option value="sold">Sold</option>
                  </NativeSelect>
                </td>
                <td className="px-3 py-2">
                  {v.is_active ? <Badge tone={STATUS_TONE[v.availability]}>Active</Badge> : <Badge>Deactivated</Badge>}
                </td>
                <td className="px-3 py-2 text-right whitespace-nowrap">
                  {canEdit && <Button variant="ghost" size="sm" onClick={() => setEditing(v)}>Edit</Button>}
                  {!canEdit ? null : v.is_active ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        if (confirm(`Deactivate ${v.make} ${v.model}? The assistant will stop offering it.`)) {
                          void mutate(() => adminApi.deactivateVehicle(v.id));
                        }
                      }}
                    >
                      Deactivate
                    </Button>
                  ) : (
                    <Button variant="ghost" size="sm" onClick={() => mutate(() => adminApi.updateVehicle(v.id, { is_active: true }))}>
                      Reactivate
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
