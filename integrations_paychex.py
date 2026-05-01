from integrations_base import PayrollAdapter


class PaychexAdapter(PayrollAdapter):
    def map_time_entries(self, records):
        return {
            "timeEntries": [
                {
                    "workerId": record.get("external_paychex_id"),
                    "hours": record.get("hours"),
                    "code": "REG",
                }
                for record in records
            ]
        }

    def push_time_entries(self, records):
        payload = self.map_time_entries(records)
        return {"status": "submitted", "payload": payload}