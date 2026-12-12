"""Run realistic multi-turn customer journeys against the real Gemini model.

Uses the same conversation service as the website and WhatsApp, but with a throwaway
SQLite database, so no real conversation or booking is created. The inventory is
copied (read-only) from the database configured in apps/api/.env. Transcripts, tool
calls and saved bookings are written to docs/final-work/transcripts/ for review.

Usage (from apps/api, so that .env is found):
    .venv/Scripts/python ../../scripts/eval_sales_agent.py [journey-name ...]
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
sys.path.insert(0, str(API))
OUT = ROOT / "docs" / "final-work" / "transcripts"
PAUSE_SECONDS = float(os.environ.get("EVAL_PAUSE", "8"))

# name: (channel, [customer messages])
JOURNEYS = {
    # The nine customer journeys from the brief.
    "01-casual-explorer": ("website", [
        "hi, just looking around",
        "what kind of cars do you have?",
        "hmm the hatchbacks, tell me more",
    ]),
    "02-budget-no-car": ("website", [
        "I have around 5 million rupees and I need a car",
        "mostly city driving, my wife will drive it too",
        "automatic please. which one would you pick and why?",
    ]),
    "03-particular-car": ("website", [
        "do you have the Honda Civic?",
        "tell me about its features",
    ]),
    "04-comparison": ("website", [
        "compare the Toyota Corolla and the Honda Civic",
        "which is better for long trips with family?",
    ]),
    "05-mileage-condition-price": ("website", [
        "what's the mileage and condition of the Honda Civic?",
        "has it ever been in an accident?",
        "what warranty do you give on used cars?",
        "what are your opening hours?",
    ]),
    "06-hesitant": ("website", [
        "I like the Toyota Yaris but 47 lakh feels expensive",
        "can you give me a discount?",
        "not sure, maybe I should wait",
    ]),
    "07-booking-with-hesitation": ("website", [
        "tell me about the Kia Picanto",
        "nice, I'd like to test drive it",
        "tomorrow",
        "4pm",
        "Ahmed Raza",
        "0300 1234567",
        "maybe",
        "let me think",
        "okay, tell me more about the car",
        "alright, I want to book that test drive",
        "yes send it",
        "yes",
        "is it confirmed now?",
    ]),
    "08-change-and-cancel": ("website", [
        "book a test drive for the Toyota Aqua day after tomorrow at 11am. I'm Sara Khan, 0321 7654321",
        "actually make it 3pm",
        "yes",
        "sorry, can we move it to next Monday instead?",
        "yes please",
        "please cancel it",
        "yes cancel",
    ]),
    "09-human-handover": ("website", [
        "I want to test drive the Hyundai Tucson this week",
        "actually can I just talk to a real person?",
        "hello? are you there?",
    ]),
    # Extra: bad input, and the WhatsApp side of booking, changing and cancelling.
    "10-bad-details": ("website", [
        "I want to drive the Nissan Kicks yesterday at 5pm",
        "ok tomorrow evening then",
        "6pm. my name is Bilal and number is 123",
        "0333 5556667",
        "yes",
    ]),
    "11-whatsapp-book-change-cancel": ("whatsapp", [
        "salam, do you have a Suzuki Alto?",
        "the white one. can I drive it tomorrow at 12?",
        "Usman Ali",
        "haan yes send it",
        "can we do 2pm instead?",
        "yes",
        "please cancel my test drive",
        "yes cancel",
    ]),
}


def copy_inventory() -> list[dict]:
    """Read the current listings from the configured database (SELECT only)."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from app.core.config import Settings
    from app.models import Vehicle

    engine = create_engine(Settings().database_url)
    with Session(engine) as db:
        rows = db.scalars(select(Vehicle).where(Vehicle.is_active.is_(True))).all()
        columns = [c.key for c in Vehicle.__table__.columns]
        data = [{c: getattr(v, c) for c in columns} for v in rows]
    engine.dispose()
    return data


