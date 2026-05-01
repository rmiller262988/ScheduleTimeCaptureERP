# MONITORING_AND_ALERTING.md

## Monitoring, Dashboards, and Alerting for Pre-Production/Production

### 1. Logging & Error Handling
- Python logging is configured (see app_logging.py, main.py)
- All requests are logged with timing and status
- Errors are logged via logger.exception in service code
- For production, integrate with a log aggregator (Azure Monitor, ELK, Datadog, etc.)
- For error alerting, consider Sentry or Azure Application Insights

### 2. Metrics & Dashboards
- Expose a /healthz endpoint for liveness/readiness probes
- For advanced metrics, add Prometheus or OpenTelemetry instrumentation
- Use Azure Monitor or Grafana for dashboards (requires metrics export)

### 3. Alerting
- Set up alerts in your cloud provider (Azure Monitor Alerts, etc.) for:
  - High error rates (5xx responses)
  - High latency (X-Process-Time-Ms header)
  - Service downtime (failed /healthz checks)
- Integrate alerting with email, Teams, Slack, or PagerDuty

### 4. Next Steps
- Add Prometheus FastAPI middleware or OpenTelemetry for metrics
- Add Sentry SDK for error tracking
- Document runbook for on-call engineers

---

_This file is a checklist and guidance. Let me know if you want code for Prometheus, Sentry, or Azure Monitor integration!_
