from board_narrative import BOARD_NARRATIVE_EXAMPLE
from canonocial_entities import CANONICAL_ENTITIES
from country_configuration_model import COUNTRY_CONFIGURATION
from evidence_package_example import EVIDENCE_PACKAGE_EXAMPLE
from example_api_output import EXAMPLE_API_OUTPUT
from example_rule import EXAMPLE_RULE
from feature_flags import FEATURE_FLAGS
from forecast_api import FORECAST_METHOD, FORECAST_PATH


def test_forecast_api_contract_constants() -> None:
    assert FORECAST_METHOD == "POST"
    assert FORECAST_PATH == "/api/v1/forecast"


def test_feature_flags_values() -> None:
    assert FEATURE_FLAGS["skills_scheduling"] is True
    assert FEATURE_FLAGS["forecasting_v2"] is False


def test_country_configuration_shape() -> None:
    assert COUNTRY_CONFIGURATION["country"] == "US"
    assert COUNTRY_CONFIGURATION["labor_laws"]["meal_break_required"] is True


def test_example_api_output_contains_recommended_action() -> None:
    assert EXAMPLE_API_OUTPUT["anomaly"] is True
    assert "recommended_action" in EXAMPLE_API_OUTPUT


def test_example_rule_requires_approval() -> None:
    assert EXAMPLE_RULE["requires_approval"] is True
    assert EXAMPLE_RULE["approver_role"] == "manager"


def test_board_narrative_contains_risks_and_mitigations() -> None:
    assert len(BOARD_NARRATIVE_EXAMPLE["key_risks"]) >= 1
    assert len(BOARD_NARRATIVE_EXAMPLE["mitigations"]) >= 1


def test_canonical_entities_has_fact_labor_hours() -> None:
    fact = CANONICAL_ENTITIES["fact_labor_hours"]
    assert fact["tenant"] == "acme"
    assert fact["overtime_hours"] == 24


def test_evidence_package_contains_expected_links() -> None:
    links = EVIDENCE_PACKAGE_EXAMPLE["evidence_links"]
    assert "audit_events.csv" in links
    assert EVIDENCE_PACKAGE_EXAMPLE["violations"] == 0