from integrations_base import PayrollAdapter


class WorkdayAdapter(PayrollAdapter):
    def map_time_blocks(self, records):
        return {
            "timeBlocks": [
                {
                    "worker": e["external_workday_id"],
                    "hours": e["hours"],
                    "timeType": "Regular"
                }
                for e in records
            ]
        }

    def push_time_entries(self, records):
        return self.map_time_blocks(records)