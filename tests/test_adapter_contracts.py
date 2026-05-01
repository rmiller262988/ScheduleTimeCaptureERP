"""Adapter contract tests.

These tests verify the *mapping* and *push* behaviour of every vendor adapter
without making real HTTP calls.  They serve as a regression guard: if the
output shape changes the receiving vendor API will break, so any field rename
or structural change must be a conscious decision reflected here.
"""

import pytest

from integrations_adp import ADPAdapter
from integrations_base import PayrollAdapter
from integrations_paychex import PaychexAdapter
from integrations_workday import WorkdayAdapter

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

ADP_RECORD = {"external_adp_id": "AID001", "hours": 8.0}
WORKDAY_RECORD = {"external_workday_id": "WID001", "hours": 7.5}
PAYCHEX_RECORD = {"external_paychex_id": "PID001", "hours": 6.0}


# ---------------------------------------------------------------------------
# Base adapter contract
# ---------------------------------------------------------------------------

class _ConcreteAdapter(PayrollAdapter):
    def push_time_entries(self, records):
        return records


def test_base_adapter_push_raises_not_implemented() -> None:
    with pytest.raises(NotImplementedError):
        PayrollAdapter().push_time_entries([])


def test_base_adapter_subclass_can_override() -> None:
    adapter = _ConcreteAdapter()
    assert adapter.push_time_entries([{"x": 1}]) == [{"x": 1}]


# ---------------------------------------------------------------------------
# ADP adapter
# ---------------------------------------------------------------------------

class TestADPAdapter:
    def setup_method(self):
        self.adapter = ADPAdapter()

    def test_map_single_record_shape(self) -> None:
        result = self.adapter.map_time_entries([ADP_RECORD])
        assert "timeCards" in result
        assert len(result["timeCards"]) == 1

    def test_map_record_fields(self) -> None:
        card = self.adapter.map_time_entries([ADP_RECORD])["timeCards"][0]
        assert card["associateOID"] == "AID001"
        assert card["workAssignments"][0]["hoursWorked"] == 8.0
        assert card["workAssignments"][0]["payCode"] == "REG"

    def test_map_multiple_records(self) -> None:
        records = [
            {"external_adp_id": "A1", "hours": 4.0},
            {"external_adp_id": "A2", "hours": 5.5},
        ]
        result = self.adapter.map_time_entries(records)
        assert len(result["timeCards"]) == 2
        assert result["timeCards"][1]["associateOID"] == "A2"

    def test_map_empty_list(self) -> None:
        result = self.adapter.map_time_entries([])
        assert result == {"timeCards": []}

    def test_push_returns_submitted_status(self) -> None:
        result = self.adapter.push_time_entries([ADP_RECORD])
        assert result["status"] == "submitted"

    def test_push_embeds_mapped_payload(self) -> None:
        result = self.adapter.push_time_entries([ADP_RECORD])
        assert "payload" in result
        assert "timeCards" in result["payload"]

    def test_push_preserves_record_count(self) -> None:
        records = [{"external_adp_id": f"A{i}", "hours": i} for i in range(5)]
        result = self.adapter.push_time_entries(records)
        assert len(result["payload"]["timeCards"]) == 5


# ---------------------------------------------------------------------------
# Workday adapter
# ---------------------------------------------------------------------------

