"""Knowledge base: upload validation, storage, extraction, chunking, embeddings and retrieval."""

from app.services.embeddings import MockEmbeddingClient, normalise
from app.services.knowledge import chunk_pages, clean_text, safe_filename
from app.tools import ToolContext, run_tool
from tests.pdf_utils import make_pdf

POLICY_PDF = make_pdf([
    ["TEST DOCUMENT - Showroom warranty policy.", "Every used car includes a six month engine and gearbox warranty."],
    ["Trade-in policy: customers can trade in their old car after an inspection."],
])


def _upload(client, headers, data=POLICY_PDF, name="policy.pdf", title="Warranty policy"):
    return client.post("/api/admin/documents", files={"file": (name, data, "application/pdf")},
                       data={"title": title}, headers=headers)


def test_upload_processes_document_and_stores_file(client, admin_headers, storage):
    res = _upload(client, admin_headers)
    assert res.status_code == 202, res.text
    doc_id = res.json()["id"]
    # TestClient runs background tasks before returning.
    doc = client.get(f"/api/admin/documents/{doc_id}", headers=admin_headers).json()
    assert doc["status"] == "ready" and doc["page_count"] == 2 and doc["chunk_count"] == 2
    assert list(storage.objects) == [f"{doc_id}/policy.pdf"]
    assert storage.tokens and storage.tokens[0].count(".") == 2  # uploaded with the admin's JWT


def test_upload_validation_and_duplicates(client, admin_headers):
    assert _upload(client, admin_headers, data=b"hello", name="notes.txt").status_code == 400
    assert _upload(client, admin_headers, data=b"not a pdf", name="fake.pdf").status_code == 400
    assert _upload(client, admin_headers, data=b"", name="empty.pdf").status_code == 400
    assert _upload(client, admin_headers).status_code == 202
    dup = _upload(client, admin_headers, name="copy.pdf")
    assert dup.status_code == 409 and "already uploaded" in dup.json()["error"]["message"]


def test_unreadable_pdf_is_marked_failed_and_can_be_deleted(client, admin_headers, storage):
    broken = b"%PDF-1.4\n this is not really a pdf"
    doc = _upload(client, admin_headers, data=broken, name="broken.pdf").json()
    doc = client.get(f"/api/admin/documents/{doc['id']}", headers=admin_headers).json()
    assert doc["status"] == "failed" and doc["error_message"]
    assert client.delete(f"/api/admin/documents/{doc['id']}", headers=admin_headers).status_code == 204
    assert storage.objects == {}
    assert client.get("/api/admin/documents", headers=admin_headers).json() == []


def test_reprocess_reindexes_from_storage(client, admin_headers):
    doc = _upload(client, admin_headers).json()
    res = client.post(f"/api/admin/documents/{doc['id']}/reprocess", headers=admin_headers)
    assert res.status_code == 202
    assert client.get(f"/api/admin/documents/{doc['id']}", headers=admin_headers).json()["status"] == "ready"


def test_retrieval_returns_relevant_passages_only(db, client, admin_headers):
    _upload(client, admin_headers)
    ctx = ToolContext(db=db, channel="website", embedder_factory=lambda: MockEmbeddingClient())
    hit = run_tool(ctx, "search_knowledge_base", {"query": "What warranty do used cars include?"})
    assert hit["ok"] and hit["passages"]
    assert "six month engine and gearbox warranty" in hit["passages"][0]["content"]
    assert hit["passages"][0]["document"] == "Warranty policy" and hit["passages"][0]["page"] == 1

    miss = run_tool(ctx, "search_knowledge_base", {"query": "zzzz qqqq xylophone"})
    assert miss["ok"] and miss["passages"] == [] and "No relevant information" in miss["note"]


def test_chat_answers_document_question_through_rag(client, admin_headers, session_id):
    _upload(client, admin_headers)
    res = client.post("/api/chat", json={"message": "What is your warranty policy?", "session_id": session_id})
    reply = res.json()["reply"]["content"]
    assert "search_knowledge_base" in reply and "gearbox warranty" in reply


def test_chunking_and_cleaning():
    assert clean_text("war-\nranty  \x00 text\n\n\n\nnext") == "warranty text\n\nnext"
    long_page = " ".join(f"Sentence number {i} about the showroom." for i in range(200))
    chunks = chunk_pages([long_page, "", "Short page."])
    assert all(len(c.content) <= 1200 for c in chunks)
    assert chunks[-1].page_number == 3 and len(chunks) > 3
    # Overlap: the start of a chunk repeats the end of the previous one.
    assert chunks[1].content.split()[0] in chunks[0].content
    assert safe_filename("../../etc/pass wd.PDF") == "pass-wd.PDF"
    assert safe_filename("report") == "report.pdf"


def test_mock_embeddings_are_normalised():
    vec = MockEmbeddingClient().embed_query("engine warranty")
    assert abs(sum(v * v for v in vec) - 1) < 1e-9
    assert normalise([3.0, 4.0]) == [0.6, 0.8]
