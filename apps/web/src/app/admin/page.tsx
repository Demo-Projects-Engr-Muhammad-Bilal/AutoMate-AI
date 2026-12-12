"use client";

import Link from "next/link";
import { ArrowUpRight, CalendarCheck, CheckCircle2, FileText, Globe, Inbox, MessageCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { CONVERSATION_STATUS_LABEL, STATUS_TONE, customerName, timeAgo } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi, type ConversationSummary, type DailyConversations } from "@/lib/admin-api";
import { cn } from "cn";

function AttentionCard({ icon: Icon, label, value, href, cta, clear }: {
  icon: typeof Inbox; label: string; value: number; href: string; cta: string; clear: string;
}) {
  const open = value > 0;
  return (
    <Link
      href={href}
      className={cn(
        "surface surface-raised group relative flex flex-col gap-4 p-5 outline-none focus-visible:ring-2 focus-visible:ring-ring",
        open && "ring-1 ring-brass/70",
      )}
    >
      <div className="flex items-center justify-between">
        <span className={cn("grid size-10 place-items-center rounded-xl", open ? "bg-brass/30 text-brass-foreground dark:bg-brass/20 dark:text-brass" : "bg-muted text-muted-foreground")}>
          <Icon className="size-5" aria-hidden />
        </span>
        <ArrowUpRight className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden />
      </div>
      <div>
        <p className="t-figure">{value}</p>
        <p className="mt-2 text-sm font-medium">{label}</p>
        <p className="mt-0.5 text-sm text-muted-foreground">{open ? cta : clear}</p>
      </div>
    </Link>
  );
}

const DAY = new Intl.DateTimeFormat("en-GB", { weekday: "short" });

function ActivityChart({ days }: { days: DailyConversations[] }) {
  const max = Math.max(1, ...days.map((d) => d.website + d.whatsapp));
  const total = days.reduce((n, d) => n + d.website + d.whatsapp, 0);
  return (
    <div>
      <div
        role="img"
        aria-label={`Conversations started each day this week: ${days.map((d) => `${DAY.format(new Date(d.date))} ${d.website + d.whatsapp}`).join(", ")}`}
        className="flex h-44 items-end gap-2 sm:gap-3"
      >
        {days.map((d) => {
          const sum = d.website + d.whatsapp;
          return (
            <div key={d.date} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-2">
              <span className="tabular text-xs text-muted-foreground">{sum || ""}</span>
              <div className="flex w-full max-w-12 flex-col-reverse overflow-hidden rounded-lg bg-muted" style={{ height: `${Math.max(sum / max, 0.03) * 100}%` }}>
                {d.website > 0 && <div className="bg-primary" style={{ flexGrow: d.website }} />}
                {d.whatsapp > 0 && <div className="bg-brass" style={{ flexGrow: d.whatsapp }} />}
              </div>
              <span className="text-xs font-medium text-muted-foreground">{DAY.format(new Date(d.date))}</span>
            </div>
          );
        })}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted-foreground">
        <span className="inline-flex items-center gap-2"><span className="size-2.5 rounded-sm bg-primary" aria-hidden />Website</span>
        <span className="inline-flex items-center gap-2"><span className="size-2.5 rounded-sm bg-brass" aria-hidden />WhatsApp</span>
        <span className="ml-auto tabular">{total} in 7 days</span>
      </div>
    </div>
  );
}

function StockCard({ v }: { v: Record<string, number> }) {
  const parts = [
    { key: "available", label: "Available", n: v.available ?? 0, cls: "bg-success" },
    { key: "reserved", label: "Reserved", n: v.reserved ?? 0, cls: "bg-brass" },
    { key: "sold", label: "Sold, still listed", n: v.sold ?? 0, cls: "bg-muted-foreground/50" },
  ];
  const total = parts.reduce((n, p) => n + p.n, 0);
  return (
    <div>
      <p className="t-figure">{v.active ?? 0}</p>
      <p className="mt-2 text-sm text-muted-foreground">active listings</p>
      <div className="mt-5 flex h-2.5 overflow-hidden rounded-full bg-muted" role="img" aria-label={parts.map((p) => `${p.label} ${p.n}`).join(", ")}>
        {total > 0 && parts.map((p) => <div key={p.key} className={p.cls} style={{ flexGrow: p.n }} />)}
      </div>
      <ul className="mt-4 space-y-2 text-sm">
        {parts.map((p) => (
          <li key={p.key} className="flex items-center gap-2">
            <span className={cn("size-2.5 rounded-sm", p.cls)} aria-hidden />
            <span className="flex-1">{p.label}</span>
            <span className="tabular font-medium">{p.n}</span>
          </li>
        ))}
        <li className="flex items-center gap-2 text-muted-foreground">
          <span className="size-2.5 rounded-sm border border-dashed border-muted-foreground/60" aria-hidden />
          <span className="flex-1">Deactivated</span>
          <span className="tabular">{v.inactive ?? 0}</span>
        </li>
      </ul>
    </div>
  );
}

