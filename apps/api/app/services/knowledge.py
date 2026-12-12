"""Knowledge base: PDF validation, storage, extraction, chunking, embedding and retrieval."""

import hashlib
import io
import logging
import math
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, BadRequestError, ConflictError, NotFoundError
from app.database.types import parse_vector, to_vector_literal
from app.models.knowledge import DocumentChunk, KnowledgeDocument
from app.services.embeddings import EmbeddingClient
from app.services.storage import StorageClient

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200
MAX_CHUNKS = 600
MAX_PAGES = 300


# ---------- validation and extraction ----------------------------------------------------

def validate_pdf(filename: str, data: bytes) -> None:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if not filename.lower().endswith(".pdf"):
        raise BadRequestError("Only PDF files can be uploaded.")
    if not data:
        raise BadRequestError("The file is empty.")
    if len(data) > max_bytes:
        raise BadRequestError(f"The file is larger than {get_settings().max_upload_mb} MB.")
    if not data[:1024].lstrip().startswith(b"%PDF-"):
        raise BadRequestError("The file is not a valid PDF.")


def safe_filename(filename: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]).strip("-.")
    stem = stem[:120] or "document"
    return stem if stem.lower().endswith(".pdf") else stem + ".pdf"


def clean_text(raw: str) -> str:
    textv = raw.replace("\x00", " ")
    textv = re.sub(r"(\w)-\n(\w)", r"\1\2", textv)       # join words hyphenated across lines
    textv = re.sub(r"[ \t\f\v]+", " ", textv)
    textv = re.sub(r" *\n *", "\n", textv)
    textv = re.sub(r"\n{3,}", "\n\n", textv)
    return textv.strip()


def extract_pages(data: bytes) -> list[str]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise BadRequestError("Password-protected PDFs are not supported.")
        if len(reader.pages) > MAX_PAGES:
            raise BadRequestError(f"The PDF has more than {MAX_PAGES} pages.")
        return [clean_text(page.extract_text() or "") for page in reader.pages]
    except AppError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        raise BadRequestError("The PDF could not be read.") from exc


@dataclass(frozen=True)
class Chunk:
    page_number: int
    content: str


def chunk_pages(pages: list[str], size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[Chunk]:
    """Split each page into ~size-character chunks on paragraph/sentence boundaries, with overlap."""
    chunks: list[Chunk] = []
    for page_number, page in enumerate(pages, start=1):
        if not page.strip():
            continue
        pieces = [p.strip() for p in re.split(r"\n\n+|(?<=[.!?])\s+", page) if p.strip()]
        current = ""
        for piece in pieces:
            while len(piece) > size:  # a single very long sentence
                head, piece = piece[:size], piece[size - overlap:]
                if current:
                    chunks.append(Chunk(page_number, current))
                    current = ""
                chunks.append(Chunk(page_number, head))
            if current and len(current) + 1 + len(piece) > size:
                chunks.append(Chunk(page_number, current))
                tail = current[-overlap:]
                tail = tail[tail.find(" ") + 1:] if " " in tail else tail
                current = f"{tail} {piece}".strip()
            else:
                current = f"{current} {piece}".strip()
        if current:
            chunks.append(Chunk(page_number, current))
    return chunks


# ---------- upload / process / delete ----------------------------------------------------

def upload_document(
    db: Session, storage: StorageClient, *, filename: str, title: str | None, data: bytes,
    access_token: str, uploaded_by: uuid.UUID | None,
) -> KnowledgeDocument:
    validate_pdf(filename, data)
    digest = hashlib.sha256(data).hexdigest()
    existing = db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.content_sha256 == digest)).first()
    if existing:
        raise ConflictError(f"This document was already uploaded as \"{existing.title}\".")

    name = safe_filename(filename)
    doc = KnowledgeDocument(
        title=(title or "").strip()[:200] or name.rsplit(".", 1)[0],
        filename=name,
        content_sha256=digest,
        size_bytes=len(data),
        status="uploaded",
        uploaded_by=uploaded_by,
    )
    db.add(doc)
    db.flush()
    doc.storage_path = f"{doc.id}/{name}"
    try:
        storage.upload(doc.storage_path, data, "application/pdf", access_token)
    except Exception:
        db.rollback()
        raise
    db.commit()
    db.refresh(doc)
    return doc


