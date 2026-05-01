def simulate_labor_cost(units, productivity, rate, overtime_rate):
    hours_needed = units / productivity
    regular_hours = min(hours_needed, 40)
    overtime_hours = max(0, hours_needed - 40)

    return {
        "regular_cost": regular_hours * rate,
        "overtime_cost": overtime_hours * rate * overtime_rate,
        "total_cost": (
            regular_hours * rate +
            overtime_hours * rate * overtime_rate
        )
    }