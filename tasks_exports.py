from functools import lru_cache

from integrations_adp import ADPAdapter
from integrations_paychex import PaychexAdapter
from integrations_workday import WorkdayAdapter
from tasks_celery_app import celery


def _get_adapter_for_vendor(vendor: str):
    adapter_by_vendor = {
        "adp": ADPAdapter,
        "paychex": PaychexAdapter,
        "workday": WorkdayAdapter,
    }
    adapter_class = adapter_by_vendor.get(vendor.lower())
    if adapter_class is None:
        raise ValueError(f"Unsupported vendor: {vendor}")
    return _adapter_instance(adapter_class)


@lru_cache(maxsize=3)
def _adapter_instance(adapter_class):
    return adapter_class()

@celery.task(bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 3})
def export_time_entries(self, vendor: str, entries: list):
    adapter = _get_adapter_for_vendor(vendor)
    return adapter.push_time_entries(entries)