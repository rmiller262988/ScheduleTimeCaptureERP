def detect_labor_drift(current_cost, baseline_cost):
    if not baseline_cost:
        return "Unknown"
    delta = (current_cost - baseline_cost) / baseline_cost
    if delta > 0.1:
        return "High risk"
    return "Normal"