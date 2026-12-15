# Automated Legal Assistance and Advisory System (ALAAS)

ALAAS is an academic prototype for AI-assisted legal information and complaint-management workflows in India. The repository contains a Flask backend, two Flutter applications (citizen/authority and admin), SQLite persistence, a BNS spreadsheet, and experimental NLP/LLM integrations.

> **Project status:** This is a legacy prototype undergoing a baseline and security review. It is not currently certified or verified for production use, and it must not be relied on as a substitute for a qualified advocate. Do not submit real sensitive complaints or evidence until authentication, authorization, privacy, storage, and operational safeguards have been reviewed and tested.

## Product goals

- Help users understand legal information in accessible language.
- Support complaint registration, evidence management, and status tracking.
- Provide authority workflows for reviewing and updating complaints.
- Explore AI-assisted summarization and retrieval of relevant legal provisions.
- Build toward a bilingual, accessible experience, including Malayalam.

AI-generated explanations must be grounded in authoritative, versioned legal sources, cite those sources, communicate uncertainty, and avoid guaranteeing legal outcomes.

## Current application structure

| Path | Purpose |
|---|---|
| `Backend-code/` | Flask backend and legal-data processing |
| `Frontend code-app/` | Citizen and authority Flutter app |
| `Frontend code - admin/` | Admin Flutter app |
| `Backend-code/BNS_off.xlsx` | BNS spreadsheet used by the current backend |
| `requirements.txt` | Python backend dependencies |
| `.github/workflows/` | GitHub Actions CI |
| `.github/dependabot.yml` | Automated dependency update configuration |
| `docs/` | Technical inventory and product roadmap |

## Technology currently present

- Python and Flask
- SQLite and Flask-SQLAlchemy
- Flutter / Dart
- Sentence Transformers, TF-IDF, FAISS and LangChain
- Groq API integration
- Gmail integration through Simple Gmail

The target architecture and migration strategy are documented in [docs/PRODUCT_ROADMAP.md](docs/PRODUCT_ROADMAP.md). The observed legacy implementation is documented in [docs/CURRENT_STATE.md](docs/CURRENT_STATE.md).

## Development setup

Use Python 3.11 as the initial CI baseline. The backend imports PyTorch and Transformers through its summarization module, so install CPU-only PyTorch before the remaining requirements:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python -m pip check
```

The current backend reads `BNS_off.xlsx` relative to its working directory and initializes Gmail/AI integrations. Its startup and external credential setup have not yet been verified from a clean environment. In particular, the current source still contains placeholder Groq configuration and requires a secure configuration refactor before it can be considered deployable.

The backend entry point is `Backend-code/app.py`. A reliable end-to-end run guide will be added after Phase 0 confirms all required data files, external credentials, model downloads, and startup behavior. Do not commit API keys, Gmail tokens, `.env` files, local databases, or real user evidence.

### Flutter applications

Citizen/authority app:

```bash
cd "Frontend code-app"
flutter pub get
flutter analyze
flutter test
```

Admin app:

```bash
cd "Frontend code - admin"
flutter pub get
flutter analyze
flutter test
```

## CI and dependency updates

GitHub Actions checks Python dependency consistency and syntax, and runs Flutter analysis and widget tests for both apps. Dependabot checks Python, both Flutter packages, and GitHub Actions dependencies weekly.

See [CONTRIBUTING.md](CONTRIBUTING.md) for local verification commands and pull request expectations.

## Roadmap

Development is planned in gated phases:

1. Baseline, reproducible setup, endpoint/client mapping, and verification.
2. Security, authentication, authorization, privacy, and data-handling fixes.
3. Backend modularization and database foundation.
4. Reliable, cited, evaluated legal AI and document analysis.
5. User-facing product experience and complaint workflow improvements.
6. Production readiness, followed by lawyer consultation and other expansion features.

See [docs/PRODUCT_ROADMAP.md](docs/PRODUCT_ROADMAP.md) and the [technical audit issue](https://github.com/akhilcj22/automated-legal-assistance-and-advisory-system/issues/1).

## Original academic project

Originally developed as an academic project by Akhil C J, Avanthika Kakkadan, Deepika P, and Hrithika Pradeep under the guidance of Ms. Divya B at Vimal Jyothi Engineering College, Kerala, India (2025).
