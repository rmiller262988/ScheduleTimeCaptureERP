import pytest

from integrations_adp import ADPAdapter
from integrations_base import PayrollAdapter
from integrations_workday import WorkdayAdapter


def test_base_adapter_requires_implementation() -> None:
    with pytest.raises(NotImplementedError):
        PayrollAdapter().push_time_entries([])


def test_adp_adapter_maps_and_pushes_time_entries() -> None:
    records = [{"external_adp_id": "A1", "hours": 8}]
    adapter = ADPAdapter()
    mapped = adapter.map_time_entries(records)
    assert mapped["timeCards"][0]["associateOID"] == "A1"
    assert mapped["timeCards"][0]["workAssignments"][0]["hoursWorked"] == 8

    pushed = adapter.push_time_entries(records)
    assert pushed["status"] == "submitted"
    assert pushed["payload"] == mapped


def test_workday_adapter_maps_blocks() -> None:
    records = [{"external_workday_id": "W1", "hours": 7.5}]
    adapter = WorkdayAdapter()
    mapped = adapter.map_time_blocks(records)
    assert mapped["timeBlocks"][0]["worker"] == "W1"
    assert mapped["timeBlocks"][0]["hours"] == 7.5
    assert adapter.push_time_entries(records) == mapped