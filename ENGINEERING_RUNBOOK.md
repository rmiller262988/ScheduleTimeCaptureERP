# Workforce App Engineering Runbook

Date: 2026-04-08
Audience: Engineering, SRE, and DevOps

## 1. System Overview

- Runtime: FastAPI service
- Background processing: Celery task workers
- Data: SQLAlchemy with PostgreSQL target support
- Billing: Stripe checkout + webhook pipeline
- Cache: Redis for subscription status lookups
- Deployment target: Azure Container Apps + Azure Container Registry

## 2. Repository Pipelines

### 2.1 CI Workflow

File: `.github/workflows/pr-quality.yml`

Checks:

1. Ruff lint
2. Pytest test suite
3. Docker build validation
4. Bicep template validation (`acr.bicep`, `containerapp.bicep`)

### 2.2 CD Workflow

File: `.github/workflows/deploy-azure-containerapp.yml`

Flow:

1. Quality gate (lint + tests + Bicep validation)
2. Azure OIDC login
3. Resource group and ACR deployment (Bicep)
4. ACR image build and push
5. Container App deployment (Bicep)
6. Post-deploy health check (`/healthz`)
7. Automatic rollback to previous active revision on health check failure

## 3. Required GitHub Configuration

### 3.1 Secrets

- `AZURE_CLIENT_ID`
- `AZURE_TENANT_ID`
- `AZURE_SUBSCRIPTION_ID`

### 3.2 Repository Variables

- `AZURE_RESOURCE_GROUP`
- `AZURE_LOCATION`
- `ACR_NAME`
- `IMAGE_NAME`
- `CONTAINER_APP_NAME`
- `CONTAINER_ENV_NAME`

### 3.3 Branch/Environment Controls

- Require CI checks on `main`
- Use protected `production` environment for deployment approvals

## 4. Standard Release Procedure

1. Merge approved PR to `main`.
2. CI quality workflow completes successfully.
3. Deployment workflow runs automatically.
4. Verify deployment job health check success.
5. Confirm endpoint status and logs.

## 5. Rollback Procedure

Rollback is automatic in workflow when post-deploy health fails.

Manual fallback procedure:

1. List revisions for the Container App.
2. Activate previously healthy revision.
3. Set traffic weight to previous revision = 100.
4. Confirm `/healthz` and critical endpoint behavior.

## 6. Operational Checks After Deployment

1. `GET /healthz` returns `{"status": "ok"}`.
2. Auth token endpoint and protected route function correctly.
3. Stripe webhook endpoint receives and processes events.
4. Redis cache reads/writes are functioning.
5. Error rates and latency remain within expected limits.

## 7. Current Test Baseline

- Latest recorded automated tests: 103 passed
- Latest recorded coverage: 92.04%
- Latest hardening areas validated:
  - RBAC route enforcement
  - DB-backed auth and password reset flow
  - persisted schedule/time/payroll route behavior

## 8. Remaining Pre-Production Hardening Tasks

1. Execute load/stress/soak tests and capture p95/p99 latency.
2. Run real sandbox contract tests for ADP, Workday, Paychex, and Stripe.
3. Add dependency and container vulnerability scanning gates.
4. Validate backup/restore and incident response drills.

## 9. Useful Local Commands

- Run tests: `pytest -q`
- Run lint: `ruff check .`
- Build image: `docker build -t workforce-api:local .`
- Deploy helper script: `./deploy_to_acr_and_containerapp.sh <rg> <location> <acr> <image> <tag>`

## 10. Ownership Guidance

- Engineering: feature correctness and test coverage
- DevOps/SRE: deployment reliability, observability, rollback readiness
- Security: secret management, vulnerability policy gates, access controls

## 11. Release Checklist Template

- Use `RELEASE_CHECKLIST_TEMPLATE.md` for every release.
- Create a versioned copy per release (example: `RELEASE_CHECKLIST_2026-04-07_v1.3.0.md`).

## 12. Jira-Ready Delivery Backlog

### 12.1 Sprint 1 - End-User MVP

#### Story S1-1: Self-service sign-up and verification

- Points: 5
- Description: Enable end users to register and verify accounts before accessing protected features.
- Acceptance Criteria:
  - User can register with username/password.
  - Verification token is generated and sent via configured delivery channel.
  - Unverified users cannot access protected routes.
  - Verification endpoint activates account and returns success response.

#### Story S1-2: Password reset end-user flow

- Points: 3
- Description: Provide complete forgot/reset password experience for end users.
- Acceptance Criteria:
  - User can request a reset token with username/email.
  - Reset token expires in 15 minutes.
  - Password reset confirmation invalidates old password.
  - Reset request and completion events are auditable.

#### Story S1-3: Employee shift view

