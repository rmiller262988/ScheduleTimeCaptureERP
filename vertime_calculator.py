def calculate_overtime(hours: float, rules: dict):
    overtime = max(0, hours - rules["daily_overtime"])
    double_time = max(0, hours - rules["double_time"])
    return {
        "regular": hours - overtime,
        "overtime": overtime - double_time,
        "double_time": double_time
    }