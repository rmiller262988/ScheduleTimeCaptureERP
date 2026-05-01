def evaluate_rule(rule, context):
    try:
        threshold = rule["conditions"]["hours_per_day"][">"]
    except (KeyError, TypeError):
        return []
    if context.get("hours", 0) > threshold:
        return rule.get("actions", [])
    return []