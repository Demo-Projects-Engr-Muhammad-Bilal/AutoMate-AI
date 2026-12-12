"use client";

import { useMemo, useState } from "react";
import { CalendarCheck, Globe, MessageCircle, NotebookPen, Phone } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { EmptyState, ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { STATUS_TONE, formatDateTime, label, timeAgo } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi, type TestDrive, type TestDriveStatus } from "@/lib/admin-api";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "cn";

const STATUSES: TestDriveStatus[] = ["new", "contacted", "confirmed", "completed", "cancelled"];
const STATUS_ITEMS = Object.fromEntries(STATUSES.map((s) => [s, label(s)]));
/** Work that still needs a person comes first. */
const PRIORITY: Record<TestDriveStatus, number> = { new: 0, contacted: 1, confirmed: 2, completed: 3, cancelled: 4 };

const MONTH = new Intl.DateTimeFormat("en-GB", { month: "short" });
const WEEKDAY = new Intl.DateTimeFormat("en-GB", { weekday: "short" });

function DateBlock({ iso }: { iso: string }) {
  const d = new Date(`${iso}T00:00:00`);
  return (
    <div className="grid w-14 shrink-0 place-items-center rounded-xl bg-accent py-2 text-accent-foreground" aria-label={d.toDateString()}>
      <span className="t-micro uppercase-none font-medium">{WEEKDAY.format(d)}</span>
      <span className="font-display text-2xl leading-none font-bold">{d.getDate()}</span>
      <span className="t-micro font-medium">{MONTH.format(d)}</span>
    </div>
  );
}

function NotesEditor({ request, onSave }: { request: TestDrive; onSave: (notes: string) => Promise<boolean> }) {
  const [open, setOpen] = useState(Boolean(request.admin_notes));
  const [notes, setNotes] = useState(request.admin_notes ?? "");
  const [saving, setSaving] = useState(false);
  const dirty = notes !== (request.admin_notes ?? "");
  if (!open) {
    return (
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)}><NotebookPen aria-hidden /> Add a note</Button>
    );
  }
  return (
    <div className="flex w-full items-start gap-2">
      <Textarea
        aria-label={`Notes for ${request.customer_name}`}
        value={notes}
        maxLength={2000}
        rows={2}
        placeholder="Visible to staff only"
        className="min-h-12 rounded-xl text-sm"
        onChange={(e) => setNotes(e.target.value)}
      />
      {dirty && (
        <Button
          disabled={saving}
          onClick={async () => {
            setSaving(true);
            await onSave(notes);
            setSaving(false);
          }}
        >
          {saving ? "Saving…" : "Save note"}
        </Button>
      )}
    </div>
  );
}

