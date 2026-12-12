"use client";

import { useEffect, useMemo, useRef, useState, type DragEvent, type FormEvent } from "react";
import { FileText, Loader2, RefreshCw, Search, Trash2, TriangleAlert, Upload } from "lucide-react";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { useAuth } from "@/features/admin/auth-context";
import { STATUS_TONE, formatDateTime, label } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi, type KnowledgeDocument } from "@/lib/admin-api";
import { cn } from "cn";

const MAX_MB = 10;

function sizeLabel(bytes: number): string {
  return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function DocumentRow({ d, onReprocess, onDelete }: { d: KnowledgeDocument; onReprocess: () => void; onDelete: () => void }) {
  const working = d.status === "uploaded" || d.status === "processing";
  return (
    <li className="flex flex-col gap-3 p-4 sm:p-5">
      <div className="flex flex-wrap items-start gap-4 xl:flex-nowrap">
        <span className={cn("grid size-11 shrink-0 place-items-center rounded-xl", d.status === "failed" ? "bg-danger/10 text-danger" : "bg-accent text-accent-foreground")}>
          {working ? <Loader2 className="size-5 animate-spin" aria-hidden /> : d.status === "failed" ? <TriangleAlert className="size-5" aria-hidden /> : <FileText className="size-5" aria-hidden />}
        </span>
        <div className="min-w-0 flex-1">
          <p className="t-h3 truncate">{d.title}</p>
          <p className="t-small truncate text-muted-foreground">{d.filename} · {sizeLabel(d.size_bytes)} · uploaded {formatDateTime(d.created_at)}</p>
          {d.status === "ready" && <p className="t-small mt-1 text-muted-foreground tabular">{d.page_count ?? "–"} pages, {d.chunk_count} searchable passages</p>}
          {working && <p className="t-small mt-1 text-muted-foreground">Reading the document. This usually takes under a minute.</p>}
        </div>
        <div className="flex w-full shrink-0 items-center gap-2 xl:w-auto">
          <Badge tone={STATUS_TONE[d.status]} dot>{label(d.status)}</Badge>
          <span className="flex-1 xl:hidden" />
          {(d.status === "failed" || d.status === "ready") && (
            <Button variant="outline" size="sm" onClick={onReprocess}><RefreshCw aria-hidden /> Reprocess</Button>
          )}
          <Button variant="ghost" size="sm" onClick={onDelete} aria-label={`Delete ${d.title}`} className="text-danger hover:bg-danger/10 hover:text-danger"><Trash2 aria-hidden /> Delete</Button>
        </div>
      </div>
      {d.error_message && (
        <p role="alert" className="rounded-xl bg-danger/10 px-3 py-2 text-sm text-danger sm:ml-[3.75rem]">{d.error_message}</p>
      )}
    </li>
  );
}

export default function DocumentsPage() {
  const { can } = useAuth();
  const { data, error, loading, reload, mutate, setError } = useAdminData(adminApi.listDocuments);
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [query, setQuery] = useState("");
  const [deleting, setDeleting] = useState<KnowledgeDocument | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // Poll while documents are being processed in the background.
  const pending = data?.some((d) => d.status === "uploaded" || d.status === "processing");
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => void reload(), 3000);
    return () => clearInterval(timer);
  }, [pending, reload]);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data ?? []).filter((d) => !q || `${d.title} ${d.filename}`.toLowerCase().includes(q));
  }, [data, query]);

  if (!can("admin")) {
    return (
      <>
        <PageHeader title="Knowledge base" />
        <div className="surface"><EmptyState icon={FileText} title="Not available for your role" description="Ask an admin or the owner to manage the knowledge base." /></div>
      </>
    );
  }

  function pick(next: File | undefined | null) {
    if (!next) return;
    if (!next.name.toLowerCase().endsWith(".pdf")) return setError("Only PDF files can be uploaded.");
    if (next.size > MAX_MB * 1024 * 1024) return setError(`The file is larger than ${MAX_MB} MB.`);
    setError(null);
    setFile(next);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    pick(event.dataTransfer.files?.[0]);
  }

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setUploading(true);
    setNotice(null);
    const ok = await mutate(() => adminApi.uploadDocument(file, title));
    setUploading(false);
    if (ok) {
      setNotice(`"${title.trim() || file.name}" uploaded. The assistant can use it once processing finishes.`);
      setTitle("");
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <>
      <PageHeader
        title="Knowledge base"
        description="PDFs the assistant answers from: brochures, FAQs, policies and terms. Text-based PDFs only; scans can't be read."
      />
      <ErrorNote message={error} />

      <form onSubmit={upload} className="surface mb-6 grid gap-5 p-5 sm:p-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            "grid place-items-center gap-2 rounded-2xl border-2 border-dashed px-4 py-8 text-center transition-colors",
            dragging ? "border-primary bg-accent" : "border-input bg-muted/40",
          )}
        >
          <span className="grid size-12 place-items-center rounded-2xl bg-accent text-accent-foreground"><Upload className="size-6" aria-hidden /></span>
          {file ? (
            <>
              <p className="t-h3 break-all">{file.name}</p>
              <p className="text-sm text-muted-foreground">{sizeLabel(file.size)} · ready to upload</p>
            </>
          ) : (
            <>
              <p className="t-h3">Drop a PDF here</p>
              <p className="text-sm text-muted-foreground">or choose a file, up to {MAX_MB} MB</p>
            </>
          )}
          <input
            ref={fileRef}
            id="pdf-file"
            type="file"
            accept="application/pdf,.pdf"
            className="sr-only"
            aria-label={`PDF file (max ${MAX_MB} MB)`}
            onChange={(e) => pick(e.target.files?.[0])}
          />
          <Button type="button" variant="outline" onClick={() => fileRef.current?.click()}>{file ? "Choose a different file" : "Choose file"}</Button>
        </div>
        <div className="flex flex-col justify-between gap-4">
          <label className="grid gap-1.5 text-sm font-medium text-foreground/80">
            Title (optional)
            <Input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Warranty policy 2026" />
            <span className="text-sm font-normal text-muted-foreground">Shown to staff. Customers never see document names.</span>
          </label>
          <div className="space-y-3">
            <Button type="submit" size="lg" className="w-full" disabled={!file || uploading}>
              {uploading ? <><Loader2 className="animate-spin" aria-hidden /> Uploading…</> : <><Upload aria-hidden /> Upload document</>}
            </Button>
            <p role="status" aria-live="polite" className="text-sm text-success empty:hidden">{notice}</p>
          </div>
        </div>
      </form>

      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="t-h2">Documents</h2>
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search documents…" aria-label="Search documents" className="pl-9" />
        </div>
      </div>
      <div className="surface overflow-hidden">
        {loading && !data ? (
          <div className="space-y-3 p-4" role="status" aria-label="Loading documents">
            {[0, 1, 2].map((i) => <Skeleton key={i} className="h-20 rounded-xl" />)}
          </div>
        ) : rows.length === 0 ? (
          <EmptyState icon={FileText} title={data?.length ? "No documents match" : "No documents yet"} description={data?.length ? "Try a different search." : "Upload a brochure or policy PDF and the assistant will start answering from it."} />
        ) : (
          <ul className="divide-y divide-border/70" aria-label="Documents">
            {rows.map((d) => (
              <DocumentRow key={d.id} d={d} onReprocess={() => void mutate(() => adminApi.reprocessDocument(d.id))} onDelete={() => setDeleting(d)} />
            ))}
          </ul>
        )}
      </div>

      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={deleting ? `Delete "${deleting.title}"?` : ""}
        description="The assistant will no longer answer from this document. This cannot be undone, but you can upload the PDF again."
        confirmLabel="Delete document"
        destructive
        onConfirm={async () => { if (deleting) await mutate(() => adminApi.deleteDocument(deleting.id)); }}
      />
    </>
  );
}
