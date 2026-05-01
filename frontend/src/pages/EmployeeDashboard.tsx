import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { useAuth } from "../auth/AuthContext";
import { clockIn, clockOut, getMyTimeEntries } from "../lib/api";

export function EmployeeDashboard() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [statusMessage, setStatusMessage] = useState("Ready to track time.");

  const { data: timeData, isLoading: loadingTime } = useQuery({
    queryKey: ["my-time-entries"],
    queryFn: getMyTimeEntries,
  });

  const clockInMutation = useMutation({
    mutationFn: (employeeId: string) => clockIn(employeeId),
    onSuccess: () => {
      setStatusMessage("Clock-in recorded.");
      void queryClient.invalidateQueries({ queryKey: ["my-time-entries"] });
    },
    onError: () => setStatusMessage("Clock-in failed. Check your role and employee ID."),
  });

  const clockOutMutation = useMutation({
    mutationFn: (employeeId: string) => clockOut(employeeId),
    onSuccess: () => {
      setStatusMessage("Clock-out recorded.");
      void queryClient.invalidateQueries({ queryKey: ["my-time-entries"] });
    },
    onError: () => setStatusMessage("Clock-out failed. No open shift or insufficient access."),
  });

  const defaultEmployeeId = user?.username ?? "employee-001";

  function formatDt(iso: string | null): string {
    if (!iso) return "—";
    return new Date(iso).toLocaleString();
  }

  return (
    <section>
      <header className="page-header">
        <p className="kicker">Employee Hub</p>
        <h2>Shift Pulse</h2>
        <p>Track attendance quickly and surface issues before payroll cutover.</p>
      </header>

      <div className="grid-two">
        <article className="panel">
          <h3>Time Actions</h3>
          <p>Employee ID used: <strong>{defaultEmployeeId}</strong></p>
          <div className="button-row">
            <button
              disabled={clockInMutation.isPending}
              onClick={() => clockInMutation.mutate(defaultEmployeeId)}
              type="button"
            >
              Clock In
            </button>
            <button
              className="ghost"
              disabled={clockOutMutation.isPending}
              onClick={() => clockOutMutation.mutate(defaultEmployeeId)}
              type="button"
            >
              Clock Out
            </button>
          </div>
          <p aria-live="polite" className="status" role="status">
            {statusMessage}
          </p>
        </article>

        <article className="panel">
          <h3>Recent Shifts</h3>
          {loadingTime && <p className="status">Loading…</p>}
          {!loadingTime && (!timeData?.entries || timeData.entries.length === 0) && (
            <p className="status">No time entries yet.</p>
          )}
          {timeData?.entries && timeData.entries.length > 0 && (
            <table className="data-table">
              <caption className="sr-only">Recent employee time entries</caption>
              <thead>
                <tr>
                  <th>Clock In</th>
                  <th>Clock Out</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {timeData.entries.map((e) => (
                  <tr key={e.id}>
                    <td>{formatDt(e.clock_in)}</td>
                    <td>{formatDt(e.clock_out)}</td>
                    <td>{e.approved ? "✓ Approved" : e.clock_out ? "Pending" : "Open"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </article>
      </div>
    </section>
  );
}