- Points: 5
- Description: Let employees view assigned shifts for current and upcoming periods.
- Acceptance Criteria:
  - Employee can fetch own shifts by date range.
  - Shift data includes id, location, start/end time, and status.
  - Empty state returns 200 with an empty list.
  - UI displays today and upcoming shifts.

#### Story S1-4: Clock-in/clock-out UX completion

- Points: 5
- Description: Complete user-facing time tracking with robust feedback.
- Acceptance Criteria:
  - Employee can clock in and clock out from UI.
  - Duplicate open entries are prevented.
  - Clock-out without an open entry returns actionable error.
  - Time entry list reflects latest status immediately.

#### Story S1-5: Manager schedule create/edit

- Points: 8
- Description: Provide manager/admin schedule management experience.
- Acceptance Criteria:
  - Manager/admin can create and edit schedules.
  - Employee role receives 403 for manager-only schedule actions.
  - Validation prevents invalid schedule windows.
  - Persisted schedule changes are visible to assigned users.

#### Story S1-6: Manager approval queue (basic)

- Points: 8
- Description: Enable manager workflow for time entry approvals.
- Acceptance Criteria:
  - Manager can list pending approvals.
  - Manager can approve/reject with optional reason.
  - Employee can view updated approval status.
  - Status transitions are recorded in audit history.

- Sprint 1 Total: 34 points

### 12.2 Sprint 2 - Operational Maturity

#### Story S2-1: Payroll preview drill-down

- Points: 5
- Description: Provide period-level and employee-level payroll preview details.
- Acceptance Criteria:
  - Manager/admin can view totals and employee breakdown.
  - Gross estimate is computed from persisted hours and rates.
  - API returns deterministic totals for same period input.
  - Unauthorized roles receive 403.

#### Story S2-2: Notification center

- Points: 8
- Description: Add in-app notifications and event-triggered outbound notifications.
- Acceptance Criteria:
  - Notification events generated for schedule changes, approvals, and password resets.
  - User can list and mark notifications read/unread.
  - Delivery failures are retried and logged.
  - Basic notification preferences are persisted.

#### Story S2-3: Error UX hardening

- Points: 3
- Description: Improve end-user clarity for common failure states.
- Acceptance Criteria:
  - API errors map to user-readable messages.
  - Frontend handles auth/permission/server states consistently.
  - Internal stack traces are not exposed to end users.

#### Story S2-4: Audit timeline visibility

- Points: 5
- Description: Allow users/managers to view relevant activity timelines.
- Acceptance Criteria:
  - User can view own activity events.
  - Manager can view team activity with role-appropriate access.
  - Event payload includes actor, action, entity, and timestamp.
  - Pagination and date filters are supported.

#### Story S2-5: Session/device management

- Points: 5
- Description: Provide basic account session visibility and revocation controls.
- Acceptance Criteria:
  - User can list active sessions/devices.
  - User can revoke selected sessions.
  - Revoked sessions lose access to protected endpoints.
  - Session revocation action is audited.

- Sprint 2 Total: 26 points

### 12.3 Sprint 3 - Enterprise Go-Live Gate

#### Story S3-1: Integration sandbox contract tests

- Points: 8
- Description: Validate partner API compatibility in realistic environments.
- Acceptance Criteria:
  - Contract tests run against vendor sandbox or replay fixtures.
  - Breaking schema/contract changes fail CI.
  - Retry/backoff behavior validated for transient failures.

#### Story S3-2: Security scanning gates in CI

- Points: 5
- Description: Enforce dependency and container security quality gates.
- Acceptance Criteria:
  - Dependency and container scans run in CI.
  - High-severity vulnerabilities block merge/deploy.
  - Exception workflow exists with explicit expiration.

#### Story S3-3: Performance qualification and SLO sign-off

- Points: 8
- Description: Validate scale behavior and sign off service-level objectives.
- Acceptance Criteria:
  - Load tests cover auth, schedules, time, payroll, and webhook endpoints.
  - p95/p99 latency and error-rate reports are captured.
  - SLO thresholds are documented and approved.

#### Story S3-4: DR and incident drill execution

- Points: 5
- Description: Validate operational readiness for incidents and rollback.
- Acceptance Criteria:
  - Rollback drill executed and timed.
  - Backup/restore drill executed and validated.
  - Incident response path tested with evidence retained.

- Sprint 3 Total: 26 points

### 12.4 Release Cutoff Guidance

1. Internal pilot release may proceed after Sprint 1 if stakeholders accept managed risk.
2. Controlled preproduction readiness should require Sprint 2 and Sprint 3 completion.
3. End-user readiness sign-off should require Sprint 4 completion.
4. Broad production release should require Sprint 5 completion.

### 12.5 Sprint 4 - End-User Readiness and UX Reliability

