def detect_time_anomaly(hours_today, avg_hours, threshold=2.5):
    deviation = abs(hours_today - avg_hours)
    return deviation > threshold