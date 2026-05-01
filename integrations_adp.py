from integrations_base import PayrollAdapter


class ADPAdapter(PayrollAdapter):
    def map_time_entries(self, records):
        return {
            "timeCards": [
                {
                    "associateOID": e["external_adp_id"],
                    "workAssignments": [
                        {
                            "hoursWorked": e["hours"],
                            "payCode": "REG"
                        }
                    ]
                }
                for e in records
            ]
        }

    def push_time_entries(self, records):
        payload = self.map_time_entries(records)
        # POST to ADP Workforce Now API
        return {"status": "submitted", "payload": payload}