function RecentConversations({ items }: { items: ConversationSummary[] | null }) {
  if (!items) return <div className="space-y-2 p-1"><Skeleton className="h-14 rounded-xl" /><Skeleton className="h-14 rounded-xl" /><Skeleton className="h-14 rounded-xl" /></div>;
  if (items.length === 0) return <EmptyState icon={Inbox} title="No conversations yet" description="Customers who chat on the website or WhatsApp appear here." />;
  return (
    <ul className="-mx-2 divide-y divide-border/60">
      {items.slice(0, 5).map((c) => (
        <li key={c.id}>
          <Link href="/admin/conversations" className="flex items-center gap-3 rounded-xl px-2 py-3 outline-none transition-colors hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground">
              {c.channel === "whatsapp" ? <MessageCircle className="size-4" aria-label="WhatsApp" /> : <Globe className="size-4" aria-label="Website" />}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{customerName(c.channel, c.customer_ref)}</span>
              <span className="block truncate text-sm text-muted-foreground">{c.last_message ?? "No messages yet"}</span>
            </span>
            <span className="flex shrink-0 flex-col items-end gap-1">
              <Badge tone={STATUS_TONE[c.status] ?? "neutral"} dot>{CONVERSATION_STATUS_LABEL[c.status] ?? c.status}</Badge>
              <span className="t-micro text-muted-foreground">{timeAgo(c.updated_at)}</span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Panel({ title, action, children, className }: { title: string; action?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn("surface p-5 sm:p-6", className)}>
      <div className="mb-5 flex items-center justify-between gap-3">
        <h2 className="t-h2">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export default function AdminOverviewPage() {
  const { data, error, loading } = useAdminData(adminApi.overview);
  const recent = useAdminData(() => adminApi.listConversations({}));
  const v = data?.vehicles ?? {};
  const t = data?.test_drives ?? {};
  const c = data?.conversations ?? {};
  const d = data?.documents ?? {};
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  return (
    <>
      <PageHeader
        title={greeting}
        description="What needs a person today, and how the showroom is doing this week."
        actions={
          <Link href="/admin/conversations" className={buttonVariants({ size: "lg" })}>
            <Inbox aria-hidden /> Open inbox
          </Link>
        }
      />
      <ErrorNote message={error} />
      {loading && !data ? (
        <div className="grid gap-4 md:grid-cols-3" role="status" aria-label="Loading overview">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-44 rounded-2xl" />)}
        </div>
      ) : (
        <div className="space-y-6">
          <section aria-label="Needs attention" className="grid gap-4 md:grid-cols-3">
            <AttentionCard icon={Inbox} label="Customers waiting for a person" value={c.handover ?? 0} href="/admin/conversations" cta="Open the inbox and claim one" clear="Nobody is waiting" />
            <AttentionCard icon={CalendarCheck} label="New test-drive requests" value={t.new ?? 0} href="/admin/test-drives" cta="Contact the customers to confirm" clear="No new requests" />
            <AttentionCard icon={FileText} label="Documents that failed" value={d.failed ?? 0} href="/admin/documents" cta="Check why and upload again" clear="Every document is readable" />
          </section>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <Panel title="Conversations this week" action={<span className="text-sm text-muted-foreground">{c.total ?? 0} all time</span>}>
              {data?.daily && data.daily.length > 0 ? <ActivityChart days={data.daily} /> : <EmptyState icon={Inbox} title="No activity yet" />}
            </Panel>
            <Panel title="Stock" action={<Link href="/admin/vehicles" className="text-sm font-medium text-primary hover:underline">Manage</Link>}>
              <StockCard v={v} />
            </Panel>
          </div>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <Panel title="Latest conversations" action={<Link href="/admin/conversations" className="text-sm font-medium text-primary hover:underline">See all</Link>}>
              <RecentConversations items={recent.data} />
            </Panel>
            <Panel className="self-start" title="Knowledge base" action={<Link href="/admin/documents" className="text-sm font-medium text-primary hover:underline">Manage</Link>}>
              <p className="t-figure">{d.ready ?? 0}</p>
              <p className="mt-2 text-sm text-muted-foreground">documents the assistant can answer from</p>
              <div className="mt-5 flex flex-wrap gap-2">
                {(d.processing ?? 0) > 0 && <Badge tone="blue" dot>{d.processing} processing</Badge>}
                {(d.failed ?? 0) > 0 && <Badge tone="red" dot>{d.failed} failed</Badge>}
                {(d.processing ?? 0) === 0 && (d.failed ?? 0) === 0 && <Badge tone="green" dot><CheckCircle2 className="size-3" aria-hidden /> All processed</Badge>}
              </div>
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
