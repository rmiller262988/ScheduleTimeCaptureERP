from drift_detection import detect_labor_drift
from example_permissionguar import can_access
from forecast_service import forecast_demand
from labor_optimizer import optimize_staffing, optimize_with_skills
from union_rules import UNION_RULES


def test_forecast_demand_short_history_uses_all_points() -> None:
    assert forecast_demand([10, 20], window=7) == 15


def test_forecast_demand_uses_window_tail() -> None:
    assert forecast_demand([1, 2, 3, 4, 5, 6, 7, 8], window=3) == 7


def test_optimize_staffing_returns_expected_shape_and_values() -> None:
    result = optimize_staffing(demand_units=80, productivity_rate=10, cost_per_hour=25.0)
    assert result == {
        "required_hours": 8.0,
        "recommended_headcount": 1,
        "estimated_cost": 200.0,
    }


def test_optimize_with_skills_assigns_eligible_employees() -> None:
    demand = {"picker": 1, "loader": 2}
    employees = [
        {"id": "E1", "skills": ["picker", "loader"]},
        {"id": "E2", "skills": ["loader"]},
    ]

    result = optimize_with_skills(demand, employees)
    assert result[0]["role"] == "picker"
    assert len(result[0]["assigned"]) == 1
    assert result[1]["role"] == "loader"
    assert len(result[1]["assigned"]) == 2


def test_detect_labor_drift_threshold_behavior() -> None:
    assert detect_labor_drift(121, 100) == "High risk"
    assert detect_labor_drift(110, 100) == "Normal"


def test_can_access_handles_missing_permissions() -> None:
    assert can_access({"permissions": ["approve"]}, "approve") is True
    assert can_access({}, "approve") is False


def test_union_rules_contains_expected_local_settings() -> None:
    local_118 = UNION_RULES["LOCAL_118"]
    assert local_118["daily_overtime"] == 8
    assert local_118["weekly_overtime"] == 40
    assert local_118["double_time"] == 12