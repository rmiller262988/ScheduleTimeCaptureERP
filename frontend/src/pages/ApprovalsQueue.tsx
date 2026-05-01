import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { approveTimeEntry, getPendingTimeEntries, rejectTimeEntry } from "../lib/api";

export function ApprovalsQueue() {
  const queryClient = useQueryClient();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["pending-time-entries"],
    queryFn: getPendingTimeEntries,
  });

  const approveMutation = useMutation({
    mutationFn: (entryId: number) => approveTimeEntry(entryId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["pending-time-entries"] }),
  });

  const rejectMutation = useMutation({
    mutationFn: (entryId: number) => rejectTimeEntry(entryId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["pending-time-entries"] }),
  });

  function formatDt(iso: string | null): string {
    if (!iso) return "—";
    return new Date(iso).toLocaleString();
  }

  function calcHours(clockIn: string | null, clockOut: string | null): string {
    if (!clockIn || !clockOut) return "—";
    const diff = (new Date(clockOut).getTime() - new Date(clockIn).getTime()) / 3_600_000;
    return `${diff.toFixed(2)} h`;
  }

  const isActionPending = () =>
    approveMutation.isPending || rejectMutation.isPending;

  return (
    <section>
      <header className="page-header">
        <p className="kicker">Manager Console</p>
        <h2>Approval Queue</h2>
        <p>Review completed shifts and approve or reject them before payroll cutover.</p>
      </header>

      <article className="panel">
        {isLoading && <p className="status">Loading pending entries…</p>}
        {isError && <p className="status">Failed to load pending entries.</p>}
        {!isLoading && !isError && (!data?.entries || data.entries.length === 0) && (
          <p className="status">No shifts awaiting approval.</p>
        )}
        {data?.entries && data.entries.length > 0 && (
          <table className="data-table">
            <caption className="sr-only">Pending time entries awaiting manager decision</caption>
            <thead>
              <tr>
                <th>Employee</th>
                <th>Clock In</th>
                <th>Clock Out</th>
                <th>Hours</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.entries.map((e) => (
                <tr key={e.id}>
                  <td>{e.employee_id}</td>
                  <td>{formatDt(e.clock_in)}</td>
                  <td>{formatDt(e.clock_out)}</td>
                  <td>{calcHours(e.clock_in, e.clock_out)}</td>
                  <td>
                    <div className="button-row">
                      <button
                        aria-label={`Approve time entry ${e.id} for ${e.employee_id}`}
                        disabled={isActionPending()}
                        onClick={() => approveMutation.mutate(e.id)}
                        type="button"
                      >
                        Approve
                      </button>
                      <button
                        aria-label={`Reject time entry ${e.id} for ${e.employee_id}`}
                        className="ghost"
                        disabled={isActionPending()}
                        onClick={() => rejectMutation.mutate(e.id)}
                        type="button"
                      >
                        Reject
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </article>
    </section>
  );
}
