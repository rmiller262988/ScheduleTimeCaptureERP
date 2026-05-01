# Production OAuth2 & OIDC Security Checklist

1. **Use HTTPS everywhere** (enforced in config.py for preprod/prod)
2. **Set strong JWT_SECRET** and rotate regularly
3. **Set secure, unique OIDC client_id/client_secret** (never commit secrets)
4. **Restrict allowed redirect URIs** in OIDC provider
5. **Validate tokens and userinfo** from IdP
6. **Enforce user roles/permissions** after login
7. **Log all auth events and errors** for audit
8. **Set short token lifetimes** and use refresh tokens if needed
9. **Revoke tokens on logout or password change**
10. **Test with real IdP in staging/preprod**
11. **Monitor for suspicious login attempts**
12. **Document recovery and breach notification process**

_Review this checklist before go-live for every environment._
