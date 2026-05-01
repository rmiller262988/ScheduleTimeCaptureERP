def forecast_demand(history: list[int], window: int = 7):
    if not history:
        return 0.0
    if len(history) < window:
        return sum(history) / len(history)
    return sum(history[-window:]) / window