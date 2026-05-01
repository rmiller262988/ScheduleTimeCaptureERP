PLAN_FEATURES = {
    "core": {"time", "scheduling"},
    "pro": {"time", "scheduling", "approvals", "exports"},
    "enterprise": {"*"}
}

def require_feature(plan: str, feature: str):
    allowed = PLAN_FEATURES.get(plan, set())
    return feature in allowed or "*" in allowed