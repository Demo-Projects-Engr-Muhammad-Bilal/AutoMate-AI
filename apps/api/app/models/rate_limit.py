"""Fixed-window request counters (see app/services/rate_limit.py)."""

from sqlalchemy import BigInteger, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class RateLimitCounter(Base):
    __tablename__ = "rate_limits"
    __table_args__ = (Index("rate_limits_window_idx", "window_start"),)

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
