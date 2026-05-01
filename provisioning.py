def provision_tenant(tenant_id: str, name: str):
    return {
        "tenant_id": tenant_id,
        "name": name,
        "roles": ["employee", "manager", "payroll_admin"],
        "status": "ACTIVE"
    }