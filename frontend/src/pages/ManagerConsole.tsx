import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { createSchedule, getPayrollPreview, getSchedules } from "../lib/api";

export function ManagerConsole() {
  const queryClient = useQueryClient();
  const [location, setLocation] = useState("WH-A");
  const [shift, setShift] = useState("AM");
  const [period, setPeriod] = useState("2026-04");
  const [message, setMessage] = useState("No manager actions run yet.");

  const { data: schedulesData, isLoading: loadingSchedules } = useQuery({
    queryKey: ["schedules"],
    queryFn: getSchedules,
  });

  const scheduleMutation = useMutation({
    mutationFn: () => createSchedule({ location, shift }),
    onSuccess: () => {
      setMessage("Schedule published.");
      void queryClient.invalidateQueries({ queryKey: ["schedules"] });
    },
    onError: () => setMessage("Schedule publish failed. Manager/Admin role required."),
  });

  const payrollMutation = useMutation({
    mutationFn: () => getPayrollPreview(period),
    onSuccess: (data) => {
      setMessage(`Payroll preview loaded for ${data.period}. Employees: ${data.employees.length}.`);
    },
    onError: () => setMessage("Payroll preview failed. Manager/Admin role required."),
  });

  function formatDt(iso: string | null): string {
    if (!iso) return "—";
    return new Date(iso).toLocaleString();
  }

  return (
    <section>
      <header className="page-header">
        <p className="kicker">Manager Console</p>
        <h2>Operations Flight Deck</h2>
        <p>Publish schedules and preview payroll outcomes from one control center.</p>
      </header>

      <div className="grid-two">
        <article className="panel">
          <h3>Create Schedule</h3>
          <label htmlFor="location">Location</label>
          <input id="location" onChange={(e) => setLocation(e.target.value)} value={location} />

          <label htmlFor="shift">Shift</label>
          <input id="shift" onChange={(e) => setShift(e.target.value)} value={shift} />

          <button disabled={scheduleMutation.isPending} onClick={() => scheduleMutation.mutate()} type="button">
            Publish Schedule
          </button>
        </article>

        <article className="panel">
          <h3>Payroll Preview</h3>
          <label htmlFor="period">Period (YYYY-MM)</label>
          <input id="period" onChange={(e) => setPeriod(e.target.value)} value={period} />

          <button className="ghost" disabled={payrollMutation.isPending} onClick={() => payrollMutation.mutate()} type="button">
            Load Preview
          </button>
        </article>
      </div>

      <p aria-live="polite" className="status" role="status">
        {message}
      </p>

      <article className="panel" style={{ marginTop: "1.5rem" }}>
        <h3>Published Schedules</h3>
        {loadingSchedules && <p className="status">Loading…</p>}
        {!loadingSchedules && (!schedulesData?.schedules || schedulesData.schedules.length === 0) && (
          <p className="status">No schedules published yet.</p>
        )}
        {schedulesData?.schedules && schedulesData.schedules.length > 0 && (
          <table className="data-table">
            <caption className="sr-only">Published schedules</caption>
            <thead>
              <tr>
                <th>Location</th>
                <th>Shift</th>
                <th>Created By</th>
                <th>Created At</th>
              </tr>
            </thead>
            <tbody>
              {schedulesData.schedules.map((s) => (
                <tr key={s.id}>
                  <td>{s.location}</td>
                  <td>{s.shift}</td>
                  <td>{s.created_by}</td>
                  <td>{formatDt(s.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </article>
    </section>
  );
}
