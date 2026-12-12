# 06-booking (website)

Real Gemini run on Saturday 2026-12-12 14:35. Local throwaway database, 10 listings.

**Customer:** tell me about the Kia Picanto

**AutoMate AI:** We currently have a used 2020 Kia Picanto hatchback in dark blue-grey with an automatic transmission and 41,000 km on the odometer, priced at PKR 3,450,000. 

Please note that this is a demo listing, meaning the model year is unconfirmed and the details are placeholder values from third-party listings. 

Would you like to see photos of this car?

_tools: search_cars_

**Customer:** nice, I'd like to test drive it

**AutoMate AI:** That's easy to arrange. What day and time would work best for you?

_tools: prepare_test_drive (refused)_

**Customer:** tomorrow

**AutoMate AI:** What time tomorrow would you prefer for the test drive?

_tools: prepare_test_drive (refused)_

**Customer:** 4pm

**AutoMate AI:** What is your name?

_tools: prepare_test_drive (refused)_

**Customer:** Ahmed Raza

**AutoMate AI:** Since you're messaging from the website, could you please share your phone number so the showroom team can reach you to confirm the booking?

_tools: prepare_test_drive (refused)_

**Customer:** 0300 1234567

**AutoMate AI:** Here is the summary for your test drive request:

- Car: 2020 Kia Picanto
- Date: Sunday 13 December 2026
- Time: 4:00 PM
- Name: Ahmed Raza
- Phone: 0300 1234567

Shall I send this request?

_tools: prepare_test_drive_

**Customer:** yes send it

**AutoMate AI:** Your test drive request has been submitted with reference TD-1283EB77 for Sunday, 13 December 2026 at 4:00 PM. 

The showroom team will review the details and contact you to confirm the appointment.

_tools: prepare_test_drive, confirm_test_drive_

**Customer:** is it confirmed now?

**AutoMate AI:** Not yet. Your request (reference TD-1283EB77) is currently received and waiting for the showroom team to review and confirm it with you.

_tools: get_test_drive_requests_

## Database after the journey

- TD-1283EB77: 2020 Kia Picanto, 2026-12-13 16:00, Ahmed Raza, 03001234567, status new