#### Story S4-1: End-to-end user journey automation

- Points: 8
- Description: Add automated E2E coverage for critical employee and manager workflows.
- Acceptance Criteria:
  - E2E tests cover register/login, clock-in/out, manager approval, payroll preview, password reset, and logout.
  - Test suite runs in CI and publishes pass/fail artifacts.
  - Flaky test threshold and retry policy are documented.

#### Story S4-2: Frontend RBAC and route guard hardening

- Points: 5
- Description: Ensure role-based UI access is enforced consistently with backend RBAC.
- Acceptance Criteria:
  - Employee cannot access manager-only pages through direct URL navigation.
  - Manager/admin navigation and actions remain available.
  - 401/403 API responses show actionable UI messaging.

#### Story S4-3: Approval audit trail and rejection reason policy

- Points: 8
- Description: Capture complete approval lifecycle events for compliance and supportability.
- Acceptance Criteria:
  - Approve/reject actions persist actor, timestamp, status, and reason.
  - Rejection reason is required and returned to employee timeline views.
  - Audit records are queryable by date range and entity id.

#### Story S4-4: Schedule and time history pagination/filtering

- Points: 5
- Description: Make employee and manager list views production-usable under higher data volume.
- Acceptance Criteria:
  - Schedule and time history endpoints support pagination and date filters.
  - Frontend tables expose filter controls and page navigation.
  - Empty/loading/error states are implemented and accessible.

#### Story S4-5: Form/input validation hardening

- Points: 3
- Description: Tighten input constraints to avoid malformed requests and data quality issues.
- Acceptance Criteria:
  - Backend validates period, shift, location, and username with explicit error payloads.
  - Frontend applies matching client-side constraints for fast feedback.
  - Invalid payload tests are added for all updated routes.

#### Story S4-6: Idempotency and duplicate-submit protection

- Points: 5
- Description: Prevent duplicate writes from retries and repeated user actions.
- Acceptance Criteria:
  - Duplicate clock-in and duplicate schedule publish are safely rejected or deduplicated.
  - Approve/reject actions are idempotent for the same entry/state.
  - Frontend disables duplicate action submissions until completion.

#### Story S4-7: Accessibility and mobile usability QA

- Points: 5
- Description: Validate that primary user flows are usable and understandable across devices.
- Acceptance Criteria:
  - Keyboard navigation, focus order, and visible focus states are verified.
  - Color contrast and form validation messaging meet WCAG AA targets for key screens.
  - Mobile viewport QA completed for auth, employee, and manager flows.

- Sprint 4 Total: 39 points

### 12.6 Sprint 5 - Preproduction Security and Operational Gate

#### Story S5-1: Auth endpoint rate limiting and abuse controls

- Points: 5
- Description: Protect auth and reset endpoints from brute-force and abuse patterns.
- Acceptance Criteria:
  - Rate limits enforce per-identity and per-IP thresholds on token and password-reset routes.
  - Backoff/lockout behavior is documented and test-covered.
  - Abuse events are logged with traceable request identifiers.

#### Story S5-2: Security headers, CORS, and token policy finalization

- Points: 5
- Description: Finalize transport and browser security posture for production traffic.
- Acceptance Criteria:
  - Production CORS allowlist is configured and verified.
  - Baseline headers (CSP, HSTS, X-Content-Type-Options) are enforced.
  - Token storage/rotation and expiry behavior are documented in runbooks.

#### Story S5-3: Secrets and configuration hardening

- Points: 5
- Description: Remove remaining dev defaults and centralize runtime secrets management.
- Acceptance Criteria:
  - Secrets are sourced from managed secret store in deploy environments.
  - No default credentials remain in deploy templates or workflow variables.
  - Config validation fails startup for missing required secrets.

#### Story S5-4: Migration safety gate in CI

- Points: 3
- Description: Ensure schema changes are safely deployable before merge/release.
- Acceptance Criteria:
  - CI job runs migration upgrade and downgrade checks in ephemeral database.
  - Migration failures block merge.
  - Migration execution logs are retained as build artifacts.

#### Story S5-5: Observability dashboards and actionable alerting

- Points: 8
- Description: Establish production-grade telemetry and alert response paths.
- Acceptance Criteria:
  - Dashboard includes auth failures, request latency, error rates, and queue health.
  - Alert thresholds are defined for SLO breaches and integration failures.
  - On-call runbook links and escalation path are attached to alerts.

#### Story S5-6: Backup/restore and rollback evidence run

- Points: 5
- Description: Execute and document operational recovery drills before production launch.
- Acceptance Criteria:
  - Backup restore drill completes within target RTO/RPO.
  - Application rollback drill is executed in preproduction.
  - Evidence package is stored with timestamped outputs and owner sign-off.