def _insert_chunks(db: Session, document_id: uuid.UUID, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    if db.get_bind().dialect.name == "postgresql":
        stmt = text(
            "insert into public.document_chunks (document_id, chunk_index, page_number, content, embedding) "
            "values (:document_id, :chunk_index, :page_number, :content, cast(:embedding as vector))"
        )
        db.execute(stmt, [
            {"document_id": document_id, "chunk_index": i, "page_number": c.page_number, "content": c.content,
             "embedding": to_vector_literal(v)}
            for i, (c, v) in enumerate(zip(chunks, vectors))
        ])
    else:
        db.add_all([
            DocumentChunk(document_id=document_id, chunk_index=i, page_number=c.page_number, content=c.content, embedding=v)
            for i, (c, v) in enumerate(zip(chunks, vectors))
        ])


def process_document(db: Session, embedder: EmbeddingClient, document_id: uuid.UUID, data: bytes) -> KnowledgeDocument:
    """Extract, chunk, embed and store. Leaves the document "ready" or "failed" (never half-indexed)."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    doc.status, doc.error_message = "processing", None
    db.commit()
    try:
        pages = extract_pages(data)
        chunks = chunk_pages(pages)
        if not chunks:
            raise BadRequestError("No text could be extracted (scanned image PDFs are not supported).")
        if len(chunks) > MAX_CHUNKS:
            raise BadRequestError(f"The document is too long ({len(chunks)} chunks, limit {MAX_CHUNKS}).")
        vectors = embedder.embed_documents([c.content for c in chunks])
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        _insert_chunks(db, doc.id, chunks, vectors)
        doc.page_count, doc.chunk_count, doc.status = len(pages), len(chunks), "ready"
        db.commit()
        logger.info("Indexed document id=%s pages=%s chunks=%s", doc.id, len(pages), len(chunks))
    except Exception as exc:
        db.rollback()
        doc = db.get(KnowledgeDocument, document_id)
        doc.status = "failed"
        doc.chunk_count = 0
        doc.error_message = exc.message if isinstance(exc, AppError) else "Processing failed unexpectedly."
        db.commit()
        logger.warning("Document processing failed id=%s error=%s", document_id, type(exc).__name__)
    db.refresh(doc)
    return doc


def get_document(db: Session, document_id: uuid.UUID) -> KnowledgeDocument:
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    return doc


def restart_processing(
    db: Session, storage: StorageClient, document_id: uuid.UUID, access_token: str
) -> tuple[KnowledgeDocument, bytes]:
    """Reset a stored document for another processing run and return its file."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None or not doc.storage_path:
        raise NotFoundError("Document not found.")
    if doc.status == "processing":
        raise BadRequestError("This document is already being processed.")
    data = storage.download(doc.storage_path, access_token)
    doc.status, doc.error_message = "uploaded", None
    db.commit()
    db.refresh(doc)
    return doc, data


def delete_document(db: Session, storage: StorageClient, document_id: uuid.UUID, access_token: str) -> None:
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    if doc.storage_path:
        storage.delete(doc.storage_path, access_token)
    db.delete(doc)
    db.commit()


def list_documents(db: Session) -> list[KnowledgeDocument]:
    return list(db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())).all())


def count_documents(db: Session) -> dict[str, int]:
    rows = db.execute(select(KnowledgeDocument.status, func.count()).group_by(KnowledgeDocument.status)).all()
    return {status: n for status, n in rows}


# ---------- retrieval --------------------------------------------------------------------

def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def search_knowledge(db: Session, embedder: EmbeddingClient, query: str, top_k: int | None = None,
                     min_similarity: float | None = None) -> list[dict]:
    settings = get_settings()
    top_k = top_k or settings.rag_top_k
    floor = settings.rag_min_similarity if min_similarity is None else min_similarity
    query = (query or "").strip()
    if not query:
        return []
    qvec = embedder.embed_query(query[:2000])

    if db.get_bind().dialect.name == "postgresql":
        rows = db.execute(
            text(
                "select d.title, c.page_number, c.content, "
                "1 - (c.embedding <=> cast(:q as vector)) as similarity "
                "from public.document_chunks c join public.knowledge_documents d on d.id = c.document_id "
                "where d.status = 'ready' "
                "order by c.embedding <=> cast(:q as vector) limit :k"
            ),
            {"q": to_vector_literal(qvec), "k": top_k},
        ).all()
        scored = [(float(r.similarity), r.title, r.page_number, r.content) for r in rows]
    else:
        rows = db.execute(
            select(KnowledgeDocument.title, DocumentChunk.page_number, DocumentChunk.content,
                   DocumentChunk.__table__.c.embedding)
            .join(KnowledgeDocument, KnowledgeDocument.id == DocumentChunk.document_id)
            .where(KnowledgeDocument.status == "ready")
        ).all()
        scored = sorted(
            ((_cosine(qvec, parse_vector(r[3])), r[0], r[1], r[2]) for r in rows), key=lambda s: -s[0]
        )[:top_k]

    return [
        {"document": title, "page": page, "content": content, "similarity": round(sim, 3)}
        for sim, title, page, content in scored
        if sim >= floor
    ]
