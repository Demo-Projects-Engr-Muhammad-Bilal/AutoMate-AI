"use client";

import Link from "next/link";

import { ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi } from "@/lib/admin-api";

function Stat({ label, value, href, highlight }: { label: string; value: number; href: string; highlight?: boolean }) {
  return (
    <Link
      href={href}
      className={`rounded-xl bg-white p-4 ring-1 ring-stone-200 transition hover:ring-stone-400 ${highlight ? "ring-red-300" : ""}`}
    >
      <p className="text-xs text-stone-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${highlight ? "text-red-700" : ""}`}>{value}</p>
    </Link>
  );
}

export default function AdminOverviewPage() {
  const { data, error, loading } = useAdminData(adminApi.overview);
  const v = data?.vehicles ?? {};
  const t = data?.test_drives ?? {};
  const c = data?.conversations ?? {};
  const d = data?.documents ?? {};

  return (
    <>
      <PageHeader title="Overview" description="What needs attention in the showroom today." />
      <ErrorNote message={error} />
      {loading && !data ? (
        <p className="text-sm text-stone-500">Loading…</p>
      ) : (
        <div className="space-y-6">
          <section>
            <h2 className="mb-2 text-sm font-medium text-stone-700">Needs attention</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="New test-drive requests" value={t.new ?? 0} href="/admin/test-drives" highlight={(t.new ?? 0) > 0} />
              <Stat label="Customers waiting for a human" value={c.handover ?? 0} href="/admin/conversations" highlight={(c.handover ?? 0) > 0} />
              <Stat label="Documents that failed" value={d.failed ?? 0} href="/admin/documents" highlight={(d.failed ?? 0) > 0} />
              <Stat label="Conversations (last 7 days)" value={c.last_7_days ?? 0} href="/admin/conversations" />
            </div>
          </section>
          <section>
            <h2 className="mb-2 text-sm font-medium text-stone-700">Inventory</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <Stat label="Active listings" value={v.active ?? 0} href="/admin/vehicles" />
              <Stat label="Available" value={v.available ?? 0} href="/admin/vehicles" />
              <Stat label="Reserved" value={v.reserved ?? 0} href="/admin/vehicles" />
              <Stat label="Sold (still listed)" value={v.sold ?? 0} href="/admin/vehicles" />
              <Stat label="Deactivated" value={v.inactive ?? 0} href="/admin/vehicles" />
            </div>
          </section>
          <section>
            <h2 className="mb-2 text-sm font-medium text-stone-700">Activity</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <Stat label="Conversations" value={c.total ?? 0} href="/admin/conversations" />
              <Stat label="Website" value={c.website ?? 0} href="/admin/conversations" />
              <Stat label="WhatsApp" value={c.whatsapp ?? 0} href="/admin/conversations" />
              <Stat label="Confirmed test drives" value={t.confirmed ?? 0} href="/admin/test-drives" />
              <Stat label="Documents ready" value={d.ready ?? 0} href="/admin/documents" />
            </div>
          </section>
        </div>
      )}
    </>
  );
}
