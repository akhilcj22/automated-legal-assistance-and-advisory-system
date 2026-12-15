# Phase 1.2 — Resource-level ownership

## Ownership rules

- Citizen identity is reloaded from the signed token subject and the citizen complaint query is scoped to that account's username. The API ignores identity headers and never trusts a username supplied in the request body.
- Authority identity is reloaded from the signed token subject. Active complaint queue reads and status updates are scoped by the authority's stable database ID.
- Evidence reports are scoped to the authority ID that created them. An authority cannot list, open, or retrieve another authority's report image.
- Admin forwarding resolves the selected authority name to exactly one database record and stores its ID on the processed complaint. Duplicate/ambiguous names are rejected instead of silently assigning to the first match.
- Authority login rejects duplicate names rather than authenticating an arbitrary matching row.

## Existing database migration

The backend performs additive SQLite migrations for:
- `processed_email.authority_id`
- `processed_email.user_complaint_id`
- `report.authority_id`

Existing name-only processed-email assignments are temporarily readable only when the authority name is unique. When an authority updates one of those complaints, the record is migrated to the stable authority ID. If multiple authority accounts share a name, legacy rows remain hidden until an admin reassigns them.

Existing evidence reports have no trustworthy owner metadata. They remain inaccessible through the authority API until an administrator has reviewed and assigned ownership; the migration deliberately does not guess an owner.

## Complaint-to-queue linkage

Citizen-submitted complaints are linked to their processing queue entry using `user_complaint_id` when the database complaint-processing path creates the processed email. Admin and authority status changes update that exact citizen complaint, rather than selecting the first complaint with a matching sender.

Gmail-originated messages do not receive a citizen complaint link unless a trusted mapping exists.

## Verification

The backend test suite includes isolated SQLAlchemy tests proving:
- Authority ID filters do not expose another authority's rows.
- Legacy name fallback is only enabled by the caller when the name is unique.
- Citizen complaint filters return only the authenticated user's records.
- Evidence report filters return only the creating authority's records.

This phase does not yet complete private evidence storage, strict upload validation, password recovery, rate limiting, notification transaction/outbox handling, or production release readiness.
