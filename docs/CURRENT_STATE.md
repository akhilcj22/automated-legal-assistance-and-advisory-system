# Current-State Technical Inventory

> Review type: source-level repository inspection. Runtime startup, endpoint behavior, Flutter builds, and deployment have not yet been verified.

## Product scope observed

ALAAS is intended to support:
- Citizen complaint registration and status tracking.
- Authority access to assigned complaints and complaint status updates.
- Administrative management of users, authorities, and complaints.
- Email-based complaint intake and processing.
- AI-assisted complaint summarization and matching against a BNS spreadsheet.
- A legal question-answering assistant.
- Evidence/image submission.

## Current application structure

| Area | Current implementation | Notes |
|---|---|---|
| Backend | Flask application in `Backend-code/app.py` | Large, monolithic module; approximately 1,140 lines in the reviewed snapshot. |
| Additional backend module | `Backend-code/proceed.py` | T5-based summarization helper. |
| Citizen/authority client | `Frontend code-app/` | Flutter application; Dart SDK constraint `^3.7.0`. |
| Admin client | `Frontend code - admin/` | Separate Flutter application; Dart SDK constraint `^3.7.0`. |
| Database | SQLite via Flask-SQLAlchemy, plus direct SQLite/SQLAlchemy usage | Database access patterns should be consolidated. |
| Legal dataset | `Backend-code/BNS_off.xlsx` is present in the repository | Backend currently opens `BNS_off.xlsx` using a relative path. |
| AI/search | Groq client, Sentence Transformers, TF-IDF, LangChain and FAISS imports | Configuration and startup dependencies need correction and verification. |

## Backend route inventory

The reviewed backend includes routes or route families for:
- Email inbox/processing and status updates: `/emails`, `/update_status/<email_id>`, `/reload`.
- Summary/debugging: `/get_summary`, `/debug`.
- Administration: `/api/admin/login`, `/add_authority`, `/get_authorities`, `/complaints`.
- Citizen accounts and complaints: `/register_user`, `/login_user`, `/verify_user`, `/reset_password`, `/register_complaint`, `/view_user_complaints`.
- Authority workflows: `/login_authority`, `/view_authority_complaints`, `/update_authority_complaint_status`.
- Legal assistant: `/ask`.

This is an initial inventory, not a complete API contract. Phase 0 should map every route to its request/response schema and Flutter caller.

## Risks and verification items

### Security and access control
- The reviewed source contains placeholder/hardcoded credential configuration. Do not reuse any committed credential; rotate any real credential that may have been exposed.
- Flask's secret key is generated randomly at process startup, which invalidates sessions after a restart.
- CORS is enabled broadly with default configuration.
- Debug mode is enabled in the development run block.
- Some workflows identify users/authorities through request headers. Every protected operation must instead derive identity from a verified server-side session or token and enforce role/ownership checks.
- Password reset must require a verified, expiring, single-use reset challenge; username knowledge alone is not proof of identity.
- Evidence uploads need strict type/size validation, safe filenames, and controlled storage.

### Reliability and maintainability
- Backend startup reads the BNS spreadsheet by a relative path and loads AI models during module import. This makes startup sensitive to the working directory, network/model availability, and memory.
- The root requirements file does not list every imported dependency (including `langchain-text-splitters`, `transformers`, and `torch` in the reviewed files).
- Complaint resolution and notification code needs targeted tests for complaint identity and database connection/transaction lifecycle.
- SQLite ORM and direct database access are mixed.
- The two Flutter apps need a shared, environment-based API configuration approach; hardcoded localhost/LAN URLs are not suitable for deployed builds.

### Quality and delivery
- No GitHub Actions workflow was found in the reviewed repository snapshot.
- Existing Flutter widget tests appear to be starter tests; meaningful backend and workflow tests are still required.
- Root setup documentation does not accurately describe all current file paths and runtime dependencies.
- Dependency versions are largely unpinned.

## Phase 0 verification checklist

- [ ] Confirm Python version and install dependencies in a clean virtual environment.
- [ ] Reconcile imports against `requirements.txt`; identify optional/heavy model dependencies.
- [ ] Confirm the exact BNS spreadsheet path and required columns/sheet name.
- [ ] Verify whether Gmail integration requires local credentials and document setup without committing secrets.
- [ ] Start the backend from the documented working directory and record reproducible steps.
- [ ] Enumerate every Flask route, HTTP method, request fields, response shape, auth requirement, and Flutter caller.
- [ ] Run citizen and admin Flutter dependency resolution, static analysis, and builds where supported.
- [ ] Capture representative happy-path and failure-path behavior for registration, login, complaint submission, authority update, and AI query.
- [ ] Add a sanitized `.env.example` only after the actual configuration variables are confirmed.
- [ ] Record unresolved blockers before beginning security changes.

## Safety boundary

ALAAS should provide legal information and administrative workflow support, not claim to replace a qualified advocate. AI-generated legal explanations must show authoritative source references, indicate uncertainty, and be reviewed before being relied on for legal decisions. Complaint submission or forwarding must remain an explicit user-authorized action.
