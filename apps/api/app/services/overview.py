"""Figures for the admin dashboard."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.schemas.admin import DailyConversations, Overview
from app.services import knowledge as kb
from app.services import test_drives as td
from app.services import vehicles as vsvc


def build_overview(db: Session) -> Overview:
    """Counts shown on the admin dashboard."""
    since = datetime.now(timezone.utc) - timedelta(days=7)
    conv_rows = db.execute(select(Conversation.channel, Conversation.status, func.count())
                           .group_by(Conversation.channel, Conversation.status)).all()
    conversations = {"total": 0, "website": 0, "whatsapp": 0, "handover": 0}
    for channel, status, n in conv_rows:
        conversations["total"] += n
        conversations[channel] = conversations.get(channel, 0) + n
        if status == "handover":
            conversations["handover"] += n
    conversations["last_7_days"] = db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.created_at >= since)) or 0
    today = datetime.now(timezone.utc).date()
    days = {today - timedelta(days=i): DailyConversations(date=(today - timedelta(days=i)).isoformat()) for i in range(6, -1, -1)}
    for channel, created in db.execute(select(Conversation.channel, Conversation.created_at)
                                       .where(Conversation.created_at >= since.replace(hour=0, minute=0, second=0, microsecond=0))):
        point = days.get(created.date())
        if point is not None and channel in ("website", "whatsapp"):
            setattr(point, channel, getattr(point, channel) + 1)
    return Overview(
        daily=list(days.values()),
        vehicles=vsvc.count_vehicles(db),
        test_drives=td.count_by_status(db),
        conversations=conversations,
        documents=kb.count_documents(db),
    )
