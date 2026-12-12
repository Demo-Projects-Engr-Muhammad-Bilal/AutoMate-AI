"""Is a customer message a clear "yes" to the booking summary just shown?

Deliberately strict and fail-closed: every word must be a plain agreement or a harmless
filler. "maybe", "let me think", "okay, tell me more", questions, and "yes, but at 5"
are all refused, and the summary is shown again instead.
"""

import re

_AGREE = {
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "confirm", "confirmed", "correct", "right", "send",
    "submit", "book", "proceed", "ahead", "fine", "perfect", "great", "absolutely", "definitely", "done",
    "haan", "han", "ji", "jee", "theek", "thik", "bilkul", "zaroor", "kardo", "کردو", "ہاں", "جی", "ٹھیک",
}
# Words that agree only when that is what was summarised.
_ACTION_AGREE = {"cancel": {"cancel"}, "change": {"change", "update", "move", "reschedule"}, "new": set()}
_FILLER = {
    "please", "plz", "pls", "kindly", "thanks", "thank", "you", "sir", "it", "that", "this", "the", "a",
    "request", "booking", "test", "drive", "go", "do", "now", "then", "all", "good", "looks", "sounds",
    "is", "its", "thats", "i", "me", "my", "for", "with", "and", "as", "shown", "details", "are", "one", "to",
    "hai", "kar", "do", "dein", "den", "bhai", "بالکل", "ہے", "دیں",
}
_EMOJI_YES = ("👍", "✅")
MAX_WORDS = 14


def is_clear_yes(text: str, action: str = "new") -> bool:
    text = (text or "").strip().lower().replace("'", "").replace("\u2019", "")
    if "?" in text or "؟" in text:
        return False
    words = re.findall(r"\w+", text)
    if not words:
        return text.startswith(_EMOJI_YES) and len(text) <= 4
    if len(words) > MAX_WORDS:
        return False
    agree = _AGREE | _ACTION_AGREE.get(action, set())
    if action == "cancel":
        agree = agree - {"book", "send", "submit"}
    elif "cancel" in words:
        return False
    return any(w in agree for w in words) and all(w in agree or w in _FILLER for w in words)