#### Story S5-7: UAT completion and go-live sign-off package

- Points: 5
- Description: Close release governance with formal user acceptance and launch approvals.
- Acceptance Criteria:
  - UAT scripts executed for employee, manager, and admin personas.
  - All Sev-1/Sev-2 defects are resolved or approved with mitigation.
  - Final go-live checklist is approved by Engineering, Security, and Operations.

- Sprint 5 Total: 36 points

### 12.7 Jira Ticket Mapping and Delivery Sequencing

#### Proposed Ticket Keys

- S4-1 -> WF-401
- S4-2 -> WF-402
- S4-3 -> WF-403
- S4-4 -> WF-404
- S4-5 -> WF-405
- S4-6 -> WF-406
- S4-7 -> WF-407
- S5-1 -> WF-501
- S5-2 -> WF-502
- S5-3 -> WF-503
- S5-4 -> WF-504
- S5-5 -> WF-505
- S5-6 -> WF-506
- S5-7 -> WF-507

#### Dependency Order (Critical Path)

1. WF-405 (validation hardening) -> WF-406 (idempotency)
2. WF-402 (frontend RBAC guards) -> WF-401 (E2E journey automation)
3. WF-403 (approval audit trail) -> WF-401 (E2E journey automation)
4. WF-404 (pagination/filtering) -> WF-401 (E2E journey automation)
5. WF-503 (secrets hardening) -> WF-502 (security headers/CORS finalization)
6. WF-502 (security headers/CORS finalization) -> WF-501 (rate limiting and abuse controls)
7. WF-503 (secrets hardening) -> WF-504 (migration safety gate)
8. WF-501 (rate limiting), WF-504 (migration gate) -> WF-505 (observability/alerting)
9. WF-505 (observability/alerting) -> WF-506 (backup/restore and rollback evidence)
10. WF-401 (E2E), WF-506 (drills), WF-505 (alerts) -> WF-507 (UAT and go-live sign-off)

#### Capacity Recommendation

- Planning assumption: team velocity 18-22 points per 2-week sprint.
- Recommendation: split each sprint section into two execution sprints.

Suggested rollout:

1. Sprint 4A target 20 points:
  - WF-405 (3)
  - WF-402 (5)
  - WF-404 (5)
  - WF-407 (5)
  - Reserve 2 points for defects/chore spillover
2. Sprint 4B target 19 points:
  - WF-406 (5)
  - WF-403 (8)
  - WF-401 (8)
  - Carry-over buffer managed from Sprint 4A reserve
3. Sprint 5A target 18 points:
  - WF-503 (5)
  - WF-502 (5)
  - WF-504 (3)
  - WF-501 (5)
4. Sprint 5B target 18 points:
  - WF-505 (8)
  - WF-506 (5)
  - WF-507 (5)

#### Jira Workflow Recommendation

1. Use `Ready for Dev` only when dependencies above are satisfied.
2. Require linked test evidence artifact for WF-401, WF-505, WF-506, and WF-507.
3. Apply release labels:
  - `release:preprod-gate` for WF-501 through WF-506
  - `release:end-user-ready` for WF-401 through WF-407
  - `release:go-live-signoff` for WF-507

### 12.8 Node 20+ Upgrade Plan for Dev Toolchain Security

Objective: remove remaining dev-only vulnerabilities that require modern toolchain versions.

Current constraint:

- Environment currently runs Node 18.19.x.
- Forced audit remediation upgrades Vite to v8, which requires Node 20.19+ or 22.12+.

Execution plan:

1. Runtime upgrade and guardrails
  - Add `.nvmrc` with `20.19.0` (or newer approved LTS).
  - Add `engines.node` in `frontend/package.json` to `>=20.19.0`.
  - Update CI jobs to use Node 20 before dependency install.
2. Toolchain upgrade
  - Upgrade `vite` to latest secure major.
  - Upgrade `@vitejs/plugin-react` to matching supported range.
  - Upgrade `@typescript-eslint/parser` and `@typescript-eslint/eslint-plugin` to latest secure major.
  - Align TypeScript version to supported range for upgraded eslint tooling.
3. Verification gates
  - Run `npm ci`, `npm audit`, `npm run lint`, `npm run build`, `npm run test:e2e`.
  - Require zero high severity vulnerabilities in both production and dev dependency scans.
4. Rollout
  - Merge behind a dedicated `toolchain/node20-upgrade` change set.
  - Communicate one-time local upgrade steps for developers.
  - Enforce Node version in onboarding/setup docs and CI checks.

Definition of done:

- Frontend runs on Node 20+ in local and CI.
- `npm audit` returns zero high severity vulnerabilities.
- Lint, build, and E2E workflows pass with upgraded toolchain.
