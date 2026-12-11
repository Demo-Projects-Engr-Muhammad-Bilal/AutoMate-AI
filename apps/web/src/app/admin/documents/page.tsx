"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Upload } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { STATUS_TONE, formatDateTime, label } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi } from "@/lib/admin-api";

const MAX_MB = 10;

export default function DocumentsPage() {
  const { data, error, loading, reload, mutate, setError } = useAdminData(adminApi.listDocuments);
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  // Poll while documents are being processed in the background.
  const pending = data?.some((d) => d.status === "uploaded" || d.status === "processing");
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => void reload(), 3000);
    return () => clearInterval(timer);
  }, [pending, reload]);

  async function upload(event: FormEvent) {
    event.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) return setError("Only PDF files can be uploaded.");
    if (file.size > MAX_MB * 1024 * 1024) return setError(`The file is larger than ${MAX_MB} MB.`);
    setUploading(true);
    const ok = await mutate(() => adminApi.uploadDocument(file, title));
    setUploading(false);
    if (ok) {
      setTitle("");
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <>
      <PageHeader
        title="Knowledge base"
        description="PDFs the assistant answers from: brochures, FAQs, policies, terms. Text-based PDFs only (no scans)."
      />
      <ErrorNote message={error} />
      <form onSubmit={upload} className="mb-5 grid gap-3 rounded-xl bg-white p-4 ring-1 ring-stone-200 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <Label>
          PDF file (max {MAX_MB} MB)
          <Input ref={fileRef} type="file" accept="application/pdf,.pdf" required className="pt-1.5" />
        </Label>
        <Label>
          Title (optional)
          <Input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Warranty policy 2026" />
        </Label>
        <Button type="submit" className="h-9" disabled={uploading}>
          <Upload aria-hidden /> {uploading ? "Uploading…" : "Upload"}
        </Button>
      </form>
      <div className="overflow-x-auto rounded-xl bg-white ring-1 ring-stone-200">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-stone-200 text-xs text-stone-500">
            <tr>
              <th className="px-3 py-2 font-medium">Document</th>
              <th className="px-3 py-2 font-medium">Status</th>
              <th className="px-3 py-2 font-medium">Pages / chunks</th>
              <th className="px-3 py-2 font-medium">Uploaded</th>
              <th className="px-3 py-2 font-medium"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {loading && !data && <tr><td colSpan={5} className="px-3 py-6 text-stone-500">Loading…</td></tr>}
            {data?.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-stone-500">No documents yet.</td></tr>}
            {data?.map((d) => (
              <tr key={d.id} className="border-b border-stone-100 align-top last:border-0">
                <td className="px-3 py-2">
                  <p className="font-medium">{d.title}</p>
                  <p className="text-xs text-stone-500">{d.filename} · {(d.size_bytes / 1024).toFixed(0)} KB</p>
                </td>
                <td className="px-3 py-2">
                  <Badge tone={STATUS_TONE[d.status]}>{label(d.status)}</Badge>
                  {d.error_message && <p className="mt-1 max-w-xs text-xs text-red-700">{d.error_message}</p>}
                </td>
                <td className="px-3 py-2 text-stone-600">{d.page_count ?? "–"} / {d.chunk_count}</td>
                <td className="px-3 py-2 text-xs text-stone-500">{formatDateTime(d.created_at)}</td>
                <td className="px-3 py-2 text-right whitespace-nowrap">
                  {(d.status === "failed" || d.status === "ready") && (
                    <Button variant="ghost" size="sm" onClick={() => mutate(() => adminApi.reprocessDocument(d.id))}>
                      Reprocess
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      if (confirm(`Delete "${d.title}"? The assistant will no longer use it.`)) {
                        void mutate(() => adminApi.deleteDocument(d.id));
                      }
                    }}
                  >
                    Delete
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
