# Company Assessment test plan

## Scope and evidence

Backend pytest covers CSV and weighted grading, scheduling, Flask APIs, acceptance, permissions, PostgreSQL constraints and migration guards, concurrency, task logic and placement regressions. Vitest exercises Vue components with jsdom, fake timers, fresh Pinia and mocked transport. These layers do not establish browser-to-server integration.

The former Playwright run failed all ten journeys at the shared **Publish Assessment** step. Browser automation is outside the current scope. The failure did not establish a publication defect or verify any downstream journey. The user reported 179 backend passes locally in 33.60 seconds. With the regenerated test lockfile, clean installs and all 28 component tests passed on Ubuntu under WSL using Node 22.22.2 and npm 11.21.3. Hosted CI remains unverified. Matrix IDs are requirements, not counts of independent tests or verified passes.

## PostgreSQL safety and local backend runs

Use Python 3.13 (local example 3.13.7) and an existing disposable local PostgreSQL database named `meridian_test`. Provision a dedicated non-superuser role with CONNECT and CREATE on this database only. Do not grant access to application databases. From Windows, the repository Compose mapping is **127.0.0.1:5434 → 5432**. PostgreSQL inside the container listens on 5432. CI uses loopback port 5432. The fixture accepts loopback only. Do not point it at forwarded remote services.

Run from the repository root in a fresh PowerShell session. Use the actual test role and a test-only password. Keep secrets out of source, terminal output and logs.

```powershell
# Create once if missing
py -3.13 -m venv .venv-assessment
.\.venv-assessment\Scripts\Activate.ps1
python -m pip install -r src/backend/requirements.txt
python -m pip install tzdata
$env:APP_ENV = 'testing'
$env:TEST_DB_NAME = 'meridian_test'
$env:TEST_DB_USER = 'meridian_test_user'
$env:TEST_DB_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Test-only password' -AsSecureString)).Password
$env:DB_HOST = '127.0.0.1'
$env:DB_PORT = '5434'

# Full run or select a category below
python -m pytest tests/backend -v
python -m pytest tests/backend/unit -v
python -m pytest tests/backend/integration -v
python -m pytest tests/backend/acceptance -v
python -m pytest tests/backend/security -v
python -m pytest tests/backend/database -v
python -m pytest tests/backend/concurrency -v
python -m pytest tests/backend/tasks -v
python -m pytest tests/backend/regression -v
```

The harness requires explicit database variables before imports, disables dotenv and selects testing mode. Database workflows use random assessment_test_* schemas with a schema-only search path. The harness verifies the engine, database and current schema before teardown. PostgreSQL rolls back failed setup DDL. The migration tests start with empty schemas and invoke real Alembic operations, including b146ff39ad72 to d38bc2fa7e61 and a refused downgrade. Recheck revision pins when adding migrations. Independent request clients and application contexts give racing threads separate sessions. Normal teardown drops only the generated schema. After interruption, a fresh run uses a new name. Have the test database owner inspect any orphaned test schemas after confirming the run stopped. Never delete a database to recover.

The default world uses two Applied students, a closed drive, Kolkata time on 2032-01-15, a 2.5-mark MCQ and a 3-mark MSQ with a cutoff of 3. Active publishes, started begins an attempt, released submits and delayed adds five minutes before release. The task tests call the service directly and check worker delegation without a live broker.

## Frontend installation and runs

Use Node **22.22.2 or later in 22.x** and npm **11.x** for local and CI runs. The test manifest also permits 24.15.0+ in 24.x or 26+. Node 22.19.0 is below the observed minimum. Vue Test Utils 2.6.0 pulls js-beautify 2.0.3, which pulls nopt 10.0.1 and then abbrev 5.0.0. Both latter packages impose this engine range independently of browser automation.

The test lockfile includes Windows and Linux bindings for Rolldown and Lightning CSS. When updating dependencies, check that `@rolldown/binding-linux-x64-gnu` and `lightningcss-linux-x64-gnu` have their own package entries. Listing them only under optional dependencies can break npm ci on Ubuntu. Keep peer checks enabled.

```powershell
node --version
npm --version
npm --prefix src/frontend ci
Push-Location tests
npm ci --engine-strict --legacy-peer-deps=false
npm test -- frontend/unit/StudentExam.spec.js frontend/unit/AssessmentResult.spec.js
npm test
npm audit
Pop-Location
npm --prefix src/frontend audit
npm --prefix src/frontend audit --omit=dev
```

If the Linux bindings are missing, regenerate the test lock from `tests/package.json` in a clean temporary directory without an existing lock or node_modules, using `npm install --package-lock-only --ignore-scripts --legacy-peer-deps=false`. Review the changes and verify both platforms before replacing the project lock.

## Outstanding audit and CI work

The December 22 local installation reports counted seven high and one critical app-tree findings and five moderate test-tree findings. These are historical totals. Advisory entries and affected-package counts differ because dependencies can propagate findings.

- The app lock includes axios 1.18.1 and follow-redirects 1.16.0. Logs include request handling, prototype pollution, redirect and denial-of-service advisories. Some apply to Node adapters. The browser bundle's reachability was not evaluated.
- Other app-tree entries include @vue/server-renderer 3.5.39, nanoid 3.3.15, postcss 8.5.15 and source-map-js 1.2.1. Their presence in the dependency tree does not prove runtime exposure.
- Development-only Vite 8.1.0 falls in the logged critical range for GHSA-p4f5-76q4-ffq7 (8.0.0 through versions below 8.1.7). The app config binds to all interfaces. Keep the dev server off untrusted networks pending a reviewed upgrade and fresh audit.
- The legacy test tree reported glob 13.0.7 and minimatch 10.2.6 pattern-handling advisories through formatting tools. Review the regenerated tree even after browser removal.

