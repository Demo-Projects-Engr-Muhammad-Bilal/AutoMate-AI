"use client";

import Link from "next/link";
import { Globe, Inbox, MessageCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { CONVERSATION_STATUS_LABEL, STATUS_TONE, customerName, timeAgo } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi, type ConversationSummary, type DailyConversations } from "@/lib/admin-api";

/** One line of work for a person: what it is, how many, and where to act on it. */
function WorkRow({ label, value, href, action, clear }: { label: string; value: number; href: string; action: string; clear: string }) {
  return (
    <li>
      <Link href={href} className="flex items-baseline gap-4 py-3.5 outline-none hover:bg-muted/50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:px-1">
        <span className={`w-8 text-right text-xl font-semibold tabular ${value > 0 ? "text-foreground" : "text-muted-foreground"}`}>{value}</span>
        <span className="min-w-0 flex-1">
          <span className="block font-medium">{label}</span>
          <span className="block text-sm text-muted-foreground">{value > 0 ? action : clear}</span>
        </span>
        {value > 0 && <span className="shrink-0 text-sm text-primary">Open</span>}
      </Link>
    </li>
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
        className="flex h-40 items-end gap-2 border-b sm:gap-4"
      >
        {days.map((d) => {
          const sum = d.website + d.whatsapp;
          return (
            <div key={d.date} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-1.5">
              <span className="tabular text-xs text-muted-foreground">{sum || ""}</span>
              <div className="flex w-full max-w-10 flex-col-reverse" style={{ height: `${Math.max(sum / max, 0.02) * 100}%` }}>
                {d.website > 0 && <div className="bg-primary" style={{ flexGrow: d.website }} />}
                {d.whatsapp > 0 && <div className="bg-muted-foreground/45" style={{ flexGrow: d.whatsapp }} />}
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-1.5 flex gap-2 sm:gap-4" aria-hidden>
        {days.map((d) => <span key={d.date} className="flex-1 text-center text-xs text-muted-foreground">{DAY.format(new Date(d.date))}</span>)}
      </div>
      <p className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted-foreground">
        <span className="inline-flex items-center gap-2"><span className="size-2.5 bg-primary" aria-hidden />Website</span>
        <span className="inline-flex items-center gap-2"><span className="size-2.5 bg-muted-foreground/45" aria-hidden />WhatsApp</span>
        <span className="ml-auto tabular">{total} in 7 days</span>
      </p>
    </div>
  );
}

function Stock({ v, d }: { v: Record<string, number>; d: Record<string, number> }) {
  const rows: [string, number][] = [
    ["Active listings", v.active ?? 0],
    ["Available", v.available ?? 0],
    ["Reserved", v.reserved ?? 0],
    ["Sold, still listed", v.sold ?? 0],
    ["Deactivated", v.inactive ?? 0],
  ];
  return (
    <dl className="divide-y border-y text-sm">
      {rows.map(([k, n]) => (
        <div key={k} className="flex items-center justify-between py-2.5">
          <dt className="text-muted-foreground">{k}</dt>
          <dd className="font-medium tabular">{n}</dd>
        </div>
      ))}
      <div className="flex items-center justify-between py-2.5">
        <dt className="text-muted-foreground">Documents ready</dt>
        <dd className="font-medium tabular">
          {d.ready ?? 0}
          {(d.processing ?? 0) > 0 && <span className="ml-2 font-normal text-muted-foreground">{d.processing} processing</span>}
        </dd>
      </div>
    </dl>
  );
}

function RecentConversations({ items }: { items: ConversationSummary[] | null }) {
  if (!items) return <div className="space-y-2"><Skeleton className="h-12 rounded-md" /><Skeleton className="h-12 rounded-md" /><Skeleton className="h-12 rounded-md" /></div>;
  if (items.length === 0) return <EmptyState icon={Inbox} title="No conversations yet" description="Customers who chat on the website or WhatsApp appear here." />;
  return (
    <ul className="divide-y border-y">
      {items.slice(0, 6).map((c) => (
        <li key={c.id}>
          <Link href="/admin/conversations" className="flex items-center gap-3 py-3 outline-none hover:bg-muted/50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:px-1">
            {c.channel === "whatsapp" ? <MessageCircle className="size-4 shrink-0 text-muted-foreground" aria-label="WhatsApp" /> : <Globe className="size-4 shrink-0 text-muted-foreground" aria-label="Website" />}
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{customerName(c.channel, c.customer_ref)}</span>
              <span className="block truncate text-sm text-muted-foreground">{c.last_message ?? "No messages yet"}</span>
            </span>
            <span className="flex shrink-0 flex-col items-end gap-0.5">
              <Badge tone={STATUS_TONE[c.status] ?? "neutral"}>{CONVERSATION_STATUS_LABEL[c.status] ?? c.status}</Badge>
              <span className="t-micro text-muted-foreground">{timeAgo(c.updated_at)}</span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Section({ title, action, children }: { title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="t-h3">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

const LINK = "text-sm text-primary underline-offset-4 hover:underline";

export default function AdminOverviewPage() {
  const { data, error, loading } = useAdminData(adminApi.overview);
  const recent = useAdminData(() => adminApi.listConversations({}));
  const v = data?.vehicles ?? {};
  const t = data?.test_drives ?? {};
  const c = data?.conversations ?? {};
  const d = data?.documents ?? {};

  return (
    <>
      <PageHeader
        title="Overview"
        description="What needs a person today, and how the showroom is doing this week."
        actions={<Link href="/admin/conversations" className={buttonVariants()}>Open inbox</Link>}
      />
      <ErrorNote message={error} />
      {loading && !data ? (
        <div className="space-y-3" role="status" aria-label="Loading overview">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-14 rounded-md" />)}
        </div>
      ) : (
        <div className="space-y-10">
          <Section title="Needs a person">
            <ul className="divide-y border-y" aria-label="Work waiting">
              <WorkRow label="Customers waiting for a person" value={c.handover ?? 0} href="/admin/conversations" action="Open the inbox and claim one" clear="Nobody is waiting" />
              <WorkRow label="New test-drive requests" value={t.new ?? 0} href="/admin/test-drives" action="Contact the customers to confirm" clear="No new requests" />
              <WorkRow label="Documents that failed" value={d.failed ?? 0} href="/admin/documents" action="Check why and upload again" clear="Every document is readable" />
            </ul>
          </Section>

          <div className="grid gap-10 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <Section title="Conversations this week" action={<span className="text-sm text-muted-foreground tabular">{c.total ?? 0} all time</span>}>
              {data?.daily && data.daily.length > 0 ? <ActivityChart days={data.daily} /> : <EmptyState icon={Inbox} title="No activity yet" />}
            </Section>
            <Section title="Stock and documents" action={<Link href="/admin/vehicles" className={LINK}>Manage stock</Link>}>
              <Stock v={v} d={d} />
            </Section>
          </div>

          <Section title="Latest conversations" action={<Link href="/admin/conversations" className={LINK}>See all</Link>}>
            <RecentConversations items={recent.data} />
          </Section>
        </div>
      )}
    </>
  );
}
