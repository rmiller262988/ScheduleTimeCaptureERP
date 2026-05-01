# Pre-Production Release Checklist

Date: 2026-04-10
Target environment: Pre-production
Status: Pending environment verification and sign-off

## 1. Release Metadata

- [ ] Release version:
- [ ] Release date/time window:
- [ ] Change ticket / work item IDs:
- [ ] Release owner:
- [ ] Approvers:
- [x] Target environment: Pre-production
- [ ] Rollback owner:

## 2. Scope and Risk

- [x] Scope summary documented (features, fixes, migrations)
- [ ] Breaking changes documented
- [ ] Risk level assigned (Low / Medium / High)
- [ ] User impact and comms plan documented

Notes:

- Scope is supported by [PRODUCTION_READINESS_SUMMARY.md](PRODUCTION_READINESS_SUMMARY.md) and workflow/template changes in this repo.
- Breaking-change and comms decisions still need explicit owner confirmation.

## 3. Code and Quality Gate

- [ ] PR approvals complete
- [ ] Branch protection checks passed
- [x] CI lint passed
- [x] CI tests passed
- [x] Coverage threshold passed
- [x] Docker build validation passed
- [x] Bicep validation passed

Evidence:

- Local lint: passed (`ruff check .`)
- Local smoke test: passed (`./.venv/bin/python smoke_test.py`)
- Local tests: passed (`./.venv/bin/python -m pytest`)
- Current total tests: 103 passed
- Current coverage gate: passed

## 4. Security and Compliance

- [ ] Secrets/credentials stored in approved secret manager only
- [x] Dependency vulnerability scan reviewed
- [x] Container image vulnerability scan reviewed
- [x] RBAC and least-privilege access reviewed
- [ ] Audit requirements satisfied

Notes:

- Dependency and container scans are enforced in [pr-quality.yml](.github/workflows/pr-quality.yml) and [deploy-azure-containerapp.yml](.github/workflows/deploy-azure-containerapp.yml).
- Secret storage and audit sign-off still require environment-side validation.

## 5. Data and Integration Readiness

- [x] Database migration impact reviewed
- [ ] Migration rollback plan validated
- [ ] Backup/restore checkpoints confirmed
- [x] Vendor integration contracts verified (ADP/Workday/Paychex)
- [ ] Stripe webhook/test event verification complete

Notes:

- Alembic migration execution is wired into deploy.
- Contract regression tests exist and a live sandbox probe workflow exists, but live sandbox evidence is still pending.

## 6. Pre-Deployment Verification

- [ ] Release artifact/image tag frozen
- [ ] Deployment variables and secrets verified
- [ ] Azure OIDC credentials verified
- [ ] Production environment approval gate ready
- [ ] On-call and incident channel confirmed

Notes:

- Workflow validation checks for required variables and core secrets at deploy time.
- Actual repo/environment configuration still needs confirmation.

## 7. Deployment Execution

- [ ] CD workflow started
- [ ] ACR deployment/build step successful
- [ ] Container App deployment successful
- [ ] Post-deploy health check passed (`/healthz`)
- [ ] Smoke test suite passed

Notes:

- Deployment automation is ready in [deploy-azure-containerapp.yml](.github/workflows/deploy-azure-containerapp.yml).
- Items remain unchecked until a real pre-prod deployment run completes.

## 8. Post-Deployment Validation

- [ ] Auth token and protected route verified
- [ ] Core API endpoints verified
- [ ] Stripe checkout and webhook path verified
- [ ] Payroll export flow verified
- [ ] Logs/metrics/traces show no critical anomalies
- [ ] Error rate and latency within expected thresholds

Notes:

- Post-deploy authenticated smoke validation is wired into the deploy workflow.
- Monitoring and vendor-path evidence still require a real deployment run.

## 9. Rollback and Incident Handling

- [x] Previous active revision recorded
- [x] Automatic rollback behavior validated or observed
- [x] Manual rollback command path validated
- [ ] Incident created if rollback required

Notes:

- Automatic rollback and previous revision capture are implemented in [deploy-azure-containerapp.yml](.github/workflows/deploy-azure-containerapp.yml).
- Manual rollback steps are documented in [ENGINEERING_RUNBOOK.md](ENGINEERING_RUNBOOK.md).

## 10. Sign-Off

- [ ] Engineering sign-off:
- [ ] QA sign-off:
- [ ] Security sign-off:
- [ ] Operations/SRE sign-off:
- [ ] Product/Business sign-off:
- [ ] Release status (Approved / Blocked / Rolled Back):

## 11. Release Evidence

- [ ] Link to CI run:
- [ ] Link to CD run:
- [ ] Link to deployment logs:
- [ ] Link to monitoring dashboard:
- [ ] Link to incident (if any):

## 12. Retrospective Notes

- [ ] What went well:
- [ ] Issues encountered:
- [ ] Follow-up actions and owners:

## Summary

Ready in repo:

- Code quality gates
- Test and coverage gates
- Security scan gates
- Migration execution during deploy
- Container App secret wiring, probes, scaling, health checks, rollback, and authenticated smoke checks

Still required before actual pre-prod go-live:

- Populate and verify Azure/GitHub secrets and variables
- Run the live sandbox probe workflow
- Execute one real pre-prod deployment and capture evidence
- Validate backup/restore and migration rollback with owners
- Complete formal sign-offs

## Owner-Based Action List

### Engineering

- Finalize release version, scope summary, and breaking-change assessment.
- Freeze the release artifact/image tag for the pre-prod candidate.
- Run one real pre-prod deployment and attach CI/CD evidence links.
- Verify Stripe checkout/webhook and payroll export behavior against the deployed environment.

### DevOps / SRE

- Populate and verify GitHub repository variables and deployment secrets.
- Confirm Azure OIDC credentials and protected environment approval configuration.
- Run the live sandbox probe workflow and archive results.
- Confirm monitoring dashboards, alert routing, on-call ownership, and incident channel readiness.
- Validate backup/restore checkpoints and the manual migration rollback path.

### Security

- Confirm secrets are stored only in the approved secret management path.
- Review dependency scan and container scan results from CI.
- Sign off on RBAC / least-privilege posture and audit requirements.

### QA

- Review the current 103-pass test baseline and smoke-test results.
- Validate the pre-prod deployment outputs against expected API behavior.
- Confirm no release-blocking regressions in auth, schedules, time, payments, and payroll preview flows.

### Product / Business

- Approve release timing and user impact communications.
- Confirm risk acceptance for the pre-prod candidate.
- Provide final business sign-off for the release checklist.
