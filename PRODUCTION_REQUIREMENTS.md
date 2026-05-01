# PRODUCTION_REQUIREMENTS.md

## Uptime & Reliability
- Deploy with redundancy (multiple replicas, load balancer)
- Health checks configured and used by orchestrator
- Automated monitoring and alerting (Azure Monitor, etc.)
- Automated recovery (auto-restart, self-healing)
- Regular backups and disaster recovery plan
- SLI/SLO tracking for uptime and latency

## Monitoring & Alerting
- Log aggregation (Azure Monitor, ELK, Datadog, etc.)
- Metrics collection (Prometheus, OpenTelemetry, Azure Monitor)
- Dashboards for key metrics and health
- Alerting for errors, downtime, and latency

## Error Handling
- API error handling with HTTPException and logging
- Global exception handler for unhandled errors
- Integration with error tracking (Sentry, Azure Monitor)

## Security
- OAuth2 and OIDC with strong secrets
- Secure environment variable management
- Regular dependency and vulnerability scanning
- Role-based access control

## CI/CD & Testing
- Automated tests for all major flows
- CI pipeline runs tests and linting on every PR
- Automated deployment to staging/preprod/prod

## Environments
- Separate configs for dev, sandbox, preprod, prod
- .env files for each environment

## Documentation
- API docs (OpenAPI/Swagger)
- Sample payloads and test data
- Runbooks for on-call and incident response

---

_Review and update this file before every major release. Let me know if you want automation or code samples for any item!_
