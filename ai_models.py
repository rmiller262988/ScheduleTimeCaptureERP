"""PyTorch model definitions for workforce AI use-cases.

This module is intentionally safe to import even when torch is not installed.
Model classes become usable when the optional AI dependency set is installed.
"""

from __future__ import annotations

from importlib import import_module


class TorchNotAvailableError(RuntimeError):
    """Raised when a torch-backed action is called without torch installed."""


def is_torch_available() -> bool:
    try:
        import_module("torch")
        return True
    except Exception:
        return False


def require_torch():
    if not is_torch_available():
        raise TorchNotAvailableError(
            "PyTorch is not installed. Install optional AI deps: `pip install -r requirements-ai.txt`."
        )
    torch = import_module("torch")
    nn = import_module("torch.nn")

    return torch, nn


def create_labor_demand_regressor(input_size: int = 8, hidden_size: int = 32):
    """Create a torch MLP for labor demand forecasting."""
    _torch, nn = require_torch()
    return nn.Sequential(
        nn.Linear(input_size, hidden_size),
        nn.ReLU(),
        nn.Linear(hidden_size, hidden_size),
        nn.ReLU(),
        nn.Linear(hidden_size, 1),
    )


def create_overtime_risk_classifier(input_size: int = 8, hidden_size: int = 32):
    """Create a torch binary classifier for overtime risk."""
    _torch, nn = require_torch()
    return nn.Sequential(
        nn.Linear(input_size, hidden_size),
        nn.ReLU(),
        nn.Linear(hidden_size, hidden_size),
        nn.ReLU(),
        nn.Linear(hidden_size, 1),
        nn.Sigmoid(),
    )

