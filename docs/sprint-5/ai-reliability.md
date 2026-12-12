# Gemini quota and reliability

| Behaviour | Detail |
|---|---|
| Models | `GEMINI_MODEL`, then `GEMINI_FALLBACK_MODELS` |
| Temporary errors (500, 502, 503, 504) | 2 attempts per model, exponential delay with random jitter, then the next model |
| Quota (429) | No retry. The model is skipped for the delay Google suggests (15 minutes for a daily quota, 60 seconds otherwise) |
| All models out of quota | No call is made; the customer gets `429 ai_rate_limited` with `Retry-After` |
| Missing model (404), network error, empty answer | Next model |
| Permanent errors (400, 401, 403) | No retry, logged as an error naming the settings to check |
| Time limits | 20 s per call; no new call starts after 45 s (`AI_TIME_BUDGET_SECONDS`), so one message can take slightly longer than that |
| Embeddings | 2 attempts for a customer search, 4 while indexing a PDF |

The fallback model receives the same instructions and tools. Booking safeguards are enforced by backend
code (summary, the customer's own "yes", ownership checks), so they do not depend on which model answers.
When every model fails, no assistant message is stored and the customer sees an error; a booking that was
already saved is still reported.

Cooldowns are held in memory by each instance, so a restarted instance tries the primary model once again.

## Evidence

- Automated tests in `apps/api/tests/test_agent_and_llm.py` simulate provider errors: cooldown, no calls
  while everything is exhausted, time budget, identical tools on the fallback, both models failing.
- Live (2026-12-12): normal chat answers from real inventory on the deployed site.
- **Not verified live:** quota exhaustion and fallback. Forcing them would use up the real quota.

Known limitation: the project uses the Gemini free tier, whose daily quota is small. The site-wide
limit of 1500 AI messages a day is a safety cap and is probably higher than that quota.
