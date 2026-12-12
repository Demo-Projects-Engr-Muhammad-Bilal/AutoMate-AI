"""Rate limiting shared by every backend instance.

Counters live in the `rate_limits` table (fixed windows, updated with one atomic upsert), so limits
hold across restarts and several instances. If the database cannot be reached the same rules are
applied with in-process counters: limiting stays on, it just stops being shared.

Only salted hashes of IPs, session ids and phone numbers are stored or logged.
"""

import hashlib
import logging
import random
import threading
import time
from dataclasses import dataclass

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.core.config import get_settings
from app.core.errors import RateLimitedError
from app.database.session import get_engine
from app.models.rate_limit import RateLimitCounter

logger = logging.getLogger(__name__)

_memory: dict[tuple[str, int], int] = {}
_memory_lock = threading.Lock()
_CLEANUP_CHANCE = 0.01
_RETENTION_SECONDS = 2 * 86400


@dataclass(frozen=True)
class Rule:
    limit: int
    window: int  # seconds


def parse_rules(spec: str) -> list[Rule]:
    """ "10/60,100/3600" -> at most 10 per minute and 100 per hour. An empty string disables."""
    rules = []
    for part in filter(None, (p.strip() for p in spec.split(","))):
        limit, _, window = part.partition("/")
        rule = Rule(int(limit), int(window))
        if rule.limit < 1 or rule.window < 1:
            raise ValueError(f"Invalid rate limit: {part}")
        rules.append(rule)
    return rules


def _key(scope: str, value: str) -> str:
    settings = get_settings()
    salt = settings.rate_limit_salt or settings.database_url
    return hashlib.sha256(f"{salt}|{scope}|{value}".encode()).hexdigest()


Row = tuple[str, int]  # (key, window_start)


def _increment(rows: list[Row], amount: int = 1) -> dict[Row, int]:
    """Add to every counter in one statement, so a request costs one trip however many rules apply."""
    engine = get_engine()
    insert = sqlite_insert if engine.dialect.name == "sqlite" else pg_insert
    statement = (
        insert(RateLimitCounter)
        .values([{"key": key, "window_start": window_start, "count": amount} for key, window_start in rows])
        .on_conflict_do_update(index_elements=["key", "window_start"],
                               set_={"count": RateLimitCounter.count + amount})
        .returning(RateLimitCounter.key, RateLimitCounter.window_start, RateLimitCounter.count)
    )
    with engine.begin() as conn:
        counts = {(key, window_start): count for key, window_start, count in conn.execute(statement)}
    if random.random() < _CLEANUP_CHANCE:
        with engine.begin() as conn:
            conn.execute(delete(RateLimitCounter).where(
                RateLimitCounter.window_start < int(time.time()) - _RETENTION_SECONDS))
    return counts


def _count(rows: list[Row], amount: int = 1) -> dict[Row, int]:
    try:
        return _increment(rows, amount)
    except Exception as exc:  # never let the limiter's storage take the site down
        logger.error("Rate limit storage failed (%s); using in-process counters", type(exc).__name__)
        with _memory_lock:
            if len(_memory) > 10_000:
                _memory.clear()
            for row in rows:
                _memory[row] = _memory.get(row, 0) + amount
            return {row: _memory[row] for row in rows}


class Exceeded(RateLimitedError):
    def __init__(self, retry_after: int, first: bool):
        wait = "a while" if retry_after > 90 else "1 second" if retry_after == 1 else f"{retry_after} seconds"
        super().__init__(f"You're sending requests too quickly. Please wait {wait} and try again.")
        self.retry_after = retry_after
        self.first = first  # the first rejection in this window (to warn a WhatsApp customer only once)


Check = tuple[str, str, list[Rule]]  # (scope, value, rules)


def hit_all(checks: list[Check], budget: Check | None = None, now: float | None = None) -> None:
    """Count one request against every rule; raise `Exceeded` if one is broken.

    `budget` is a site-wide allowance: a caller rejected by their own rules is taken off it again.
    """
    now = time.time() if now is None else now

    def rows(group: list[Check]) -> list[tuple[str, Rule, Row]]:
        return [(scope, rule, (_key(f"{scope}:{rule.window}", value), int(now) // rule.window * rule.window))
                for scope, value, rules in group for rule in rules]

    own, shared = rows(checks), rows([budget] if budget else [])
    if not own and not shared:
        return
    counts = _count([row for _, _, row in own + shared])
    for group in (own, shared):
        broken = [(row[1] + rule.window - int(now), scope, rule, row)
                  for scope, rule, row in group if counts[row] > rule.limit]
        if broken:
            if group is own and shared:
                _count([row for _, _, row in shared], amount=-1)
            wait, scope, rule, row = max(broken, key=lambda b: b[0])  # the rule that holds longest
            logger.warning("Rate limited scope=%s window=%ss key=%s", scope, rule.window, row[0][:8])
            raise Exceeded(max(1, wait), first=counts[row] == rule.limit + 1)


def hit(scope: str, value: str, rules: list[Rule], now: float | None = None) -> None:
    hit_all([(scope, value, rules)], now=now)


def clear(scope: str, value: str, rules: list[Rule]) -> None:
    keys = [_key(f"{scope}:{rule.window}", value) for rule in rules]
    with _memory_lock:
        for stored in [k for k in _memory if k[0] in keys]:
            del _memory[stored]
    try:
        with get_engine().begin() as conn:
            conn.execute(delete(RateLimitCounter).where(RateLimitCounter.key.in_(keys)))
    except Exception as exc:
        logger.error("Rate limit reset failed (%s)", type(exc).__name__)


# ---------- what is limited --------------------------------------------------------------------

def _enforce(checks: list[tuple[str, str, str]], budget: tuple[str, str, str] | None = None) -> None:
    if not get_settings().rate_limit_enabled:
        return
    hit_all([(scope, value, parse_rules(spec)) for scope, value, spec in checks],
            budget and (budget[0], budget[1], parse_rules(budget[2])))


def check_chat(ip: str, session_id: str, message: str, new_conversation: bool) -> None:
    """A website chat message. The IP rules hold however many session ids are invented, and
    rejected callers do not use up the site-wide budget."""
    s = get_settings()
    checks = [("chat-ip", ip, s.rate_limit_chat_ip),
              ("chat-session", session_id, s.rate_limit_chat_session),
              ("chat-repeat", f"{session_id}|{message.strip().casefold()}", s.rate_limit_chat_repeat)]
    if new_conversation:
        checks.append(("chat-new", ip, s.rate_limit_chat_new_ip))
    _enforce(checks, budget=("ai-global", "all", s.rate_limit_ai_global))


def check_whatsapp(wa_id: str) -> None:
    s = get_settings()
    _enforce([("whatsapp", wa_id, s.rate_limit_whatsapp)], budget=("ai-global", "all", s.rate_limit_ai_global))


def check_public_read(ip: str) -> None:
    _enforce([("public-read", ip, get_settings().rate_limit_public_read)])


def check_admin(ip: str) -> None:
    _enforce([("admin", ip, get_settings().rate_limit_admin_ip)])
