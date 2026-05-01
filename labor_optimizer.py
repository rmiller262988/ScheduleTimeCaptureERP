
def optimize_staffing(demand_units: int, productivity_rate: int, cost_per_hour: float):
    if not productivity_rate:
        raise ValueError("productivity_rate must be a non-zero positive number")
    required_hours = demand_units / productivity_rate
    recommended_headcount = round(required_hours / 8)

    return {
        "required_hours": required_hours,
        "recommended_headcount": recommended_headcount,
        "estimated_cost": required_hours * cost_per_hour
    }


def optimize_with_skills(demand: dict, employees: list):
    assignments = []
    for role, required in demand.items():
        eligible = [e for e in employees if role in e["skills"]]
        assignments.append({
            "role": role,
            "assigned": eligible[:required]
        })
    return assignments
