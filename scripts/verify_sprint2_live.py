"""Live Sprint 2 check against the real Supabase database and Gemini.

Creates clearly marked TEST vehicles and a TEST policy document, runs real customer
conversations through the shared agent (handle_customer_message, the same code the
website and WhatsApp use), prints the transcripts and database effects, then deletes
everything it created (vehicles, test-drive requests, document, conversations).

Usage (repo root, API virtualenv, apps/api/.env holds real credentials):
    apps/api/.venv/Scripts/python scripts/verify_sprint2_live.py
"""

import os
import sys
import time
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
sys.path.insert(0, str(API_DIR))
os.chdir(API_DIR)

from sqlalchemy import delete, select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.database.session import get_session_factory  # noqa: E402
from app.models import Conversation, KnowledgeDocument, TestDriveRequest, Vehicle  # noqa: E402
from app.services.conversation import handle_customer_message  # noqa: E402
from app.services.embeddings import get_embedding_client  # noqa: E402
from app.services.knowledge import process_document, search_knowledge  # noqa: E402
from app.services.llm import get_llm_client  # noqa: E402
from tests.pdf_utils import make_pdf  # noqa: E402

TAG = "[TEST RECORD - sprint 2 live check, deleted automatically]"
SESSION = "live-check-" + uuid.uuid4().hex[:12]
PAUSE = float(os.environ.get("LIVE_CHECK_PAUSE", "20"))

TEST_VEHICLES = [
    dict(make="Testmake", model="Alpha", variant="GLX", model_year=2022, price=Decimal("4500000"), currency="PKR",
         transmission="automatic", fuel_type="petrol", body_type="Sedan", mileage_km=25000, condition="used",
         color="White", specifications={"engine": "1.5L", "seats": 5}, availability="available"),
    dict(make="Testmake", model="Beta", variant="Sport", model_year=2023, price=Decimal("6900000"), currency="PKR",
         transmission="manual", fuel_type="hybrid", body_type="SUV", mileage_km=8000, condition="used",
         color="Grey", specifications={"engine": "1.8L hybrid", "seats": 7}, availability="reserved"),
]
POLICY = make_pdf([
    ["TEST DOCUMENT for automated checks.", "Testmake Motors service policy: every used Testmake car comes with a",
     "free first service within 3 months and a 12 month gearbox warranty."],
    ["Trade-in: Testmake Motors accepts trade-ins after a 30 minute inspection."],
])

CONVERSATIONS = {
    "search + details + compare": [
        "Do you have any Testmake cars? What are the prices?",
        "Compare the Testmake Alpha and the Testmake Beta for me.",
        "Is the Beta available right now?",
        "Do you have a Lamborghini Aventador?",
    ],
    "test drive": [
        "I'd like to test drive the Testmake Alpha.",
        "My name is Test Customer, number 0300 1234567, tomorrow at 3pm please.",
        "Yes, that's correct.",
    ],
    "documents": [
        "What warranty comes with a used Testmake car?",
        "Do you offer free car washes for life?",
    ],
    "handover": ["Can I speak to a real person about financing?"],
}


def main() -> None:
    settings = get_settings()
    print(f"LLM={settings.llm_provider}/{settings.gemini_model} embeddings={settings.embedding_provider}/{settings.embedding_model}")
    db = get_session_factory()()
    vehicle_ids, conv_ids, doc_id = [], [], None
    try:
        for data in TEST_VEHICLES:
            v = Vehicle(**data, description=TAG)
            db.add(v)
            db.flush()
            vehicle_ids.append(v.id)
        doc = KnowledgeDocument(title="TEST Testmake service policy", filename="test-policy.pdf",
                                content_sha256=uuid.uuid4().hex * 2, size_bytes=len(POLICY))
        db.add(doc)
        db.commit()
        doc_id = doc.id

        doc = process_document(db, get_embedding_client(), doc_id, POLICY)
        print(f"\n== document: status={doc.status} pages={doc.page_count} chunks={doc.chunk_count} error={doc.error_message}")
        for q in ("gearbox warranty for used cars", "free car wash"):
            hits = search_knowledge(db, get_embedding_client(), q, min_similarity=0.0)
            print(f"   raw similarity for {q!r}: {[h['similarity'] for h in hits]}")

        llm = get_llm_client()
        for name, turns in CONVERSATIONS.items():
            print(f"\n== conversation: {name}")
            conv_id = None
            for text in turns:
                time.sleep(PAUSE)  # stay under the Gemini free-tier requests-per-minute quota
                conv, reply = handle_customer_message(db, llm, channel="website", text=text,
                                                      conversation_id=conv_id, customer_ref=SESSION)
                conv_id = conv.id
                tools = [a["tool"] + ("" if a["ok"] else "(failed)") for a in reply.meta.get("tools", [])]
                print(f"   customer: {text}\n   tools: {tools}\n   agent: {reply.content}\n")
            conv_ids.append(conv_id)
            conv = db.get(Conversation, conv_id)
            db.refresh(conv)
            print(f"   conversation status={conv.status} handover_reason={conv.handover_reason!r}")

        requests = db.scalars(select(TestDriveRequest).where(TestDriveRequest.conversation_id.in_(conv_ids))).all()
        print("\n== test-drive requests saved:")
        for r in requests:
            print(f"   {r.vehicle.display_name} | {r.customer_name} | {r.contact_number} | {r.preferred_date} "
                  f"{r.preferred_time} | status={r.status} | channel={r.channel}")
    finally:
        try:
            db.close()
        except Exception:
            pass
        cleanup()


def cleanup() -> None:
    """Delete every record this script can create, in a fresh session (retried: the pooler
    can drop idle connections during long Gemini waits)."""
    for attempt in range(3):
        db = get_session_factory()()
        try:
            test_vehicles = select(Vehicle.id).where(Vehicle.description == TAG)
            db.execute(delete(TestDriveRequest).where(TestDriveRequest.vehicle_id.in_(test_vehicles)))
            db.execute(delete(Conversation).where(Conversation.customer_ref.like("live-check-%")))
            db.execute(delete(Vehicle).where(Vehicle.description == TAG))
            db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.title.like("TEST Testmake%")))
            db.commit()
            print("\nCleaned up all test records.")
            return
        except Exception as exc:
            print(f"cleanup attempt {attempt + 1} failed: {type(exc).__name__}")
            time.sleep(5)
        finally:
            db.close()
    print("CLEANUP FAILED: remove rows tagged as TEST RECORD manually")


if __name__ == "__main__":
    main()
