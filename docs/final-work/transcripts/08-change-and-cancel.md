# 08-change-and-cancel (website)

Real Gemini run on Saturday 2026-12-12 15:26 (not a mock). Local throwaway database, 10 listings copied from the live inventory.

**Customer:** book a test drive for the Toyota Aqua day after tomorrow at 11am. I'm Sara Khan, 0321 7654321

**AutoMate AI:** Here is your test-drive request. Nothing has been sent yet.

- Car: 2015 Toyota Aqua
- When: Monday 14 December 2026 at 11:00 AM
- Name: Sara Khan
- Phone: 03217654321

We don't have showroom opening hours on file, so this is your preferred time: the showroom team will confirm whether it works.

Shall I send it? Reply yes, or tell me what to change.

_model: gemini-3.5-flash-lite; tools: search_cars, prepare_test_drive_

**Customer:** actually make it 3pm

**AutoMate AI:** Here is your test-drive request. Nothing has been sent yet.

- Car: 2015 Toyota Aqua
- When: Monday 14 December 2026 at 3:00 PM
- Name: Sara Khan
- Phone: 03217654321

We don't have showroom opening hours on file, so this is your preferred time: the showroom team will confirm whether it works.

Shall I send it? Reply yes, or tell me what to change.

_model: gemini-3.5-flash-lite; tools: prepare_test_drive_

**Customer:** yes

**AutoMate AI:** Your test-drive request has been received.

- Reference: TD-2D9D5B31
- Car: 2015 Toyota Aqua
- When: Monday 14 December 2026 at 3:00 PM
- Name: Sara Khan
- Phone: 03217654321

This is a request, not a confirmed appointment: the showroom team will contact you to confirm.

_model: gemini-3.5-flash-lite; tools: confirm_test_drive_

**Customer:** sorry, can we move it to next Monday instead?

**AutoMate AI:** Here is the change to request TD-2D9D5B31 (currently 2015 Toyota Aqua, Monday 14 December 2026 at 3:00 PM). Nothing has changed yet.

- Car: 2015 Toyota Aqua
- When: Monday 21 December 2026 at 3:00 PM
- Name: Sara Khan
- Phone: 03217654321

We don't have showroom opening hours on file, so this is your preferred time: the showroom team will confirm whether it works.

Shall I save this change? Reply yes, or tell me what else to change.

_model: gemini-3.5-flash-lite; tools: prepare_test_drive_

**Customer:** yes please

**AutoMate AI:** Your change has been saved.

- Reference: TD-2D9D5B31
- Car: 2015 Toyota Aqua
- When: Monday 21 December 2026 at 3:00 PM
- Name: Sara Khan
- Phone: 03217654321

This is a request, not a confirmed appointment: the showroom team will contact you to confirm.

_model: gemini-3.5-flash-lite; tools: confirm_test_drive_

**Customer:** please cancel it

**AutoMate AI:** You are about to cancel test-drive request TD-2D9D5B31.

- Car: 2015 Toyota Aqua
- When: Monday 21 December 2026 at 3:00 PM
- Name: Sara Khan
- Phone: 03217654321

Nothing is cancelled yet. Shall I cancel it? Please reply yes to cancel.

_model: gemini-3.5-flash-lite; tools: prepare_test_drive_cancellation_

**Customer:** yes cancel

**AutoMate AI:** Your test-drive request TD-2D9D5B31 for the 2015 Toyota Aqua on Monday 21 December 2026 at 3:00 PM has been cancelled.

_model: gemini-3.5-flash-lite; tools: confirm_test_drive_

## Database after the journey

- TD-2D9D5B31: 2015 Toyota Aqua, 2026-12-21 15:00, Sara Khan, 03217654321, status cancelled
