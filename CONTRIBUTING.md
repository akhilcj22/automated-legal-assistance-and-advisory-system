# Contributing to ALAAS

Thank you for contributing. ALAAS handles sensitive complaint information and legal-domain content, so changes should be small, testable, privacy-aware, and reviewed before merging.

## Development principles

- Work on a focused branch; do not commit directly to `main`.
- Open a pull request with the supplied checklist.
- Keep secrets, real user data, database files, credentials, and uploaded evidence out of Git.
- Document API changes and keep citizen/admin clients compatible.
- Treat AI output as informational. Do not claim guaranteed legal outcomes or replace professional legal advice.
- Obtain explicit user consent before sharing documents or forwarding complaints.

## Current project layout

- `Backend-code/`: Flask backend and legal-data processing.
- `Frontend code-app/`: citizen and authority Flutter application.
- `Frontend code - admin/`: administration Flutter application.
- `requirements.txt`: Python backend dependencies.
- `.github/workflows/`: automated checks.
- `.github/dependabot.yml`: dependency update configuration.

## Local checks

### Backend

Use Python 3.11 for the current CI baseline. Install CPU-only PyTorch first, then the declared requirements:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python -m pip check
python -m compileall -q Backend-code
```

The current backend still loads external configuration, the BNS spreadsheet, and AI resources during startup. Follow the setup notes in the project documentation and do not commit credentials or private Gmail tokens. Runtime startup and endpoint tests remain part of Phase 0 verification.

### Citizen Flutter app

```bash
cd "Frontend code-app"
flutter pub get
flutter analyze
flutter test
```

### Admin Flutter app

```bash
cd "Frontend code - admin"
flutter pub get
flutter analyze
flutter test
```

## CI checks

Pull requests targeting `main` run:
- Python dependency installation, dependency consistency, and syntax compilation when backend files or backend workflow/dependency files change.
- Flutter analysis and widget tests for both Flutter applications when either client or the Flutter workflow changes.

A passing CI run is necessary but not sufficient: reviewers must also inspect the diff, security implications, data handling, and user-facing behavior.

## Dependency updates

Dependabot checks the root Python dependencies, both Flutter packages, and GitHub Actions weekly. Review update PRs individually, run the applicable CI checks, and avoid blindly accepting major-version changes.

## Pull request expectations

Every PR should explain:
1. The problem being solved.
2. The scope and affected user journeys.
3. Tests and manual verification performed.
4. Security/privacy impact.
5. Configuration, migration, or rollout requirements.
