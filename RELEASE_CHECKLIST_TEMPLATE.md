# Release Checklist Template

Use this checklist for every release candidate. Copy this file to a new versioned file (example: `RELEASE_CHECKLIST_2026-04-07_v1.3.0.md`) and complete all sections.

## 1. Release Metadata

- [ ] Release version:
- [ ] Release date/time window:
- [ ] Change ticket / work item IDs:
- [ ] Release owner:
- [ ] Approvers:
- [ ] Target environment:
- [ ] Rollback owner:

## 2. Scope and Risk

- [ ] Scope summary documented (features, fixes, migrations)
- [ ] Breaking changes documented
- [ ] Risk level assigned (Low / Medium / High)
- [ ] User impact and comms plan documented

## 3. Code and Quality Gate

- [ ] PR approvals complete
- [ ] Branch protection checks passed
- [ ] CI lint passed
- [ ] CI tests passed
- [ ] Coverage threshold passed
- [ ] Docker build validation passed
- [ ] Bicep validation passed

## 4. Security and Compliance

- [ ] Secrets/credentials stored in approved secret manager only
- [ ] Dependency vulnerability scan reviewed
- [ ] Container image vulnerability scan reviewed
- [ ] RBAC and least-privilege access reviewed
- [ ] Audit requirements satisfied

## 5. Data and Integration Readiness

- [ ] Database migration impact reviewed
- [ ] Migration rollback plan validated
- [ ] Backup/restore checkpoints confirmed
- [ ] Vendor integration contracts verified (ADP/Workday/Paychex)
- [ ] Stripe webhook/test event verification complete

## 6. Pre-Deployment Verification

- [ ] Release artifact/image tag frozen
- [ ] Deployment variables and secrets verified
- [ ] Azure OIDC credentials verified
- [ ] Production environment approval gate ready
- [ ] On-call and incident channel confirmed

## 7. Deployment Execution

- [ ] CD workflow started
- [ ] ACR deployment/build step successful
- [ ] Container App deployment successful
- [ ] Post-deploy health check passed (`/healthz`)
- [ ] Smoke test suite passed

## 8. Post-Deployment Validation

- [ ] Auth token and protected route verified
- [ ] Core API endpoints verified
- [ ] Stripe checkout and webhook path verified
- [ ] Payroll export flow verified
- [ ] Logs/metrics/traces show no critical anomalies
- [ ] Error rate and latency within expected thresholds

## 9. Rollback and Incident Handling

- [ ] Previous active revision recorded
- [ ] Automatic rollback behavior validated or observed
- [ ] Manual rollback command path validated
- [ ] Incident created if rollback required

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
