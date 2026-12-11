"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { EmptyState, ErrorNote, LoadingRows, PageHeader } from "@/features/admin/admin-shell";
import { STATUS_TONE, formatDate, formatDateTime, label } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi, type TestDrive, type TestDriveStatus } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

const STATUSES: TestDriveStatus[] = ["new", "contacted", "confirmed", "completed", "cancelled"];

function NotesEditor({ request, onSave }: { request: TestDrive; onSave: (notes: string) => Promise<boolean> }) {
  const [notes, setNotes] = useState(request.admin_notes ?? "");
  const [saving, setSaving] = useState(false);
  const dirty = notes !== (request.admin_notes ?? "");
  return (
    <div className="flex items-start gap-2">
      <Textarea
        aria-label={`Notes for ${request.customer_name}`}
        value={notes}
        maxLength={2000}
        rows={1}
        className="min-h-8 text-xs"
        onChange={(e) => setNotes(e.target.value)}
      />
      {dirty && (
        <Button
          size="sm"
          disabled={saving}
          onClick={async () => {
            setSaving(true);
            await onSave(notes);
            setSaving(false);
          }}
        >
          Save
        </Button>
      )}
    </div>
  );
}

export default function TestDrivesPage() {
  const [filter, setFilter] = useState<TestDriveStatus | undefined>(undefined);
  const { data, error, loading, mutate } = useAdminData(() => adminApi.listTestDrives(filter), filter ?? "all");

  return (
    <>
      <PageHeader
        title="Test-drive requests"
        description="Requests start as New. Customers are told a team member will contact them to confirm."
      />
      <ErrorNote message={error} />
      <div className="mb-3 flex flex-wrap gap-1" role="tablist" aria-label="Filter by status">
        {[undefined, ...STATUSES].map((s) => (
          <button
            key={s ?? "all"}
            role="tab"
            aria-selected={filter === s}
            onClick={() => setFilter(s)}
            className={cn(
              "rounded-lg px-2.5 py-1 text-sm text-muted-foreground ring-1 ring-border hover:bg-card",
              filter === s && "bg-primary text-primary-foreground ring-stone-900 hover:bg-primary/90",
            )}
          >
            {s ? label(s) : "All"}
          </button>
        ))}
      </div>
      <div className="overflow-x-auto rounded-xl bg-card ring-1 ring-border">
        <table className="w-full min-w-[900px] text-left text-sm">
          <thead className="border-b border-border text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Customer</th>
              <th className="px-3 py-2 font-medium">Vehicle</th>
              <th className="px-3 py-2 font-medium">Preferred slot</th>
              <th className="px-3 py-2 font-medium">Received</th>
              <th className="px-3 py-2 font-medium">Status</th>
              <th className="px-3 py-2 font-medium w-64">Notes</th>
            </tr>
          </thead>
          <tbody>
            {loading && !data && <tr><td colSpan={6}><LoadingRows /></td></tr>}
            {data?.length === 0 && <tr><td colSpan={6}><EmptyState title="No requests here" description="New test-drive requests from the website and WhatsApp appear in this list." /></td></tr>}
            {data?.map((r) => (
              <tr key={r.id} className="border-b border-border align-top last:border-0">
                <td className="px-3 py-2">
                  <p className="font-medium">{r.customer_name}</p>
                  <a className="text-xs text-primary hover:underline" href={`tel:${r.contact_number}`}>{r.contact_number}</a>
                </td>
                <td className="px-3 py-2">
                  <p>{r.vehicle.display_name}</p>
                  {(!r.vehicle.is_active || r.vehicle.availability !== "available") && (
                    <Badge tone="amber" className="mt-1">{r.vehicle.is_active ? label(r.vehicle.availability) : "Deactivated"}</Badge>
                  )}
                </td>
                <td className="px-3 py-2 whitespace-nowrap">
                  {formatDate(r.preferred_date)}
                  <p className="text-xs text-muted-foreground">{r.preferred_time.slice(0, 5)}</p>
                </td>
                <td className="px-3 py-2 text-xs text-muted-foreground whitespace-nowrap">
                  {formatDateTime(r.created_at)}
                  <p>via {label(r.channel)}</p>
                </td>
                <td className="px-3 py-2">
                  <div className="flex items-center gap-2">
                    <Badge tone={STATUS_TONE[r.status]}>{label(r.status)}</Badge>
                    <NativeSelect
                      aria-label={`Status for ${r.customer_name}`}
                      value={r.status}
                      className="h-8 w-32"
                      onChange={(e) => mutate(() => adminApi.updateTestDrive(r.id, { status: e.target.value as TestDriveStatus }))}
                    >
                      {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
                    </NativeSelect>
                  </div>
                </td>
                <td className="px-3 py-2">
                  <NotesEditor key={`${r.id}-${r.updated_at}`} request={r} onSave={(notes) => mutate(() => adminApi.updateTestDrive(r.id, { admin_notes: notes || null }))} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
