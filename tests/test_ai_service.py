from ai_models import TorchNotAvailableError, create_labor_demand_regressor, is_torch_available
from ai_service import AIServiceLayer


def test_register_and_predict_with_callable() -> None:
    service = AIServiceLayer()
    service.register_predictor("labor_demand_stub", lambda features: sum(features) / len(features))

    result = service.predict("labor_demand_stub", [8.0, 10.0, 12.0])
    assert result["model"] == "labor_demand_stub"
    assert result["prediction"] == 10.0


def test_predict_unknown_model_raises_key_error() -> None:
    service = AIServiceLayer()

    try:
        service.predict("missing_model", [1.0])
        raise AssertionError("Expected KeyError")
    except KeyError as exc:
        assert "Unknown model" in str(exc)


def test_pytorch_model_registration_behavior() -> None:
    service = AIServiceLayer()

    if not is_torch_available():
        try:
            _ = create_labor_demand_regressor()
            raise AssertionError("Expected TorchNotAvailableError")
        except TorchNotAvailableError:
            pass
        return

    model = create_labor_demand_regressor(input_size=3, hidden_size=4)
    service.register_pytorch_model("labor_demand_torch", model)
    result = service.predict("labor_demand_torch", [1.0, 2.0, 3.0])

    assert result["model"] == "labor_demand_torch"
    assert isinstance(result["prediction"], float)