No app dependency refresh or forced overrides were applied. Compatible resolutions need lock generation, separate full and production-only audits and regression checks. No advisory is verified resolved. Audits remain manual.

## GitHub Actions

[Workflow step names and local commands](../TESTING_GUIDELINES.md#backend-tests-job) match the eight directories above. Feature pushes (`feature/**`) and PRs targeting main run the Backend Tests and Frontend Build jobs. PRs add Docker Compose Integration. A separate main push or manual main dispatch reuses the PR checks and then archives both commit-tagged images as `meridian-images-<commit SHA>` without publishing or deploying.

Backend Tests uses Python 3.13 and the ephemeral PostgreSQL 18 service at 127.0.0.1:5432. Its CI-only bootstrap role owns meridian_test and can create and remove fixture schemas. Each directory runs once. Additional Backend Tests covers any other test_*.py files, including those at the root. After setup, later categories still run on test failure, which remains fatal. Download **backend-test-report** from the run summary for available category XML, even after a failure.

The app build retains its own npm ci. With `tests/package-lock.json` present, the Frontend Build job uses Node 22.22.2+ within 22.x and npm 11, runs npm ci with strict engines and peer resolution enabled, and runs **Frontend Component Tests** using the complete Vitest configuration. Available JUnit XML uploads as **frontend-test-report** even after a test failure. Installation or test failures fail the job. Report and image retention is seven days.

## Manual browser checks

Use synthetic accounts in a disposable environment. For every journey below, verify the company owns the drive, applications are closed with applicants, the draft contains valid questions and publication succeeds after confirmation. Record failures before continuing. Use separate student and company sessions. Check keyboard focus, narrow screens, actual colors, scroll and layout stability as well as the manual rows below. Repeat offline recovery, cross-tab conflicts, reloads and account changes in a real browser. Real scheduler outages, network partitions and all possible race orderings remain outside automated coverage.

## Traceability matrix

The final column links related checks or identifies manual work. Shared test descriptions summarize several assertions. Partial rows specify what still needs verification.

### UT

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| UT01 | Upload valid MCQ CSV | Accepted | [`test_csv_valid_rows_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT02 | Upload valid MSQ CSV | Accepted | [`test_csv_valid_rows_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT03 | Upload mixed MCQ and MSQ | Accepted | [`test_csv_valid_rows_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT04 | Upload empty CSV | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT05 | Upload header-only CSV | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT06 | Incorrect CSV header | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT07 | Missing marks column | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT08 | Missing question text | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT09 | Missing answer options | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT10 | Duplicate answer options | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT11 | Invalid question type | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT12 | MCQ with multiple correct answers | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT13 | MSQ with only one correct answer | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT14 | Invalid answer labels | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT15 | Repeated answer labels | Rejected | [`test_csv_error_identifies_row`](../tests/backend/unit/test_csv_validation.py) |
| UT16 | CSV containing quoted commas | Accepted | [`test_csv_bom_quotes_and_case_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT17 | CSV containing programming symbols | Accepted | [`test_csv_bom_quotes_and_case_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT18 | CSV containing Unicode characters | Accepted | [`test_csv_bom_quotes_and_case_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT19 | Invalid UTF-8 encoding | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT20 | CSV exceeding 1 MiB | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT21 | Exactly 250 questions | Accepted | [`test_csv_valid_rows_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT22 | More than 250 questions | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT23 | Exactly one question | Accepted | [`test_csv_valid_rows_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT24 | Malformed CSV quoting | Rejected | [`test_csv_invalid_file_rejected`](../tests/backend/unit/test_csv_validation.py) |
| UT25 | Case-sensitive answer options | Preserved | [`test_csv_bom_quotes_and_case_preserved`](../tests/backend/unit/test_csv_validation.py) |
| UT26 | Integer marks | Accepted | [`test_marks_exact`](../tests/backend/unit/test_marks_validation.py) |
| UT27 | Decimal marks such as 0.5 and 2.5 | Accepted | [`test_marks_exact`](../tests/backend/unit/test_marks_validation.py) |
| UT28 | Individual zero-mark question | Accepted | [`test_marks_exact`](../tests/backend/unit/test_marks_validation.py) |
| UT29 | Negative marks | Rejected | [`test_marks_invalid`](../tests/backend/unit/test_marks_validation.py) |
| UT30 | Empty marks | Rejected | [`test_marks_invalid`](../tests/backend/unit/test_marks_validation.py) |
| UT31 | Alphabetic marks | Rejected | [`test_marks_invalid`](../tests/backend/unit/test_marks_validation.py) |
| UT32 | NaN or Infinity | Rejected | [`test_marks_invalid`](../tests/backend/unit/test_marks_validation.py) |
| UT33 | Exactly four decimal places | Accepted | [`test_marks_exact`](../tests/backend/unit/test_marks_validation.py) |
| UT34 | More than four decimal places | Rejected | [`test_marks_invalid`](../tests/backend/unit/test_marks_validation.py) |
| UT35 | Marks exceeding database capacity | Rejected | [`test_marks_invalid`](../tests/backend/unit/test_marks_validation.py) |
| UT36 | Calculate weighted maximum | Correct sum | [`test_weighted_maximum_and_optional_cutoff`](../tests/backend/unit/test_marks_validation.py) |
| UT37 | Passing mark exceeding maximum | Rejected | [`test_invalid_configuration_rejected`](../tests/backend/unit/test_marks_validation.py) |
| UT38 | Passing mark equal to maximum | Accepted | [`test_weighted_maximum_and_optional_cutoff`](../tests/backend/unit/test_marks_validation.py) |
| UT39 | Optional passing mark omitted | Accepted | [`test_weighted_maximum_and_optional_cutoff`](../tests/backend/unit/test_marks_validation.py) |
| UT40 | Assessment containing only zero marks | Existing behavior accepts a zero maximum without a cutoff. Score and percentage are both zero. | [`test_weighted_maximum_and_optional_cutoff`](../tests/backend/unit/test_marks_validation.py)<br>[`test_round_once_and_zero`](../tests/backend/unit/test_assessment_grading.py) |
| UT41 | Correct MCQ | Full marks | [`test_mcq_marked_exact_only`](../tests/backend/unit/test_assessment_grading.py) |
| UT42 | Incorrect MCQ | Zero | [`test_mcq_marked_exact_only`](../tests/backend/unit/test_assessment_grading.py) |
| UT43 | Unanswered MCQ | Zero | [`test_mcq_marked_exact_only`](../tests/backend/unit/test_assessment_grading.py) |
| UT44 | MSQ with all correct selections | Full marks | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT45 | MSQ with two of three correct selections | Two-thirds marks | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT46 | MSQ with one of three correct selections | One-third marks | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT47 | MSQ with one correct and one incorrect selection | Zero | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT48 | MSQ with all correct plus one incorrect selection | Zero | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT49 | MSQ containing only incorrect selections | Zero | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT50 | Unanswered MSQ | Zero | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT51 | Correct options selected in different order | Same score | [`test_msq_partial_credit`](../tests/backend/unit/test_assessment_grading.py) |
| UT52 | Decimal-weighted MCQ | Correct decimal score | [`test_mcq_marked_exact_only`](../tests/backend/unit/test_assessment_grading.py) |
| UT53 | Decimal-weighted MSQ | Correct proportional score | [`test_round_once_and_zero`](../tests/backend/unit/test_assessment_grading.py) |
| UT54 | Marked-for-review answered question | Graded normally | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| UT55 | Marked-for-review unanswered question | Zero | [`test_mcq_marked_exact_only`](../tests/backend/unit/test_assessment_grading.py) |
| UT56 | Calculate overall percentage | Correct percentage | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| UT57 | Calculate assessment average | Correct average | [`test_average_half_up_excludes_missing`](../tests/backend/unit/test_assessment_grading.py) |
| UT58 | Repeating decimal partial credit | Correct rounding | [`test_round_once_and_zero`](../tests/backend/unit/test_assessment_grading.py) |
| UT59 | Score equal to cutoff | Qualified | [`test_cutoff_comparison`](../tests/backend/unit/test_assessment_grading.py) |
| UT60 | Score below cutoff | Below Cutoff | [`test_cutoff_comparison`](../tests/backend/unit/test_assessment_grading.py) |
| UT61 | Score above cutoff | Qualified | [`test_cutoff_comparison`](../tests/backend/unit/test_assessment_grading.py) |
| UT62 | Assessment without cutoff | No Cutoff | [`test_cutoff_comparison`](../tests/backend/unit/test_assessment_grading.py) |

### IT

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| IT01 | Approved company creates assessment | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT02 | Unapproved company cannot create assessment | Unapproved company denied | [`test_unapproved_drive_owner_blocked`](../tests/backend/security/test_assessment_permissions.py) |
| IT03 | Create assessment for another company's drive is forbidden | Invalid creation leaves no assessment | [`test_invalid_creation_leaves_no_exam`](../tests/backend/integration/test_company_assessments.py) |
| IT04 | Prevent multiple assessments for the same drive | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT05 | Create assessment with valid scheduling details | Only published exam on scheduled day can start | [`test_schedule_and_publication_guard`](../tests/backend/integration/test_student_assessments.py) |
| IT06 | Reject assessment with a past date | Invalid creation leaves no assessment | [`test_invalid_creation_leaves_no_exam`](../tests/backend/integration/test_company_assessments.py) |
| IT07 | Edit draft assessment | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT08 | Replace questions in draft | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT09 | Recalculate maximum after CSV replacement | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT10 | Invalid replacement preserves original questions | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT11 | Delete draft assessment | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT12 | Recreate assessment after draft deletion | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT13 | Prevent editing published assessment | Publication requires closed intake and applicants, published content locked | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT14 | Prevent deleting published assessment | Publication requires closed intake and applicants, published content locked | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT15 | Preview uploaded questions and answer keys | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| IT16 | Prevent publishing without applicants | Publication requires closed intake and applicants, published content locked | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT17 | Prevent publishing while applications remain open | Publication requires closed intake and applicants, published content locked | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT18 | Publish after application deadline | Publication requires closed intake and applicants, published content locked | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT19 | Publish after manually closing drive | Closed fixture permits publishing. Manually check the close button workflow. | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT20 | Prevent publishing the same assessment twice | Publication requires closed intake and applicants, published content locked | [`test_publication_guards`](../tests/backend/integration/test_company_assessments.py) |
| IT21 | Applied student can view scheduled assessment | Only published exam on scheduled day can start | [`test_schedule_and_publication_guard`](../tests/backend/integration/test_student_assessments.py) |
| IT22 | Non-applicant cannot access assessment | Unauthorized access denied without mutation | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| IT23 | Student cannot access questions before publication | Only published exam on scheduled day can start | [`test_schedule_and_publication_guard`](../tests/backend/integration/test_student_assessments.py) |
| IT24 | Student cannot start before scheduled date | Only published exam on scheduled day can start | [`test_schedule_and_publication_guard`](../tests/backend/integration/test_student_assessments.py) |
| IT25 | Student starts assessment on scheduled date | Only published exam on scheduled day can start | [`test_schedule_and_publication_guard`](../tests/backend/integration/test_student_assessments.py) |
| IT26 | Attempt created successfully | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT27 | Refresh restores existing attempt | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT28 | Resume restores previously saved answers | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT29 | Student saves MCQ answer | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT30 | Student saves MSQ answer | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT31 | Student clears existing answer | Cleared answers are persisted on submit. Check autosave of clear separately. | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT32 | Student marks question for review | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT33 | Student removes review flag | Submission persists an empty review list. Manually verify standalone unmark after refresh. | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT34 | Review flags persist after refresh | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT35 | Reject invalid question IDs | Invalid payload leaves revision and answers unchanged | [`test_invalid_save_is_atomic`](../tests/backend/integration/test_student_assessments.py) |
| IT36 | Reject invalid answer selections | Invalid payload leaves revision and answers unchanged | [`test_invalid_save_is_atomic`](../tests/backend/integration/test_student_assessments.py) |
| IT37 | Submit completed examination | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT38 | Submit examination with unanswered questions | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT39 | Prevent second attempt | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT40 | Prevent answer modification after submission | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| IT41 | Score generated after submission | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT42 | Immediate result publication | Completed status recovers immediate result | [`test_lost_submission_recovered_by_status`](../tests/backend/integration/test_assessment_results.py) |
| IT43 | Delayed result publication | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT44 | Score hidden from student before release | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT45 | Score visible after release | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT46 | Results saved permanently | Fresh session retains exact weights, answers and score | [`test_fractional_attempt_reload`](../tests/backend/database/test_assessment_constraints.py) |
| IT47 | Assessment appears in student history | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT48 | Results appear on company dashboard | Results API returns both grades. Verify live dashboard wiring manually. | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT49 | Company average score calculated correctly | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py) |
| IT50 | Qualification statistics calculated correctly | Score hidden until release, then 3.5/5.5 and 63.64%, company mean 3 and history stable | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py)<br>[`statistics, sort, filter and search preserve applicant details`](../tests/frontend/unit/AssessmentResults.spec.js) |
| IT51 | Previous assessment results remain unchanged | Delayed history retains score and migration preserves legacy data. No longitudinal browser check. | [`test_release_and_lightweight_results`](../tests/backend/integration/test_assessment_results.py)<br>[`test_upgrade_preserves_legacy_and_guards_downgrade`](../tests/backend/database/test_assessment_migrations.py) |
| IT52 | Student without attempt receives Missed status after closure | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |

### BL

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| BL01 | Every applicant can participate regardless of company preference | Two Applied students can start independently. Other preference permutations are unverified. | [`test_independent_timers_and_midnight`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL02 | Assessment is available only on the selected calendar day | Only published exam on scheduled day can start | [`test_schedule_and_publication_guard`](../tests/backend/integration/test_student_assessments.py)<br>[`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL03 | Publishing an assessment does not start individual timers | No attempt before start, independent deadlines survive refresh | [`test_independent_timers_and_midnight`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL04 | Opening examination instructions does not start an attempt | Schedule, instructions, resume and weighted history match state | [`scheduled, open, resume and weighted history`](../tests/frontend/unit/DashboardAssessments.spec.js)<br>[`test_independent_timers_and_midnight`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL05 | Timer starts when student begins examination | No attempt before start, independent deadlines survive refresh | [`test_independent_timers_and_midnight`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL06 | Different students receive independent timers | No attempt before start, independent deadlines survive refresh | [`test_independent_timers_and_midnight`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL07 | Refreshing does not reset examination duration | No attempt before start, independent deadlines survive refresh | [`test_independent_timers_and_midnight`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL08 | Late-starting students receive only time remaining before midnight | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL09 | Examination closes permanently at midnight | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL10 | Expired attempts automatically receive grades | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py)<br>[`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BL11 | Students who never started are marked Missed | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL12 | Students cannot take the examination twice | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py) |
| BL13 | Review flags do not affect grading | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL14 | Focus losses do not affect marks | Midnight freezes saved score, logs focus separately and marks absentees Missed | [`test_late_start_saved_review_and_activity`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL15 | Qualification does not automatically shortlist | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL16 | Below-cutoff status does not automatically reject | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL17 | Qualified applicant can be shortlisted | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL18 | Qualified applicant can be rejected | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL19 | Below-cutoff applicant can be manually shortlisted | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL20 | Below-cutoff applicant can be rejected | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL21 | No shortlist or rejection before assessment completion | Decision refused and application unchanged | [`test_decisions_blocked_until_release`](../tests/backend/integration/test_application_decisions.py) |
| BL22 | No decision during an active attempt | Decision refused and application unchanged | [`test_decisions_blocked_until_release`](../tests/backend/integration/test_application_decisions.py) |
| BL23 | No decision before configured result release | Decision refused and application unchanged | [`test_decisions_blocked_until_release`](../tests/backend/integration/test_application_decisions.py)<br>[`test_both_actions_available_at_release`](../tests/backend/integration/test_application_decisions.py) |
| BL24 | Rejection requires a valid reason | Invalid reason refused | [`test_rejection_requires_note`](../tests/backend/integration/test_application_decisions.py)<br>[`test_reason_private_and_cache_invalidated`](../tests/backend/integration/test_rejection_reasons.py) |
| BL25 | Rejection is permanent for the particular drive | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL26 | Rejection does not prevent applying to other drives | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL27 | Student can view their rejection reason | Owner retrieves trimmed note, unrelated responses omit it | [`test_reason_private_and_cache_invalidated`](../tests/backend/integration/test_rejection_reasons.py) |
| BL28 | Rejected student retains assessment score and qualification | Only the manual action changes Applied, with grade intact and rejection final for this drive | [`test_manual_decision_preserves_grade`](../tests/backend/acceptance/test_assessment_workflows.py) |
| BL29 | Shortlisted applicant can proceed to interview | Interview and selection proceed to chosen offer response | [`test_offer_journey_with_and_without_exam`](../tests/backend/regression/test_placement_workflow.py) |
| BL30 | Existing drives without assessments retain normal recruitment workflow | Interview and selection proceed to chosen offer response | [`test_offer_journey_with_and_without_exam`](../tests/backend/regression/test_placement_workflow.py) |

### ST

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| ST01 | Unauthenticated user cannot access assessment APIs | Anonymous start, submission and company read are denied. Other routes require separate review. | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST02 | Student cannot create assessments | Unauthorized access denied without mutation | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST03 | Company cannot take student assessments | Unauthorized access denied without mutation | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST04 | Unauthorized company cannot edit another assessment | Unauthorized access denied without mutation | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST05 | Unauthorized company cannot view another company's results | Unauthorized access denied without mutation | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST06 | Student cannot view another student's score | Partial. Bob gets 404 for his own missing result while Alice is active. Check isolation after Alice submits separately. | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST07 | Student cannot view another student's rejection reason | Owner retrieves trimmed note, unrelated responses omit it | [`test_reason_private_and_cache_invalidated`](../tests/backend/integration/test_rejection_reasons.py) |
| ST08 | Student cannot modify another student's answers | Bob cannot save without his own attempt and Alice’s answer map stays empty. | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST09 | Student API responses never contain answer keys | Selected student payloads exclude nested answer keys. | [`test_nested_student_responses_exclude_keys`](../tests/backend/security/test_assessment_permissions.py) |
| ST10 | Client-provided scores cannot override backend grading | Server controls grade and identity, response marked private | [`test_student_payload_cannot_override_grade_or_identity`](../tests/backend/security/test_assessment_permissions.py) |
| ST11 | Invalid or missing CSRF token is handled correctly | Invalid body or security context rejected without writing | [`test_invalid_request_no_write`](../tests/backend/security/test_assessment_permissions.py) |
| ST12 | Invalid session cannot submit answers | Stale session denied | [`test_invalidated_session_cannot_submit`](../tests/backend/security/test_assessment_permissions.py) |
| ST13 | Account switching cannot restore another user's answers | Previous account draft inaccessible | [`account change removes the previous unsaved draft`](../tests/frontend/unit/StudentExam.spec.js)<br>[`test_invalid_request_no_write`](../tests/backend/security/test_assessment_permissions.py) |
| ST14 | Assessment responses prevent sensitive browser caching | Student status and result responses set private and no-store. | [`test_student_payload_cannot_override_grade_or_identity`](../tests/backend/security/test_assessment_permissions.py) |
| ST15 | Rejection reasons containing HTML render as plain text | Private text fetched on demand, escaped, retried and dismissed | [`lazy popup, failure, retry, plain text, X and account change`](../tests/frontend/unit/RejectionReason.spec.js) |
| ST16 | Company-owned activity history remains protected | Unauthorized access denied without mutation | [`test_isolation_forbidden_access`](../tests/backend/security/test_assessment_permissions.py) |
| ST17 | Invalid JSON requests are handled gracefully | Invalid body or security context rejected without writing | [`test_invalid_request_no_write`](../tests/backend/security/test_assessment_permissions.py) |
| ST18 | Direct API requests cannot bypass decision restrictions | Decision refused and application unchanged | [`test_decisions_blocked_until_release`](../tests/backend/integration/test_application_decisions.py) |

### DB

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| DB01 | Assessment persists after creation | One draft, exact preview, atomic replacement and successful recreation | [`test_draft_replacement_atomic_and_recreatable`](../tests/backend/integration/test_company_assessments.py) |
| DB02 | Questions are associated with the correct assessment | Fresh session retains exact weights, answers and score | [`test_fractional_attempt_reload`](../tests/backend/database/test_assessment_constraints.py) |
| DB03 | Assessment-drive uniqueness constraint | Constraint failure rolls back without corrupting original rows | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB04 | Attempt-application uniqueness constraint | Constraint failure rolls back without corrupting original rows | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB05 | Question position uniqueness constraint | Constraint failure rolls back without corrupting original rows | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB06 | Weighted marks retain decimal precision | Fresh session retains exact weights, answers and score | [`test_fractional_attempt_reload`](../tests/backend/database/test_assessment_constraints.py) |
| DB07 | Negative question marks violate database constraints | Constraint failure rolls back without corrupting original rows | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB08 | Submitted score persists across new database sessions | Fresh session retains exact weights, answers and score | [`test_fractional_attempt_reload`](../tests/backend/database/test_assessment_constraints.py) |
| DB09 | Review flags persist in the database | Fresh session retains exact weights, answers and score | [`test_fractional_attempt_reload`](../tests/backend/database/test_assessment_constraints.py) |
| DB10 | Activity events persist correctly | One event survives rollback of a duplicate insert. | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB11 | Duplicate activity event IDs are prevented | Constraint failure rolls back without corrupting original rows | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB12 | Rejection reason persists correctly | Owner retrieves trimmed note, unrelated responses omit it | [`test_reason_private_and_cache_invalidated`](../tests/backend/integration/test_rejection_reasons.py) |
| DB13 | Historical assessment records are protected from deletion | Deleting an application with an attempt raises 23001. Both rows and grade survive rollback. | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB14 | Failed transactions roll back properly | Constraint failure rolls back without corrupting original rows | [`test_database_rejects_invalid_state`](../tests/backend/database/test_assessment_constraints.py) |
| DB15 | Fresh database migration reaches latest revision | Head revision and weighted column exist | [`test_fresh_schema_reaches_head`](../tests/backend/database/test_assessment_migrations.py) |
| DB16 | Existing one-mark questions retain their value after migration | Historic scores and unit weights survive, unsafe rollback refused | [`test_upgrade_preserves_legacy_and_guards_downgrade`](../tests/backend/database/test_assessment_migrations.py) |
| DB17 | Historical scores survive weighted assessment migration | Historic scores and unit weights survive, unsafe rollback refused | [`test_upgrade_preserves_legacy_and_guards_downgrade`](../tests/backend/database/test_assessment_migrations.py) |
| DB18 | Unsafe migration downgrade is prevented | Guard raises the specified RuntimeError. Revision and fractional score survive. | [`test_upgrade_preserves_legacy_and_guards_downgrade`](../tests/backend/database/test_assessment_migrations.py) |

### CT

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| CT01 | Simultaneous attempt creation creates only one attempt | One attempt per student application | [`test_parallel_start_unique`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT02 | Multiple students start simultaneously | One attempt per student application | [`test_parallel_start_unique`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT03 | Simultaneous submissions cannot generate duplicate results | Duplicate writes leave one consistent revision, grade or event | [`test_duplicate_writes_serialized`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT04 | Older autosave cannot overwrite newer answers | Single attempt retains latest answers and review state, stale or final writes denied | [`test_resume_clear_and_revision_conflict`](../tests/backend/integration/test_student_assessments.py)<br>[`test_duplicate_writes_serialized`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT05 | Conflicting browser tabs trigger revision conflict handling | Conflict prompts explicit reconciliation | [`revision conflict requires a choice and review`](../tests/frontend/unit/StudentExam.spec.js) |
| CT06 | Concurrent shortlist and reject requests preserve consistent status | One decision wins and status agrees with remarks | [`test_concurrent_decisions_single_winner`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT07 | Concurrent assessment publication requests | One coherent published paper survives | [`test_publish_versus_edit_atomic`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT08 | Save request near examination expiry | Expired writes cannot change saved credit | [`test_deadline_rejects_concurrent_write`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT09 | Manual submission and automatic expiry occurring simultaneously | Expired writes cannot change saved credit | [`test_deadline_rejects_concurrent_write`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT10 | Duplicate activity requests do not increase focus count | Duplicate writes leave one consistent revision, grade or event | [`test_duplicate_writes_serialized`](../tests/backend/concurrency/test_assessment_concurrency.py) |
| CT11 | Interrupted submission can recover | Status resolves uncertain submission once | [`lost submit response recovers without a duplicate attempt`](../tests/frontend/unit/StudentExam.spec.js)<br>[`test_lost_submission_recovered_by_status`](../tests/backend/integration/test_assessment_results.py) |
| CT12 | Failed autosave retries correctly | Pending edits survive failure and warn before navigation | [`failed save retries, warns, survives remount and reconnects`](../tests/frontend/unit/StudentExam.spec.js) |
| CT13 | Network reconnection restores correct examination state | Reconnection retries current revision | [`online event resumes a paused save without resetting revision`](../tests/frontend/unit/StudentExam.spec.js) |
| CT14 | Pending answers survive temporary network failures | Red at five minutes, editing paused until server confirmation | [`server timer turns red then waits for authoritative expiry and retries`](../tests/frontend/unit/StudentExam.spec.js)<br>[`failed save retries, warns, survives remount and reconnects`](../tests/frontend/unit/StudentExam.spec.js) |
| CT15 | Concurrent CSV replacement and publication remain consistent | One coherent published paper survives | [`test_publish_versus_edit_atomic`](../tests/backend/concurrency/test_assessment_concurrency.py) |

### BT

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| BT01 | Expired individual attempt is finalized | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT02 | Entire assessment closes at midnight | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT03 | Completed attempts are not graded again | Manual submission preserved while due assessments close | [`test_multiple_papers_keep_manual_submission`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT04 | Non-expired attempts remain active | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT05 | Only successfully saved answers are graded at expiry | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT06 | Repeated expiration tasks are idempotent | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT07 | Multiple expired assessments are processed correctly | Manual submission preserved while due assessments close | [`test_multiple_papers_keep_manual_submission`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT08 | Expiration works when student closes the browser | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT09 | Delayed result release uses correct submission time | Only due attempts finalized once from saved answers at deadline | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py) |
| BT10 | Due assessments are processed after scheduler downtime | Service processes overdue work after a clock jump. Verify real scheduler restart manually. | [`test_closed_browser_overdue_jobs_idempotent`](../tests/backend/tasks/test_assessment_expiration.py)<br>[`test_celery_task_delegates`](../tests/backend/tasks/test_assessment_expiration.py) |

### FE

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| FE01 | CSV template downloads with eight correct columns | Template link decodes to the required header. Actual download is manual. | [`required upload, exact template and creation payload`](../tests/frontend/unit/DriveAssessment.spec.js) |
| FE02 | Assessment creation form validates required fields | Required attributes present. Browser-native validation remains manual. | [`required upload, exact template and creation payload`](../tests/frontend/unit/DriveAssessment.spec.js) |
| FE03 | Draft editing displays correct existing values | Existing title is prefilled and can be changed. Check other fields manually. | [`draft preview, update and publish`](../tests/frontend/unit/DriveAssessment.spec.js) |
| FE04 | Company question preview displays marks | Draft values and marks shown, edits and publication sent | [`draft preview, update and publish`](../tests/frontend/unit/DriveAssessment.spec.js) |
| FE05 | Dashboard displays scheduled assessment date | Schedule, instructions, resume and weighted history match state | [`scheduled, open, resume and weighted history`](../tests/frontend/unit/DashboardAssessments.spec.js) |
| FE06 | Start button disabled before assessment availability | Schedule, instructions, resume and weighted history match state | [`scheduled, open, resume and weighted history`](../tests/frontend/unit/DashboardAssessments.spec.js) |
| FE07 | Examination instructions appear correctly | Schedule, instructions, resume and weighted history match state | [`scheduled, open, resume and weighted history`](../tests/frontend/unit/DashboardAssessments.spec.js) |
| FE08 | Individual countdown displays correctly | Red at five minutes, editing paused until server confirmation | [`server timer turns red then waits for authoritative expiry and retries`](../tests/frontend/unit/StudentExam.spec.js) |
| FE09 | Timer turns red during final five minutes | Red at five minutes, editing paused until server confirmation | [`server timer turns red then waits for authoritative expiry and retries`](../tests/frontend/unit/StudentExam.spec.js) |
| FE10 | Previous and Next navigation works | Navigation, question colors, saved state and final confirmation match progress | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE11 | Submit button appears only on final question | Navigation, question colors, saved state and final confirmation match progress | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE12 | Answered questions appear green | Answered button gets btn-success. Inspect rendered green manually. | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE13 | Review questions appear orange | Review button gets marked-question. Inspect rendered orange manually. | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE14 | Unanswered questions retain default styling | Navigation, question colors, saved state and final confirmation match progress | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE15 | Saved indicator appears correctly | Navigation, question colors, saved state and final confirmation match progress | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE16 | Unsaved answers trigger navigation warning | Pending edits survive failure and warn before navigation | [`failed save retries, warns, survives remount and reconnects`](../tests/frontend/unit/StudentExam.spec.js) |
| FE17 | Submission confirmation displays unanswered count | Navigation, question colors, saved state and final confirmation match progress | [`selection, review, navigation, clear and final confirmation`](../tests/frontend/unit/StudentExam.spec.js) |
| FE18 | Result publication countdown works | Countdown replaced by grade and reason control | [`pending result counts down then reveals weighted grade and reason control`](../tests/frontend/unit/AssessmentResult.spec.js) |
| FE19 | Assessment history displays weighted marks | Schedule, instructions, resume and weighted history match state | [`scheduled, open, resume and weighted history`](../tests/frontend/unit/DashboardAssessments.spec.js) |
| FE20 | Decision buttons hidden before result availability | Actions follow eligibility | [`applicant details remain visible when eligibility is %s`](../tests/frontend/unit/Applicants.spec.js)<br>[`no decisions for unavailable %s`](../tests/frontend/unit/AssessmentResults.spec.js) |
| FE21 | Both decision buttons appear after eligibility | Actions follow eligibility | [`applicant details remain visible when eligibility is %s`](../tests/frontend/unit/Applicants.spec.js)<br>[`manual decision row %i %s`](../tests/frontend/unit/AssessmentResults.spec.js) |
| FE22 | Rejection dialog validates mandatory reason | Blank and oversized notes blocked, valid note trimmed | [`trimmed required note, limit, busy and cancellation`](../tests/frontend/unit/RejectApplicantDialog.spec.js) |
| FE23 | Rejection reason opens in a modal popup | Private text fetched on demand, escaped, retried and dismissed | [`lazy popup, failure, retry, plain text, X and account change`](../tests/frontend/unit/RejectionReason.spec.js)<br>[`pending result counts down then reveals weighted grade and reason control`](../tests/frontend/unit/AssessmentResult.spec.js)<br>[`only rejected records with notes offer a popup and retain offer statuses`](../tests/frontend/unit/ApplicationHistory.spec.js)<br>[`only rejected records with notes offer a popup and retain offer statuses`](../tests/frontend/unit/PlacementHistory.spec.js) |
| FE24 | Long rejection reasons are scrollable | Scroll through a 2,000-character note and keep Close reachable. | Manual browser check |
| FE25 | Closing rejection modal does not resize table rows | Compare row heights before opening and after closing the reason dialog. | Manual browser check |
| FE26 | Rejection modal closes using X | Private text fetched on demand, escaped, retried and dismissed | [`lazy popup, failure, retry, plain text, X and account change`](../tests/frontend/unit/RejectionReason.spec.js) |
| FE27 | Rejection modal handles failed requests | Private text fetched on demand, escaped, retried and dismissed | [`lazy popup, failure, retry, plain text, X and account change`](../tests/frontend/unit/RejectionReason.spec.js) |
| FE28 | Company result filtering and sorting work | Counts match, order and visible rows follow filters | [`statistics, sort, filter and search preserve applicant details`](../tests/frontend/unit/AssessmentResults.spec.js) |
| FE29 | Company results refresh without resetting filters | Search survives polling. Verify other filters manually. | [`poll retains search`](../tests/frontend/unit/DriveAssessment.spec.js) |
| FE30 | Assessment components render correctly on mobile devices | Check exam, controls, results and dialogs on a narrow screen with no clipped actions. | Manual browser check |

### E2E (manual only)

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| E2E01 | Create drive → Apply → Publish assessment → Complete → Qualify → Shortlist | Qualified grade persists after manual shortlisting. | Manual browser check |
| E2E02 | Complete assessment → Qualify → Reject → View rejection reason | Rejected applicant alone can open the saved note in student history. | Manual browser check |
| E2E03 | Complete assessment → Below cutoff → Manual shortlist | Below-cutoff applicant can be shortlisted. | Manual browser check |
| E2E04 | Complete assessment → Below cutoff → Reject | Rejection requires a note and leaves the below-cutoff grade intact. | Manual browser check |
| E2E05 | Start examination → Save answers → Refresh → Resume → Submit | Reload restores saved answers and original deadline. Submit once. | Manual browser check |
| E2E06 | Start examination → Mark for review → Submit → Verify marks | Marked answer earns normal credit. | Manual browser check |
| E2E07 | Start examination → Timer expires → Automatic grading | Only saved choices count at expiry. | Manual browser check |
| E2E08 | Never start examination → Assessment expires → Missed | No attempt appears as Missed after midnight. | Manual browser check |
| E2E09 | Submit examination → Delayed results → Result becomes available | Score hidden until release, visible afterwards. | Manual browser check |
| E2E10 | Shortlist → Interview → Selection → Accept offer | Accepted offer persists in history. | Manual browser check |

### RT

| ID | Scenario and input | Expected outcome | Evidence or manual check |
|---|---|---|---|
| RT01 | Student registration and login | Registration, approval, login and drive administration succeed | [`test_registration_approval_login_and_drive`](../tests/backend/regression/test_placement_workflow.py) |
| RT02 | Company registration and approval | Registration, approval, login and drive administration succeed | [`test_registration_approval_login_and_drive`](../tests/backend/regression/test_placement_workflow.py) |
| RT03 | Drive creation and approval | Registration, approval, login and drive administration succeed | [`test_registration_approval_login_and_drive`](../tests/backend/regression/test_placement_workflow.py) |
| RT04 | Student eligibility validation | Eligible application succeeds once | [`test_eligibility_and_duplicate_applications`](../tests/backend/regression/test_placement_workflow.py) |
| RT05 | Student drive application | Eligible application succeeds once | [`test_eligibility_and_duplicate_applications`](../tests/backend/regression/test_placement_workflow.py) |
| RT06 | Duplicate application prevention | Eligible application succeeds once | [`test_eligibility_and_duplicate_applications`](../tests/backend/regression/test_placement_workflow.py) |
| RT07 | Existing drives without assessments | Interview and selection proceed to chosen offer response | [`test_offer_journey_with_and_without_exam`](../tests/backend/regression/test_placement_workflow.py) |
| RT08 | Interview scheduling | Interview and selection proceed to chosen offer response | [`test_offer_journey_with_and_without_exam`](../tests/backend/regression/test_placement_workflow.py) |
| RT09 | Student selection | Interview and selection proceed to chosen offer response | [`test_offer_journey_with_and_without_exam`](../tests/backend/regression/test_placement_workflow.py) |
| RT10 | Offer acceptance and rejection | Interview and selection proceed to chosen offer response | [`test_offer_journey_with_and_without_exam`](../tests/backend/regression/test_placement_workflow.py) |
| RT11 | Application history | Owner retrieves trimmed note, unrelated responses omit it | [`test_reason_private_and_cache_invalidated`](../tests/backend/integration/test_rejection_reasons.py) |
| RT12 | Administrative dashboard | Registration, approval, login and drive administration succeed | [`test_registration_approval_login_and_drive`](../tests/backend/regression/test_placement_workflow.py) |
| RT13 | Existing health endpoints | Healthy response | [`test_application_health`](../tests/backend/integration/test_app.py)<br>[`test_blueprint_health`](../tests/backend/regression/test_placement_workflow.py) |
| RT14 | Existing authentication protections | Protected request denied | [`test_protected_endpoints_reject_unauthenticated_users`](../tests/backend/integration/test_app.py) |

### Additional boundaries

The suite also covers a file exactly at the size limit, invalid settings, halfway rounding, zero scores, legacy records without notes, account changes, nested response privacy, task delegation and listener cleanup. See the corresponding CSV, marks, grading, eligibility, rejection, permission, expiration and StudentExam files in the inventory.
