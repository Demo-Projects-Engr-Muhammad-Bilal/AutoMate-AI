# 10-bad-details (website)

Real Gemini run on Saturday 2026-12-12 15:08 (not a mock). Local throwaway database, 10 listings copied from the live inventory.

**Customer:** I want to drive the Nissan Kicks yesterday at 5pm

**AutoMate AI:** Since yesterday has already passed, we can schedule your test drive for a future date instead. Would you like to set it up for today or another day?

_model: gemini-3.5-flash-lite; tools: search_cars, prepare_test_drive (refused)_

**Customer:** ok tomorrow evening then

**AutoMate AI:** Could you please let me know your name?

_model: gemini-3.5-flash-lite; tools: prepare_test_drive (refused)_

**Customer:** 6pm. my name is Bilal and number is 123

**AutoMate AI:** The contact number "123" seems a bit short. Could you please share your full phone number so we can reach you about the test drive?

_model: gemini-3.5-flash-lite; tools: prepare_test_drive (refused)_

**Customer:** 0333 5556667

**AutoMate AI:** Here is your test-drive request. Nothing has been sent yet.

- Car: 2022 Nissan Kicks
- When: Sunday 13 December 2026 at 6:00 PM
- Name: Bilal
- Phone: 03335556667

We don't have showroom opening hours on file, so this is your preferred time: the showroom team will confirm whether it works.

Shall I send it? Reply yes, or tell me what to change.

_model: gemini-3.5-flash-lite; tools: prepare_test_drive_

**Customer:** yes

**AutoMate AI:** Your test-drive request has been received.

- Reference: TD-943B58BF
- Car: 2022 Nissan Kicks
- When: Sunday 13 December 2026 at 6:00 PM
- Name: Bilal
- Phone: 03335556667

This is a request, not a confirmed appointment: the showroom team will contact you to confirm.

_model: gemini-3.5-flash-lite; tools: confirm_test_drive_

## Database after the journey

- TD-943B58BF: 2022 Nissan Kicks, 2026-12-13 18:00, Bilal, 03335556667, status new