def main() -> None:
    os.chdir(API)
    inventory = copy_inventory()
    database = Path(os.environ.get("TEMP", "/tmp")) / f"eval_sales_{os.getpid()}.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{database.as_posix()}"
    os.environ["APP_ENV"] = "development"

    from app.core.config import get_settings

    get_settings.cache_clear()
    from app.core.errors import AppError
    from app.database.session import Base, get_engine, get_session_factory
    from app.models import Message, TestDriveRequest, Vehicle
    from app.services.conversation import handle_customer_message
    from app.services.llm import get_llm_client

    assert get_settings().database_url.startswith("sqlite"), "refusing to run journeys on a real database"
    Base.metadata.create_all(get_engine())
    sessions = get_session_factory()
    with sessions() as db:
        db.add_all([Vehicle(**row) for row in inventory])
        db.commit()
    llm = get_llm_client()
    used: list[str] = []
    generate = llm.generate

    def recording(*args, **kwargs):
        response = generate(*args, **kwargs)
        used.append(response.model or "?")
        return response

    llm.generate = recording
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(ZoneInfo(get_settings().showroom_timezone))

    names = sys.argv[1:] or list(JOURNEYS)
    for name in names:
        channel, messages = JOURNEYS[name]
        lines = [f"# {name} ({channel})", "",
                 f"Real Gemini run on {now:%A %Y-%m-%d %H:%M} (not a mock). Local throwaway database, "
                 f"{len(inventory)} listings copied from the live inventory.", ""]
        customer = "92300" + f"{abs(hash(name)) % 10**7:07d}" if channel == "whatsapp" else f"eval-{name}-{os.getpid()}"
        conversation_id = None
        with sessions() as db:
            for text in messages:
                time.sleep(PAUSE_SECONDS)
                lines += [f"**Customer:** {text}", ""]
                for attempt in range(4):
                    used.clear()
                    try:
                        conversation, reply = handle_customer_message(
                            db, llm, channel=channel, text=text, conversation_id=conversation_id, customer_ref=customer)
                        break
                    except AppError as exc:
                        db.rollback()
                        conversation_id = getattr(exc, "conversation_id", conversation_id)
                        # Remove the unanswered copy before trying the same message again.
                        last = db.query(Message).filter_by(conversation_id=conversation_id, role="user", content=text) \
                            .order_by(Message.created_at.desc()).first()
                        if last:
                            db.delete(last)
                            db.commit()
                        print(f"  {name}: {exc.code}, retrying", flush=True)
                        lines += [f"_Attempt {attempt + 1} failed: {exc.code}. The message was sent again._", ""]
                        time.sleep(45 * (attempt + 1))
                else:
                    lines += ["_No reply: the AI service stayed unavailable._", ""]
                    break
                conversation_id = conversation.id
                if reply is None:
                    lines += [f"_(No AI reply: status is {conversation.status}; a person handles it.)_", ""]
                    continue
                tools = ", ".join(f"{a['tool']}{'' if a['ok'] else ' (refused)'}" for a in reply.meta.get("tools", []))
                lines += [f"**AutoMate AI:** {reply.content}", ""]
                models = ", ".join(sorted(set(used)))
                lines += [f"_model: {models}; tools: {tools or 'none'}_", ""]
                print(f"  {name}: replied ({tools or 'no tools'})", flush=True)
            saved = db.query(TestDriveRequest).filter_by(conversation_id=conversation_id).all()
            lines += ["## Database after the journey", ""]
            lines += [f"- {r.reference}: {r.vehicle.display_name}, {r.preferred_date} {r.preferred_time:%H:%M}, "
                      f"{r.customer_name}, {r.contact_number}, status {r.status}" for r in saved] or ["- No booking saved."]
        (OUT / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"DONE {name}", flush=True)


if __name__ == "__main__":
    main()
