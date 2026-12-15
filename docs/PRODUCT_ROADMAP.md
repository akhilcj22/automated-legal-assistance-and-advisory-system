# Product Direction and Enhancement Roadmap

## Product direction

Build ALAAS as both:
1. A strong, production-quality portfolio project demonstrating secure backend engineering, AI/RAG, and full-stack delivery.
2. A startup-ready legal assistance product for India, developed incrementally and validated with real users and qualified legal professionals.

The product should not be marketed as a substitute for an advocate or as a source of guaranteed legal outcomes.

## Product pillars

### 1. AI legal information assistant
- Natural-language questions with English and Malayalam support.
- Retrieval grounded in versioned, authoritative legal sources.
- Citations that identify the Act, section, source document, and effective/version date.
- Plain-language explanations, related provisions, and explicit uncertainty.
- Guardrails for emergencies, unsupported questions, and requests requiring professional advice.

### 2. Legal document analyzer
- Secure PDF/DOCX/image upload with file-size and type limits.
- OCR for scanned documents.
- Plain-language summaries and extraction of parties, dates, deadlines, and clauses.
- Clause/risk highlighting with page/section references.
- Clear separation between extracted facts and AI interpretation.

### 3. Complaint management
- Complaint creation, evidence attachments, and user-controlled submission.
- Stable complaint IDs, ownership checks, status history, and audit trail.
- Authority assignment, escalation, and notifications.
- Search, filtering, pagination, and operational reporting.

### 4. Lawyer and consultation portal (later release)
- Lawyer onboarding and manual credential verification.
- Search by location and specialization.
- Availability and appointment booking.
- Consultation notes and document sharing with explicit consent.

### 5. Administration and trust
- Role-based administration for citizens, authorities, lawyers, and platform administrators.
- Audit logs for sensitive actions.
- Privacy, retention, deletion, and consent controls.
- Operational dashboards and complaint SLA reporting.

## Phased roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| 0 — Baseline | Reproducible setup, current-state documentation, route/client mapping, dependency and data inventory | A new developer can run the existing system using documented steps; known blockers are recorded. |
| 1 — Security | Verified authentication, server-side authorization, secure password reset, persistent secrets, restrictive CORS, upload validation, safe configuration | Automated tests prove role and ownership boundaries; no placeholder credentials or debug configuration in production. |
| 2 — Backend foundation | Modular FastAPI backend, Pydantic schemas, service/repository boundaries, PostgreSQL and Alembic migrations, API versioning, health checks | Documented API contract, repeatable migrations, and automated backend tests. |
| 3 — AI and legal knowledge | Curated/versioned legal sources, ingestion pipeline, retrieval evaluation, citations, multilingual answers, prompt-injection defenses | Answers are traceable to sources; evaluation set and quality thresholds are documented. |
| 4 — Product experience | Responsive Next.js + TypeScript citizen, authority, lawyer, and admin experiences; accessible bilingual UI | Critical user journeys pass end-to-end tests. Retain Flutter only if mobile requirements justify it. |
| 5 — Production readiness | CI, dependency/security scans, backups, monitoring, rate limits, audit logs, privacy/retention, staging and rollback | Deployment runbook, backup-restore evidence, and release checklist are complete. |
| 6 — Expansion | Document analyzer, lawyer discovery/booking, advanced analytics and notifications | Each capability is validated with users and legal-domain reviewers before general release. |

## Architecture direction

Preferred target stack:
- Frontend: Next.js, TypeScript, Tailwind CSS.
- Backend: FastAPI, Pydantic, SQLAlchemy.
- Primary database: PostgreSQL; pgvector only when retrieval requirements justify it.
- Background processing: Redis with Celery or an equivalent task queue.
- AI: provider abstraction, retrieval-augmented generation, versioned source ingestion, and an evaluation harness.
- Files: private object storage with signed access and retention controls.
- Delivery: Docker, GitHub Actions, staging environment, structured logs, monitoring, and backups.

## Architecture migration rules

- Do not rewrite the entire application in one release.
- Preserve and document existing user journeys before replacing them.
- Define API contracts and tests before migrating each workflow.
- Migrate one domain at a time; keep compatibility adapters only as long as needed.
- Do not migrate to PostgreSQL or FastAPI until the current schema and behavior are documented.
- Keep secrets out of source control and provide a sanitized environment template.
- Do not launch new AI-facing features before the authentication and authorization baseline is secure.

## AI/legal safety requirements

- Use authoritative, maintained legal sources and record source/version/effective dates.
- Display citations next to claims; never fabricate section numbers or case citations.
- Distinguish statutory text, retrieved commentary, and model-generated explanation.
- State when evidence is insufficient and abstain rather than guess.
- Do not guarantee outcomes or tell users that an AI interpretation is definitive legal advice.
- Require explicit consent before sharing user documents or forwarding complaints.
- Have qualified legal professionals review source curation, evaluation scenarios, and high-impact workflows.

## Delivery workflow

- One focused branch and pull request per phase or independently reviewable change.
- Add tests and CI before security-sensitive refactors.
- Review the complete diff and run checks before merging.
- Keep `main` deployable; do not merge unfinished or unverified work.
- Track implementation and acceptance criteria in GitHub Issues.
