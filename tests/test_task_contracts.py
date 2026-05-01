import pytest

import tasks_exports


def test_export_task_has_retry_contract() -> None:
    task = tasks_exports.export_time_entries
    assert Exception in task.autoretry_for
    assert task.retry_kwargs.get("max_retries") == 3


def test_export_task_routes_to_adp_adapter(monkeypatch) -> None:
    calls = []

    def fake_push(self, records):
        calls.append(("adp", records))
        return {"status": "submitted", "vendor": "adp", "payload": {"size": len(records)}}

    monkeypatch.setattr(tasks_exports.ADPAdapter, "push_time_entries", fake_push)
    result = tasks_exports.export_time_entries("adp", [{"external_adp_id": "X1", "hours": 9}])

    assert calls[0][0] == "adp"
    assert result["vendor"] == "adp"


def test_export_task_routes_to_workday_adapter(monkeypatch) -> None:
    calls = []

    def fake_push(self, records):
        calls.append(("workday", records))
        return {"status": "submitted", "vendor": "workday"}

    monkeypatch.setattr(tasks_exports.WorkdayAdapter, "push_time_entries", fake_push)
    result = tasks_exports.export_time_entries("workday", [{"external_workday_id": "W1", "hours": 8}])

    assert calls[0][0] == "workday"
    assert result["vendor"] == "workday"


def test_export_task_routes_to_paychex_adapter(monkeypatch) -> None:
    calls = []

    def fake_push(self, records):
        calls.append(("paychex", records))
        return {"status": "submitted", "vendor": "paychex"}

    monkeypatch.setattr(tasks_exports.PaychexAdapter, "push_time_entries", fake_push)
    result = tasks_exports.export_time_entries("paychex", [{"external_paychex_id": "P1", "hours": 7.5}])

    assert calls[0][0] == "paychex"
    assert result["vendor"] == "paychex"


def test_export_task_rejects_unknown_vendor() -> None:
    with pytest.raises(ValueError, match="Unsupported vendor"):
        tasks_exports.export_time_entries("unknown", [{"hours": 1}])