class TestWorkdayAdapter:
    def setup_method(self):
        self.adapter = WorkdayAdapter()

    def test_map_single_record_shape(self) -> None:
        result = self.adapter.map_time_blocks([WORKDAY_RECORD])
        assert "timeBlocks" in result
        assert len(result["timeBlocks"]) == 1

    def test_map_record_fields(self) -> None:
        block = self.adapter.map_time_blocks([WORKDAY_RECORD])["timeBlocks"][0]
        assert block["worker"] == "WID001"
        assert block["hours"] == 7.5
        assert block["timeType"] == "Regular"

    def test_map_multiple_records(self) -> None:
        records = [
            {"external_workday_id": "W1", "hours": 2.0},
            {"external_workday_id": "W2", "hours": 3.0},
        ]
        result = self.adapter.map_time_blocks(records)
        assert len(result["timeBlocks"]) == 2
        assert result["timeBlocks"][0]["worker"] == "W1"

    def test_map_empty_list(self) -> None:
        result = self.adapter.map_time_blocks([])
        assert result == {"timeBlocks": []}

    def test_push_returns_mapped_blocks(self) -> None:
        result = self.adapter.push_time_entries([WORKDAY_RECORD])
        assert "timeBlocks" in result
        assert result["timeBlocks"][0]["worker"] == "WID001"

    def test_push_preserves_record_count(self) -> None:
        records = [{"external_workday_id": f"W{i}", "hours": i} for i in range(4)]
        result = self.adapter.push_time_entries(records)
        assert len(result["timeBlocks"]) == 4

    def test_push_uses_map_time_blocks(self) -> None:
        """push_time_entries must delegate to map_time_blocks (not bypass it)."""
        called = []
        original = self.adapter.map_time_blocks

        def spy(*args, **kwargs):
            called.append(True)
            return original(*args, **kwargs)

        self.adapter.map_time_blocks = spy
        self.adapter.push_time_entries([WORKDAY_RECORD])
        assert called, "push_time_entries did not call map_time_blocks"


# ---------------------------------------------------------------------------
# Paychex adapter
# ---------------------------------------------------------------------------

class TestPaychexAdapter:
    def setup_method(self):
        self.adapter = PaychexAdapter()

    def test_map_single_record_shape(self) -> None:
        result = self.adapter.map_time_entries([PAYCHEX_RECORD])
        assert "timeEntries" in result
        assert len(result["timeEntries"]) == 1

    def test_map_record_fields(self) -> None:
        entry = self.adapter.map_time_entries([PAYCHEX_RECORD])["timeEntries"][0]
        assert entry["workerId"] == "PID001"
        assert entry["hours"] == 6.0
        assert entry["code"] == "REG"

    def test_map_multiple_records(self) -> None:
        records = [
            {"external_paychex_id": "P1", "hours": 1.5},
            {"external_paychex_id": "P2", "hours": 2.5},
        ]
        result = self.adapter.map_time_entries(records)
        assert len(result["timeEntries"]) == 2
        assert result["timeEntries"][1]["workerId"] == "P2"

    def test_map_empty_list(self) -> None:
        result = self.adapter.map_time_entries([])
        assert result == {"timeEntries": []}

    def test_map_missing_optional_fields_are_none(self) -> None:
        """Records without optional fields must not raise; fields must be None."""
        entry = self.adapter.map_time_entries([{}])["timeEntries"][0]
        assert entry["workerId"] is None
        assert entry["hours"] is None

    def test_push_returns_submitted_status(self) -> None:
        result = self.adapter.push_time_entries([PAYCHEX_RECORD])
        assert result["status"] == "submitted"

    def test_push_embeds_mapped_payload(self) -> None:
        result = self.adapter.push_time_entries([PAYCHEX_RECORD])
        assert "payload" in result
        assert "timeEntries" in result["payload"]

    def test_push_preserves_record_count(self) -> None:
        records = [{"external_paychex_id": f"P{i}", "hours": i} for i in range(3)]
        result = self.adapter.push_time_entries(records)
        assert len(result["payload"]["timeEntries"]) == 3


# ---------------------------------------------------------------------------
# Cross-adapter shape consistency
# ---------------------------------------------------------------------------

class TestCrossAdapterConsistency:
    """Verify that all adapters share the same external push contract."""

    @pytest.mark.parametrize("adapter,record", [
        (ADPAdapter(), ADP_RECORD),
        (WorkdayAdapter(), WORKDAY_RECORD),
        (PaychexAdapter(), PAYCHEX_RECORD),
    ])
    def test_push_returns_dict(self, adapter, record) -> None:
        result = adapter.push_time_entries([record])
        assert isinstance(result, dict)

    @pytest.mark.parametrize("adapter,record", [
        (ADPAdapter(), ADP_RECORD),
        (PaychexAdapter(), PAYCHEX_RECORD),
    ])
    def test_push_has_status_key(self, adapter, record) -> None:
        result = adapter.push_time_entries([record])
        assert "status" in result

    @pytest.mark.parametrize("adapter", [ADPAdapter(), WorkdayAdapter(), PaychexAdapter()])
    def test_push_empty_list_does_not_raise(self, adapter) -> None:
        result = adapter.push_time_entries([])
        assert isinstance(result, dict)
