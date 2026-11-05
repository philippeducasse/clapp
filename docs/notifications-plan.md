# Notifications page plan

Turn the frontend `/reminders` page into `/notifications`. The page aggregates three sources:

1. Reminders (existing `Reminder` model, unchanged)
2. Inbound emails (existing `InboundEmail` model)
3. Email delivery events from Brevo (new `EmailDeliveryEvent` model)

No new generic "notification" model is introduced.

## 1. Reminders stay unchanged

- `Reminder`, its API, scheduling forms, profile reminder tab and organisation reminder cards are untouched.
- The Notifications page reads reminders through the existing reminder API.
- Reminders remain named "Reminders" everywhere outside the new page.

## 2. New `EmailDeliveryEvent` model in `applications.models`

Stores every Brevo webhook event, not just failures.

Fields:

- `profile` FK
- `application` FK, nullable, `related_name="email_delivery_events"`
- `event`: `request`, `delivered`, `opened`, `unique_opened`, `click`, `hard_bounce`, `soft_bounce`, `deferred`, `blocked`, `spam`, `invalid_email`, `error`, `unsubscribed`, etc.
- `message_id`
- `recipient`
- `subject`
- `reason`
- `link`
- `occurred_at`
- `created_at`
- `read_at`
- `dedupe_key` (unique) to ignore webhook retries
- `payload` JSON with the raw Brevo event

Add a shared `FAILURE_EVENTS` set so backend and frontend agree on what counts as a delivery problem.

## 3. Track unread inbound emails

- Add `notification_read_at` to `InboundEmail`.
- Backfill existing rows to `created_at` so the bell is not flooded on deploy.
- New inbound emails start unread.
- Review state (`PENDING_REVIEW`, `UNMATCHED`, `APPROVED`, `DISMISSED`) remains separate from notification read state.

## 4. Notification center API

Add aggregate endpoints that do not need their own model:

- `GET /api/profiles/me/notifications/unread-count/`
  - unread delivered reminders
  - unread `InboundEmail` rows
  - unread failed `EmailDeliveryEvent` rows
- `POST /api/profiles/me/notifications/mark-read/`
  - marks all three sources as read

Add a read API for delivery events:

- `GET /api/email-delivery-events/?application=<id>` for the application detail history
- `GET /api/email-delivery-events/?is_failure=true` for the Notifications page

## 5. Brevo webhook

- When sending an application email via Brevo, add `X-Mailin-custom: clapp:application:<id>`.
- Add `POST /api/webhooks/brevo/`:
  - protected by `BREVO_WEBHOOK_TOKEN`
  - accepts single events or batched arrays
  - stores every event in `EmailDeliveryEvent`
  - resolves the application via `X-Mailin-custom`, then `sent_message_id`, then the `BREVO_PROFILE_EMAIL` profile
  - links the event to the application when possible
  - deduplicates retries
  - returns 2xx for ignored/unknown events so Brevo does not retry forever
- Failure events stay unread and appear in the Notifications page.
- Document the manual Brevo dashboard setup.
- Add `BREVO_WEBHOOK_TOKEN` to settings/env.

## 6. Frontend `/notifications`

- Move `(main)/reminders` to `(main)/notifications`; redirect old `/reminders`.
- Update Navbar bell, breadcrumbs and heading to "Notifications".
- Fetch and merge:
  - reminders
  - inbound emails
  - failed delivery events
- Keep the current `Delivered / Upcoming / Past` grouping:
  - upcoming reminders remain removable
  - delivered reminders keep their current display
  - inbound emails show sender/subject and link to `/inbound-emails`
  - delivery failures show recipient/event/reason and link to the application
- Bell count uses the new aggregate unread count.
- Opening the page calls the aggregate mark-read endpoint.
- Add an "Email activity" section on application details showing all delivery events for that application (sent, delivered, opened, clicked, bounced, deferred, etc.) with timestamps and reasons.

## 7. Tests and verification

Backend:

- webhook stores all event types, correlates to applications, deduplicates and marks failures unread
- inbound emails create unread notifications via `notification_read_at`
- aggregate unread count and mark-read
- delivery-event API filtering
- existing reminder tests remain unchanged

Frontend:

- aggregate feed grouping and item rendering
- notification count/slice/API tests
- application email-activity tests

Run:

```bash
# backend
pytest

# frontend
npm run test:run
npm run lint
npm run type
```

## Notes

Brevo events only cover mail sent through the Brevo relay for `BREVO_PROFILE_EMAIL`. Applications sent through Gmail, Outlook or custom SMTP cannot appear in this event history.