function Booking({ r, onStatus, onNotes }: { r: TestDrive; onStatus: (s: TestDriveStatus) => void; onNotes: (notes: string) => Promise<boolean> }) {
  const closed = r.status === "completed" || r.status === "cancelled";
  const ChannelIcon = r.channel === "whatsapp" ? MessageCircle : Globe;
  return (
    <li className={cn("flex flex-col gap-4 p-4 sm:p-5", closed && "opacity-75")}>
      <div className="flex flex-wrap items-start gap-4 sm:flex-nowrap">
        <DateBlock iso={r.preferred_date} />
        <div className="grid min-w-0 flex-1 gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] md:gap-6">
          <div className="min-w-0">
            <p className="t-h3 truncate">{r.customer_name}</p>
            <a className="mt-0.5 inline-flex items-center gap-1.5 text-sm text-primary hover:underline" href={`tel:${r.contact_number}`}>
              <Phone className="size-3.5" aria-hidden /> {r.contact_number}
            </a>
            <p className="t-small mt-1 flex items-center gap-1.5 text-muted-foreground">
              <ChannelIcon className="size-3.5" aria-label={label(r.channel)} role="img" /> {label(r.channel)} · {timeAgo(r.created_at)}
              <span className="sr-only"> ({formatDateTime(r.created_at)})</span>
            </p>
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium">{r.vehicle.display_name}</p>
            <p className="mt-0.5 text-sm text-muted-foreground tabular">Preferred time {r.preferred_time.slice(0, 5)}</p>
            {(!r.vehicle.is_active || r.vehicle.availability !== "available") && (
              <Badge tone="amber" dot className="mt-1.5">{r.vehicle.is_active ? `Vehicle ${r.vehicle.availability}` : "Vehicle deactivated"}</Badge>
            )}
          </div>
        </div>
        <div className="flex w-full shrink-0 items-center gap-2 sm:w-auto sm:flex-col sm:items-end">
          <Badge tone={STATUS_TONE[r.status]} dot>{label(r.status)}</Badge>
          <Select items={STATUS_ITEMS} value={r.status} onValueChange={(v) => v && v !== r.status && onStatus(v as TestDriveStatus)}>
            <SelectTrigger aria-label={`Status for ${r.customer_name}`} className="h-9 w-40"><SelectValue /></SelectTrigger>
            <SelectContent>
              {STATUSES.map((s) => <SelectItem key={s} value={s}>{label(s)}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>
      <div className="sm:pl-[4.5rem]">
        <NotesEditor key={`${r.id}-${r.updated_at}`} request={r} onSave={onNotes} />
      </div>
    </li>
  );
}

export default function TestDrivesPage() {
  const [filter, setFilter] = useState<TestDriveStatus | "all">("all");
  const { data, error, loading, mutate } = useAdminData(() => adminApi.listTestDrives(undefined));

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: data?.length ?? 0 };
    for (const s of STATUSES) c[s] = data?.filter((r) => r.status === s).length ?? 0;
    return c;
  }, [data]);

  const rows = useMemo(
    () =>
      (data ?? [])
        .filter((r) => filter === "all" || r.status === filter)
        .sort((a, b) => PRIORITY[a.status] - PRIORITY[b.status] || a.preferred_date.localeCompare(b.preferred_date) || a.preferred_time.localeCompare(b.preferred_time)),
    [data, filter],
  );

  return (
    <>
      <PageHeader
        title="Test drives"
        description="Requests start as New. Customers are told a team member will contact them to confirm, so a booking is only confirmed once you set it."
      />
      <ErrorNote message={error} />

      <div className="scroll-x -mx-1 mb-5 flex gap-1 overflow-x-auto px-1" role="tablist" aria-label="Filter by status">
        {(["all", ...STATUSES] as const).map((s) => (
          <button
            key={s}
            role="tab"
            aria-selected={filter === s}
            onClick={() => setFilter(s)}
            className={cn(
              "inline-flex shrink-0 items-center gap-2 rounded-full px-3.5 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              filter === s && "bg-foreground text-background hover:bg-foreground hover:text-background",
            )}
          >
            {s === "all" ? "All" : label(s)}
            <span className={cn("tabular t-micro rounded-full px-1.5", filter === s ? "bg-background/20" : "bg-muted")}>{counts[s]}</span>
          </button>
        ))}
      </div>

      <div className="surface overflow-hidden">
        {loading && !data ? (
          <div className="space-y-3 p-4" role="status" aria-label="Loading requests">
            {[0, 1, 2].map((i) => <Skeleton key={i} className="h-24 rounded-xl" />)}
          </div>
        ) : rows.length === 0 ? (
          <EmptyState
            icon={CalendarCheck}
            title={filter === "all" ? "No test-drive requests yet" : `No ${label(filter).toLowerCase()} requests`}
            description="New requests from the website and WhatsApp appear here as soon as a customer books through the assistant."
          />
        ) : (
          <ul className="divide-y divide-border/70" aria-label="Test-drive requests">
            {rows.map((r) => (
              <Booking
                key={r.id}
                r={r}
                onStatus={(status) => void mutate(() => adminApi.updateTestDrive(r.id, { status }))}
                onNotes={(notes) => mutate(() => adminApi.updateTestDrive(r.id, { admin_notes: notes || null }))}
              />
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
