# Workforce App Summary

Date: 2026-04-10

## What This App Does

This application is a workforce operations API built on FastAPI. It supports employee time tracking, manager scheduling, payroll preview, billing/subscription handling, and payroll vendor export workflows.

In practical terms, it helps teams run a workforce system of engagement by:

- Authenticating users and enforcing role-based permissions.
- Capturing clock-in and clock-out events.
- Letting managers create and review schedules.
- Generating payroll preview calculations from persisted time entries.
- Integrating with payroll vendors (ADP, Workday, Paychex) via adapter contracts.
- Managing Stripe subscription checkout and webhook-driven subscription state updates.

## Primary User Roles

- Employee: can access employee-level features such as personal time workflows.
- Manager: can manage schedules and manager-level workflows.
- Admin: full privileged operations where configured.

Role checks are enforced in route dependencies and protected endpoints.

## Core API Domains

The service is organized into API domains under versioned routes:

- Auth: user registration, token issuance, identity lookup, password reset flow.
- Time: clock-in, clock-out, and time-entry retrieval routes.
- Schedules: schedule creation/listing with role enforcement.
- Payroll Preview: manager/admin payroll preview calculations for a period.
- Payments: Stripe checkout session creation, webhook processing, and subscription lookup.

A health endpoint is exposed at:

- GET /healthz

## Main Business Flows

1. Authentication and Access

- User registers with a role.
- User obtains a bearer token through OAuth2 password flow.
- Protected endpoints validate token and role.

1. Time Capture to Payroll Preview

- Employee clocks in and later clocks out.
- Time entries are persisted in the database.
- Manager/admin requests payroll preview for a period.
- API returns per-employee hours, base rate, and gross estimate summary.

1. Billing and Subscription State

- Client requests Stripe checkout session.
- Stripe sends signed webhook events.
- Webhook events are validated and deduplicated.
- Subscription records are created/updated and cached in Redis.

1. Payroll Vendor Export Abstraction

- Vendor adapters map internal records to vendor-specific payload shapes.
- Export tasks call the appropriate adapter by vendor.
- Contract tests guard payload schema expectations.

## Technical Architecture

Backend and Runtime:

- FastAPI application with middleware for gzip compression and request timing headers.
- SQLAlchemy ORM models and session management.
- Alembic migration stack for schema evolution.
- Celery task wiring for async export/webhook delivery operations.

Storage and State:

- Primary relational database via DATABASE_URL.
- Redis used for selected cache paths and Celery transport/backend.

Security and Reliability:

- JWT-based auth with configurable secret and algorithm.
- Password hashing and token validation helpers.
- Webhook signature validation and idempotency recording.
- Request-level observability headers and structured completion logs.

## Deployment Model

The app is designed for Azure Container Apps deployment.

Infrastructure and CI/CD include:

- Bicep templates for ACR and Container App resources.
- Managed identity pull from ACR.
- Container App secrets/environment variable wiring for runtime config.
- Container probes (startup/readiness/liveness) and baseline scaling settings.
- Deployment workflow with:

  - quality gate checks,
  - vulnerability scans,
  - image build/push,
  - database migrations,
  - post-deploy health and authenticated smoke checks,
  - automatic rollback on health failure.

## Integrations

- Stripe for billing checkout and subscription webhooks.
- Payroll vendor adapters for:
  - ADP
  - Workday
  - Paychex

A separate live probe workflow is present for environment-side sandbox connectivity/auth checks.

## Testing and Quality Status (Current)

Current local baseline at time of this summary:

- Lint: passing.
- Smoke test: passing.
- Full pytest suite: passing.
- Coverage gate: passing.

Automated workflows include lint, tests, coverage gating, container build validation, Bicep validation, dependency scanning, and container vulnerability scanning.

## Typical Stakeholders

- Engineering: feature development and correctness.
- QA: functional and regression verification.
- DevOps/SRE: deployment reliability, rollback, monitoring, and operations.
- Security: secret handling, scan results, and access controls.
- Product/Business: release readiness and operational sign-off.

## In One Sentence

This app is a production-oriented workforce operations API that connects time capture, scheduling, payroll preview, billing, and vendor integration workflows behind a secured, tested, and automated Azure deployment pipeline.
