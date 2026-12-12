# AI sales consultant

## What changed and why

The assistant was a general support bot with a short prompt: "be friendly, concise and helpful". It now has the instructions of a showroom sales consultant (`apps/api/app/agents/prompts.py`):

- understands the need before recommending, asks at most one question per reply, and does not repeat questions;
- recommends one to three cars with the reason each fits and the trade-off, in everyday words;
- handles price, mileage and trust objections with facts and an alternative, with no pressure, invented urgency or discounts;
- tells apart general interest, considering a test drive, asking to book, and agreeing to a summary;
- hands over to a person for negotiation, finance approval, complaints and unknown information;
- says it is an AI if asked.

It remains one LangGraph agent for both channels; the graph itself was not changed. The history window grew from 20 to 30 messages so longer sales conversations keep context. Booking is described in `booking-workflow.md`.

## Architecture

```text
website / WhatsApp -> handle_customer_message -> LangGraph agent <-> Gemini
                                                    |
                     inventory, knowledge, handover, booking tools -> database
                     booking summaries and results: written by the backend
```

Before, the model wrote every reply, including booking claims. After, anything that states what will be or was booked comes from stored data.

## Evidence

Two kinds of evidence are kept apart.

**Automated tests (scripted or mock model, not Gemini).** They prove what the backend guarantees. See `final-acceptance-report.md` for counts.

**Real Gemini transcripts** (`transcripts/`). Reproduce with, from `apps/api`:

```powershell
.venv\Scripts\python ..\..\scripts\eval_sales_agent.py
```

The script copies the live inventory (read only) into a throwaway local database, runs every journey through the real conversation service, and writes every attempt, including failures, with the model that answered. `transcripts/run-1-before-strict-gate/` is an earlier partial run kept for the record.

## Limitations

- Model output varies from run to run; transcripts show one run, not a guarantee of wording.
- The Gemini free tier limits requests per minute and per day. When the main model is rate limited the fallback model answers, and if both are, the customer is asked to try again.
- No showroom opening hours, warranty or finance information is loaded unless the owner uploads documents.
- Listings are demo data, and the assistant says so where the listing does.
