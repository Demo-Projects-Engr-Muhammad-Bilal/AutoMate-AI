"""Allow-list of Supabase Auth users who may use the admin dashboard."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class AdminUser(Base):
    __tablename__ = "admin_users"

    # References auth.users(id) in PostgreSQL (see migration); plain UUID here so the
    # SQLite test database does not need Supabase's auth schema.
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320))
    role: Mapped[str] = mapped_column(String(20), default="agent", server_default="agent")  # owner | admin | agent
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now()
    )
