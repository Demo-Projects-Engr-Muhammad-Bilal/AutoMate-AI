# 09-human-handover (website)

Real Gemini run on Saturday 2026-12-12 15:08 (not a mock). Local throwaway database, 10 listings copied from the live inventory.

**Customer:** I want to test drive the Hyundai Tucson this week

**AutoMate AI:** We have a white 2021 Hyundai Tucson available to test drive. Which day this week would suit you best?

_model: gemini-3.5-flash-lite; tools: search_cars, prepare_test_drive (refused)_

**Customer:** actually can I just talk to a real person?

**AutoMate AI:** I have notified our showroom team and a team member will review our conversation and get in touch with you shortly.

_model: gemini-3.5-flash-lite; tools: request_human_handover_

**Customer:** hello? are you there?

_(No AI reply: status is handover; a person handles it.)_

## Database after the journey

- No booking saved.
