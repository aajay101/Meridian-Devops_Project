# Meridian Testing Guidelines

This document defines how developers should run tests, verify builds, and maintain testing standards in the Meridian project.

## 1. Backend and frontend tests

Start at the project root. Follow the [assessment test plan](docs/assessment-test-plan.md) for the complete PowerShell setup, individual pytest categories, audit findings and manual browser checklist.

Use Python 3.13, a dedicated test role and the PostgreSQL database meridian_test. Set APP_ENV, TEST_DB_NAME, TEST_DB_USER, TEST_DB_PASSWORD, DB_HOST and DB_PORT as described in the plan. Windows uses 127.0.0.1 port 5434 for Compose. Internal PostgreSQL and loopback CI use 5432. Never reuse development credentials. Database tests include real migration operations within disposable schemas.

```powershell
python -m pytest tests/backend -v
```

Use Node 22.22.2+ within 22.x and npm 11.x. The frontend application and Vitest use separate lockfiles. Check [Linux compatibility](docs/assessment-test-plan.md#frontend-installation-and-runs) before relying on the component job.

```powershell
npm --prefix src/frontend ci
npm --prefix tests ci --legacy-peer-deps=false
npm --prefix tests test
```

Vitest runs Vue components in jsdom. Manually verify publication, exam recovery, results, rejection feedback and offers in a browser.

## 2. Frontend Build Verification

Navigate to the frontend directory:

```powershell
cd src/frontend
```

Install dependencies:

```powershell
npm ci
```

Build the frontend:

```powershell
npm run build
```

Return to the project root:

```powershell
cd ../..
```

The build must complete successfully without errors.

## 3. Test Directory Structure

Tests should be organized according to their purpose:

- `tests/backend/unit/`: Individual backend functions and components.
- `tests/backend/integration/`: Interactions between backend components and API endpoints.
- `tests/backend/acceptance/`, `security/`, `database/`, `concurrency/`, `tasks/` and `regression/` cover business rules, permissions, persistence, races, expiry and placement workflows.
- `tests/frontend/unit/`: Individual frontend components and functions.
- `tests/backend/conftest.py`: Shared pytest fixtures and test configuration.

## 4. Test Naming Convention

Use descriptive test names following this format:

`test_<what>_<expected>`

Examples:

- `test_application_health_returns_success`
- `test_unauthorized_user_cannot_access_protected_endpoint`
- `test_invalid_input_returns_validation_error`

Test names should clearly communicate the expected behaviour.

## 5. Test Case Requirements

Every newly implemented feature should include relevant test cases covering:

1. **Positive cases:** Verify that the feature works with valid inputs.
2. **Negative cases:** Verify that invalid inputs or unauthorized actions are handled correctly.
3. **Edge cases:** Verify boundary conditions and unusual scenarios.

Tests should verify actual application behaviour rather than simply checking that code executes.

## 6. Pull Request Requirements

Before submitting a pull request, developers must:

1. Run the relevant backend tests locally.
2. Verify that the frontend builds successfully.
3. Add appropriate tests for newly implemented functionality.
4. Ensure Feature CI completes successfully.
5. Review their changes before creating a pull request.
6. Resolve CI failures before requesting a merge.

Pull requests targeting `main` are additionally checked by the Meridian Pull Request CI workflow.

## 7. Test Environment and Security

- Automated tests must use the dedicated test database.
- Production database credentials must never be used for testing.
- Test data must remain separate from development and production data.
- Never commit `.env` files, passwords, API keys, or other sensitive credentials.
- CI workflows use temporary test credentials and isolated environments.
- Tests must not depend on sensitive information stored on a developer's local machine.

## 8. Continuous Integration

Meridian uses GitHub Actions for automated validation.

### Backend Tests job

The same steps appear in Feature CI and Pull Request CI. Main calls Pull Request CI under the verify job. Run the equivalent commands locally after [configuring the test database](docs/assessment-test-plan.md#postgresql-safety-and-local-backend-runs).

| GitHub Actions step | Local command |
|---|---|
| Backend Unit Tests | `python -m pytest tests/backend/unit -v` |
| Backend Integration Tests | `python -m pytest tests/backend/integration -v` |
| Business Logic and Acceptance Tests | `python -m pytest tests/backend/acceptance -v` |
| Security and Authorization Tests | `python -m pytest tests/backend/security -v` |
| Database and Migration Tests | `python -m pytest tests/backend/database -v` |
| Concurrency Tests | `python -m pytest tests/backend/concurrency -v` |
| Background Task Tests | `python -m pytest tests/backend/tasks -v` |
| Regression Tests | `python -m pytest tests/backend/regression -v` |

Additional Backend Tests automatically picks up root-level test_*.py modules and new directories outside these eight trees. Integration includes the original health and unauthenticated-access checks in test_app.py. There is no count threshold or second full-suite run.

After dependency setup, each category runs even if an earlier category failed, unless the run was cancelled. Any failure fails the job. Open the workflow run summary and download **backend-test-report** for per-category JUnit XML files. Upload runs even on failure. An early setup failure may produce no XML.

### Frontend Build job

The production build uses the app lock. The **Frontend Component Tests** step follows the build when tests/package-lock.json exists. If the test lock is absent, CI emits a warning and reports that component tests did not run. A present but invalid lock fails npm ci. The full Vitest command uses tests/vitest.config.js and publishes available JUnit XML as **frontend-test-report** even on test failure. A failed component suite fails the job. See the [assessment plan](docs/assessment-test-plan.md#outstanding-audit-and-ci-work) for outstanding advisories, including the Vite development-server finding.

### Triggers and artifacts

- **Meridian Feature CI** runs on pushes to `feature/**`.
- **Meridian Pull Request CI** runs on PRs targeting `main`. It also validates Compose, builds and starts services, applies migrations, checks backend and frontend health and verifies the Nginx proxy.
- **Meridian Main Verification and Images** runs on pushes to `main`, including merges, or a manual dispatch on main. It reuses the PR checks. After they succeed, it builds both images from the same commit and uploads **meridian-images-<commit SHA>** containing meridian-images.tar.gz. Images have commit tags. There is no registry push or deployment.

All artifacts request seven days of retention. Enable Actions and allow the referenced GitHub actions and artifact storage. No additional repository secrets are required. To enforce PR gates, require Backend Tests, Frontend Build and Docker Compose Integration in the main branch ruleset.
